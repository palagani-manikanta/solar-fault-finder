import pytest

from app.csv_reader import read_readings
from fault_model.daily import AnalysisError


def test_one_inverter():
    table = read_readings(b"\xef\xbb\xbfTimestamp,Voltage,Current,Irradiance\n2026-01-01 10:00,200,5,800\n")
    row = table.iloc[0]
    assert (row["unit"], row["voltage"], row["current"], row["irradiance"]) == ("inverter", 200, 5, 800)


def test_two_strings():
    table = read_readings(
        b"timestamp,voltage_1,current_1,voltage_2,current_2,irradiance\n2026-01-01T10:00,200,5,210,6,800\n"
    )
    assert table[["unit", "voltage"]].values.tolist() == [["string 1", 200], ["string 2", 210]]


def test_extra_comma_at_the_end_does_not_shift_columns():
    table = read_readings(b"timestamp,voltage,current,irradiance\n2026-01-01 10:00,200,5,800,\n")
    assert table[["voltage", "current", "irradiance"]].values.tolist() == [[200, 5, 800]]


def test_time_zone_is_dropped_so_days_stay_local():
    table = read_readings(b"timestamp,voltage,current,irradiance\n2026-01-01T23:30:00+05:30,1,1,1\n")
    assert str(table["time"].iloc[0]) == "2026-01-01 23:30:00"


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        (b"", "not a readable CSV"),
        (b"\xff\xfe\x00\x01", "not a readable CSV"),
        (b"timestamp,voltage,current,irradiance\n" + b"," * 200, "more than 200 columns"),
        (b"voltage,current,irradiance\n1,1,1\n", "named timestamp"),
        (b"timestamp,voltage,current\n2026-01-01,1,1\n", "named irradiance"),
        (b"timestamp,irradiance,voltage_1\n2026-01-01,1,1\n", "matching current"),
        (b"timestamp,voltage,current,irradiance\n31/12/2026,1,1,1\n", "timestamps like"),
        (b"timestamp,voltage,current,irradiance\n2026-01-01,x,1,1\n", "no numbers"),
        (b"timestamp,voltage,current,irradiance\n2026-01-01,inf,1,1\n", "impossible"),
        (b"timestamp,voltage,current,irradiance\n2026-01-01,1,,1\n2026-01-02,,1,1\n", "no complete readings"),
    ],
)
def test_bad_files_say_what_is_wrong(content, reason):
    with pytest.raises(AnalysisError, match=reason):
        read_readings(content)


def test_reads_panel_temperature_first():
    table = read_readings(b"timestamp,voltage,current,irradiance,air_temperature,panel_temperature\n2026-01-01 10:00,200,5,800,20,45\n")
    assert table["panel_temperature"].tolist() == [45]
    assert "air_temperature" not in table


def test_temperature_with_gaps_or_wrong_unit():
    start = b"timestamp,voltage,current,irradiance,air_temperature\n2026-01-01 10:00,200,5,800,"
    with pytest.raises(AnalysisError, match="too many gaps"):
        read_readings(start + b"20\n2026-01-01 10:15,200,5,800,\n")
    with pytest.raises(AnalysisError, match="Celsius"):
        read_readings(start + b"293\n")


def test_impossible_year_is_dropped():
    rows = b"".join(b"2026-01-01 10:%02d,200,5,800\n" % minute for minute in range(60)) * 2
    table = read_readings(b"timestamp,voltage,current,irradiance\n" + rows + b"-5,200,5,800\n")
    assert len(table) == 120


def test_sensor_spike_is_dropped_but_a_wrong_unit_is_refused():
    start = b"timestamp,voltage,current,irradiance\n"
    rows = b"".join(b"2026-01-01 10:%02d,200,5,800\n" % minute for minute in range(60)) * 2
    spike = b"2026-01-01 11:00,200,5,65535\n"
    assert read_readings(start + rows + spike)["irradiance"].max() == 800
    with pytest.raises(AnalysisError, match="W/m²"):
        read_readings(start + spike)
