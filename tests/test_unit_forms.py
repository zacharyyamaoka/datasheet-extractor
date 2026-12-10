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
