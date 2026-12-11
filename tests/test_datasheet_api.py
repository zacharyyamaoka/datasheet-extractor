"""`extract_datasheet`'s helpers beyond the frozen ruler: how compare_datasheets reads units and boxes, how the option
is picked, a recorded reply in place of the model, `extract datasheet --write`, and the OCR-page label lookup the
golden cases needed. No model call, no network."""

from __future__ import annotations

import pathlib
import subprocess
import sys

import pytest
from source_capture import Source

from datasheet_extractor import compare_datasheets, datasheet, extract_datasheet, llm, option1
from datasheet_extractor.compare import same_unit, same_value

ROOT = pathlib.Path(__file__).resolve().parents[1]
BUNDLES = ROOT / "tests" / "fixtures" / "bundles"
FIELDS = ROOT / "fields" / "actuator.json"
PDF_CASE = BUNDLES / "12-full-datasheet-pdf"


def _file(entries: str) -> str:
    return f"from robotparts.datasheet import Datasheet, Source, Stated\ndatasheet = Datasheet(\n{entries})\n"


@pytest.mark.parametrize("a, b", [("Nm", "N·m"), ("N.M", "N·m"), ("KG.M²", "kg·m²"), ("kg.cm2", "kg·cm²"),
                                  (None, ""), ("Nm/A", "N·m/A"), ("v/krpm", "V/krpm")])
def test_unit_spellings_are_one_unit(a, b):
    assert same_unit(a, b)


@pytest.mark.parametrize("a, b", [("N·m", "mN·m"), ("kg·m²", "kg·cm²"), ("V", "W")])
def test_other_units_differ(a, b):
    assert not same_unit(a, b)


def test_values_compare_as_numbers_else_as_text():
    assert same_value(0.64, "0.640") and same_value(3000, 3000.0) and same_value("IP54", ["ip54"])
    assert not same_value(1.28, 1.3) and not same_value("IP54", "IP65") and same_value((-10, 90), [-10, 90])


def test_where_boxes_that_do_not_overlap_are_reported_not_failed():
    golden = _file('    a=Stated(1, "V", "A", where="page=1&xywh=percent:10,10,5,2"),\n'
                   '    b=Stated(2, "V", "B", where="page=1&xywh=percent:10,20,5,2"),\n')
    regenerated = _file('    a=Stated(1, "V", "A", where="page=1&xywh=percent:12,10.5,5,2"),\n'
                        '    b=Stated(2, "V", "B", where="page=1&xywh=percent:50,50,5,2"),\n')
    comparison = compare_datasheets(golden, regenerated)
    assert comparison.agree == ["a", "b"] and comparison.where_off == ["b"]


def test_the_option_is_picked_from_the_source(monkeypatch):
    assert datasheet.choose_option("text/html") == 2
    assert datasheet.choose_option("image/png", bundle=PDF_CASE) == 1
    monkeypatch.setattr(datasheet, "markdownify_available", lambda: False)
    assert datasheet.choose_option("application/pdf") == 2
    with pytest.raises(ValueError, match="needs Option 1"):
        datasheet.choose_option("image/jpeg")


def test_a_recorded_reply_runs_without_any_model(monkeypatch, tmp_path):
    monkeypatch.setattr(llm, "CLAUDE_BIN", str(tmp_path / "no-such-claude"))
    result = extract_datasheet(Source.from_file(PDF_CASE / "source.pdf"), FIELDS, part_model="KM45-10",
                               bundle=PDF_CASE, reply=PDF_CASE / "reply.json", out=tmp_path / "run")
    assert len(result.rows) == 7 and (tmp_path / "run" / "datasheet.py").read_text() == result.text
    assert "peak_torque=Spec(4.8, \"N·m\"" in result.text


def test_the_cli_writes_beside_the_raw_and_refuses_to_overwrite(tmp_path):
    fake = tmp_path / "claude"
    fake.write_text("#!/bin/sh\nexit 1\n")
    fake.chmod(0o755)
    command = [sys.executable, "-m", "datasheet_extractor.cli", "datasheet", str(PDF_CASE / "source.pdf"),
               "--fields", str(FIELDS), "--part-model", "KM45-10", "--bundle", str(PDF_CASE), "--write",
               str(tmp_path / "sources")]
    # the CLI has no --reply: replay through the package's own switch, a stand-in CLI that prints the recorded reply
    reply = (PDF_CASE / "reply.json").read_text()
    fake.write_text(f"#!{sys.executable}\nimport json, sys\nif sys.argv[1:] == ['--version']:\n    print('fake')\n"
                    "    sys.exit(0)\nsys.stdin.buffer.read()\n"
                    f"print(json.dumps({{'type': 'result', 'is_error': False, 'structured_output': {reply}}}))\n")
    env = {"PATH": "/usr/bin:/bin", "DATASHEET_EXTRACTOR_CLAUDE": str(fake), "HOME": str(tmp_path)}
    first = subprocess.run(command, capture_output=True, text=True, env=env, timeout=300)
    assert first.returncode == 0, first.stderr
    written = sorted(path.name for path in (tmp_path / "sources").iterdir())
    assert written == ["source_datasheet.pdf", "source_datasheet.py"]
    assert (tmp_path / "sources" / "source_datasheet.py").read_text() == first.stdout
    again = subprocess.run(command, capture_output=True, text=True, env=env, timeout=300)
    assert again.returncode == 1 and "not overwritten" in again.stderr


def test_an_ocr_value_takes_the_label_beside_it_on_its_line():
    """JMC's 200 W drawing, OCR'd: '36' follows 'SPEIFICATION' in the markdown but sits right of 'Rated Voltage(V)'."""
    bundle = option1.Bundle.load(ROOT / "tests" / "golden" / "jmc-60asm200-drawing-jpg" / "bundle")
    value = next(block for block in bundle.index["blocks"] if block.get("range") and bundle.printed(block) == "36")
    assert "SPEIFICATION" in bundle.printed(bundle.label_before(value))
    assert bundle.printed(bundle.label_left_of(value)) == "额定电压Rated Voltage(V)"
    rows = [[bundle.printed(block) for block in row] for row in bundle.page_lines()]
    assert ["额定电压Rated Voltage(V)", "36", "转子惯量Rotor Interial (KG.M2)", "0.32"] in rows


def test_a_short_born_digital_pdf_is_not_read_as_a_picture():
    assert not option1.outlined_pdf(BUNDLES / "01-prose-spec-pdf" / "source.pdf")


def test_a_golden_in_the_spec_form_reads_like_the_stated_form():
    """robotparts source files moved to `Spec(..., raw=, at=PageBox(...))` (PEP 0012, 2026-12-10); the golden
    reader gives the same rows for either form."""
    old = _file('    a=Stated(1, "V", "Rated Voltage", where="page=1&xywh=percent:10,10,5,2"),\n')
    new = ("from robotparts import Spec\nfrom robotparts.datasheet import Datasheet, Source\n"
           "from source_capture import PageBox\nsrc = Source('x', kind='manufacturer')\n"
           "datasheet = Datasheet(\n    a=Spec(1, \"V\", src=src, raw=\"Rated Voltage\", at=PageBox(1, .1, .1, .05, .02)),\n)\n")
    from datasheet_extractor.compare import stated
    assert stated(old) == stated(new) and stated(new)["a"][2] is not None
    # the third form (robotparts PEP 0012, 2026-12-10): `Datasheet(source, ...)` with no `src=` is still read
    older = new.replace("src = Source", "source = Source").replace("Datasheet(\n", "Datasheet(source,\n").replace("src=src, ", "")
    assert stated(older) == stated(new)

