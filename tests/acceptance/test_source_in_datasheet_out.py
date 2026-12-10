"""Acceptance: `Source` in, robotparts datasheet source file out — one call, and the gates that keep it honest.

WHY (Zach, Daily Note 2026-12-10, "Datasheet extractor"): "make sure we can like point it at a source and it can
correctly create the py file ... please clearly define the gates (I thought like doing it for sytehtically generated
things could work, or doing it for like known verified things that A human verifies are correct, and then making sure
you can always keep thoose) ... So like the jmc things etc if you assume they are correct right now, than in the
future right you need to be able to regenreate the same thing".

The three gates this file freezes:

- **API** — `extract_datasheet(Source, fields)` returns the source file robotparts reads (`source = Source(...)` that
  pins the bytes by sha256, `datasheet = Datasheet(key=Stated(...))`); the same Source + the same model reply give the
  same file byte for byte; the CLI `extract datasheet` prints that same file; `.write(folder)` never overwrites.
- **Synthetic hidden truth** — a page generated from numbers this test draws (the truth is never shown to the code
  under test except through the page): an oracle model that answers the truth gets every value back, exactly, in the
  file; a lying model (a number not printed, a unit not printed, a quote not on the page) gets none of its lies in.
- **Golden (human-verified)** — source files in robotparts that a human checked are the truth. Each is regenerated from
  its raw file and a recorded model reply (`tests/golden/`), and `compare_datasheets(golden, regenerated)` must find
  no value that differs, except differences frozen in that case's `accepted` list with a reason. A few values per
  golden are pinned below by hand and can never be accepted away.

FROZEN RULER: committed before the change was dispatched; the implementer must not edit it.
    uv run pytest -q tests/acceptance/test_source_in_datasheet_out.py
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import os
import pathlib
import random
import subprocess
import sys
import tomllib

import pytest
from source_capture import Source, parse

ROOT = pathlib.Path(__file__).resolve().parents[2]
BUNDLES = ROOT / "tests" / "fixtures" / "bundles"
FIELDS = ROOT / "fields" / "actuator.json"
GOLDEN = ROOT / "tests" / "golden"
ROBOTPARTS = pathlib.Path(os.environ.get("ROBOTPARTS_ROOT", "/home/bam/robotparts"))

_spec = importlib.util.spec_from_file_location("_api_helpers", ROOT / "tests" / "test_api.py")
api_helpers = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(api_helpers)

from datasheet_extractor import compare_datasheets, extract_datasheet, llm  # noqa: E402


def _stand_in(monkeypatch, folder: pathlib.Path, reply: dict):
    """The logged-in CLI replaced by one that answers `reply` (no model call, no network)."""
    fake = api_helpers.FakeCli(folder, "claude", reply)
    for name in ("DATASHEET_EXTRACTOR_CLAUDE", "DATASHEET_EXTRACTOR_CODEX", "CODEX_HOME"):
        monkeypatch.setenv(name, fake.env[name])
    monkeypatch.setattr(llm, "CLAUDE_BIN", fake.env["DATASHEET_EXTRACTOR_CLAUDE"], raising=False)
    return fake


def _raw(case: str) -> pathlib.Path:
    return next(path for path in sorted((BUNDLES / case).iterdir()) if path.stem == "source" and path.suffix != ".json")


def _stated(text: str) -> dict[str, ast.Call]:
    """{keyword: the Stated(...) call} of the file's `datasheet = Datasheet(...)`."""
    for node in ast.parse(text).body:
        if isinstance(node, ast.Assign) and [t.id for t in node.targets if isinstance(t, ast.Name)] == ["datasheet"]:
            return {kw.arg: kw.value for kw in node.value.keywords}
    raise AssertionError("no `datasheet = Datasheet(...)` in the file")


def _assigned(text: str) -> set[str]:
    return {t.id for node in ast.parse(text).body if isinstance(node, ast.Assign)
            for t in node.targets if isinstance(t, ast.Name)}


def _wheres(text: str) -> list[str]:
    return [kw.value.value for node in ast.walk(ast.parse(text)) if isinstance(node, ast.Call)
            for kw in node.keywords if kw.arg == "where" and isinstance(kw.value, ast.Constant)]


# --- the API -------------------------------------------------------------------------------------------------------

RECORDED = ["12-full-datasheet-pdf", "03-simple-table-html"]


