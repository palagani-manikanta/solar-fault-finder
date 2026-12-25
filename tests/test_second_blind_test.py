import numpy as np
import pandas as pd
import pytest

from fault_model.second_blind_test import add_loss, clock_lag, drop_shared_outages, healthy_month, load_system, score


def system(heat_loss=0.004):
    """A made-up working system over a year: hot in July, cold in January."""
    times = pd.date_range("2015-01-01", "2015-12-31 23:45", freq="15min")
    hours = times.hour + times.minute / 60
    sun = 900 * np.clip(np.sin((hours - 7) / 10 * np.pi), 0, None) * (abs(hours - 12) < 5)
    warmth = 20 - 20 * np.cos(2 * np.pi * times.dayofyear / 365) + 0.03 * sun
    voltage = 200 * (1 - heat_loss * (warmth - 25))
    return pd.DataFrame(
        {"time": times, "unit": "system", "voltage": voltage, "current": 5 * sun / 1000, "irradiance": sun, "panel_temperature": warmth}
    )


def test_working_system_passes_and_losses_are_found():
    scores = score(system())
    assert list(scores.index) == [1, 4, 7, 10]
    assert scores["false alarms"].max() == 0
    assert scores["finds 30% loss"].min() == 1


def test_old_rules_mistake_heat_for_a_fault():
    assert score(system())["false alarms, old rules"].loc[1] > 0.2


def test_loss_is_only_added_outside_the_healthy_month():
    table = system()
    changed = add_loss(table, healthy_month(table, 4), 0.3)["current"] < table["current"]
    assert set(table["time"].dt.month[changed]) == set(range(1, 13)) - {4}


def test_clock_and_outages():
    table = system()
    assert clock_lag(table) == 0
    assert clock_lag(table.assign(irradiance=table["irradiance"].shift(2)).dropna()) == -30
    broken = table.copy()
    broken.loc[48, "current"] = 0.0
    assert [len(t) for t in drop_shared_outages({"a": broken, "b": table}).values()] == [len(table)] * 2
    assert [len(t) for t in drop_shared_outages({"a": broken, "b": broken}).values()] == [len(table) - 1] * 2


def test_load_system(tmp_path):
    path = tmp_path / "x.csv"
    path.write_text(
        "Fecha;Vmpp(V);Impp(A);Temp. Mod (°C);Front GPOA (W/m²);Amb. Temp. (°C)\n"
        "2015-01-01 10:00:00+00:00;30.5;4.5;20;500.0;5\n2015-01-01 10:15:00+00:00;;4.5;20;500.0;5\n"
    )
    [row] = load_system(path, "air_temperature").to_dict("records")
    assert str(row["time"]) == "2015-01-01 10:00:00"
    assert (row["voltage"], row["air_temperature"]) == (30.5, pytest.approx(5))
