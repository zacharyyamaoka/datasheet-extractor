"""`extract part-sources` (part_sources.py) and the family field lists, offline: no model call, no network."""
from __future__ import annotations

import ast
import pathlib
import re

import pytest

from datasheet_extractor import part_sources
from datasheet_extractor.fields import FAMILIES, UNIT_FORMS, for_family

HAND = '''"""SteadyWin's page."""
from robotparts import Spec
from robotparts.datasheet import Datasheet, Source

src = Source(
    "SteadyWin product page",
    kind="manufacturer",
    role=("product_page", "datasheet"),
    url="https://www.steadywin.cn/en/h-pd-9.html",
    file="steadywin_page.html",
    sha256="d04c01187bfcbe507a636ba630f491f0442d3a230ce12cbef472b30deca6abb5",
    columns=("GDZ34", "GDS34"),
)

datasheet = Datasheet(
    nominal_voltage=Spec(24, "V", src=src, raw="额定电压(Nominal Voltage)"),
    kv=Spec({"GDZ34": 16.75, "GDS34": 15.25}, "rpm/V", src=src, raw="转速常数(Speed Constant)", side="output",
            note="after the 10:1"),
    mass=Spec(140, "g", src=src, raw="电机重量不带驱动(Motor Weight without Driver)"),
)
'''

PART = '''from robotparts import RobotPart
from robotparts.datasheet import Datasheet, Sources

sources = Sources(__file__)
part = RobotPart("steadywin-gim4305-10", category="actuator", brand="SteadyWin", model="GIM4305-10")
datasheet = Datasheet.combine(sources, prefer=[sources.steadywin_page, sources.estimates],
                              pick={"mass": (sources.steadywin_page, "the page's")})
'''


@pytest.fixture
def part(tmp_path):
    folder = tmp_path / "servo" / "steadywin-gim4305-10"
    (folder / "sources").mkdir(parents=True)
    (folder / "steadywin-gim4305-10.py").write_text(PART, encoding="utf-8")
    (folder / "sources" / "steadywin_page.py").write_text(HAND, encoding="utf-8")
    (folder / "sources" / "steadywin_page.html").write_text("<html>额定电压(Nominal Voltage) 24V</html>")
    (folder / "sources" / "measurements.py").write_text('src = Source("rack fits", kind="inspected")\n')
    return folder


def test_every_family_list_names_units_the_checker_knows():
    for name, fields in FAMILIES.items():
        assert len({field.key for field in fields}) == len(fields), f"{name} repeats a key"
        for field in fields:
            assert all(unit == "" or unit in UNIT_FORMS for unit in field.units), (name, field.key, field.units)
            assert field.patterns
    for family in ("bldc", "gearbox", "foc_controller", "integrated_servo", "power", "camera", "adapter", "compute",
                   "connector"):
        assert for_family(family), family
    assert for_family("structure") is None


def test_robot_models_names_head_each_actuator_family():
    keys = {name: {field.key for field in for_family(name)} for name in ("bldc", "gearbox", "foc_controller")}
    assert {"kt", "kv", "rotor_inertia", "resistance_line_to_line", "inductance_line_to_line"} <= keys["bldc"]
    assert {"gear_ratio", "backlash", "efficiency", "gearbox_input_inertia", "max_axial_load"} <= keys["gearbox"]
    assert {"voltage_min", "voltage_max", "max_phase_current", "continuous_phase_current"} <= keys["foc_controller"]


def test_a_hand_file_reads_statically(part):
    source = part_sources.read_source_file(part / "sources" / "steadywin_page.py")
    assert source.header["title"] == "SteadyWin product page" and source.header["columns"] == ("GDZ34", "GDS34")
    assert [spec.key for spec in source.specs] == ["nominal_voltage", "kv", "mass"]
    assert source.specs[1].value == {"GDZ34": 16.75, "GDS34": 15.25} and source.specs[1].keywords["side"] == '"output"'
    assert part_sources.extractable(source) == (True, "")


def test_measurements_and_estimates_are_never_regenerated(part):
    measured = part_sources.read_source_file(part / "sources" / "measurements.py")
    assert part_sources.extractable(measured)[0] is False
    report = part_sources.regenerate_source(part_sources.read_part(part), measured, write=True)
    assert report.status == "skipped"
    assert (part / "sources" / "measurements.py").read_text() == 'src = Source("rack fits", kind="inspected")\n'