@pytest.mark.parametrize("case", RECORDED)
def test_a_source_in_gives_a_robotparts_source_file_out(tmp_path, monkeypatch, case):
    _stand_in(monkeypatch, tmp_path / "fake", json.loads((BUNDLES / case / "reply.json").read_text()))
    part_model = json.loads((BUNDLES / case / "case.json").read_text())["part_model"]
    raw = _raw(case)
    result = extract_datasheet(Source.from_file(raw), FIELDS, part_model=part_model, bundle=BUNDLES / case)

    assert {"source", "datasheet"} <= _assigned(result.text)
    assert "from robotparts.datasheet import" in result.text
    assert hashlib.sha256(raw.read_bytes()).hexdigest() in result.text, "the file must pin the raw bytes by sha256"
    assert "BldcMotor" not in result.text and "extra=" not in result.text
    stated = _stated(result.text)
    assert result.rows, "a recorded reply with kept values must give rows"
    assert len(stated) >= len({row["key"] for row in result.rows}) - 1
    for where in _wheres(result.text):
        parse(where)                                                   # every `where` is a source_capture selector
    assert result.name.isidentifier()


@pytest.mark.parametrize("case", RECORDED)
def test_the_same_source_and_reply_give_the_same_file_byte_for_byte(tmp_path, monkeypatch, case):
    _stand_in(monkeypatch, tmp_path / "fake", json.loads((BUNDLES / case / "reply.json").read_text()))
    part_model = json.loads((BUNDLES / case / "case.json").read_text())["part_model"]
    texts = [extract_datasheet(Source.from_file(_raw(case)), FIELDS, part_model=part_model, bundle=BUNDLES / case).text
             for _ in range(2)]
    assert texts[0] == texts[1]


def test_the_cli_prints_the_same_file(tmp_path, monkeypatch):
    case = "12-full-datasheet-pdf"
    fake = _stand_in(monkeypatch, tmp_path / "fake", json.loads((BUNDLES / case / "reply.json").read_text()))
    result = extract_datasheet(Source.from_file(_raw(case)), FIELDS, part_model="KM45-10", bundle=BUNDLES / case)
    done = subprocess.run([sys.executable, "-m", "datasheet_extractor.cli", "datasheet", str(_raw(case)),
                           "--fields", str(FIELDS), "--part-model", "KM45-10", "--bundle", str(BUNDLES / case)],
                          capture_output=True, text=True, env=fake.env, cwd=tmp_path, timeout=300)
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == result.text.strip()


def test_write_puts_the_file_beside_its_raw_and_never_overwrites(tmp_path, monkeypatch):
    case = "12-full-datasheet-pdf"
    _stand_in(monkeypatch, tmp_path / "fake", json.loads((BUNDLES / case / "reply.json").read_text()))
    raw = _raw(case)
    result = extract_datasheet(Source.from_file(raw), FIELDS, part_model="KM45-10", bundle=BUNDLES / case)
    folder = tmp_path / "part" / "sources"
    folder.mkdir(parents=True)
    written = result.write(folder)
    assert written == folder / f"{result.name}.py" and written.read_text() == result.text
    copies = [path for path in folder.iterdir() if path.suffix != ".py"]
    assert [hashlib.sha256(path.read_bytes()).hexdigest() for path in copies] == \
        [hashlib.sha256(raw.read_bytes()).hexdigest()]
    with pytest.raises(FileExistsError):
        result.write(folder)


# --- the synthetic hidden-truth gate -------------------------------------------------------------------------------

LABELS = {"nominal_voltage": ("Rated voltage", "V"), "rated_torque": ("Rated torque", "N·m"),
          "peak_torque": ("Peak torque", "N·m"), "rated_speed": ("Rated speed", "rpm"), "mass": ("Weight", "kg")}


def _hidden_truth(seed: int) -> dict[str, str]:
    rng = random.Random(seed)
    return {"nominal_voltage": str(rng.choice([12, 24, 36, 48])), "rated_torque": f"{rng.uniform(0.3, 9):.2f}",
            "peak_torque": f"{rng.uniform(10, 30):.1f}", "rated_speed": str(rng.randrange(500, 4000, 50)),
            "mass": f"{rng.uniform(0.2, 3):.2f}"}


def _page(truth: dict[str, str]) -> str:
    rows = "".join(f"<tr><td>{LABELS[k][0]}</td><td>{v} {LABELS[k][1]}</td></tr>" for k, v in truth.items())
    return f"<html><body><h1>Acme ZX-12 servo</h1><table>{rows}</table></body></html>"


