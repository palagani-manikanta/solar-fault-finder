"""Can sunlight from a weather service replace a sensor on the roof? Compared with the sensor in La Reunion."""

import json
from datetime import date
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

import pandas as pd

from data_check.load import DATA_DIR, load_reunion
from fault_model.daily import judge_days

SAVED = Path(DATA_DIR) / "reunion/open_meteo.json"
FIRST, LAST = "2021-10-29", "2022-05-19"
HEALTHY = (date(2021, 11, 1), date(2021, 11, 14))
QUERY = {
    "latitude": -20.90126,
    "longitude": 55.48422,
    "start_date": FIRST,
    "end_date": LAST,
    "hourly": "global_tilted_irradiance,temperature_2m",
    "tilt": 26,
    "azimuth": 180,  # facing north. The dataset does not give the direction
    "timezone": "auto",
}


def look_up() -> pd.DataFrame:
    if not SAVED.exists():
        with urlopen(f"https://archive-api.open-meteo.com/v1/archive?{urlencode(QUERY)}", timeout=120) as response:
            SAVED.write_bytes(response.read())
    hourly = json.loads(SAVED.read_text())["hourly"]
    # Each value is the average of the hour before its time.
    start = pd.to_datetime(hourly["time"]) - pd.Timedelta(hours=1)
    return pd.DataFrame({"looked_up": hourly["global_tilted_irradiance"], "air_temperature": hourly["temperature_2m"]}, index=start)


def main() -> None:
    minutes = load_reunion()
    minutes["time"] = pd.to_datetime(minutes["minute"])
    minutes["shaded"] = minutes["label"] != "normal"
    by_hour = minutes.groupby(pd.Grouper(key="time", freq="h"))
    hours = by_hour[["voltage", "current", "irradiance", "panel_temperature"]].mean()[by_hour.size() >= 50]
    hours = hours.join(look_up(), how="inner")
    shaded_minutes = minutes.groupby(minutes["time"].dt.date)["shaded"].sum()
    shaded_days = set(shaded_minutes.index[shaded_minutes >= 60])

    error = (hours["looked_up"] - hours["irradiance"]).abs().sum() / hours["irradiance"].sum()
    print(f"typical hourly error: {error:.0%}, correlation {hours['looked_up'].corr(hours['irradiance']):.2f}")

    rows = hours.rename_axis("time").reset_index().assign(unit="inverter")
    sources = {
        "sensor": rows.drop(columns=["looked_up", "air_temperature"]),
        "weather service": rows.drop(columns=["irradiance", "panel_temperature"]).rename(columns={"looked_up": "irradiance"}),
    }
    for name, table in sources.items():
        days = pd.DataFrame(judge_days(table, *HEALTHY))
        state = days["day"].isin(shaded_days).map({True: "staged shade", False: "no staged fault"})
        print(f"\nSunlight from the {name}\n{pd.crosstab(state, days['verdict']).to_string()}")


if __name__ == "__main__":
    main()
