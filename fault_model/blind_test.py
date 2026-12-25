"""Blind test on five defective panels in Bilbao, Spain. The rules are in docs/step-5-blind-test.md.

The detector and the daily rules are used exactly as they were, without any tuning on this site.
"""

from datetime import date
from pathlib import Path

import pandas as pd

from data_check.load import load_cameroon
from fault_model.daily import judge_days, load_detector
from fault_model.prepare import MIN_IRRADIANCE, scale_unit

SPAIN_DIR = Path("data/spain/TECNALIA")
NOVEMBER = (date(2024, 11, 1), date(2024, 11, 30))
RATED_DAYS = (date(2024, 10, 1), date(2024, 10, 2))  # before the data starts
CAMEROON_WATTS = 120

# Voltage and current at full sun, from the dataset's own table of panel ratings.
PANELS = {
    "JaSolar3": (33.16, 9.50),
    "NingboSolar": (35.20, 4.96),
    "TrinaSolar": (37.50, 4.95),
    "Atersa": (34.17, 9.66),
    "Photowatt": (34.10, 4.70),
}
# The authors' poster gives this panel 210 W, while the dataset's table gives 175 W.
NINGBO_POSTER = (35.20, 4.96 * 210 / 175)


def load_panel(name: str) -> pd.DataFrame:
    raw = pd.read_csv(SPAIN_DIR / f"data_{name}/data_{name}.csv", sep=";")
    columns = {"Vmpp(V)": "voltage", "Impp(A)": "current", "Front GPOA (W/m²)": "irradiance"}
    table = raw[list(columns)].rename(columns=columns).assign(time=pd.to_datetime(raw["Fecha"]), unit=name)
    return table.dropna()


def drop_outages(panels: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Remove sunny moments when every panel reads zero: the logger was off, not the panels."""
    everything = pd.concat(panels.values())
    sunny = everything[everything["irradiance"] >= MIN_IRRADIANCE]
    best = (sunny["voltage"] * sunny["current"]).groupby(sunny["time"]).max()
    outages = best.index[best <= 0]
    print(f"logger outages removed: {len(outages)} moments")
    return {name: table[~table["time"].isin(outages)] for name, table in panels.items()}


def clock_lag(table: pd.DataFrame) -> int:
    """Minutes by which sunlight must be moved to match the current best. 0 means the clocks agree."""
    steady = table.set_index("time")[["current", "irradiance"]].resample("10min").mean().fillna(0)
    lags = range(-24, 25)
    return 10 * max(lags, key=lambda lag: steady["current"].corr(steady["irradiance"].shift(lag)))


def rated_days(name: str, rating: tuple[float, float]) -> pd.DataFrame:
    """Two made-up days at the panel's rating, so the rating plays the part of the healthy period."""
    voltage, current = rating
    times = [t for day in RATED_DAYS for t in pd.date_range(f"{day} 09:00", f"{day} 16:55", freq="5min")]
    return pd.DataFrame({"time": times, "unit": name, "voltage": voltage, "current": current, "irradiance": 1000.0})


def summary(table: pd.DataFrame, healthy: tuple[date, date]) -> dict[str, float]:
    verdicts = pd.DataFrame(judge_days(table, *healthy, midday_only=False))
    counts = verdicts["verdict"].value_counts()
    judged = len(verdicts) - counts.get("too little sun", 0)
    return {
        "days judged": judged,
        "fault": counts.get("fault", 0),
        "cannot tell": counts.get("cannot tell", 0),
        "healthy": counts.get("healthy", 0),
        "fault share": round(counts.get("fault", 0) / judged, 2),
        "middle power ratio": round(verdicts["power_ratio"].median(), 2),
    }


def rating_control() -> dict[str, float]:
    """How often the rating rule wrongly flags working panels, on Cameroon's normal minutes."""
    detector = load_detector()
    shares = {}
    for name, panel in load_cameroon().groupby("unit"):
        normal = scale_unit(panel).query("label == 'normal'")
        ratio = normal["voltage"] * normal["current"] / (CAMEROON_WATTS * normal["irradiance"] / 1000)
        shares[name] = round(float((ratio <= detector.cut - detector.margin).mean()), 2)
    return shares


def main() -> None:
    panels = drop_outages({name: load_panel(name) for name in PANELS})
    print("clock lag in minutes:", {name: clock_lag(table) for name, table in panels.items()})

    print("\nTest A: November is the healthy period, so an unchanged panel should stay healthy")
    print(pd.DataFrame({name: summary(table, NOVEMBER) for name, table in panels.items()}).T.to_string())

    print("\nTest B: the rating replaces the healthy period, so these defective panels should be faults")
    ratings = {**PANELS, "NingboSolar (210 W)": NINGBO_POSTER}
    results = {}
    for label, rating in ratings.items():
        name = label.split()[0]
        table = pd.concat([rated_days(name, rating), panels[name]], ignore_index=True)
        results[label] = summary(table, RATED_DAYS)
    print(pd.DataFrame(results).T.to_string())
    print("\nControl for test B: share of normal Cameroon minutes flagged:", rating_control())


if __name__ == "__main__":
    main()
