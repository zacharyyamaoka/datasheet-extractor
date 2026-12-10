"""The API gate: one test per promise in README `## API`, each calling the package the way a user does (the `extract`
command in a subprocess, or a public import), on the recorded fixtures in tests/fixtures/. No model call and no
network: the logged-in CLI is replaced by a stand-in binary through the package's own `DATASHEET_EXTRACTOR_CLAUDE` /
`DATASHEET_EXTRACTOR_CODEX` switches, which replays a reply recorded from a real run (tests/fixtures/bundles/*/reply.json).
"""

from __future__ import annotations

import ast
import json
import os
import pathlib
import shutil
import subprocess
import sys
import urllib.request

import pytest
from source_capture import PageBox, TextQuote, parse

import datasheet_extractor
from datasheet_extractor import cli
from datasheet_extractor import fields as fields_module

ROOT = pathlib.Path(__file__).resolve().parents[1]
BUNDLES = ROOT / "tests" / "fixtures" / "bundles"
ACTUATOR_FIELDS = ROOT / "fields" / "actuator.json"
RECORDED_PDF = BUNDLES / "12-full-datasheet-pdf"
RECORDED_HTML = BUNDLES / "03-simple-table-html"

# A stand-in for `claude -p --output-format stream-json`: logs its argv, swallows stdin, prints the recorded reply as the
# CLI's structured output. `--version` answers like the real binary.
FAKE_CLAUDE = """#!{python}
import json, pathlib, sys
if sys.argv[1:] == ["--version"]:
    print("9.9.9 (fake claude)"); sys.exit(0)
sys.stdin.buffer.read()
pathlib.Path({argv_log!r}).write_text(json.dumps(sys.argv[1:]))
reply = json.loads(pathlib.Path({reply!r}).read_text())
if reply.get("fail"):
    print(json.dumps({{"type": "result", "is_error": True, "result": "the fake model was told to fail"}}))
    sys.exit(1)
print(json.dumps({{"type": "system", "subtype": "init", "model": "claude-fake"}}))
print(json.dumps({{"type": "result", "is_error": False, "structured_output": reply}}))
"""

# A stand-in for `codex exec --json`: the reply comes back as the agent's last message.
FAKE_CODEX = """#!{python}
import json, pathlib, sys
if sys.argv[1:] == ["--version"]:
    print("codex-cli 9.9.9 (fake)"); sys.exit(0)
sys.stdin.buffer.read()
pathlib.Path({argv_log!r}).write_text(json.dumps(sys.argv[1:]))
reply = pathlib.Path({reply!r}).read_text()
print(json.dumps({{"type": "thread.started", "thread_id": "fake-thread"}}))
print(json.dumps({{"type": "item.completed", "item": {{"type": "agent_message", "text": reply}}}}))
"""


class FakeCli:
    """One stand-in CLI binary in a temp folder, plus the environment that points the extractor at it."""

    def __init__(self, folder: pathlib.Path, backend: str, reply: dict) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        self.reply_path = folder / "reply.json"
        self.argv_log = folder / "argv.json"
        self.reply_path.write_text(json.dumps(reply, ensure_ascii=False), encoding="utf-8")
        binary = folder / f"fake-{backend}"
        template = FAKE_CLAUDE if backend == "claude" else FAKE_CODEX
        binary.write_text(template.format(python=sys.executable, argv_log=str(self.argv_log),
                                          reply=str(self.reply_path)), encoding="utf-8")
        binary.chmod(0o755)
        self.env = dict(os.environ, DATASHEET_EXTRACTOR_CLAUDE=str(binary), DATASHEET_EXTRACTOR_CODEX=str(binary),
                        CODEX_HOME=str(folder / "codex-home"))

    def argv(self) -> list[str]:
        return json.loads(self.argv_log.read_text(encoding="utf-8"))


def run_extract(arguments: list[str], env: dict) -> subprocess.CompletedProcess:
    """The `extract` command exactly as a user types it (`uv run extract …` resolves to this entry point)."""
    command = [sys.executable, "-c", "import sys; from datasheet_extractor.cli import main; sys.exit(main())",
               *arguments]
    return subprocess.run(command, capture_output=True, text=True, env=env, timeout=300, cwd=ROOT)


def recorded(case: pathlib.Path) -> tuple[dict, dict]:
    """(the model reply recorded for a fixture, its case.json)."""
    return (json.loads((case / "reply.json").read_text(encoding="utf-8")),
            json.loads((case / "case.json").read_text(encoding="utf-8")))


