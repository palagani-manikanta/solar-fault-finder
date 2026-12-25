"""Read an uploaded CSV into rows of time, unit, voltage, current, irradiance and temperature."""

import io
import re

import pandas as pd

from fault_model.daily import TEMPERATURES, AnalysisError

MAX_ROWS = 500_000
MAX_COLUMNS = 200
MAX_TEMPERATURE_GAPS = 0.05
MAX_IRRADIANCE = 2000  # W/m2. Even sunlight reflected by clouds stays below this
COLUMN = re.compile(r"^(voltage|current)(?:_([a-z0-9]{1,20}))?$")


def read_readings(content: bytes) -> pd.DataFrame:
    """Accept voltage and current, or voltage_1, current_1, voltage_2, current_2 and so on."""
    # Checked before parsing, because a very wide file can use up all the memory.
    if any(line.count(b",") >= MAX_COLUMNS for line in io.BytesIO(content)):
        raise AnalysisError(f"The file has more than {MAX_COLUMNS} columns.")
    try:
        # index_col=False keeps columns in place when rows end with an extra comma.
        raw = pd.read_csv(io.BytesIO(content), nrows=MAX_ROWS + 1, encoding="utf-8-sig", index_col=False)
    except (ValueError, UnicodeDecodeError, pd.errors.ParserError) as error:
        raise AnalysisError("The file is not a readable CSV.") from error
    if len(raw) > MAX_ROWS:
        raise AnalysisError(f"The file has more than {MAX_ROWS:,} rows. Split it and try again.")
    raw.columns = [str(name).strip().lower() for name in raw.columns]
    if raw.columns.duplicated().any():
        raise AnalysisError("Two columns have the same name.")
    for name in ("timestamp", "irradiance"):
        if name not in raw.columns:
            raise AnalysisError(f"The file needs a column named {name}.")

    units: dict[str, set[str]] = {}
    for name in raw.columns:
        if match := COLUMN.match(name):
            units.setdefault(match[2] or "", set()).add(match[1])
    if not units:
        raise AnalysisError("The file needs voltage and current columns.")
    if any(measures != {"voltage", "current"} for measures in units.values()):
        raise AnalysisError("Every voltage column needs a matching current column.")

    time = parse_times(raw["timestamp"])
    irradiance = numbers(raw, "irradiance")
    impossible = irradiance > MAX_IRRADIANCE
    if impossible.mean() > 0.01:
        raise AnalysisError("The column irradiance must be in W/m².")
    # One wrong spike would otherwise count as the strongest sun of its day.
    shared = {"irradiance": irradiance.mask(impossible)}
    if temperature := next((name for name in TEMPERATURES if name in raw.columns), None):
        shared[temperature] = numbers(raw, temperature)
        if not shared[temperature].dropna().between(-50, 120).all():
            raise AnalysisError(f"The column {temperature} must be in degrees Celsius.")
        sunny = shared["irradiance"] > 0
        if shared[temperature][sunny].isna().mean() > MAX_TEMPERATURE_GAPS:
            raise AnalysisError(f"The column {temperature} has too many gaps. Fill them or remove the column.")
    tables = []
    for unit in units:
        suffix = f"_{unit}" if unit else ""
        tables.append(
            pd.DataFrame(
                {
                    "time": time,
                    "unit": f"string {unit}" if unit else "inverter",
                    "voltage": numbers(raw, f"voltage{suffix}"),
                    "current": numbers(raw, f"current{suffix}"),
                    **shared,
                }
            )
        )
    readings = pd.concat(tables, ignore_index=True).dropna()
    if readings.empty:
        raise AnalysisError("The file has no complete readings.")
    return readings


def parse_times(column: pd.Series) -> pd.Series:
    """Keep the clock time as written, so a day means a local day."""
    text = column.astype("string").str.strip().str.replace(r"(Z|[+-]\d{2}:?\d{2})$", "", regex=True)
    times = pd.to_datetime(text, format="ISO8601", errors="coerce")
    times = times.where(times.dt.year.between(1980, 2100))  # a lone number would be read as a year
    if times.isna().mean() > 0.01:
        raise AnalysisError("Write timestamps like 2026-03-31 14:05.")
    return times


def numbers(raw: pd.DataFrame, name: str) -> pd.Series:
    values = pd.to_numeric(raw[name], errors="coerce").astype(float)
    if values.isna().all():
        raise AnalysisError(f"The column {name} has no numbers.")
    if (values.abs() > 1e6).any():
        raise AnalysisError(f"The column {name} has impossible values.")
    return values
