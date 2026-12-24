import pandas as pd
import pytest

from data_check.check import add_ratios
from data_check.load import to_minutes


def samples(rows):
    return pd.DataFrame(rows, columns=["minute", "label", "voltage", "current", "irradiance"])


def test_minutes_are_averaged():
    table = to_minutes(samples([(0, "normal", 10, 1, 500), (0, "normal", 20, 3, 700)]), "s", "u")
    assert table.loc[0, ["voltage", "current", "irradiance"]].tolist() == [15, 2, 600]


def test_minute_with_two_labels_is_dropped():
    table = to_minutes(
        samples([(0, "normal", 1, 1, 500), (0, "shade", 1, 1, 500), (1, "shade", 1, 1, 500)]), "s", "u"
    )
    assert table["label"].tolist() == ["shade"]


def test_new_episode_starts_when_label_changes():
    rows = [(i, label, 1, 1, 500) for i, label in enumerate(["normal", "shade", "shade", "normal"])]
    assert to_minutes(samples(rows), "s", "u")["episode"].tolist() == [1, 2, 2, 3]


def test_ratios_are_relative_to_healthy_minutes_and_ignore_low_light():
    rows = [(0, "normal", 100, 5, 1000), (1, "shade", 50, 1, 1000), (2, "shade", 50, 1, 50)]
    table = add_ratios(to_minutes(samples(rows), "s", "u"))
    shade = table[table["label"] == "shade"]
    assert len(shade) == 1
    assert shade["voltage_ratio"].item() == pytest.approx(0.5)
    assert shade["current_ratio"].item() == pytest.approx(0.2)
