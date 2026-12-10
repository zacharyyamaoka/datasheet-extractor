"""v0.4's "Source in, result out" promises (docs/peps/0004): field lists as typed Python, a read with no list through
the logged-in CLI, the functional cache and `result.highlight()`. `match=` and `keep_unlisted` are PEP 0003's,
held by tests/test_open_and_match.py. No model call and no network: the CLI is the FakeCli stand-in (tests/test_api.py)
or a reply given in its place."""

from __future__ import annotations

import ast
import importlib.util
import json
import pathlib

import pytest
from source_capture import Source

from datasheet_extractor import cache, extract_datasheet, llm
from datasheet_extractor import fields as fields_module
from datasheet_extractor.fields import ACTUATOR, Field, label_found

ROOT = pathlib.Path(__file__).resolve().parents[1]
CASE = ROOT / "tests" / "fixtures" / "bundles" / "12-full-datasheet-pdf"
OPEN = CASE / "reply-open.json"            # recorded with no field list (claude-opus-5-5, 2026-12-10)

_spec = importlib.util.spec_from_file_location("_api_helpers", ROOT / "tests" / "test_api.py")
api_helpers = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(api_helpers)


def _stand_in(monkeypatch, folder: pathlib.Path, reply: dict):
    """The logged-in CLI replaced by one that answers `reply`. WHY `llm.CLAUDE_BIN` and not the env var: it is read
    once, at import."""
    fake = api_helpers.FakeCli(folder, "claude", reply)
    monkeypatch.setattr(llm, "CLAUDE_BIN", fake.env["DATASHEET_EXTRACTOR_CLAUDE"])
    return fake


def _keywords(text: str) -> dict[str, ast.Call]:
    for node in ast.parse(text).body:
        if isinstance(node, ast.Assign) and [t.id for t in node.targets if isinstance(t, ast.Name)] == ["datasheet"]:
            return {keyword.arg: keyword.value for keyword in node.value.keywords}
    raise AssertionError("no `datasheet = Datasheet(...)`")


def _pdf() -> Source:
    return Source.from_file(CASE / "source.pdf")


# -- field lists are typed Python; fields.json is generated from them ---------------------------------------------------

def test_the_committed_fields_json_is_generated_from_the_python_list():
    assert (ROOT / "fields" / "actuator.json").read_text(encoding="utf-8") == fields_module.to_json(ACTUATOR), \
        "regenerate it: uv run python -m datasheet_extractor.fields actuator > fields/actuator.json"
    assert fields_module.load(ROOT / "fields" / "actuator.json") == ACTUATOR


def test_a_field_list_is_imported_not_read_from_a_path():
    from datasheet_extractor.fields.actuator import ACTUATOR as direct
    assert direct is ACTUATOR and all(isinstance(field, Field) for field in ACTUATOR)
    peak = fields_module.by_key(ACTUATOR)["peak_torque"]
    assert "峰值扭矩" in peak.labels and "max. torque" in peak.labels


def test_labels_are_words_in_any_language_or_spelling():
    power = Field("rated_power", ["rated power", "额定功率", "Max. power"], units=["W"])
    assert power.labels == ("rated power", "额定功率", "Max. power") and power.units == ("W",)
    assert label_found(power, "额定功率 350W") and label_found(power, "MAX POWER: 400 W")
    assert label_found(power, "Rated-Power 350 W") and not label_found(power, "Power")
    assert not label_found(Field("gear_ratio", ["ratio"]), "Operation")          # word-start rule kept


def test_a_path_or_the_python_list_give_the_same_file():
    by_path = extract_datasheet(_pdf(), ROOT / "fields" / "actuator.json", part_model="KM45-10", bundle=CASE,
                                reply=CASE / "reply.json")
    by_list = extract_datasheet(_pdf(), ACTUATOR, part_model="KM45-10", bundle=CASE, reply=CASE / "reply.json")
    assert by_path.text == by_list.text and len(by_list.rows) == 7


# -- fields are optional ----------------------------------------------------------------------------------------------

