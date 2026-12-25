"""Look for reasons behind the blind test's false alarms. Done after the scores were known."""

import pandas as pd

from fault_model.blind_test import NOVEMBER, PANELS, SPAIN_DIR, load_panel
from fault_model.daily import judge_days, load_detector
from fault_model.prepare import MIN_IRRADIANCE

UNCHANGED = [name for name in PANELS if name != "JaSolar3"]


def low_readings(name: str) -> pd.DataFrame:
    """Each sunny reading, whether it is clearly low, and how warm the panel was."""
    raw = pd.read_csv(SPAIN_DIR / f"data_{name}/data_{name}.csv", sep=";")
    warmth = pd.Series(raw["Temp. Mod (°C)"].to_numpy(), index=pd.to_datetime(raw["Fecha"]))
    table = load_panel(name).query("irradiance >= @MIN_IRRADIANCE").set_index("time")
    per_sun = table["current"] / table["irradiance"]
    november = table.index.month == NOVEMBER[0].month
    ratio = table["voltage"] / table["voltage"][november].median() * per_sun / per_sun[november].median()
    detector = load_detector()
    return pd.DataFrame(
        {"low": ratio <= detector.cut - detector.margin, "hour": table.index.hour, "warmth": warmth[table.index]}
    )


def main() -> None:
    by_month, by_hour, by_warmth = {}, {}, {}
    for name in UNCHANGED:
        days = pd.DataFrame(judge_days(load_panel(name), *NOVEMBER, midday_only=False))
        by_month[name] = (days["verdict"] == "fault").groupby(pd.to_datetime(days["day"]).dt.to_period("M")).sum()
        readings = low_readings(name)
        by_hour[name] = readings.groupby("hour")["low"].mean().loc[9:18]
        groups = pd.cut(readings["warmth"], [-20, 15, 25, 35, 45, 55, 90])
        by_warmth[name] = readings.groupby(groups, observed=True)["low"].mean()
    print("Fault days per month\n" + pd.DataFrame(by_month).to_string())
    print("\nShare of low readings by hour\n" + pd.DataFrame(by_hour).round(2).to_string())
    print("\nShare of low readings by panel temperature\n" + pd.DataFrame(by_warmth).round(2).to_string())


if __name__ == "__main__":
    main()
