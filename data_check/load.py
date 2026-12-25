"""Read each dataset into one shared table: one row per minute per unit.

Columns: minute, site, unit, episode, voltage, current, irradiance, label.
A minute is kept only when all its samples carry the same label.
"""

from pathlib import Path

import pandas as pd
from scipy.io import loadmat

DATA_DIR = Path("data")
MEASURES = ["voltage", "current", "irradiance"]

# From June 2022 the Reunion sunlight clock runs 4 hours ahead of the inverter clock.
# All staged faults end on 19 May 2022, so later data is left out.
REUNION_LAST_MINUTE = "2022-05-19 23:59"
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
    return table.reset_index()


def load_reunion() -> pd.DataFrame:
    """Rooftop in La Reunion: inverter 1, with staged shading. Also has panel_temperature."""
    sums, counts = [], []
    for chunk in pd.read_csv(
        DATA_DIR / "reunion/weather.csv", usecols=["time", "GTI", "TPV"], chunksize=4_000_000
    ):
        by_minute = chunk[["GTI", "TPV"]].groupby(chunk["time"].str[:16])
        sums.append(by_minute.sum())
        counts.append(by_minute.count())
        if chunk["time"].iloc[-1][:16] > REUNION_LAST_MINUTE:
            break
    weather = pd.concat(sums).groupby(level=0).sum() / pd.concat(counts).groupby(level=0).sum()

    raw = pd.read_csv(
        DATA_DIR / "reunion/inverter_1_with_faults.csv", usecols=["time", "Fault", "Ia", "Va"]
    ).dropna()
    raw = raw[raw["time"].str[:16] <= REUNION_LAST_MINUTE]
    minute = raw["time"].str[:16]
    samples = pd.DataFrame(
        {
            "minute": minute,
            "label": raw["Fault"].map(lambda code: "shade" if code in REUNION_SHADE_CODES else "normal"),
            "voltage": raw["Va"],
            "current": raw["Ia"],
            "irradiance": minute.map(weather["GTI"]),
        }
    )
    table = to_minutes(samples, "reunion", "inverter_1")
    table["panel_temperature"] = table["minute"].map(weather["TPV"])
    return table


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


def load_plant(per_string: bool = False) -> pd.DataFrame:
    """5 kW plant with two strings and one label for the whole plant.

    The files have no timestamps. 1,373,798 samples over 16 days is about one per
    second, so 60 consecutive samples are treated as a minute. The label does not
    say which string is faulty. By default voltage and current are the mean of both
    strings; per_string=True returns each string as its own unit instead.
    """
    electrical = loadmat(DATA_DIR / "plant/dataset_elec.mat")
    ambient = loadmat(DATA_DIR / "plant/dataset_amb.mat")
    strings = {
        f"string_{n}": (electrical[f"vdc{n}"].ravel(), electrical[f"idc{n}"].ravel()) for n in (1, 2)
    }
    if not per_string:
        (v1, i1), (v2, i2) = strings.values()
        strings = {"both_strings": ((v1 + v2) / 2, (i1 + i2) / 2)}
    shared = pd.DataFrame(
        {
            "label": pd.Series(ambient["f_nv"].ravel()).map(PLANT_LABELS),
            "irradiance": ambient["irr"].ravel(),
        }
    )
    shared["minute"] = shared.index // 60
    return pd.concat(
        [
            to_minutes(shared.assign(voltage=voltage, current=current), "plant", unit)
            for unit, (voltage, current) in strings.items()
        ],
        ignore_index=True,
    )


def load_all() -> pd.DataFrame:
    return pd.concat([load_reunion(), load_cameroon(), load_plant()], ignore_index=True)
