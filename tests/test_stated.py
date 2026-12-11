"""Copy as Spec's source-file form: the kept rows as a whole robotparts.datasheet `sources/<name>.py` (a
`src = Source(...)` header pinned by sha256, then `datasheet = Datasheet(key=Spec(value, unit, src=src, raw=...,
at=PageBox(...)|TextQuote(...)))`, free-form keys), and robotparts' own parts (user/parts) in the product list so a
batch can target them.

WHY robotparts.datasheet (2026-12-10, robotparts PEP 0012): the datasheet types moved there from robot_models; these
tests pinned the robot_models spelling before and pin the robotparts one now, same intent. WHY always `Datasheet`
(Zach, 2026-12-10, PEP 0012 revised): "the datasheet should be type Datasheet. and it just holds free form spec. you
shouldn't directly fill in the Bldc motor from here. thats a later step" -- no model type, no part-type picking.
WHY `Spec(..., at=<selector>)` and no `Stated(..., where="...")` (Zach, 2026-12-10, PEP 0012 revised again): "I like
having the spec Spec and the PageBox type its very pythonic. A datasheet should just be a bunch of specifications ...
Each Spec, carries it source." The tests that pinned the Stated spelling pin the Spec one now, same intent.

The emitted file is loaded with robotparts' own loader beside the raw file it names, and every `at=` is built with
source_capture's own constructors: a paste that would not load, or a selector source_capture would refuse, fails here
first.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import pathlib
import shutil

import pytest
from source_capture import PageBox, TextQuote, parse

from datasheet_extractor import fields as fields_module
from datasheet_extractor import option1
from datasheet_extractor.sources import effective as eff
from datasheet_extractor.sources import products as products_module
from datasheet_extractor.sources import server as server_module
from datasheet_extractor.sources import spec as spec_module
from datasheet_extractor.sources.store import write_json
from datasheet_extractor.values import document

ROOT = pathlib.Path(__file__).resolve().parents[1]
BUNDLES = ROOT / "tests" / "fixtures" / "bundles"
FIELDS = fields_module.load(ROOT / "fields" / "actuator.json")
ROBOTPARTS = pathlib.Path("/home/bam/robotparts")


def _has_robotparts_datasheet() -> bool:
    try:
        return importlib.util.find_spec("robotparts.datasheet") is not None
    except ImportError:
        return False


needs_robotparts_datasheet = pytest.mark.skipif(not _has_robotparts_datasheet(),
                                                reason="robotparts.datasheet is not importable on this machine")

PART_PY = '''from robotparts import RobotPart
part = RobotPart("{id}", category="actuator", brand="Acme", model="{model}")
'''
SOURCED_PART_PY = '''from robotparts.datasheet import Datasheet, Sources

from robotparts import RobotPart

sources = Sources(__file__)
part = RobotPart("{id}", category="actuator", brand="Acme", model="{model}")
datasheet = Datasheet.combine(sources, prefer=[])
'''


def _home(tmp_path: pathlib.Path, name: str, products: list[str] | None = None) -> tuple[pathlib.Path, str]:
    """A Sources home with one extracted source: the fixture's recorded reply replayed through the checker (no model
    call), assigned to `products`."""
    directory = BUNDLES / name
    case = json.loads((directory / "case.json").read_text(encoding="utf-8"))
    bundle = option1.Bundle.load(directory)
    verdicts, part = option1.judge(json.loads((directory / "reply.json").read_text(encoding="utf-8")), FIELDS, bundle,
                                   case["part_model"])
    made = json.loads((directory / "source.json").read_text(encoding="utf-8"))
    retrieval = made["retrievals"][-1]
    record = {"sha256": made["sha256"], "url": retrieval["url"], "retrieved_at": retrieval["retrieved_at"]}
    values = document(record, "option1", case["model"], part, verdicts)
    source_id = made["sha256"][:12]
    folder = tmp_path / "home" / "sources" / source_id
    folder.mkdir(parents=True)
    write_json(folder / "source.json", {"id": source_id, "batch": "b1", "kind": "url", "name": record["url"],
                                        "url": record["url"], "stage": "extracted", "sha256": made["sha256"],
                                        "bundle": str(directory), "category": "actuator"})
    write_json(folder / "values.json", values)
    if products:
        write_json(folder / "review.json", {"schema": "extractor/review@0", "values_sha256": "x", "ops": [
            {"op": "assign", "products": products, "value_ids": ["*"], "author": "zach", "at": "2026-11-24T00:00:00Z"}]})
    return tmp_path / "home", source_id


def _repo(tmp_path: pathlib.Path) -> pathlib.Path:
    """A robotparts-shaped repo: one catalogue part, one own part that is also in the catalogue, one own part only."""
    repo = tmp_path / "robotparts"
    for part_id, model in (("acme-km45-10", "KM45-10"), ("acme-km70-10", "KM70-10")):
        (repo / "parts" / part_id).mkdir(parents=True)
        (repo / "parts" / part_id / "part.py").write_text(PART_PY.format(id=part_id, model=model), encoding="utf-8")
    own = repo / "user" / "parts" / "actuators" / "servo" / "acme-km45-10"
    (own / "sources").mkdir(parents=True)
    (own / "acme-km45-10.py").write_text(SOURCED_PART_PY.format(id="acme-km45-10", model="KM45-10"), encoding="utf-8")
    only = repo / "user" / "parts" / "power" / "acme-psu"
    only.mkdir(parents=True)
    (only / "acme-psu.py").write_text(PART_PY.format(id="acme-psu", model="PSU-1"), encoding="utf-8")
    # a source file named like a part folder must not count as a part
    (own / "sources" / "sources.py").write_text(PART_PY.format(id="sources", model="x"), encoding="utf-8")
    return repo


def _wheres(text: str) -> dict[str, str | None]:
    """{key: the compact selector of its `at=` (None when it has none)} of every Spec(...) keyword in a source file's
    text, each `at=` built by source_capture's own constructors (not spec.py's reader)."""
    import source_capture
    out = {}
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.keyword) and isinstance(node.value, ast.Call) and \
                getattr(node.value.func, "id", None) == "Spec":
            at = next((k.value for k in node.value.keywords if k.arg == "at"), None)
            out[node.arg] = None if at is None else \
                eval(compile(ast.Expression(at), "<at>", "eval"), vars(source_capture)).compact()  # noqa: S307
    return out


# --- the product list -------------------------------------------------------------------------------------------------

def test_the_robotparts_provider_lists_own_parts_first_with_their_folder(tmp_path):
    repo = _repo(tmp_path)
    listed = products_module.RobotParts(repo).list()
    assert [product["id"] for product in listed] == ["acme-km45-10", "acme-psu", "acme-km70-10"]
    own = {product["id"]: product for product in listed}
    assert own["acme-km45-10"]["provider"] == "robotparts user/parts"
    assert own["acme-km45-10"]["folder"] == str(repo / "user" / "parts" / "actuators" / "servo" / "acme-km45-10")
    assert own["acme-psu"]["folder"].endswith("power/acme-psu") and own["acme-psu"]["model"] == "PSU-1"
    assert own["acme-km70-10"]["provider"] == "robotparts" and "folder" not in own["acme-km70-10"]


def test_a_batch_can_target_an_own_part(tmp_path):
    repo = _repo(tmp_path)
    app = server_module.App(tmp_path / "home", f"robotparts:{repo}")
    assert {product["id"] for product in app.catalog.list()} == {"acme-km45-10", "acme-psu", "acme-km70-10"}
    assert app.catalog.get("acme-psu")["provider"] == "robotparts user/parts"


@pytest.mark.skipif(not (ROBOTPARTS / "user" / "parts").is_dir(), reason="robotparts is not on this machine")
def test_the_real_robotparts_lists_zachs_own_parts():
    listed = {product["id"]: product for product in products_module.RobotParts(ROBOTPARTS).list()}
    own = [path.parent.name for path in (ROBOTPARTS / "user" / "parts").rglob("*.py")
           if path.parent.name == path.stem and "sources" not in path.parts]
    assert own and all(listed[part_id]["provider"] == "robotparts user/parts" for part_id in own)
    assert listed["steadywin-gim4305-10"]["folder"].endswith("actuators/servo/steadywin-gim4305-10")


# --- the source file ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", ["12-full-datasheet-pdf", "12-full-datasheet-png", "12-full-datasheet-html"])
def test_the_source_file_names_the_part_folder_and_every_value_has_its_at(tmp_path, name):
    repo = _repo(tmp_path)
    home, source_id = _home(tmp_path, name, ["acme-km45-10"])
    answer = server_module.App(home, f"robotparts:{repo}").as_spec(source_id)
    folder = repo / "user" / "parts" / "actuators" / "servo" / "acme-km45-10"
    assert answer["form"] == "stated" and answer["count"] == 7
    arm = name.rsplit("-", 1)[1]
    stem = {"pdf": "example_datasheet", "png": "example_image", "html": "example_page"}[arm]
    assert answer["save_as"] == {"py": str(folder / "sources" / f"{stem}.py"),
                                 "raw": str(folder / "sources" / f"{stem}.{arm}"),
                                 "raw_from": str(BUNDLES / name / f"source.{arm}"), "product": "acme-km45-10"}
    extension = f".{arm}"
    text = answer["text"]
    assert "from robotparts import Spec\nfrom robotparts.datasheet import Datasheet, Source\n" in text
    assert f"from source_capture import {'TextQuote' if arm == 'html' else 'PageBox'}\n" in text
    assert "datasheet = Datasheet(" in text and "TODO: check the part type" not in text and "extra=" not in text
    wheres = _wheres(text)
    assert set(wheres) == {"nominal_voltage", "rated_torque", "peak_torque", "rated_speed", "gear_ratio", "mass",
                           "buses"}
    kind = PageBox if extension != ".html" else TextQuote
    assert all(isinstance(parse(where), kind) for where in wheres.values()), wheres


@needs_robotparts_datasheet
@pytest.mark.parametrize("name", ["12-full-datasheet-pdf", "12-full-datasheet-png", "12-full-datasheet-html",
                                  "03-simple-table-html", "01-prose-spec-pdf"])
def test_the_source_file_loads_with_robotparts_beside_its_raw_file(tmp_path, name):
    repo = _repo(tmp_path)
    home, source_id = _home(tmp_path, name, ["acme-km45-10"])
    answer = server_module.App(home, f"robotparts:{repo}").as_spec(source_id)
    py, raw = pathlib.Path(answer["save_as"]["py"]), pathlib.Path(answer["save_as"]["raw"])
    py.write_text(answer["text"], encoding="utf-8")
    shutil.copyfile(answer["save_as"]["raw_from"], raw)
    from robotparts.datasheet import load_source
    source = load_source(py)
    assert source.file_sha256() == source.sha256                     # the header pins the raw file beside it
    from robotparts import Spec
    stated = dict(source.values)
    assert stated and all(isinstance(value, Spec) and value.source is source for value in stated.values())
    for value in stated.values():
        assert value.at is not None and parse(value.anchor) == value.at   # a source_capture selector, round-tripped
    if name.startswith("12-"):
        assert stated["peak_torque"].value == 4.8 and stated["peak_torque"].unit == "N·m"
        assert stated["peak_torque"].raw == "Peak torque" and stated["nominal_voltage"].raw == "Rated voltage"


def test_a_source_with_no_part_folder_is_the_same_free_form_datasheet_saved_as_a_placeholder(tmp_path):
    home, source_id = _home(tmp_path, "12-full-datasheet-pdf")
    answer = server_module.App(home).as_spec(source_id)
    text = answer["text"]
    assert "from robotparts.datasheet import Datasheet, Source\n" in text and "Stated" not in text
    assert "datasheet = Datasheet(" in text and "TODO: check the part type" not in text
    assert answer["save_as"]["py"].startswith("<part folder>/sources/")


def test_an_open_mode_label_becomes_a_keyword_and_keeps_its_printed_label_as_raw():
    rows = [{"id": "a", "key": "peak_torque", "value": 4.8, "unit": "N·m", "raw": "4.8 N·m", "cite": {"label": "Peak"}},
            {"id": "b", "key": "spec.Noise level (A)", "value": 60, "unit": "dB", "raw": "60 dB", "cite": {}},
            {"id": "c", "key": "spec.Lead", "value": 5, "unit": "mm", "raw": "5 mm", "cite": {"label": "Lead"}},
            {"id": "d", "key": "spec.class", "value": "F", "unit": "", "raw": "F", "cite": {}},
            {"id": "e", "key": "spec.2nd encoder", "value": "yes", "unit": "", "raw": "yes", "cite": {}}]
    text = spec_module.as_stated(rows, source_url="https://acme.example/km.pdf", sha256="ab" * 32,
                                 manufacturer="Acme", extension=".pdf")
    assert "from robotparts.datasheet import Datasheet, Source\n" in text and "datasheet = Datasheet(" in text
    assert "from source_capture" not in text                         # no value is located: no selector to import
    assert 'peak_torque=Spec(4.8, "N·m", src=src, raw="Peak")' in text
    assert 'noise_level_a=Spec(60, "dB", src=src, raw="Noise level (A)")' in text
    assert 'Lead=Spec(5, "mm", src=src, raw="Lead")' in text                   # already a Python name: kept as printed
    assert "class_=Spec(" in text and "spec_2nd_encoder=Spec(" in text
    assert "extra=" not in text and "values =" not in text
    compile(text, "<free form>", "exec")


def test_a_value_marked_only_by_its_cell_says_so_in_its_note():
    from datasheet_extractor import locate
    rows = [{"id": "a", "key": "buses", "value": ["can"], "unit": "", "raw": "CAN", "cite": {}}]
    wheres = {"a": locate.Where("page=1&xywh=percent:10,20,30,2", "cell",
                                "the cited block prints 'CAN' 2 times, so the block is marked, not one of them")}
    text = spec_module.as_stated(rows, source_url=None, sha256="ab" * 32, wheres=wheres, extension=".pdf")
    assert ('buses=Spec("can", src=src, at=PageBox(1, .1, .2, .3, .02), note="the cited block prints '
            "'CAN' 2 times, so the block is marked, not one of them\")") in " ".join(text.split())  # wrapped at 120
    assert "from source_capture import PageBox\n" in text
    assert "url=" not in text                                         # a saved file with no web address has none


def test_the_spec_form_carries_where_in_its_note_since_the_catalogue_json_drops_at(tmp_path):
    home, source_id = _home(tmp_path, "12-full-datasheet-pdf")
    answer = server_module.App(home).as_spec(source_id, form="spec")
    line = next(line for line in answer["text"].splitlines() if '"peak_torque"' in line)
    note = ast.literal_eval(line.split("note=", 1)[1].rsplit(")", 1)[0])
    where = note.split("where ", 1)[1].split(";", 1)[0]
    assert isinstance(parse(where), PageBox) and answer["save_as"] is None


def test_an_unknown_form_is_refused(tmp_path):
    home, source_id = _home(tmp_path, "12-full-datasheet-pdf")
    with pytest.raises(server_module.ApiError) as error:
        server_module.App(home).as_spec(source_id, form="yaml")
    assert error.value.status == 400


def test_the_cli_prints_the_source_file_and_says_where_to_save_it(tmp_path, capsys):
    from datasheet_extractor import cli
    home, source_id = _home(tmp_path, "12-full-datasheet-html")
    assert cli.main(["as-spec", source_id, "--home", str(home)]) == 0
    captured = capsys.readouterr()
    assert captured.out.startswith('"""KM45-10, as the web page on example.com prints it.')
    assert "save as <part folder>/sources/example_page.py" in captured.err
    compile(captured.out, "<pasted>", "exec")


