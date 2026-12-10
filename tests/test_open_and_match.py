"""`extract_datasheet(source, fields=None, *, keep_unlisted=False, match="label")`: the field list is optional context,
and how tightly a value must sit by its label is a knob. Written before the change (docs/peps/0003-optional-fields-
and-match.md). No model call, no network: every reply is hand-written here, on synthetic sheets and on the KM45-10
fixture (tests/fixtures/bundles/12-full-datasheet-pdf, an Option 1 bundle with its recorded reply).

The rule the three levels share: whatever the level, a value is kept only when the source prints it where the model
says (the cited block or the quote) and the number is printed in `raw`; every drop carries its reason.

- "label" (the default, today's rule): a label of the value's field beside it, by the binding rule.
- "loose": a label (any synonym, any case, inside a word too) anywhere in the value's block or the block next to it.
- "value_only": the value text just has to be printed in the source.
"""

from __future__ import annotations

import ast
import json
import pathlib
import subprocess
import sys

import pytest
from source_capture import Source

from datasheet_extractor import extract_datasheet

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIELDS = ROOT / "fields" / "actuator.json"
KM45 = ROOT / "tests" / "fixtures" / "bundles" / "12-full-datasheet-pdf"


def _km45(**options):
    reply = options.pop("reply", KM45 / "reply.json")
    fields = options.pop("fields", FIELDS)
    return extract_datasheet(Source.from_file(KM45 / "source.pdf"), fields, part_model="KM45-10", bundle=KM45,
                             reply=reply, **options)


def _stated(text: str) -> dict[str, ast.Call]:
    """{keyword: Spec(...) call} of the file's `datasheet = Datasheet(...)`."""
    module = ast.parse(text)
    call = next(node.value for node in module.body if isinstance(node, ast.Assign)
                and node.targets[0].id == "datasheet")
    return {keyword.arg: keyword.value for keyword in call.keywords}


def _value(call: ast.Call):
    return ast.literal_eval(call.args[0])


def _kept(result) -> dict[str, object]:
    return {row["key"]: row["value"] for row in result.rows}


def _dropped(result) -> dict[str, list[str]]:
    return {row["key"]: row["reasons"] for row in result.dropped}


# --- the KM45-10 fixture: "Red: V+ (18-28 V)" ---------------------------------------------------------------------

def test_the_default_is_the_label_rule_unchanged():
    default, explicit = _km45(), _km45(match="label", keep_unlisted=False)
    assert default.text == explicit.text
    assert set(_dropped(default)) == {"voltage_min", "voltage_max"}


def test_the_wiring_range_is_dropped_under_label_and_loose_but_kept_under_value_only():
    """The wiring list prints 'Red: V+ (18-28 V)': no voltage label anywhere near it, but the numbers are printed."""
    for match in ("label", "loose"):
        result = _km45(match=match)
        assert {"voltage_min", "voltage_max"} <= set(_dropped(result)), match
        assert all(_dropped(result)[key] for key in ("voltage_min", "voltage_max"))     # each drop says why
    kept = _km45(match="value_only")
    assert _kept(kept)["voltage_min"] == 18 and _kept(kept)["voltage_max"] == 28
    stated = _stated(kept.text)
    assert _value(stated["voltage_min"]) == 18 and _value(stated["voltage_max"]) == 28
    rows = {row["key"]: row for row in kept.rows}
    assert rows["voltage_min"]["match"] == "value_only"
    assert "value_only" in ast.literal_eval(next(k.value for k in stated["voltage_min"].keywords if k.arg == "note"))


def test_value_only_still_drops_a_value_the_source_does_not_print():
    reply = json.loads((KM45 / "reply.json").read_text())
    reply["values"].append({"key": "rated_power", "value": "90", "unit": "W", "raw": "90 W", "condition": "",
                            "id": "table_cell-14"})
    result = _km45(reply=reply, match="value_only")
    assert "rated_power" in _dropped(result) and "rated_power" not in _kept(result)


def test_an_unknown_match_level_is_refused():
    with pytest.raises(ValueError, match="match"):
        _km45(match="fuzzy")


# --- keep_unlisted: a field list, and what else the sheet prints -------------------------------------------------