def extract_recorded_pdf(tmp_path: pathlib.Path) -> tuple[pathlib.Path, FakeCli, subprocess.CompletedProcess]:
    """`extract <pdf> --option 1 --bundle <its recorded bundle>` with the recorded reply as the model."""
    reply, case = recorded(RECORDED_PDF)
    model = FakeCli(tmp_path / "cli", "claude", reply)
    out = tmp_path / "run"
    finished = run_extract([str(RECORDED_PDF / "source.pdf"), "--fields", str(ACTUATOR_FIELDS), "--option", "1",
                            "--part-model", case["part_model"], "--bundle", str(RECORDED_PDF), "--out", str(out)],
                           model.env)
    return out, model, finished


def read(path: pathlib.Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


# -- extract: a field list in, checked values out ---------------------------------------------------------------------

def test_option1_writes_every_proposed_value_kept_or_dropped_never_left_out(tmp_path):
    """Option 1: values.json holds every value the model proposed, each `kept` or `dropped` with the checker's reasons."""
    out, _, finished = extract_recorded_pdf(tmp_path)
    assert finished.returncode == 0, finished.stderr
    values, run = read(out / "values.json"), read(out / "run.json")
    proposed = [row["key"] for row in recorded(RECORDED_PDF)[0]["values"]]
    assert [row["key"] for row in values["values"]] == proposed
    assert {row["verdict"] for row in values["values"]} <= {"kept", "dropped"}
    assert all(row["reasons"] for row in values["values"] if row["verdict"] == "dropped")
    assert run["llm_calls"] == 1 and run["proposed"] == len(proposed)
    assert run["kept"] + run["dropped"] == run["proposed"] and run["llm_error"] is None
    assert values["extractor"] == {"tool": datasheet_extractor.TOOL, "version": datasheet_extractor.VERSION,
                                   "model": "claude-fake via 9.9.9 (fake claude)", "pipeline": "option1"}


def test_option1_matches_the_recorded_verdicts_on_the_recorded_reply(tmp_path):
    """Option 1 on a recorded reply keeps and drops exactly what the recorded run did (the checker is deterministic)."""
    out, _, _ = extract_recorded_pdf(tmp_path)
    expected = read(RECORDED_PDF / "values.json")
    assert [(row["key"], row["verdict"]) for row in read(out / "values.json")["values"]] == \
        [(row["key"], row["verdict"]) for row in expected["values"]]


def test_option1_kept_values_cite_their_cell_and_the_words_that_print_them(tmp_path):
    """Option 1: a kept value carries `grounding` (its cited cell) and `raw_grounding` (the words printing its raw)."""
    out, _, _ = extract_recorded_pdf(tmp_path)
    kept = {row["key"]: row for row in read(out / "values.json")["values"] if row["verdict"] == "kept"}
    peak = kept["peak_torque"]
    assert peak["value"] == 4.8 and peak["unit"] == "N·m" and peak["cite"]["id"].startswith("table_cell-")
    assert peak["grounding"] and peak["grounding"][0]["page"] == 1
    assert peak["raw_grounding"] and all(set(place) >= {"page", "box"} for place in peak["raw_grounding"])


def test_option1_refuses_a_bundle_made_from_another_source(tmp_path):
    """`--bundle` must have been made from this very source (sha256), else extract stops before any model call."""
    reply, _ = recorded(RECORDED_PDF)
    model = FakeCli(tmp_path / "cli", "claude", reply)
    finished = run_extract([str(RECORDED_HTML / "source.html"), "--fields", str(ACTUATOR_FIELDS), "--option", "1",
                            "--bundle", str(RECORDED_PDF), "--out", str(tmp_path / "run")], model.env)
    assert finished.returncode != 0 and "was made from" in finished.stderr
    assert not model.argv_log.exists()                                  # the model was never asked


def test_the_model_runs_headless_with_no_tools_and_the_call_is_kept(tmp_path):
    """The model is the logged-in CLI, run with no tools, MCP or session; its prompt, argv and raw events are kept."""
    out, model, _ = extract_recorded_pdf(tmp_path)
    argv = model.argv()
    assert argv[:1] == ["-p"] and argv[argv.index("--tools") + 1] == ""
    assert {"--safe-mode", "--strict-mcp-config", "--no-session-persistence", "--json-schema"} <= set(argv)
    for name in ("prompt.txt", "schema.json", "request.json", "events.jsonl", "output.json"):
        assert (out / "llm" / name).is_file(), name
    assert read(out / "run.json")["llm_model"] == "claude-fake"


def test_option2_checks_the_models_quotes_against_the_raw_source(tmp_path):
    """Option 2: one call on the raw source; a value whose quote the page prints is kept, an invented one dropped."""
    reply = {"part": {"manufacturer": {"value": "", "quote": ""},
                      "model": {"value": "KM70-10", "quote": "KM70-10 Specifications"}},
             "values": [{"key": "rated_torque", "value": "8.3", "unit": "N·m", "raw": "8.3 N·m", "condition": "",
                         "quote": "Rated torque 8.3 N·m"},
                        {"key": "peak_torque", "value": "99", "unit": "N·m", "raw": "99 N·m", "condition": "",
                         "quote": "Peak torque 99 N·m"}]}
    model = FakeCli(tmp_path / "cli", "claude", reply)
    out = tmp_path / "run"
    finished = run_extract([str(RECORDED_HTML / "source.html"), "--fields", str(ACTUATOR_FIELDS), "--option", "2",
                            "--out", str(out)], model.env)
    assert finished.returncode == 0, finished.stderr
    verdicts = {row["key"]: row["verdict"] for row in read(out / "values.json")["values"]}
    assert verdicts == {"rated_torque": "kept", "peak_torque": "dropped"}
    assert read(out / "values.json")["extractor"]["pipeline"] == "option2"


def test_model_codex_drives_the_codex_cli_read_only(tmp_path):
    """`--model codex` asks the logged-in Codex CLI, sandboxed read-only, and checks its reply the same way."""
    reply, case = recorded(RECORDED_PDF)
    model = FakeCli(tmp_path / "cli", "codex", reply)
    out = tmp_path / "run"
    finished = run_extract([str(RECORDED_PDF / "source.pdf"), "--fields", str(ACTUATOR_FIELDS), "--option", "1",
                            "--model", "codex", "--part-model", case["part_model"], "--bundle", str(RECORDED_PDF),
                            "--out", str(out)], model.env)
    assert finished.returncode == 0, finished.stderr
    argv = model.argv()
    assert argv[0] == "exec" and argv[argv.index("--sandbox") + 1] == "read-only"
    expected = read(RECORDED_PDF / "values.json")
    assert [row["verdict"] for row in read(out / "values.json")["values"]] == \
        [row["verdict"] for row in expected["values"]]


def test_a_failed_model_call_exits_1_and_says_why(tmp_path):
    """A model call that fails exits 1; run.json names the error and values.json keeps nothing."""
    model = FakeCli(tmp_path / "cli", "claude", {"fail": True})
    out = tmp_path / "run"
    finished = run_extract([str(RECORDED_PDF / "source.pdf"), "--fields", str(ACTUATOR_FIELDS), "--option", "1",
                            "--bundle", str(RECORDED_PDF), "--out", str(out)], model.env)
    assert finished.returncode == 1
    assert "fake model was told to fail" in read(out / "run.json")["llm_error"]
    assert read(out / "values.json")["values"] == []


def test_extract_from_python_returns_the_run_record(tmp_path, monkeypatch):
    """`cli.extract(...)` is the same step from Python: it writes values.json + run.json and returns the run record."""
    reply, case = recorded(RECORDED_PDF)
    model = FakeCli(tmp_path / "cli", "claude", reply)
    from datasheet_extractor import llm
    monkeypatch.setattr(llm, "CLAUDE_BIN", model.env["DATASHEET_EXTRACTOR_CLAUDE"])
    out = tmp_path / "run"
    run = cli.extract(RECORDED_PDF / "source.pdf", ACTUATOR_FIELDS, 1, "claude", case["part_model"], out,
                      bundle=RECORDED_PDF)
    assert run == read(out / "run.json") and run["kept"] == 7


def test_rejudge_rechecks_the_stored_reply_without_a_model_call(tmp_path):
    """`cli.rejudge(out)` re-runs the checker on a finished run's stored reply; no model is asked again."""
    out, model, _ = extract_recorded_pdf(tmp_path)
    before = read(out / "values.json")
    model.argv_log.unlink()
    run = cli.rejudge(out)
    assert not model.argv_log.exists()                                  # the model was not asked
    assert run["rejudged"] is True and run["llm_calls"] == 1
    assert [(row["key"], row["verdict"]) for row in read(out / "values.json")["values"]] == \
        [(row["key"], row["verdict"]) for row in before["values"]]


# -- the field list: any consumer's vocabulary -------------------------------------------------------------------------

def test_fields_are_the_consumers_words_not_robot_parts(tmp_path):
    """`fields.load(fields.json)` takes any vocabulary: plain-word labels that match case- and hyphen-insensitively."""
    vocabulary = tmp_path / "psu.json"
    vocabulary.write_text(json.dumps([{"key": "output_power", "labels": ["output power", "rated power"],
                                       "units": ["W"], "kind": "number"},
                                      {"key": "cooling", "labels": ["cooling"], "kind": "text"}]), encoding="utf-8")
    loaded = fields_module.load(vocabulary)
    assert [field.key for field in loaded] == ["output_power", "cooling"]
    power = fields_module.by_key(loaded)["output_power"]
    assert fields_module.label_found(power, "Rated-Power: 350 W") and not fields_module.label_found(power, "Power")
    assert power.units == ("W",) and fields_module.by_key(loaded)["cooling"].is_text


# -- Copy as Spec: the kept rows paste-ready -------------------------------------------------------------------------

def sources_home(tmp_path: pathlib.Path, case: pathlib.Path, values_json: pathlib.Path) -> tuple[pathlib.Path, str]:
    """A Sources app home holding one extracted source: its bundle and the values.json an `extract` run wrote."""
    made = read(case / "source.json")
    source_id = made["sha256"][:12]
    folder = tmp_path / "home" / "sources" / source_id
    folder.mkdir(parents=True)
    url = made["retrievals"][-1]["url"]
    (folder / "source.json").write_text(json.dumps({
        "id": source_id, "batch": "b1", "kind": "url", "name": url, "url": url, "stage": "extracted",
        "sha256": made["sha256"], "bundle": str(case), "category": "actuator"}), encoding="utf-8")
    shutil.copyfile(values_json, folder / "values.json")
    return tmp_path / "home", source_id


def stated_wheres(text: str) -> dict[str, str | None]:
    """{key: the compact selector of its `at=`, None when it has none} of every Spec(...) keyword of a source file's
    `datasheet = Datasheet(source, ...)`. WHY evaluated here and not by spec.py's reader: the test reads the emitted
    literal with source_capture's own constructors, independent of the code under test."""
    import source_capture
    wheres = {}
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.keyword) and isinstance(node.value, ast.Call) and \
                getattr(node.value.func, "id", None) == "Spec":
            at = next((k.value for k in node.value.keywords if k.arg == "at"), None)
            wheres[node.arg] = None if at is None else \
                eval(compile(ast.Expression(at), "<at>", "eval"), vars(source_capture)).compact()  # noqa: S307
    return wheres


