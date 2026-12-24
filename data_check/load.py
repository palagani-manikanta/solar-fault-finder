"""Read each dataset into one shared table: one row per minute per unit.

Columns: site, unit, episode, voltage, current, irradiance, label.
A minute is kept only when all its samples carry the same label.
"""

from pathlib import Path

import pandas as pd
from scipy.io import loadmat

DATA_DIR = Path("data")
MEASURES = ["voltage", "current", "irradiance"]

REUNION_SHADE_CODES = {1.0, 2.1, 2.2, 2.3, 3.1, 3.2, 4.0}
PLANT_LABELS = {0: "normal", 1: "short_circuit", 2: "degradation", 3: "open_circuit", 4: "shade"}
CAMEROON_LABELS = {
    "Normal": "normal",
    "Short Circuit": "short_circuit",
    "Degradation": "degradation",
    "Open Circuit": "open_circuit",
    "Shading": "shade",
}


def to_minutes(samples: pd.DataFrame, site: str, unit: str) -> pd.DataFrame:
    """Average samples (columns: minute, label, measures) into single-label minutes."""
    grouped = samples.groupby("minute")
    table = grouped[MEASURES].mean()
    table["label"] = grouped["label"].first()
    table = table[grouped["label"].nunique() == 1].dropna()
    table["episode"] = (table["label"] != table["label"].shift()).cumsum()
    table["site"] = site
    table["unit"] = unit
    return table.reset_index(drop=True)


def load_reunion() -> pd.DataFrame:
    """Rooftop in La Reunion: inverter 1, with staged shading."""
    weather = pd.concat(
        chunk.assign(minute=chunk["time"].str[:16]).groupby("minute")["GTI"].agg(["sum", "count"])
        for chunk in pd.read_csv(
            DATA_DIR / "reunion/weather.csv", usecols=["time", "GTI"], chunksize=4_000_000
        )
    )
    weather = weather.groupby(level=0).sum()
    irradiance = weather["sum"] / weather["count"]

    raw = pd.read_csv(
        DATA_DIR / "reunion/inverter_1_with_faults.csv", usecols=["time", "Fault", "Ia", "Va"]
    ).dropna()
    minute = raw["time"].str[:16]
    samples = pd.DataFrame(
        {
            "minute": minute,
            "label": raw["Fault"].map(lambda code: "shade" if code in REUNION_SHADE_CODES else "normal"),
            "voltage": raw["Va"],
            "current": raw["Ia"],
            "irradiance": minute.map(irradiance),
        }
    )
    return to_minutes(samples, "reunion", "inverter_1")


def load_cameroon() -> pd.DataFrame:
    """Two separate 120 W panels in Douala, each with its own label."""
    raw = pd.read_csv(DATA_DIR / "cameroon/labels.csv", sep=";")
    panels = []
    for panel in ("1", "2"):
        samples = pd.DataFrame(
            {
                "minute": raw["timestamp"].str[:16],
                "label": raw[f"Label_S{panel}"].map(CAMEROON_LABELS),
                "voltage": raw[f"V{panel}"],
                "current": raw[f"I{panel}"],
                "irradiance": raw["Irr"],
            }
        )
        panels.append(to_minutes(samples, "cameroon", f"panel_{panel}"))
    return pd.concat(panels, ignore_index=True)


def load_plant() -> pd.DataFrame:
    """5 kW plant with two strings and one label for the whole plant.

    The files have no timestamps. 1,373,798 samples over 16 days is about one per
    second, so 60 consecutive samples are treated as a minute. The label does not
    say which string is faulty, so voltage and current are the mean of both.
    """
    electrical = loadmat(DATA_DIR / "plant/dataset_elec.mat")
    ambient = loadmat(DATA_DIR / "plant/dataset_amb.mat")
    samples = pd.DataFrame(
        {
            "label": pd.Series(ambient["f_nv"].ravel()).map(PLANT_LABELS),
            "voltage": (electrical["vdc1"].ravel() + electrical["vdc2"].ravel()) / 2,
            "current": (electrical["idc1"].ravel() + electrical["idc2"].ravel()) / 2,
            "irradiance": ambient["irr"].ravel(),
        }
    )
    samples["minute"] = samples.index // 60
    return to_minutes(samples, "plant", "both_strings")


def load_all() -> pd.DataFrame:
    return pd.concat([load_reunion(), load_cameroon(), load_plant()], ignore_index=True)
