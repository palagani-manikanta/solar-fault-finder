"""Build the example upload for the website from the Reunion data: a healthy fortnight, then staged shade."""

import pandas as pd

from data_check.load import load_reunion

FIRST, LAST = "2022-01-25", "2022-03-18"


def main() -> None:
    minutes = load_reunion()
    minutes["time"] = pd.to_datetime(minutes["minute"])
    chosen = minutes.set_index("time").loc[FIRST:LAST, ["voltage", "current", "irradiance", "panel_temperature"]]
    sample = chosen.resample("15min").mean().dropna()
    sample = sample[sample["irradiance"] > 5].round({"voltage": 1, "current": 2, "irradiance": 0, "panel_temperature": 1})
    sample.index = sample.index.strftime("%Y-%m-%d %H:%M")
    sample.to_csv("web/public/example.csv", index_label="timestamp")
    print(len(sample), "rows")


if __name__ == "__main__":
    main()