UNLISTED = [
    # printed: 'The module ships with CAN ID 1.'
    {"key": "can_id", "label": "CAN ID", "value": "1", "unit": "", "raw": "1", "condition": "", "id": "paragraph-3"},
    # a lie: no 'Rated current' anywhere on the sheet
    {"key": "rated_current", "label": "Rated current", "value": "1.6", "unit": "A", "raw": "1.6 N·m",
     "condition": "", "id": "table_cell-6"},
]


def _with_unlisted() -> dict:
    reply = json.loads((KM45 / "reply.json").read_text())
    for row in reply["values"]:
        row["label"] = ""
    reply["values"] += [dict(row) for row in UNLISTED]
    return reply


def test_without_keep_unlisted_a_value_outside_the_list_is_dropped_as_today():
    result = _km45(reply=_with_unlisted())
    assert "can_id" in _dropped(result) and "not a requested field" in _dropped(result)["can_id"][0]


def test_keep_unlisted_keeps_other_printed_values_beside_their_label_and_marks_them():
    result = _km45(reply=_with_unlisted(), keep_unlisted=True)
    kept = _kept(result)
    assert kept["can_id"] == 1 and kept["peak_torque"] == 4.8
    rows = {row["key"]: row for row in result.rows}
    assert rows["can_id"]["unlisted"] is True and "unlisted" not in rows["peak_torque"]
    assert "rated_current" in _dropped(result)                       # its label is printed nowhere near 1.6
    assert _value(_stated(result.text)["can_id"]) == 1


# --- fields=None: everything printed, under the sheet's own names -------------------------------------------------

OPEN_REPLY = {
    "part": {"manufacturer": {"value": "", "raw": "", "id": ""},
             "model": {"value": "KM45-10", "raw": "KM45-10", "id": "heading-1"}},
    "values": [
        {"key": "rated_voltage", "label": "Rated voltage", "value": "24", "unit": "V", "raw": "24 V", "condition": "",
         "id": "table_cell-4"},
        {"key": "peak_torque", "label": "Peak torque", "value": "4.8", "unit": "N·m", "raw": "4.8 N·m",
         "condition": "", "id": "table_cell-8"},
        {"key": "weight", "label": "Weight", "value": "185", "unit": "g", "raw": "185 g", "condition": "",
         "id": "table_cell-14"},
        {"key": "can_id", "label": "CAN ID", "value": "1", "unit": "", "raw": "1", "condition": "",
         "id": "paragraph-3"},
        # a lie: the cell prints 1.6 N·m under 'Rated torque1', no 'Rated current'
        {"key": "rated_current", "label": "Rated current", "value": "1.6", "unit": "A", "raw": "1.6 N·m",
         "condition": "", "id": "table_cell-6"},
    ]}


def test_no_field_list_reads_the_sheet_under_its_own_names():
    result = _km45(fields=None, reply=OPEN_REPLY)
    assert _kept(result) == {"rated_voltage": 24, "peak_torque": 4.8, "weight": 185, "can_id": 1}
    assert "rated_current" in _dropped(result)
    assert all(row["unlisted"] for row in result.rows)
    stated = _stated(result.text)
    weight = {k.arg: k.value for k in stated["weight"].keywords}
    assert _value(stated["weight"]) == 185 and ast.literal_eval(stated["weight"].args[1]) == "g"
    assert ast.literal_eval(weight["raw"]) == "Weight" and "at" in weight     # its printed label and its location


def test_no_field_list_is_also_the_default():
    a = extract_datasheet(Source.from_file(KM45 / "source.pdf"), part_model="KM45-10", bundle=KM45, reply=OPEN_REPLY)
    assert a.text == _km45(fields=None, reply=OPEN_REPLY).text


def test_the_key_comes_from_the_printed_label_not_the_models_name_for_it():
    reply = json.loads(json.dumps(OPEN_REPLY))
    reply["values"][2]["key"] = "mass"                               # the model renames 'Weight'
    assert "weight" in _kept(_km45(fields=None, reply=reply))


# --- synthetic sheets (Option 2 on a web page): each level on its own case --------------------------------------

PAGE = """<html><body><h1>Acme ZX-12 servo</h1>
<p>Rated voltage 24 V</p>
<p>Motorweight 1.2 kg</p>
<p>Red: V+ (18-28 V)</p>
</body></html>"""

