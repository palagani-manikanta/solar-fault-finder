"""Second blind test, on working systems in Italy and France. Rules: docs/step-6-heat-and-midday.md."""

from datetime import date
from pathlib import Path

import pandas as pd

from fault_model.daily import AnalysisError, judge_days
from fault_model.prepare import MIN_IRRADIANCE

ITALY = Path("data/italy/EURAC")
FRANCE = Path("data/france/INES-CEA")
COLUMNS = {
    "Vmpp(V)": "voltage",
    "Impp(A)": "current",
    "Front GPOA (W/m²)": "irradiance",
    "Temp. Mod (°C)": "panel_temperature",
    "Amb. Temp. (°C)": "air_temperature",
}
# name: (file, temperature column). First Solar has no panel temperature.
ITALIAN = {
    "First Solar": (ITALY / "First Solar/First Solar.csv", "air_temperature"),
    "Trina": (ITALY / "Trina/Trina.csv", "panel_temperature"),
    "Sunpower": (ITALY / "Sunpower/Sunpower.csv", "panel_temperature"),
    "Sanyo": (ITALY / "Sanyo/Sanyo.csv", "panel_temperature"),
    "Wurth": (ITALY / "Wurth/Wurth.csv", "panel_temperature"),
}
FRENCH = {"France, two-sided panels": (FRANCE / "bifacial/data_bifacial.csv", "panel_temperature")}
HEALTHY_MONTHS = (1, 4, 7, 10)
LOSSES = (0.2, 0.3)


def load_system(path: Path, temperature: str) -> pd.DataFrame:
    raw = pd.read_csv(path, sep=";", usecols=["Fecha", *COLUMNS], low_memory=False).rename(columns=COLUMNS)
    time = pd.to_datetime(raw["Fecha"].str[:19])
    table = raw[["voltage", "current", "irradiance", temperature]].assign(time=time, unit="system").dropna()
    return table[table[temperature].between(-50, 120)]


def drop_shared_outages(systems: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Remove sunny moments when every system reads zero: the logger was off, not the panels."""
    everything = pd.concat(systems.values())
    sunny = everything[everything["irradiance"] >= MIN_IRRADIANCE]
    best = (sunny["voltage"] * sunny["current"]).groupby(sunny["time"]).max()
    outages = best.index[best <= 0]
    print(f"shared logger outages removed: {len(outages)} moments")
    return {name: table[~table["time"].isin(outages)] for name, table in systems.items()}


def clock_lag(table: pd.DataFrame) -> int:
    """Minutes by which sunlight must be moved to match the current best."""
    steady = table.set_index("time")[["current", "irradiance"]].resample("15min").mean().fillna(0)
    return 15 * max(range(-16, 17), key=lambda lag: steady["current"].corr(steady["irradiance"].shift(lag)))


def healthy_month(table: pd.DataFrame, month: int) -> tuple[date, date]:
    inside = table["time"][table["time"].dt.month == month]
    period = pd.Period(f"{inside.dt.year.mode().iloc[0]}-{month:02}")
    return period.start_time.date(), period.end_time.date()


def add_loss(table: pd.DataFrame, healthy: tuple[date, date], loss: float) -> pd.DataFrame:
    """Lower the current on every day outside the healthy month."""
    after = ~table["time"].dt.date.between(*healthy)
    return table.assign(current=table["current"].where(~after, table["current"] * (1 - loss)))


def shares(table: pd.DataFrame, healthy: tuple[date, date], **rules) -> pd.Series:
    """Share of judged days for each verdict."""
    verdicts = pd.Series([day.verdict for day in judge_days(table, *healthy, **rules)])
    judged = verdicts[verdicts != "too little sun"]
    return judged.value_counts(normalize=True).reindex(["fault", "cannot tell", "healthy"], fill_value=0.0)


def score(table: pd.DataFrame, healthy_months: tuple[int, ...] = HEALTHY_MONTHS) -> pd.DataFrame:
    rows = {}
    for month in healthy_months:
        healthy = healthy_month(table, month)
        try:
            new = shares(table, healthy)
        except AnalysisError as error:
            print(f"  healthy month {month}: {error}")
            continue
        old = shares(table.drop(columns=["panel_temperature", "air_temperature"], errors="ignore"), healthy, midday_only=False)
        rows[month] = {
            "false alarms": new["fault"],
            "cannot tell": new["cannot tell"],
            "false alarms, old rules": old["fault"],
            **{f"finds {loss:.0%} loss": shares(add_loss(table, healthy, loss), healthy)["fault"] for loss in LOSSES},
        }
    return pd.DataFrame(rows).T.rename_axis("healthy month")


def main() -> None:
    italy = drop_shared_outages({name: load_system(*source) for name, source in ITALIAN.items()})
    systems = italy | {name: load_system(*source) for name, source in FRENCH.items()}
    print("clock lag in minutes:", {name: clock_lag(table) for name, table in systems.items()})
    averages = {}
    for name, table in systems.items():
        print(f"\n{name}")
        scores = score(table)
        print(scores.round(3).to_string())
        averages[name] = scores.mean()
    print("\nAverage over the healthy months\n" + pd.DataFrame(averages).T.round(3).to_string())


if __name__ == "__main__":
    main()
