import pandas as pd
import pytest

from fault_model.detector import PowerDetector, symptom
from fault_model.evaluate import balanced_accuracy, fault_periods_caught
from fault_model.prepare import scale_unit, weakest_per_minute


def minutes(labels, voltage, current, irradiance=1000):
    return pd.DataFrame(
        {
            "minute": range(len(labels)),
            "label": labels,
            "voltage": voltage,
            "current": current,
            "irradiance": irradiance,
        }
    )


def test_scaling_uses_only_the_first_healthy_minutes_and_drops_them():
    # The first two of ten healthy minutes calibrate; the later ones run at half current.
    table = scale_unit(minutes(["normal"] * 10, 100, [10, 10] + [5] * 8))
    assert len(table) == 8
    assert table["power_ratio"].tolist() == pytest.approx([0.5] * 8)


def test_normal_minutes_without_voltage_are_dropped_unless_asked():
    voltage = [100] * 10 + [1]
    table = minutes(["normal"] * 11, voltage, 10)
    assert len(scale_unit(table)) == 8
    assert len(scale_unit(table, drop_dead_normals=False)) == 9


def test_faults_without_voltage_are_kept():
    table = minutes(["normal"] * 10 + ["open_circuit"], [100] * 10 + [0], 10)
    assert "open_circuit" in set(scale_unit(table)["label"])


def test_scaling_needs_healthy_minutes():
    with pytest.raises(ValueError, match="healthy"):
        scale_unit(minutes(["shade"] * 5, 100, 10))


def test_weakest_string_wins_each_minute():
    strings = pd.DataFrame(
        {"minute": [0, 1, 0, 1], "unit": ["a", "a", "b", "b"], "power_ratio": [1.0, 0.4, 0.7, 0.9]}
    )
    assert weakest_per_minute(strings)["unit"].tolist() == ["b", "a"]


def test_detector_learns_a_cut_between_healthy_and_faulty():
    site = pd.DataFrame(
        {"site": "s", "label": ["normal"] * 4 + ["shade"] * 4, "power_ratio": [0.96, 0.98, 1, 1.02] + [0.6] * 4}
    )
    detector = PowerDetector.learn(site)
    assert 0.6 < detector.cut <= 0.96


def test_detector_abstains_close_to_the_cut():
    detector = PowerDetector(cut=0.9, margin=0.04)
    readings = pd.Series([0.5, 0.88, 0.92, 1.0])
    assert detector.decide_or_abstain(readings).tolist() == ["fault", "cannot tell", "cannot tell", "normal"]
    assert detector.decide(readings).tolist() == ["fault", "fault", "normal", "normal"]


@pytest.mark.parametrize(
    ("voltage", "current", "expected"),
    [
        (1.2, 0.02, "no current"),
        (0.8, 1.0, "low voltage"),
        (1.0, 0.7, "low current"),
        (0.8, 0.7, "low voltage and current"),
        (1.0, 1.0, "no clear drop"),
    ],
)
def test_symptoms(voltage, current, expected):
    assert symptom(voltage, current) == expected


def test_balanced_accuracy_counts_labels_equally():
    truth = ["normal"] * 8 + ["fault"] * 2
    assert balanced_accuracy(truth, ["normal"] * 10) == 0.5


def test_short_fault_periods_are_ignored():
    test = pd.DataFrame(
        {
            "unit": "u",
            "label": "shade",
            "episode": [1] * 5 + [2] * 5 + [3],
            "power_ratio": [0.5] * 5 + [1.0] * 5 + [0.1],
        }
    )
    assert fault_periods_caught(test, cut=0.9) == 0.5