# --- review edits ------------------------------------------------------------------------------------------------------

def test_an_edit_to_raw_clears_the_located_words_and_publish_carries_them_otherwise(tmp_path):
    home, source_id = _home(tmp_path, "12-full-datasheet-pdf")
    values = json.loads((home / "sources" / source_id / "values.json").read_text(encoding="utf-8"))
    ops = [{"op": "assign", "products": ["p"], "value_ids": ["*"], "author": "z", "at": "t"},
           {"op": "edit", "value_id": "mass@table_cell-14", "field": "raw", "to": "185g", "author": "z", "at": "t"}]
    record = eff.effective(values, {"ops": ops})
    rows = {row["key"]: row for row in record["values"]}
    assert rows["mass"]["raw_grounding"] is None and rows["peak_torque"]["raw_grounding"]
    published = {row["key"]: row for row in eff.published("p", record, values["source"])["values"]}
    assert "raw_grounding" not in published["mass"] and published["peak_torque"]["raw_grounding"]


# --- at=: a selector written as the constructor that builds it ----------------------------------------------------

ROUND_TRIP = ["page=1&xywh=percent:22.18,21.88,6.21,1.24", "page=2&xywh=percent:16.42311,41.6667,5.1333333,1.2399999",
              "page=1&xywh=percent:0,0,100,100", "page=1&xywh=percent:10,20,30,2&sha256=" + "ab" * 32,
              "text=CAN%20H", "text=Yellow%3A%20-,CAN%20H", "text=voltage%20-,24%20V,-%20Rated",
              "page=3&text=1.6%20N%C2%B7m&label=Rated%20torque", "text=a%2Cb%26c%3Dd", 'text=say%20"hi"%20\\%20there',
              "char=120,131", "xpath=/html/body/table/tr[2]/td[3]", "css=td.value", "page=4",
              "table=2&row=3&col=4", "heading=Specs&block=abc", "page=1&xywh=percent:33.3333333,0.0000001,0.1,99.9"]


