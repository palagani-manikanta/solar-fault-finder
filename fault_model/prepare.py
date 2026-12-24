"""Turn raw minutes into numbers that mean the same thing at every site."""

import pandas as pd

MIN_IRRADIANCE = 200  # W/m2
CALIBRATION_SHARE = 0.2  # first part of each unit's healthy minutes
DEAD_VOLTAGE = 0.5  # share of the usual voltage


def scale_unit(minutes: pd.DataFrame, drop_dead_normals: bool = True) -> pd.DataFrame:
    """Express one unit's readings relative to its own first healthy minutes.

    Those calibration minutes are removed, so no scored minute sets its own scale.
    Minutes labelled normal whose voltage is under half the usual level are also
    removed by default: a panel in full sun that gives almost no voltage is not healthy.
    """
    minutes = minutes[minutes["irradiance"] >= MIN_IRRADIANCE].copy()
    minutes["current_per_sun"] = minutes["current"] / minutes["irradiance"]

    normal = minutes[minutes["label"] == "normal"]
    alive = normal[normal["voltage"] > DEAD_VOLTAGE * normal["voltage"].quantile(0.75)]
    calibration = alive.iloc[: int(len(alive) * CALIBRATION_SHARE)]
    if calibration.empty:
        raise ValueError("no healthy minutes to calibrate on")

    scored = minutes.drop(calibration.index)
    scored["voltage_ratio"] = scored["voltage"] / calibration["voltage"].median()
    scored["current_ratio"] = scored["current_per_sun"] / calibration["current_per_sun"].median()
    scored["power_ratio"] = scored["voltage_ratio"] * scored["current_ratio"]
    if not drop_dead_normals:
        return scored
    dead_normal = (scored["label"] == "normal") & (scored["voltage_ratio"] < DEAD_VOLTAGE)
    return scored[~dead_normal]


def weakest_per_minute(strings: pd.DataFrame) -> pd.DataFrame:
    """Keep the string with the lowest power each minute, when one label covers all."""
    return strings.loc[strings.groupby("minute")["power_ratio"].idxmin()]


def prepare(
    reunion: pd.DataFrame,
    cameroon: pd.DataFrame,
    plant_strings: pd.DataFrame,
    drop_dead_normals: bool = True,
) -> pd.DataFrame:
    def scale(table: pd.DataFrame) -> pd.DataFrame:
        return pd.concat(scale_unit(unit, drop_dead_normals) for _, unit in table.groupby("unit"))

    return pd.concat(
        [scale(reunion), scale(cameroon), weakest_per_minute(scale(plant_strings))], ignore_index=True
    )