def test_with_no_field_list_the_cli_is_asked_for_printed_labels_and_only_printed_values_are_kept(tmp_path,
                                                                                                  monkeypatch):
    """No list, through the logged-in CLI (the FakeCli, answering the reply recorded for this PDF plus one forged row):
    the prompt asks for each value's printed label; every value printed where it is cited is kept under that label in
    snake case; the forged one, not printed in its cell, is dropped with the checker's reason."""
    reply = json.loads(OPEN.read_text(encoding="utf-8"))
    reply["values"].append({"key": "rated_current", "label": "Rated voltage", "value": "3.2", "unit": "A",
                            "raw": "3.2 A", "id": "table_cell-4", "condition": ""})
    fake = _stand_in(monkeypatch, tmp_path / "fake", reply)
    result = extract_datasheet(_pdf(), part_model="KM45-10", bundle=CASE)
    schema = json.loads(fake.argv()[fake.argv().index("--json-schema") + 1])
    assert {"label", "id"} <= schema["properties"]["values"]["items"]["properties"].keys()
    stated = _keywords(result.text)
    assert {"rated_voltage", "peak_torque", "weight", "can_id"} <= set(stated)
    assert ast.literal_eval(stated["peak_torque"].args[0]) == 4.8
    assert [(row["key"], row["reasons"][0]) for row in result.dropped] == \
        [("rated_voltage", "raw '3.2 A' is not inside table_cell-4's text '24 V'")]
    assert "3.2" not in result.text


# -- the functional cache ---------------------------------------------------------------------------------------------

def test_the_same_inputs_are_answered_from_the_cache_without_a_second_model_call(tmp_path, monkeypatch):
    fake = _stand_in(monkeypatch, tmp_path / "fake", json.loads((CASE / "reply.json").read_text(encoding="utf-8")))
    folder = tmp_path / "cache"
    first = extract_datasheet(_pdf(), ACTUATOR, part_model="KM45-10", bundle=CASE, cache=folder)
    assert fake.argv_log.exists()
    fake.argv_log.unlink()
    again = extract_datasheet(_pdf(), ACTUATOR, part_model="KM45-10", bundle=CASE, cache=folder)
    assert not fake.argv_log.exists(), "the second call was answered from the cache"
    assert again.text == first.text
    other = extract_datasheet(_pdf(), ACTUATOR, part_model="KM45-11", bundle=CASE, cache=folder)
    assert fake.argv_log.exists(), "another part model is another prompt: a new call"
    fake.argv_log.unlink()
    extract_datasheet(_pdf(), ACTUATOR, part_model="KM45-10", bundle=CASE, cache=False)
    assert fake.argv_log.exists(), "cache=False always asks"
    assert other.text


def test_a_bundle_is_made_once_per_source_and_version(tmp_path):
    made = []

    def make(folder: pathlib.Path) -> None:
        made.append(folder)
        folder.mkdir(parents=True)
        (folder / "index.json").write_text("{}", encoding="utf-8")

    first = cache.bundle(tmp_path, "ab" * 32, make)
    assert cache.bundle(tmp_path, "ab" * 32, make) == first and len(made) == 1
    cache.bundle(tmp_path, "cd" * 32, make)
    assert len(made) == 2


def test_the_default_cache_folder_follows_xdg(monkeypatch, tmp_path):
    monkeypatch.delenv("DATASHEET_EXTRACTOR_CACHE")
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    assert cache.folder(True) == tmp_path / "datasheet-extractor"
    assert cache.folder(False) is None and cache.folder(tmp_path / "x") == tmp_path / "x"


# -- the result draws itself -------------------------------------------------------------------------------------------

def test_highlight_marks_one_location_per_kept_row(tmp_path):
    from source_highlighter import Highlighted

    result = extract_datasheet(_pdf(), ACTUATOR, part_model="KM45-10", bundle=CASE, reply=CASE / "reply.json")
    marked = result.highlight()
    assert isinstance(marked, Highlighted) and marked.source is result.source
    assert len(marked.layers) == 1 and len(marked.layers[0].locations) == len(result.rows) == 7
    both = result.highlight("box", dropped=True)
    assert [len(layer.locations) for layer in both.layers] == [7, len(result.dropped)]
    drawn = marked.save(tmp_path / "kept.png")
    assert len(drawn.marks) == 7 and not drawn.unresolved