@pytest.mark.parametrize("case, selector", [(RECORDED_PDF, PageBox), (BUNDLES / "12-full-datasheet-html", TextQuote)])
def test_as_spec_prints_a_source_file_whose_every_where_parses_with_source_capture(tmp_path, case, selector):
    """`extract as-spec <id>` prints a robotparts.datasheet source file; every value's `at=` is a source_capture selector."""
    home, source_id = sources_home(tmp_path, case, case / "values.json")
    finished = run_extract(["as-spec", source_id, "--home", str(home)], dict(os.environ))
    assert finished.returncode == 0, finished.stderr
    text = finished.stdout
    compile(text, "<as-spec>", "exec")
    assert "Source(" in text and read(case / "source.json")["sha256"] in text
    wheres = stated_wheres(text)
    kept = {row["key"] for row in read(case / "values.json")["values"] if row["verdict"] == "kept"}
    assert set(wheres) == kept
    assert all(isinstance(parse(where), selector) for where in wheres.values()), wheres


def test_as_spec_on_a_fresh_extract_run_end_to_end(tmp_path):
    """extract → values.json → `extract as-spec` round-trips: the kept rows come out paste-ready with parsable wheres."""
    out, _, _ = extract_recorded_pdf(tmp_path)
    home, source_id = sources_home(tmp_path, RECORDED_PDF, out / "values.json")
    finished = run_extract(["as-spec", source_id, "--home", str(home)], dict(os.environ))
    assert finished.returncode == 0, finished.stderr
    wheres = stated_wheres(finished.stdout)
    assert len(wheres) == read(out / "run.json")["kept"]
    assert all(isinstance(parse(where), PageBox) for where in wheres.values())