def test_a_hand_manual_file_is_never_overwritten(part):
    (part / "sources" / "steadywin_page_manual.py").write_text('"""typed by Zach"""\n')
    ok, why = part_sources.extractable(part_sources.read_source_file(part / "sources" / "steadywin_page.py"))
    assert not ok and "not overwritten" in why


def test_the_field_list_carries_each_hand_key_and_label(part):
    info = part_sources.read_part(part)
    assert info.family == "servo" and info.model == "GIM4305-10"
    fields = {field.key: field for field in part_sources.fields_for(info, part_sources.read_source_file(
        part / "sources" / "steadywin_page.py"))}
    assert "额定电压(Nominal Voltage)" in fields["nominal_voltage"].labels
    assert "电机重量不带驱动(Motor Weight without Driver)" in fields["mass"].labels


@pytest.mark.parametrize("hand, extracted, same", [
    ((140, "g"), (0.14, "kg"), True), ((140, "g"), (150, "g"), False), (("IP54", ""), ("ip 54", ""), True),
    (({"A": 1, "B": 2}, "V"), ({"A": 1, "B": 2}, "V"), True), (({"A": 1, "B": 2}, "V"), (1, "V"), False),
    ((3, "arcmin"), (3, "deg"), False)])
def test_values_compare_as_stated(hand, extracted, same):
    assert part_sources.same_value(*hand, *extracted) is same


def test_columns_merge_into_one_value_or_a_per_column_dict():
    one = part_sources.Extracted("kv", ["16.75", '"rpm/V"'], {"at": 'TextQuote("16.75")'})
    two = part_sources.Extracted("kv", ["15.25", '"rpm/V"'], {"at": 'TextQuote("15.25")'})
    volts = part_sources.Extracted("nominal_voltage", ["24", '"V"'], {})
    merged = part_sources._merge_columns({"GDZ34": {"kv": one, "nominal_voltage": volts},
                                          "GDS34": {"kv": two, "nominal_voltage": volts}}, ("GDZ34", "GDS34"))
    assert merged["nominal_voltage"].value == 24
    assert merged["kv"].value == {"GDZ34": 16.75, "GDS34": 15.25}
    assert "GDS34: TextQuote" in ast.literal_eval(merged["kv"].keywords["note"])


def _report(manual=(), name="steadywin_page"):
    report = part_sources.SourceReport(name, "regenerated", files=[f"{name}.py", f"{name}_manual.py"])
    report.manual = [{"key": key, "hand": "", "reason": "dropped"} for key in manual]
    return report


def test_wiring_puts_the_manual_file_after_its_source_and_moves_its_picks(part):
    path = part / "steadywin-gim4305-10.py"
    changes = part_sources.wire(path, [_report(manual=("mass",))], hold=False)
    text = path.read_text()
    assert "prefer=[sources.steadywin_page, sources.steadywin_page_manual, sources.estimates]" in text
    assert '"mass": (sources.steadywin_page_manual,' in text and len(changes) == 2
    assert part_sources.wire(path, [_report(manual=("mass",))], hold=False) == [], "wiring twice changes nothing"


def test_a_held_part_keeps_its_hand_file_and_its_wiring(part):
    path = part / "steadywin-gim4305-10.py"
    before = path.read_text()
    assert part_sources.wire(path, [_report()], hold=True) == [] and path.read_text() == before
    extracted = part_sources.HandSource(pathlib.Path("steadywin_page_extracted.py"), "", "", [],
                                        {"kind": "manufacturer", "role": "datasheet"}, "", [])
    assert part_sources.extractable(extracted)[0] is False


def test_the_manual_file_keeps_each_hand_value_verbatim(part):
    source = part_sources.read_source_file(part / "sources" / "steadywin_page.py")
    report = _report(manual=("kv",))
    text = part_sources.manual_text(source, source.header, [source.specs[1]], report, "2026-12-11", hold=False)
    ast.parse(text)
    assert source.specs[1].segment in text and "- kv: dropped" in text
    assert 'note="values read by hand that datasheet-extractor did not keep (2026-12-11)"' in text
    assert part_sources.extractable(part_sources.HandSource(
        pathlib.Path("x_manual.py"), text, "", [], {"kind": "manufacturer"}, "", []))[0] is False
