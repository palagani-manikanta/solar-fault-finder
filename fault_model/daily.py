"""Judge whole days from a system's readings, using the detector from step 2."""

import json
from collections import Counter
from dataclasses import dataclass
from datetime import date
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


def judge_days(
    readings: pd.DataFrame, healthy_from: date, healthy_to: date, detector: PowerDetector | None = None
) -> list[DayVerdict]:
    """One verdict per day outside the healthy period.

    readings has one row per time and unit (a string or a whole inverter), with DC
    voltage, DC current and irradiance on the panels. Times are local.
    """
    missing = REQUIRED - set(readings.columns)
    if missing:
        raise ValueError(f"missing columns: {sorted(missing)}")
    detector = detector or load_detector()
    step = reading_step(readings)
    step_hours = step / pd.Timedelta(hours=1)

    table = (
        readings.assign(time=readings["time"].dt.floor(step))
        .groupby(["unit", "time"], as_index=False)[["voltage", "current", "irradiance"]]
        .mean()
        .dropna()
    )
    table["day"] = table["time"].dt.date
    all_days = sorted(set(table["day"]))
    units = table["unit"].unique()
    table = table[table["irradiance"] >= MIN_IRRADIANCE]
    table["current_per_sun"] = table["current"] / table["irradiance"]

    in_healthy = table["day"].between(healthy_from, healthy_to)
    healthy = table[in_healthy].groupby("unit")
    usual = healthy[["voltage", "current_per_sun"]].median().add_suffix("_usual")
    for unit in units:
        hours = in_healthy[table["unit"] == unit].sum() * step_hours
        if hours < MIN_CALIBRATION_HOURS:
            raise AnalysisError(
                f"The healthy period has {hours:.0f} hours of good sun for {unit}. "
                f"At least {MIN_CALIBRATION_HOURS} are needed."
            )
        if (usual.loc[unit] <= 0).any():
            raise AnalysisError(f"{unit} produced nothing in the healthy period.")

    table = table[~in_healthy].join(usual, on="unit")
    table["voltage_ratio"] = table["voltage"] / table["voltage_usual"]
    table["current_ratio"] = table["current_per_sun"] / table["current_per_sun_usual"]
    table["power_ratio"] = table["voltage_ratio"] * table["current_ratio"]
    expected = table["voltage_usual"] * table["current_per_sun_usual"] * table["irradiance"]
    actual = table["voltage"] * table["current"]
    table["lost_kwh"] = (expected - actual).clip(lower=0) * step_hours / 1000

    judged = {day: judge_day(day, rows, step_hours, detector) for day, rows in table.groupby("day")}
    return [
        judged.get(day, DayVerdict(day, "too little sun", 0.0, None, None, None, None, 0.0))
        for day in all_days
        if not healthy_from <= day <= healthy_to
    ]


def judge_day(day: date, rows: pd.DataFrame, step_hours: float, detector: PowerDetector) -> DayVerdict:
    weakest = rows.loc[rows.groupby("time")["power_ratio"].idxmin()]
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
    )
