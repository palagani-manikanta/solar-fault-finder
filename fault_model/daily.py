"""Judge whole days from a system's readings, using the detector from step 2."""

import json
from collections import Counter
from dataclasses import dataclass
from datetime import date, time
from pathlib import Path

import numpy as np
import pandas as pd

from fault_model.detector import PowerDetector, symptom
from fault_model.prepare import MIN_IRRADIANCE

FINEST_STEP = pd.Timedelta(minutes=5)
MIN_SUN_HOURS = 3  # a day with less sun than this gets no verdict
MIN_CALIBRATION_HOURS = 10
FAULT_SHARE = 0.25  # share of the sunny readings that must be clearly low
HEALTHY_SHARE = 0.10
MIDDAY_SHARE = 0.5  # of the day's strongest sun; weaker morning and evening sun misleads

# Silicon panels lose about 0.4% of their power for each degree above 25 C, mostly as voltage.
# Thin-film panels lose less. The datasheet gives the value for each panel.
HEAT_LOSS_PERCENT = 0.4
# Full sun (1000 W/m2) makes a panel about 30 C warmer than the air.
WARMTH_PER_SUN = 0.03
TEMPERATURES = ("panel_temperature", "air_temperature")

REQUIRED = {"time", "unit", "voltage", "current", "irradiance"}


class AnalysisError(ValueError):
    """The readings cannot be judged. The message is safe to show to the user."""


@dataclass(frozen=True)
class DayVerdict:
    day: date
    verdict: str  # healthy, fault, cannot tell or too little sun
    sun_hours: float
    power_ratio: float | None
    low_share: float | None
    symptom: str | None
    unit: str | None
    lost_kwh: float
    low_from: time | None = None  # on a fault day, roughly when power was low
    low_to: time | None = None


def load_detector() -> PowerDetector:
    return PowerDetector(**json.loads(Path(__file__).with_name("detector.json").read_text()))


def reading_step(readings: pd.DataFrame) -> pd.Timedelta:
    gaps = readings.sort_values("time").groupby("unit")["time"].diff()
    step = gaps[gaps > pd.Timedelta(0)].median()
    if pd.isna(step):
        raise AnalysisError("The file needs more than one reading.")
    if step > pd.Timedelta(hours=1):
        raise AnalysisError("Readings must be at most one hour apart.")
    return max(step, FINEST_STEP)


def heat_factor(table: pd.DataFrame, heat_loss_percent: float = HEAT_LOSS_PERCENT) -> pd.Series:
    """Share of its 25 C voltage that a panel keeps when warm. 1 when no temperature is known."""
    if "panel_temperature" in table:
        warmth = table["panel_temperature"]
    elif "air_temperature" in table:
        warmth = table["air_temperature"] + WARMTH_PER_SUN * table["irradiance"]
    else:
        return pd.Series(1.0, index=table.index)
    return 1 - heat_loss_percent / 100 * (warmth - 25)


