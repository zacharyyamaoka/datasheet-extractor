"""The unit spellings added for consumers beyond actuators (2026-12-10): each is found where a datasheet prints it, and
never in prose where the same letter is a word."""

import pytest

from datasheet_extractor.fields import unit_found


@pytest.mark.parametrize("unit, printed", [
    ("A", "Peak phase current: 100A"), ("A", "Continuous phase current 12 A"), ("A", "Rated current (A)"),
    ("mA", "3V aux 100mA"), ("Hz", "50 Hz"), ("kHz", "Control rate: 15-30kHz"), ("MHz", "170 MHz"),
    ("N", "Grip force 20 to 235 N"), ("kN", "Max axial load 1.2 kN"), ("ms", "Response 10 ms"),
    ("mm/s", "Closing speed 20 to 150 mm/s"), ("m/s", "TCP speed 1 m/s"), ("%", "Humidity 90%"),
    ("Mbit/s", "5Mbps CAN-FD"), ("Mbit/s", "up to 8 Mbit/s"), ("fps", "90 fps"), ("µm", "±0.03 mm / 30 µm"),
    ("°C", "-40-85°C"), ("mH", "0.36 mH"),
])
def test_a_unit_is_found_where_it_is_printed(unit, printed):
    assert unit_found(unit, printed)


@pytest.mark.parametrize("unit, prose", [
    ("A", "A high performance servo"), ("N", "Nominal voltage 24V"), ("N", "Rated torque 9 Nm"),
    ("A", "Mass 14.2g"), ("Hz", "15 kHz"), ("ms", "the arms"),
])
def test_a_unit_letter_in_prose_or_another_unit_is_not_the_unit(unit, prose):
    assert not unit_found(unit, prose)


def test_a_metric_value_beside_its_imperial_twin_is_one_value_in_two_units():
    """'5 kg / 11 lbs' (UR's tech sheet) is the payload in two units, not payloads at two conditions."""
    from datasheet_extractor.bind import cells_in
    for text in ("Payload 5 kg / 11 lbs", "Reach 850 mm / 33.5 in"):
        assert [cell.kind for cell in cells_in(text)] == ["dual"], text


def test_a_ring_above_or_ordinal_sign_reads_as_degrees():
    assert unit_found("deg/s", "Base ± 180˚/s") and unit_found("deg/s", "180º/s") and unit_found("deg", "± 360˚")


def test_any_min_max_key_reads_its_end_of_a_range():
    """'20 to 235 N' (a gripper's force) gives grip_force_min 20 and grip_force_max 235, as '10-44V' gives the
    voltages; the wrong end, or a key with no _min/_max, is still refused."""
    from datasheet_extractor.bind import problems
    from datasheet_extractor.fields import Field, label_pattern

    def entry(key, *labels):
        return Field(key, tuple(label_pattern(label) for label in labels), labels, ("N",), "number", False)
    entries = (entry("grip_force_min", "grip force"), entry("grip_force_max", "grip force"),
               entry("grip_force", "grip force"))
    quote = "Grip force 20 to 235 N"
    assert problems("grip_force_max", 235, "N", "", "20 to 235 N", quote, None, entries) == []
    assert problems("grip_force_min", 20, "N", "", "20 to 235 N", quote, None, entries) == []
    assert problems("grip_force_max", 20, "N", "", "20 to 235 N", quote, None, entries)
    assert problems("grip_force", 235, "N", "", "20 to 235 N", quote, None, entries)