def _reply(rows: list[dict]) -> dict:
    named = {"value": "Acme", "quote": "Acme ZX-12 servo"}
    return {"part": {"manufacturer": named, "model": {"value": "ZX-12", "quote": "Acme ZX-12 servo"}}, "values": rows}


def _row(key, value, unit, quote):
    return {"key": key, "value": value, "unit": unit, "raw": f"{value} {unit}".strip(), "condition": "", "quote": quote}


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_an_oracle_model_gets_every_hidden_value_back_exactly(tmp_path, monkeypatch, seed):
    truth = _hidden_truth(seed)
    page = tmp_path / "zx12.html"
    page.write_text(_page(truth), encoding="utf-8")
    _stand_in(monkeypatch, tmp_path / "fake", _reply(
        [_row(k, v, LABELS[k][1], f"{LABELS[k][0]} {v} {LABELS[k][1]}") for k, v in truth.items()]))
    result = extract_datasheet(Source.from_file(page), FIELDS, part_model="ZX-12", option=2)
    stated = _stated(result.text)
    for key, value in truth.items():
        assert key in stated, f"{key} = {value} is printed on the page and the oracle gave it; it must be in the file"
        got = ast.literal_eval(stated[key].args[0])
        assert float(got) == float(value), (key, got, value)
        assert ast.literal_eval(stated[key].args[1]) == LABELS[key][1]


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_a_lying_model_gets_none_of_its_lies_into_the_file(tmp_path, monkeypatch, seed):
    truth = _hidden_truth(seed)
    page = tmp_path / "zx12.html"
    page.write_text(_page(truth), encoding="utf-8")
    speed = truth["rated_speed"]
    lies = [_row("rated_torque", "99.99", "N·m", "Rated torque 99.99 N·m"),                    # a number not printed
            _row("rated_power", speed, "W", f"Rated speed {speed} rpm"),                     # a unit not printed
            _row("pole_pairs", "5", "", "Pole pairs 5")]                                     # a quote not on the page
    _stand_in(monkeypatch, tmp_path / "fake", _reply(lies))
    result = extract_datasheet(Source.from_file(page), FIELDS, part_model="ZX-12", option=2)
    assert not result.rows
    assert {row["key"] for row in result.dropped} == {"rated_torque", "rated_power", "pole_pairs"}
    assert "99.99" not in result.text and "rated_power" not in result.text and "pole_pairs" not in result.text


# --- compare_datasheets: how a regenerated file is held to a golden one -------------------------------------------

GOLDEN_TEXT = '''from robotparts.datasheet import Datasheet, Source, Stated
source = Source("g", kind="manufacturer", file="g.pdf", sha256="00")
datasheet = Datasheet(
    rated_torque=Stated(0.64, "N·m", "Rated Torque", where="page=1&xywh=percent:10,10,5,2"),
    peak_torque=Stated(1.28, "N·m", "Peak Torque"),
    pole_pairs=Stated(5, "", "Pole-pairs"),
    rated_speed=Stated(3000, "rpm", "Rated Speed"),
)
'''
REGENERATED_TEXT = '''from robotparts.datasheet import Datasheet, Source, Stated
source = Source("r", kind="manufacturer", file="g.pdf", sha256="00")
datasheet = Datasheet(
    rated_torque=Stated(0.640, "Nm", "Rated Torque", where="page=1&xywh=percent:10.5,10.2,5,2"),
    peak_torque=Stated(1.3, "N·m", "Peak Torque"),
    rated_speed=Stated("3000", "rpm", "Rated Speed"),
    mass=Stated(1.1, "kg", "Weight"),
)
'''


def test_compare_datasheets_sorts_every_key_into_agree_differ_missing_extra():
    comparison = compare_datasheets(GOLDEN_TEXT, REGENERATED_TEXT)
    assert sorted(comparison.agree) == ["rated_speed", "rated_torque"]     # "Nm" is "N·m", "3000" is 3000
    assert sorted(comparison.differ) == ["peak_torque"]
    assert sorted(comparison.missing) == ["pole_pairs"]
    assert sorted(comparison.extra) == ["mass"]
    assert comparison.agreement == pytest.approx(2 / 4)


# --- the golden gate ----------------------------------------------------------------------------------------------

