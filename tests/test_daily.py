from datetime import date, time

import pandas as pd
import pytest

from fault_model.daily import AnalysisError, judge_days

HEALTHY = (date(2026, 1, 1), date(2026, 1, 3))


def days(count, unit="inverter", irradiance=800.0, step="15min"):
    """Full-sun readings from 10:00 to 16:00: 200 V and 5 A."""
    times = [t for d in range(count) for t in pd.date_range(f"2026-01-0{d + 1} 10:00", f"2026-01-0{d + 1} 15:59", freq=step)]
    return pd.DataFrame({"time": times, "unit": unit, "voltage": 200.0, "current": 5.0, "irradiance": irradiance})


def on(table, day, hours=24):
    start = pd.Timestamp(day) + pd.Timedelta(hours=10)
    return table["time"].between(start, start + pd.Timedelta(hours=hours), inclusive="left") & (
        table["time"].dt.date == pd.Timestamp(day).date()
    )


def test_healthy_day():
    [verdict] = judge_days(days(4), *HEALTHY)
    assert (verdict.day, verdict.verdict, verdict.sun_hours, verdict.lost_kwh) == (date(2026, 1, 4), "healthy", 6, 0)


def test_fault_day_reports_symptom_and_loss():
    table = days(4)
    table.loc[on(table, "2026-01-04"), "current"] = 0.0
    [verdict] = judge_days(table, *HEALTHY)
    assert (verdict.verdict, verdict.symptom, verdict.low_share) == ("fault", "no current", 1)
    assert verdict.lost_kwh == pytest.approx(200 * 5 * 6 / 1000)


def test_short_dip_is_cannot_tell():
    table = days(4)
    table.loc[on(table, "2026-01-04", hours=1), "current"] = 2.0
    [verdict] = judge_days(table, *HEALTHY)
    assert (verdict.verdict, verdict.lost_kwh) == ("cannot tell", 0)


def test_dark_day_gets_no_verdict():
    table = days(4)
    table.loc[on(table, "2026-01-04"), "irradiance"] = 50.0
    [verdict] = judge_days(table, *HEALTHY)
    assert (verdict.verdict, verdict.power_ratio) == ("too little sun", None)


def test_faulty_string_is_named():
    table = pd.concat([days(4, "string 1"), days(4, "string 2")], ignore_index=True)
    table.loc[on(table, "2026-01-04") & (table["unit"] == "string 2"), "voltage"] = 120.0
    [verdict] = judge_days(table, *HEALTHY)
    assert (verdict.verdict, verdict.unit, verdict.symptom) == ("fault", "string 2", "low voltage")


def test_loss_does_not_depend_on_how_often_readings_come():
    losses = []
    for step in ("1min", "15min", "60min"):
        table = days(4, step=step)
        table.loc[on(table, "2026-01-04"), "current"] = 2.5
        losses.append(judge_days(table, *HEALTHY)[0].lost_kwh)
    assert losses == pytest.approx([3.0] * 3)


@pytest.mark.parametrize(
    ("table", "reason"),
    [
        (days(4).assign(irradiance=100.0), "healthy period has 0 hours"),
        (days(4).assign(current=0.0), "produced nothing"),
        (days(4).iloc[:1], "more than one reading"),
        (days(4, step="2h"), "at most one hour"),
    ],
)
def test_unusable_files_say_why(table, reason):
    with pytest.raises(AnalysisError, match=reason):
        judge_days(table, *HEALTHY)


def hot_day(column):
    """Three mild days, then a hot one with 20% less voltage from the heat alone."""
    table = days(4)
    table[column] = 25.0
    hot = on(table, "2026-01-04")
    table.loc[hot, column] = 75.0
    table.loc[hot, "voltage"] *= 0.8
    return table


def test_heat_is_not_a_fault():
    [without] = judge_days(hot_day("panel_temperature").drop(columns="panel_temperature"), *HEALTHY)
    [verdict] = judge_days(hot_day("panel_temperature"), *HEALTHY)
    assert (without.verdict, verdict.verdict, verdict.power_ratio) == ("fault", "healthy", 1)


def test_air_temperature_works_too():
    [verdict] = judge_days(hot_day("air_temperature"), *HEALTHY)
    assert verdict.verdict == "healthy"


def test_loss_is_compared_with_a_hot_panel():
    table = hot_day("panel_temperature")
    table.loc[on(table, "2026-01-04"), "current"] = 0.0
    [verdict] = judge_days(table, *HEALTHY)
    assert verdict.lost_kwh == pytest.approx(0.8 * 200 * 5 * 6 / 1000)


def test_weak_morning_sun_is_left_out():
    table = days(4)
    morning = on(table, "2026-01-04", hours=2)
    table.loc[morning, ["irradiance", "current"]] = [300.0, 1.0]
    [verdict] = judge_days(table, *HEALTHY)
    [first_version] = judge_days(table, *HEALTHY, midday_only=False)
    assert (verdict.verdict, verdict.sun_hours, first_version.verdict) == ("healthy", 4, "fault")


def test_fault_day_says_when_power_was_low():
    table = days(4)
    table.loc[on(table, "2026-01-04", hours=2), "current"] = 0.0
    [verdict] = judge_days(table, *HEALTHY)
    assert (verdict.low_from, verdict.low_to) == (time(10, 15), time(11, 30))
    [healthy] = judge_days(days(4), *HEALTHY)
    assert (healthy.low_from, healthy.low_to) == (None, None)


def test_heat_loss_comes_from_the_datasheet():
    table = hot_day("panel_temperature")
    [thin_film] = judge_days(table, *HEALTHY, heat_loss_percent=0.2)
    assert thin_film.power_ratio == pytest.approx(0.8 / 0.9, abs=0.001)
