"""Why three Italian systems raised too many false alarms. Looked at after scoring: ideas, not proof."""

import pandas as pd

from fault_model.daily import heat_factor, judge_days
from fault_model.prepare import MIN_IRRADIANCE
from fault_model.second_blind_test import ITALIAN, healthy_month, load_system


def power_ratio(table: pd.DataFrame, healthy: tuple) -> pd.DataFrame:
    """Heat-corrected power for the sunlight, as a share of the healthy month."""
    sunny = table[table["irradiance"] >= MIN_IRRADIANCE]
    power = sunny["voltage"] * sunny["current"] / sunny["irradiance"] / heat_factor(sunny)
    usual = power[sunny["time"].dt.date.between(*healthy)].median()
    return pd.DataFrame({"time": sunny["time"], "ratio": power / usual})


def main() -> None:
    december, by_month, fault_days = {}, {}, {}
    for name, source in ITALIAN.items():
        table = load_system(*source)
        healthy = healthy_month(table, 4)
        ratio = power_ratio(table, healthy)
        month = ratio["time"].dt.month
        by_month[name] = ratio["ratio"].groupby(month).median()
        winter = ratio[month == 12]
        december[name] = winter["ratio"].groupby(winter["time"].dt.strftime("%H:%M")).median()
        faults = [day.day.month for day in judge_days(table, *healthy) if day.verdict == "fault"]
        fault_days[name] = pd.Series(faults, dtype=int).value_counts()
    print("Fault days by month\n" + pd.DataFrame(fault_days).fillna(0).astype(int).T.to_string())
    print("\nMiddle power ratio by month\n" + pd.DataFrame(by_month).round(2).T.to_string())
    print("\nMiddle power ratio in December by time of day (UTC)\n" + pd.DataFrame(december).round(2).to_string())


if __name__ == "__main__":
    main()
