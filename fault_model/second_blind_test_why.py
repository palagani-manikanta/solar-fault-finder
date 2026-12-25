"""Why three Italian systems raised too many false alarms. Looked at after scoring: ideas, not proof."""

import pandas as pd

from fault_model.daily import heat_factor, judge_days
from fault_model.prepare import MIN_IRRADIANCE
from fault_model.second_blind_test import FRENCH, HEALTHY_MONTHS, ITALIAN, add_loss, healthy_month, load_system, shares

# Power lost for each degree, in %, from the datasets' own tables of panel ratings.
RATED_HEAT_LOSS = {
    "First Solar": 0.25,
    "Trina": 0.43,
    "Sunpower": 0.38,
    "Sanyo": 0.30,
    "Wurth": 0.20,
    "France, two-sided panels": 0.38,
}


def power_ratio(table: pd.DataFrame, healthy: tuple) -> pd.DataFrame:
    """Heat-corrected power for the sunlight, as a share of the healthy month."""
    sunny = table[table["irradiance"] >= MIN_IRRADIANCE]
    power = sunny["voltage"] * sunny["current"] / sunny["irradiance"] / heat_factor(sunny)
    usual = power[sunny["time"].dt.date.between(*healthy)].median()
    return pd.DataFrame({"time": sunny["time"], "ratio": power / usual})


def with_rated_heat_loss() -> pd.DataFrame:
    """The blind test again with each panel's own heat rating. No longer blind."""
    rows = {}
    for name, source in (ITALIAN | FRENCH).items():
        table = load_system(*source)
        rating = {"heat_loss_percent": RATED_HEAT_LOSS[name]}
        months = [healthy_month(table, month) for month in HEALTHY_MONTHS]
        real = pd.DataFrame([shares(table, healthy, **rating) for healthy in months]).mean()
        lossy = pd.DataFrame([shares(add_loss(table, healthy, 0.2), healthy, **rating) for healthy in months]).mean()
        rows[name] = {"false alarms": real["fault"], "cannot tell": real["cannot tell"], "finds 20% loss": lossy["fault"]}
    return pd.DataFrame(rows).T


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
    print("\nWith each panel's own heat rating, average over four healthy months\n" + with_rated_heat_loss().round(3).to_string())


if __name__ == "__main__":
    main()