ROWS = {
    # tight: 'Rated voltage' right before the number
    "nominal_voltage": {"key": "nominal_voltage", "value": "24", "unit": "V", "raw": "24 V", "condition": "",
                        "quote": "Rated voltage 24 V"},
    # loose: 'weight' is inside the word 'Motorweight', so it is no label by the word rule
    "mass": {"key": "mass", "value": "1.2", "unit": "kg", "raw": "1.2 kg", "condition": "",
             "quote": "Motorweight 1.2 kg"},
    # value only: no voltage label at all
    "voltage_min": {"key": "voltage_min", "value": "18", "unit": "V", "raw": "18-28 V", "condition": "V+ supply",
                    "quote": "Red: V+ (18-28 V)"},
    # a lie at every level: 5 N·m is printed nowhere
    "rated_torque": {"key": "rated_torque", "value": "5", "unit": "N·m", "raw": "5 N·m", "condition": "",
                     "quote": "Rated torque 5 N·m"},
}

EXPECTED = {"label": {"nominal_voltage"}, "loose": {"nominal_voltage", "mass"},
            "value_only": {"nominal_voltage", "mass", "voltage_min"}}


def _page(tmp_path) -> pathlib.Path:
    path = tmp_path / "zx12.html"
    path.write_text(PAGE, encoding="utf-8")
    return path


def _reply(rows) -> dict:
    return {"part": {"manufacturer": {"value": "Acme", "quote": "Acme ZX-12 servo"},
                     "model": {"value": "ZX-12", "quote": "Acme ZX-12 servo"}}, "values": list(rows)}


@pytest.mark.parametrize("match", ["label", "loose", "value_only"])
def test_each_level_keeps_what_it_should_on_a_synthetic_page(tmp_path, match):
    result = extract_datasheet(Source.from_file(_page(tmp_path)), FIELDS, part_model="ZX-12", option=2,
                               reply=_reply(ROWS.values()), match=match)
    assert set(_kept(result)) == EXPECTED[match], _dropped(result)
    assert "rated_torque" in _dropped(result) and all(_dropped(result).values())


def test_no_field_list_on_a_synthetic_page(tmp_path):
    rows = [{"key": "rated_voltage", "label": "Rated voltage", "value": "24", "unit": "V", "raw": "24 V",
             "condition": "", "quote": "Rated voltage 24 V"},
            {"key": "v_min", "label": "V+", "value": "18", "unit": "V", "raw": "18-28 V", "condition": "",
             "quote": "Red: V+ (18-28 V)"},
            {"key": "v_max", "label": "V+", "value": "28", "unit": "V", "raw": "18-28 V", "condition": "",
             "quote": "Red: V+ (18-28 V)"},
            {"key": "rated_speed", "label": "Rated speed", "value": "3000", "unit": "rpm", "raw": "3000 rpm",
             "condition": "", "quote": "Rated speed 3000 rpm"}]         # a lie: not on the page
    result = extract_datasheet(Source.from_file(_page(tmp_path)), None, part_model="ZX-12", option=2,
                               reply=_reply(rows))
    kept = _kept(result)
    assert kept["rated_voltage"] == 24 and kept["v_min"] == 18 and kept["v_max"] == 28
    assert "rated_speed" in _dropped(result)


def test_keep_unlisted_on_a_synthetic_page(tmp_path):
    rows = list(ROWS.values()) + [{"key": "rated_voltage", "label": "Rated voltage", "value": "24", "unit": "V",
                                   "raw": "24 V", "condition": "", "quote": "Rated voltage 24 V"}]
    rows = [dict(row, label=row.get("label", "")) for row in rows]
    rows[-1]["key"] = "supply"                                      # unlisted, named after its printed label
    result = extract_datasheet(Source.from_file(_page(tmp_path)), FIELDS, part_model="ZX-12", option=2,
                               reply=_reply(rows), keep_unlisted=True)
    assert _kept(result)["rated_voltage"] == 24 and _kept(result)["nominal_voltage"] == 24
    assert [row["key"] for row in result.rows if row.get("unlisted")] == ["rated_voltage"]


# --- the CLI ------------------------------------------------------------------------------------------------------