def test_as_spec_run_prints_spec_lines_for_a_run_directory_cited_to_the_given_url(tmp_path):
    """`extract as-spec-run <run dir> --url U`: a finished run's kept rows as Spec lines without the Sources app's
    home, each cited to U, with its page and its where (robot_part_maker's write stage, 2026-12-10)."""
    out, _, _ = extract_recorded_pdf(tmp_path)
    url = "https://example.com/datasheet.pdf"
    finished = run_extract(["as-spec-run", str(out), "--url", url], dict(os.environ))
    assert finished.returncode == 0, finished.stderr
    entries = ast.parse("{\n" + finished.stdout + "\n}", mode="eval").body
    calls = list(entries.values)
    assert len(calls) == read(out / "run.json")["kept"] and all(call.func.id == "Spec" for call in calls)
    for call in calls:
        keywords = {k.arg: ast.literal_eval(k.value) for k in call.keywords}
        assert keywords["source_url"] == url and isinstance(keywords["page"], int)
    empty = tmp_path / "empty"
    empty.mkdir()
    (empty / "values.json").write_text(json.dumps({"source": {}, "values": []}))
    assert run_extract(["as-spec-run", str(empty)], dict(os.environ)).returncode == 1


def test_as_spec_spec_flag_prints_spec_lines_with_where_in_the_note(tmp_path):
    """`extract as-spec <id> --spec` prints `"key": Spec(...)` lines, the `where` carried in each note."""
    home, source_id = sources_home(tmp_path, RECORDED_PDF, RECORDED_PDF / "values.json")
    finished = run_extract(["as-spec", source_id, "--home", str(home), "--spec"], dict(os.environ))
    assert finished.returncode == 0, finished.stderr
    entries = ast.parse("{\n" + finished.stdout + "\n}", mode="eval").body
    lines = {key.value: call for key, call in zip(entries.keys, entries.values)}
    assert "peak_torque" in lines and all(call.func.id == "Spec" for call in lines.values())
    note = next(ast.literal_eval(k.value) for k in lines["peak_torque"].keywords if k.arg == "note")
    assert isinstance(parse(note.split("where ", 1)[1].split(";", 1)[0]), PageBox)


