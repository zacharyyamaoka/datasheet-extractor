"""Acceptance: the extractor writes the new source-file form — `src = Source(...)` + `datasheet = <Type>(...)`, typed by
robotparts.datasheet (robotparts PEP 0012, 2026-12-10), never robot_models — and can write it into the part folder
itself, so the extractor is the one writer of source files.

WHY (Zach, Daily Note 2026-12-10): "The extractor is the only thing that writes source files ... yes exactly this.
well not raw file but a Source in" and "the python thing that we extract we have the Source() of course but now we
also have the datasheet, which is like the extract values from it."

REVISED 2026-12-10 (Zach): "the datasheet should be type Datasheet. and it just holds free form spec. you shouldn't
directly fill in the Bldc motor from here. thats a later step" -- the extractor emits `datasheet = Datasheet(...)` with
free-form keys and never a model type (BldcMotor, ...); the part's type no longer matters to it.

REVISED AGAIN 2026-12-10 (Zach picked "Spec everywhere, with a typed location"): the extractor emits
`datasheet = Datasheet(key=Spec(value, unit, src=src, raw="as printed", at=PageBox(...)|TextQuote(...)), ...)` — every
value a robotparts Spec carrying its source, every location a typed source_capture selector, no Stated, no where=.

FROZEN RULER: committed before the change was dispatched; the implementer must not edit it.
    PYTHONPATH=<robotparts>/python uv run --isolated --extra test pytest -q tests/acceptance
"""
from __future__ import annotations

import ast
import importlib.util
import pathlib
import shutil

import pytest

HERE = pathlib.Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("_stated_helpers", HERE.parent / "test_stated.py")
helpers = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(helpers)

from datasheet_extractor import cli  # noqa: E402
from datasheet_extractor.sources import products as products_module  # noqa: E402
from datasheet_extractor.sources import server as server_module  # noqa: E402

NEW_SOURCED_PART_PY = '''from robotparts.datasheet import Datasheet, Sources

from robotparts import RobotPart

sources = Sources(__file__)
part = RobotPart("{id}", category="actuator", brand="Acme", model="{model}")
datasheet = Datasheet.from_sources(sources, prefer=[])
'''
MODEL_TYPES = {"BldcMotor", "Gearbox", "IntegratedServo", "IntegratedServoDatasheet"}


def _new_repo(tmp_path):
    repo = helpers._repo(tmp_path)
    own = repo / "user" / "parts" / "actuators" / "servo" / "acme-km45-10"
    (own / "acme-km45-10.py").write_text(NEW_SOURCED_PART_PY.format(id="acme-km45-10", model="KM45-10"),
                                         encoding="utf-8")
    return repo, own