# Values a human checked, pinned here so no `accepted` entry can excuse them: (golden source file, key, value, unit).
PINNED = [
    ("actuators/servo/bldc/jmc-60asm200-5-1024c/sources/jmc_drawing.py", "rated_torque", 0.64, "N·m"),
    ("actuators/servo/bldc/jmc-60asm200-5-1024c/sources/jmc_drawing.py", "peak_torque", 1.28, "N·m"),
    ("actuators/servo/bldc/jmc-60asm200-5-1024c/sources/jmc_drawing.py", "rated_speed", 3000, "rpm"),
    ("actuators/servo/bldc/jmc-60asm200-5-1024c/sources/jmc_drawing.py", "pole_pairs", 5, ""),
    ("actuators/servo/bldc/jmc-60asm400-5-1024c/sources/jmc_drawing.py", "rated_torque", 1.27, "N·m"),
    ("actuators/servo/bldc/jmc-60asm400-5-1024c/sources/jmc_drawing.py", "peak_torque", 2.5, "N·m"),
    ("actuators/servo/bldc/jmc-60asm400-5-1024c/sources/jmc_drawing.py", "rated_phase_current", 14.5, "A"),
    ("actuators/servo/gearbox/stepperonline-ad60-g10-d14/sources/stepperonline_datasheet.py", "mass", 1.4, "kg"),
    ("actuators/servo/gearbox/stepperonline-ad60-g10-d14/sources/stepperonline_datasheet.py", "peak_torque", 18.0,
     "N·m"),
]


def _cases() -> list[pathlib.Path]:
    return sorted(GOLDEN.glob("*/case.toml"))


def test_the_golden_set_covers_the_human_verified_sources():
    cases = [tomllib.loads(path.read_text()) for path in _cases()]
    goldens = {case["golden"] for case in cases}
    assert len(cases) >= 5, "at least five human-verified robotparts source files, each a golden case"
    assert {pin[0] for pin in PINNED} <= goldens
    for case in cases:
        assert {"golden", "raw_sha256", "reply"} <= set(case), case
        for accepted in case.get("accepted", []):
            assert accepted.get("key") and len(accepted.get("reason", "")) >= 20, \
                f"every accepted difference names its key and says why in a sentence: {accepted}"


@pytest.mark.parametrize("case_toml", _cases(), ids=lambda path: path.parent.name)
def test_a_golden_source_regenerates_to_the_same_datasheet(tmp_path, monkeypatch, case_toml):
    case = tomllib.loads(case_toml.read_text())
    golden_py = ROBOTPARTS / "user" / "parts" / case["golden"]
    if not golden_py.is_file():
        pytest.skip(f"robotparts golden not on this machine: {golden_py}")
    golden_text = golden_py.read_text(encoding="utf-8")
    raw = golden_py.parent / case.get("raw", "")
    assert raw.is_file(), f"the golden's raw file must be beside it (fetch it by its pinned url and sha256): {raw}"
    assert hashlib.sha256(raw.read_bytes()).hexdigest() == case["raw_sha256"]
    assert case["raw_sha256"] in golden_text, "the case must pin the very bytes the golden file pins"

    _stand_in(monkeypatch, tmp_path / "fake", json.loads((case_toml.parent / case["reply"]).read_text()))
    bundle = case_toml.parent / case["bundle"] if case.get("bundle") else None
    result = extract_datasheet(Source.from_file(raw), case_toml.parent / case.get("fields", "fields.json"),
                               part_model=case.get("part_model"), option=case.get("option"), bundle=bundle)
    comparison = compare_datasheets(golden_text, result.text)
    accepted = {entry["key"] for entry in case.get("accepted", [])}
    pinned = {key for golden, key, _, _ in PINNED if golden == case["golden"]}
    assert not (pinned & accepted), f"a hand-pinned value can never be accepted away: {pinned & accepted}"
    assert not (set(comparison.differ) - accepted), f"values that differ from the human-verified golden: " \
                                                    f"{sorted(set(comparison.differ) - accepted)}"
    assert not (set(comparison.missing) - accepted), f"golden values not regenerated: " \
                                                     f"{sorted(set(comparison.missing) - accepted)}"
    stated = _stated(result.text)
    for golden, key, value, unit in PINNED:
        if golden == case["golden"]:
            assert key in stated, key
            assert float(ast.literal_eval(stated[key].args[0])) == pytest.approx(value), key