def test_as_spec_on_an_unknown_source_exits_1_and_lists_the_known_ones(tmp_path):
    """`extract as-spec` on an id it does not know exits 1 and names the sources it does know."""
    home, source_id = sources_home(tmp_path, RECORDED_PDF, RECORDED_PDF / "values.json")
    finished = run_extract(["as-spec", "nope", "--home", str(home)], dict(os.environ))
    assert finished.returncode == 1 and source_id in finished.stderr and finished.stdout == ""


# -- the Sources app ------------------------------------------------------------------------------------------------

def test_serve_listens_on_localhost_prints_its_url_and_keeps_state_in_home(tmp_path):
    """`extract serve --port 0 --home DIR` serves the HTTP API on 127.0.0.1, prints the URL, and writes only in DIR."""
    home = tmp_path / "home"
    server = subprocess.Popen([sys.executable, "-c", "import sys; from datasheet_extractor.cli import main; "
                               "sys.exit(main())", "serve", "--port", "0", "--home", str(home)],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=ROOT)
    try:
        assert server.stdout.readline().strip() == str(home)
        url = server.stdout.readline().strip()
        assert url.startswith("http://127.0.0.1:")
        with urllib.request.urlopen(url + "api/fields", timeout=30) as response:
            categories = json.loads(response.read())
        assert "actuator" in json.dumps(categories)
        request = urllib.request.Request(url + "api/products", data=json.dumps({"title": "Acme KM45-10"}).encode(),
                                         method="POST", headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=30) as response:
            created = json.loads(response.read())
        assert created["id"] and created["title"] == "Acme KM45-10"
        assert created["id"] in json.dumps(read(home / "products.json"))
    finally:
        server.terminate()
        server.wait(timeout=30)


def test_the_package_names_itself_and_its_version_matches_the_release():
    """`datasheet_extractor.TOOL` / `VERSION` name the tool and the version pyproject.toml releases."""
    import tomllib
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert datasheet_extractor.TOOL == project["name"] and datasheet_extractor.VERSION == project["version"]