def judge_days(
    readings: pd.DataFrame,
    healthy_from: date,
    healthy_to: date,
    detector: PowerDetector | None = None,
    midday_only: bool = True,
    heat_loss_percent: float = HEAT_LOSS_PERCENT,
) -> list[DayVerdict]:
    """One verdict per day outside the healthy period.

    readings has one row per time and unit (a string or a whole inverter), with DC
    voltage, DC current and irradiance on the panels. Times are local. An optional
    panel_temperature or air_temperature in C corrects for hot and cold days.
    heat_loss_percent is the power lost per degree above 25 C, from the datasheet.
    midday_only=False gives the first version of the rules, as tested in step 5.
    """
    missing = REQUIRED - set(readings.columns)
    if missing:
        raise ValueError(f"missing columns: {sorted(missing)}")
    detector = detector or load_detector()
    step = reading_step(readings)
    step_hours = step / pd.Timedelta(hours=1)

    measures = ["voltage", "current", "irradiance", *(name for name in TEMPERATURES if name in readings)]
    table = (
        readings.assign(time=readings["time"].dt.floor(step))
        .groupby(["unit", "time"], as_index=False)[measures]
        .mean()
        .dropna()
    )
    table["day"] = table["time"].dt.date
    all_days = sorted(set(table["day"]))
    units = table["unit"].unique()
    strongest = table.groupby("day")["irradiance"].transform("max")
    table["midday"] = (table["irradiance"] >= MIDDAY_SHARE * strongest) | (not midday_only)
    table = table[table["irradiance"] >= MIN_IRRADIANCE]
    table["heat_factor"] = heat_factor(table, heat_loss_percent)
    table["cool_voltage"] = table["voltage"] / table["heat_factor"]
    table["current_per_sun"] = table["current"] / table["irradiance"]

    in_healthy = table["day"].between(healthy_from, healthy_to)
    in_calibration = in_healthy & table["midday"]
    healthy = table[in_calibration].groupby("unit")
    usual = healthy[["cool_voltage", "current_per_sun"]].median().add_suffix("_usual")
    for unit in units:
        hours = in_calibration[table["unit"] == unit].sum() * step_hours
        if hours < MIN_CALIBRATION_HOURS:
            raise AnalysisError(
                f"The healthy period has {hours:.0f} hours of good sun for {unit}. "
                f"At least {MIN_CALIBRATION_HOURS} are needed."
            )
        if (usual.loc[unit] <= 0).any():
            raise AnalysisError(f"{unit} produced nothing in the healthy period.")

    table = table[~in_healthy].join(usual, on="unit")
    table["voltage_ratio"] = table["cool_voltage"] / table["cool_voltage_usual"]
    table["current_ratio"] = table["current_per_sun"] / table["current_per_sun_usual"]
    table["power_ratio"] = table["voltage_ratio"] * table["current_ratio"]
    expected = table["cool_voltage_usual"] * table["heat_factor"] * table["current_per_sun_usual"] * table["irradiance"]
    actual = table["voltage"] * table["current"]
    table["lost_kwh"] = (expected - actual).clip(lower=0) * step_hours / 1000

    judged = {day: judge_day(day, rows, step_hours, detector) for day, rows in table.groupby("day")}
    return [
        judged.get(day, DayVerdict(day, "too little sun", 0.0, None, None, None, None, 0.0))
        for day in all_days
        if not healthy_from <= day <= healthy_to
    ]


def judge_day(day: date, rows: pd.DataFrame, step_hours: float, detector: PowerDetector) -> DayVerdict:
    midday = rows[rows["midday"]]
    weakest = midday.loc[midday.groupby("time")["power_ratio"].idxmin()]
    sun_hours = round(len(weakest) * step_hours, 2)
    if sun_hours < MIN_SUN_HOURS:
        return DayVerdict(day, "too little sun", sun_hours, None, None, None, None, 0.0)

    low = weakest[weakest["power_ratio"] <= detector.cut - detector.margin]
    share = len(low) / len(weakest)
    if share >= FAULT_SHARE:
        verdict = "fault"
    elif share < HEALTHY_SHARE:
        verdict = "healthy"
    else:
        verdict = "cannot tell"

    is_fault = verdict == "fault"
    # Leaves out the first and last tenth, so one stray cloud does not stretch the period.
    low_from, low_to = low["time"].quantile([0.1, 0.9], interpolation="nearest").dt.time if is_fault else (None, None)
    seen = Counter(symptom(v, c) for v, c in zip(low["voltage_ratio"], low["current_ratio"]))
    return DayVerdict(
        day=day,
        verdict=verdict,
        sun_hours=sun_hours,
        power_ratio=round(float(np.clip(weakest["power_ratio"].median(), 0, 2)), 3),
        low_share=round(share, 3),
        symptom=seen.most_common(1)[0][0] if is_fault else None,
        unit=low["unit"].mode().iloc[0] if is_fault else None,
        lost_kwh=round(float(rows["lost_kwh"].sum()), 3) if is_fault else 0.0,
        low_from=low_from,
        low_to=low_to,
    )