def _fake_claude(tmp_path, reply: dict) -> dict:
    fake = tmp_path / "claude"
    fake.write_text(f"#!{sys.executable}\nimport json, sys\nif sys.argv[1:] == ['--version']:\n    print('fake')\n"
                    "    sys.exit(0)\nsys.stdin.buffer.read()\n"
                    f"print(json.dumps({{'type': 'result', 'is_error': False, 'structured_output': {json.dumps(reply)}}}))\n")
    fake.chmod(0o755)
    return {"PATH": "/usr/bin:/bin", "DATASHEET_EXTRACTOR_CLAUDE": str(fake), "HOME": str(tmp_path)}


def test_the_cli_takes_no_fields_and_the_two_knobs(tmp_path):
    page = _page(tmp_path)
    base = [sys.executable, "-m", "datasheet_extractor.cli", "datasheet", str(page), "--part-model", "ZX-12",
            "--option", "2"]
    loose = subprocess.run(base + ["--fields", str(FIELDS), "--match", "value_only"], capture_output=True, text=True,
                           env=_fake_claude(tmp_path, _reply(ROWS.values())), timeout=300)
    assert loose.returncode == 0, loose.stderr
    assert set(_stated(loose.stdout)) == EXPECTED["value_only"]
    rows = [dict(row, label="") for row in ROWS.values()] + [
        {"key": "x", "label": "Rated voltage", "value": "24", "unit": "V", "raw": "24 V", "condition": "",
         "quote": "Rated voltage 24 V"}]
    unlisted = subprocess.run(base + ["--fields", str(FIELDS), "--keep-unlisted"], capture_output=True, text=True,
                              env=_fake_claude(tmp_path, _reply(rows)), timeout=300)
    assert unlisted.returncode == 0, unlisted.stderr
    assert {"nominal_voltage", "rated_voltage"} <= set(_stated(unlisted.stdout))
    bare = subprocess.run(base, capture_output=True, text=True, env=_fake_claude(tmp_path, _reply(rows[-1:])),
                          timeout=300)
    assert bare.returncode == 0, bare.stderr
    assert set(_stated(bare.stdout)) == {"rated_voltage"}


# --- the README's first snippet, the simplest call ---------------------------------------------------------------

def test_the_readme_leads_with_the_simplest_call_and_it_runs(tmp_path, monkeypatch, capsys):
    """The quick start's first block is `extract_datasheet(Source.from_file("datasheet.pdf"))`: no field list, no
    options. Run here as written, on the KM45-10 PDF saved as datasheet.pdf, with the model call answered by a stand-in
    (Option 2, the PDF's text layer: Markdownify is switched off so nothing outside this repo runs)."""
    import re

    import pdfplumber

    from datasheet_extractor import datasheet, llm

    section = (ROOT / "README.md").read_text(encoding="utf-8").split("[start:quickstart]")[1].split("[end:quickstart]")[0]
    snippet = re.search(r"```py\n(.*?)```", section, re.S).group(1)
    assert "extract_datasheet(Source.from_file(\"datasheet.pdf\"))" in snippet
    (tmp_path / "datasheet.pdf").write_bytes((KM45 / "source.pdf").read_bytes())
    with pdfplumber.open(KM45 / "source.pdf") as document:
        page = document.pages[0]
        words = page.extract_words()
        run = next(words[n:n + 2] for n in range(len(words) - 1) if [w["text"] for w in words[n:n + 2]] == ["4.8", "N·m"])
        box = [run[0]["x0"] / page.width, run[0]["top"] / page.height, run[1]["x1"] / page.width,
               run[1]["bottom"] / page.height]
    reply = {"part": {"manufacturer": {"value": "", "quote": ""}, "model": {"value": "KM45-10", "quote": "KM45-10"}},
             "values": [{"key": "peak_torque", "label": "Peak torque", "value": "4.8", "unit": "N·m", "raw": "4.8 N·m",
                         "condition": "", "quote": "Peak torque 4.8 N·m", "page": 1, "box": box}]}
    monkeypatch.setattr(datasheet, "markdownify_available", lambda: False)
    monkeypatch.setattr(llm, "extract", lambda backend, system, prompt, schema, run_dir, *rest:
                        llm.LlmResult(backend, None, reply, None, run_dir, None, 0.0))
    monkeypatch.chdir(tmp_path)
    exec(compile(snippet, "README quick start, first block", "exec"), {})
    stated = _stated(capsys.readouterr().out)
    assert set(stated) == {"peak_torque"} and _value(stated["peak_torque"]) == 4.8
