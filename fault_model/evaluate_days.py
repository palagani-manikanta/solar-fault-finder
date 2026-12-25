"""Check whole-day verdicts on the Reunion roof, the only site with months of dated days.

The detector is learned from the other two sites, so this roof is unseen by it.
"""

from datetime import date

import pandas as pd

from data_check.load import load_cameroon, load_plant, load_reunion
from fault_model.daily import FAULT_SHARE, judge_days
from fault_model.detector import PowerDetector
from fault_model.prepare import prepare

HEALTHY = (date(2021, 11, 1), date(2021, 11, 14))
OTHER_HEALTHY = [
    (date(2021, 11, 15), date(2021, 11, 28)),
    (date(2021, 12, 1), date(2021, 12, 14)),
    (date(2022, 1, 25), date(2022, 2, 7)),
    (date(2022, 3, 2), date(2022, 3, 8)),
]


def judge(readings: pd.DataFrame, healthy: tuple[date, date], detector: PowerDetector, **rules) -> pd.DataFrame:
    verdicts = pd.DataFrame(judge_days(readings, *healthy, detector, **rules)).set_index("day")
    shaded = (readings["label"] == "shade").groupby(readings["time"].dt.date).any()
    verdicts["true state"] = ["staged shade" if shaded[day] else "no staged fault" for day in verdicts.index]
    return verdicts


def flagged(verdicts: pd.DataFrame, limit: float = FAULT_SHARE) -> dict[str, int]:
    """Days called a fault if the limit were `limit`."""
    fault = verdicts["low_share"] >= limit
    shaded = verdicts["true state"] == "staged shade"
    return {"shaded days flagged": int((fault & shaded).sum()), "false alarms": int((fault & ~shaded).sum())}


def compare(readings: pd.DataFrame, no_heat: pd.DataFrame, detector: PowerDetector) -> dict[str, dict[str, int]]:
    versions = {
        "midday and heat": judge(readings, HEALTHY, detector),
        "midday only": judge(no_heat, HEALTHY, detector),
        "first version": judge(no_heat, HEALTHY, detector, midday_only=False),
    }
    return {
        name: {**flagged(verdicts), "cannot tell": int((verdicts["verdict"] == "cannot tell").sum()), "days judged": int(verdicts["low_share"].notna().sum())}
        for name, verdicts in versions.items()
    }


def main() -> None:
    minutes = load_reunion()
    table = prepare(minutes, load_cameroon(), load_plant(per_string=True))
    detector = PowerDetector.learn(table[table["site"] != "reunion"])
    readings = minutes.assign(time=pd.to_datetime(minutes["minute"]))
    readings = readings[readings["time"] >= pd.Timestamp(HEALTHY[0])]

    no_heat = readings.drop(columns="panel_temperature")
    print("Current rules\n" + pd.DataFrame(compare(readings, no_heat, detector)).T.to_string())

    print("\nFirst version of the rules, as described in step 3")
    readings = no_heat
    verdicts = judge(readings, HEALTHY, detector, midday_only=False)
    print(pd.crosstab(verdicts["true state"], verdicts["verdict"]).to_string())
    print("\nOther limits for a fault")
    print(pd.DataFrame({limit: flagged(verdicts, limit) for limit in (0.15, 0.2, 0.25, 0.3, 0.4)}).T.to_string())
    print("\nOther healthy periods")
    others = {str(start): flagged(judge(readings, (start, end), detector, midday_only=False)) for start, end in OTHER_HEALTHY}
    print(pd.DataFrame(others).T.to_string())
    faults = verdicts[(verdicts["verdict"] == "fault") | (verdicts["true state"] == "staged shade")]
    print("\n" + faults.drop(columns=["unit"]).to_string())


if __name__ == "__main__":
    main()