def _module_names(text):
    tree = ast.parse(text)
    assigned = {t.id for n in tree.body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
    imported = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    imported |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    return assigned, imported


@pytest.mark.parametrize("name", ["12-full-datasheet-pdf", "12-full-datasheet-png", "12-full-datasheet-html"])
def test_the_stated_form_is_a_robotparts_datasheet(tmp_path, name):
    repo, _ = _new_repo(tmp_path)
    home, source_id = helpers._home(tmp_path, name, ["acme-km45-10"])
    text = server_module.App(home, f"robotparts:{repo}").as_spec(source_id)["text"]
    assigned, imported = _module_names(text)
    assert {"src", "datasheet"} <= assigned and "values" not in assigned
    assert "robotparts.datasheet" in imported
    assert not any(m == "robot_models" or m.startswith("robot_models.") for m in imported)
    assert "robot_models" not in text and "TODO: check the part type" not in text
    tree = ast.parse(text)
    call = next(n.value for n in tree.body if isinstance(n, ast.Assign)
                and any(getattr(t, "id", None) == "datasheet" for t in n.targets))
    assert getattr(call.func, "id", None) == "Datasheet"
    assert call.args == []    # Datasheet(...): no positional source; each Spec carries src=src
    assert all(k.arg and k.arg != "extra" for k in call.keywords)        # free-form keys, no extra= split
    assert "Stated" not in text and "where=" not in text
    for k in call.keywords:
        assert getattr(k.value.func, "id", None) == "Spec", k.arg
        src = {kw.arg: kw.value for kw in k.value.keywords}.get("src")
        assert getattr(src, "id", None) == "src", k.arg
        at = {kw.arg: kw.value for kw in k.value.keywords}.get("at")
        assert at is not None and getattr(at.func, "id", None) in {"PageBox", "TextQuote", "TextPosition", "Page"}, k.arg
    assert "robotparts" in imported and "source_capture" in imported
    named = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | {a.name for n in ast.walk(tree)
                                                                          if isinstance(n, ast.ImportFrom) for a in n.names}
    assert not named & MODEL_TYPES, named & MODEL_TYPES


@pytest.mark.parametrize("name", ["12-full-datasheet-pdf", "12-full-datasheet-html", "01-prose-spec-pdf"])
def test_the_stated_form_loads_with_robotparts_beside_its_raw_file(tmp_path, name):
    from robotparts.datasheet import load_source
    repo, _ = _new_repo(tmp_path)
    home, source_id = helpers._home(tmp_path, name, ["acme-km45-10"])
    answer = server_module.App(home, f"robotparts:{repo}").as_spec(source_id)
    py, raw = pathlib.Path(answer["save_as"]["py"]), pathlib.Path(answer["save_as"]["raw"])
    py.write_text(answer["text"], encoding="utf-8")
    shutil.copyfile(answer["save_as"]["raw_from"], raw)
    source = load_source(py)
    assert source.file_sha256() == source.sha256
    from robotparts import Spec
    stated = dict(source.datasheet.specs)                               # every key, free form
    assert stated and all(isinstance(v, Spec) and v.at is not None and v.source is source for v in stated.values())
    if name.startswith("12-"):
        assert stated["peak_torque"].value == 4.8 and stated["peak_torque"].unit == "N·m"


@pytest.mark.parametrize("name", ["12-full-datasheet-pdf", "12-full-datasheet-html", "01-prose-spec-pdf"])
def test_the_stated_form_passes_robotparts_literal_checker(tmp_path, name):
    """The emitted `src = Source(...)` + `Spec(..., src=src)` form is the one robotparts' loader and its literal checker
    accept (robotparts PEP 0012, revised a fourth time, 2026-12-10)."""
    from robotparts.datasheet import literal, load_source
    repo, _ = _new_repo(tmp_path)
    home, source_id = helpers._home(tmp_path, name, ["acme-km45-10"])
    py = tmp_path / "checked_source.py"
    py.write_text(server_module.App(home, f"robotparts:{repo}").as_spec(source_id)["text"], encoding="utf-8")
    assert literal.problems(py) == []
    loaded = load_source(py)
    assert loaded.datasheet.specs and all(spec.source is loaded for spec in loaded.datasheet.specs.values())


def test_the_cli_writes_the_source_file_and_its_raw_into_the_part_folder_and_never_overwrites(tmp_path, capsys):
    from robotparts.datasheet import load_source
    repo, own = _new_repo(tmp_path)
    home, source_id = helpers._home(tmp_path, "12-full-datasheet-pdf", ["acme-km45-10"])
    argv = ["as-spec", source_id, "--home", str(home), "--products", f"robotparts:{repo}",
            "--product", "acme-km45-10", "--write"]
    assert cli.main(argv) == 0
    py, raw = own / "sources" / "example_datasheet.py", own / "sources" / "example_datasheet.pdf"
    assert py.is_file() and raw.is_file()
    assert load_source(py).file_sha256() == load_source(py).sha256
    py.write_text(py.read_text(encoding="utf-8") + "# hand note\n", encoding="utf-8")
    capsys.readouterr()
    assert cli.main(argv) != 0                                         # refuses: the file is already there
    assert py.read_text(encoding="utf-8").endswith("# hand note\n")
    assert "exists" in capsys.readouterr().err
