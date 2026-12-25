import numpy as np
import pandas as pd
import pytest

from fault_model import blind_test
from fault_model.blind_test import NOVEMBER, RATED_DAYS, clock_lag, drop_outages, load_panel, rated_days, summary


def panel(power_share=1.0, name="Atersa"):
    """Made-up readings at a share of the rating, 10:00 to 15:55 on each day."""
    times = [t for d in pd.date_range("2024-11-01", "2024-12-10") for t in pd.date_range(d + pd.Timedelta(hours=10), periods=72, freq="5min")]
    sun = pd.Series([400.0 + 5 * (i % 72) for i in range(len(times))])
    voltage, current = blind_test.PANELS[name]
    return pd.DataFrame(
        {"time": times, "unit": name, "voltage": voltage, "current": current * sun / 1000 * power_share, "irradiance": sun}
    )


def test_unchanged_panel_stays_healthy():
    assert summary(panel(0.7), NOVEMBER)["fault"] == 0


@pytest.mark.parametrize(("share", "faults"), [(1.0, 0), (0.7, 1)])
def test_rating_finds_a_panel_that_was_always_weak(share, faults):
    table = pd.concat([rated_days("Atersa", blind_test.PANELS["Atersa"]), panel(share)], ignore_index=True)
    assert summary(table, RATED_DAYS)["fault share"] == faults


def test_only_shared_zeros_are_outages():
    first, second = panel(name="Atersa"), panel(name="Photowatt")
    first.loc[[0, 1], "current"] = 0.0
    second.loc[0, "current"] = 0.0
    kept = drop_outages({"Atersa": first, "Photowatt": second})
    assert [len(first) - len(table) for table in kept.values()] == [1, 1]


@pytest.mark.parametrize("late", [0, 30])
def test_clock_lag_is_found(late):
    times = pd.date_range("2024-11-01", "2024-11-05", freq="10min")

    def sun(shift):
        hours = (times.hour + times.minute / 60).to_numpy() - shift / 60
        return np.clip(np.sin((hours - 7) / 11 * np.pi), 0, None) * (np.abs(hours - 12.5) < 5.5)

    table = pd.DataFrame({"time": times, "current": sun(0), "irradiance": 900 * sun(late)})
    assert clock_lag(table) == -late


def test_load_panel(tmp_path, monkeypatch):
    monkeypatch.setattr(blind_test, "SPAIN_DIR", tmp_path)
    (tmp_path / "data_Atersa").mkdir()
    (tmp_path / "data_Atersa/data_Atersa.csv").write_text(
        "Fecha;Vmpp(V);Impp(A);Front GPOA (W/m²);Other\n2024-11-01 10:00:00;30.5;4.5;500.0;\n2024-11-01 10:10:00;;4.5;500.0;\n"
    )
    [row] = load_panel("Atersa").to_dict("records")
    assert (row["voltage"], row["current"], row["irradiance"], row["unit"]) == (30.5, 4.5, 500, "Atersa")
