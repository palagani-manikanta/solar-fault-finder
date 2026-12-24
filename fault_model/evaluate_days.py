"""Check whole-day verdicts on the Reunion roof, the only site with months of dated days."""

from datetime import date

import pandas as pd

from data_check.load import load_reunion
from fault_model.daily import judge_days

HEALTHY_FROM, HEALTHY_TO = date(2021, 11, 1), date(2021, 11, 14)


def main() -> None:
    minutes = load_reunion()
    readings = minutes.assign(time=pd.to_datetime(minutes["minute"]))
    readings = readings[readings["time"] >= pd.Timestamp(HEALTHY_FROM)]
    verdicts = pd.DataFrame(judge_days(readings, HEALTHY_FROM, HEALTHY_TO)).set_index("day")
    shaded = (readings["label"] == "shade").groupby(readings["time"].dt.date).sum()
    verdicts["true state"] = ["staged shade" if shaded[day] else "no staged fault" for day in verdicts.index]
    print(pd.crosstab(verdicts["true state"], verdicts["verdict"]).to_string())
    faults = verdicts[(verdicts["verdict"] == "fault") | (verdicts["true state"] == "staged shade")]
    print("\n" + faults.drop(columns=["unit"]).to_string())


if __name__ == "__main__":
    main()