def _round_trip(compact: str) -> tuple[str, str, str]:
    import source_capture
    literal = spec_module.selector_literal(parse(compact))
    rebuilt = eval(compile(literal, "<at>", "eval"), vars(source_capture))  # noqa: S307
    return parse(compact).compact(), rebuilt.compact(), literal


@pytest.mark.parametrize("compact", ROUND_TRIP)
def test_a_selector_literal_builds_the_same_selector_as_its_compact_where(compact):
    old, new, literal = _round_trip(compact)
    assert new == old, literal
    assert spec_module.ats_of(f"datasheet = Datasheet(k=Spec(1, src=src, at={literal}))") == {"k": old}


def test_a_page_box_literal_is_short_and_reads_as_zach_writes_it():
    _, _, literal = _round_trip("page=1&xywh=percent:22.18,21.88,6.21,1.24")
    assert literal == "PageBox(1, .2218, .2188, .0621, .0124)"
    _, _, literal = _round_trip("text=Yellow%3A%20-,CAN%20H")
    assert literal == 'TextQuote("CAN H", prefix="Yellow: ")'


@pytest.mark.parametrize("name", ["12-full-datasheet-pdf", "12-full-datasheet-png", "12-full-datasheet-html",
                                  "03-simple-table-html", "01-prose-spec-pdf", "02-spec-list-png"])
def test_every_fixture_where_round_trips_through_its_at_literal(tmp_path, name):
    """Every value the fixtures locate: `parse(where).compact() == <emitted at=>.compact()`, so writing the selector
    as Python never moves a box or changes a quote."""
    from datasheet_extractor import locate
    home, source_id = _home(tmp_path, name, ["acme-km45-10"])
    values = json.loads((home / "sources" / source_id / "values.json").read_text(encoding="utf-8"))
    bundle = option1.Bundle.load(BUNDLES / name)
    rows = spec_module.kept_rows(eff.effective(values, {"ops": []}))
    wheres = {row["id"]: locate.where(row, bundle) for row in rows}
    located = [where.selector for where in wheres.values() if where.selector]
    assert located
    for compact in located:
        old, new, literal = _round_trip(compact)
        assert new == old, literal
    text = spec_module.as_stated(rows, source_url=None, sha256="ab" * 32, wheres=wheres, extension=".pdf")
    assert sorted(_wheres(text).values(), key=str) == sorted(
        (parse(where.selector).compact() if where.selector else None for where in wheres.values()), key=str)
