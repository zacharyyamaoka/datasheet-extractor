# Datasheet Extractor

A field list in, checked values out: Markdownify's CONTRACT §7 seam (`fields.json` → `values.json`). It knows
nothing about robot parts; the consumer supplies the fields (`fields/actuator.json` is robotparts' vocabulary).

```bash
uv run extract <source> --fields fields/actuator.json --option 1|2 [--model claude|codex] [--part-model P] --out DIR
```

- **Option 1:** the source through Markdownify; the model cites block and cell ids; code checks them and reads the
  row and column headers from the span index (`src/datasheet_extractor/option1.py`).
- **Option 2:** one model call on the raw source only, checked like robotparts' `check.py` (`option2.py`).

**Where each value is printed:** Option 1 (and open mode) narrow a kept value from its cited cell or paragraph to the
words that print its `raw`, from the bundle's word index (`src/datasheet_extractor/locate.py`, no model call), and
values.json keeps both: `grounding` (the cell) and `raw_grounding` (the words: a `{page, box}` per line, or a web page's
byte range + a text quote checked to match one place on the saved page). Printed twice in its cell, or not found, a
value keeps `raw_grounding: null` and is marked by its cell, which its note says. On an image or a scanned PDF the
word boxes are OCR's character-count estimates, so the box is read off the page's ink instead (`ink.py`); a line whose
words the ink cannot tell apart is marked as the line, and its note says so.

**Copy as Spec:** the Sources app's review tab copies the kept rows paste-ready (`uv run extract as-spec <source id>
[--home DIR] [--product ID] [--spec]` prints the same text):

- **Copy as Spec** (default): a whole robot_models source file for robotparts `user/parts/<id>/sources/<name>.py`: a
  `Source(...)` header pinning the raw file by sha256, then `values = <Type>(key=Stated(value, unit, "label as
  printed", where="page=1&xywh=percent:…" | "text=prefix-,exact,-suffix"), ...)`. The type is the one the part's own
  file resolves with (`<Type>.from_sources`), else the actuator type covering most fields (marked `# TODO`). The
  answer names the file to save and the bundle file to copy beside it as the raw file.
- **Spec lines** (`--spec`): `"key": Spec(...)` lines for a catalogue `parts/<id>` file's `specs={...}`. robotparts'
  `Spec` has no `where` field yet, so the selector rides in the note (`where page=1&xywh=…`) until it does.

Every `where` is written with source_capture's own selectors (source-highlighter PEP 0001 §9; formerly source_msgs), so it parses wherever robotparts
checks one. `source_kind` comes from robotparts' `makers.toml` (read at each call): a host on a maker's domain is
`manufacturer`, a known shop (aifitlab, alibaba, aliexpress, omc-stepperonline) a `retailer`, anything else keeps a
`# TODO`. With `--products robotparts:/home/bam/robotparts` the product list holds Zach's own parts (`user/parts`, read
only, listed first) as well as the catalogue, so a batch can target them.

Proof on recorded bundles (no model call): `uv run python scripts/bridge_demo.py --out DIR` prints the source files
and draws every `where` box on its page render.

Evaluation: `eval/` (`eval/RESULTS.md`). Agent skill: `skills/datasheet-extractor/SKILL.md`.

## API

The Sources app's HTTP API and state on disk: `CONTRACT.md`. Value and review formats: Markdownify CONTRACT §7.

**Extract** (a field list in → `values.json` + `run.json` out)
- `extract <source> --fields F --option 1 [--bundle B] --out DIR` — Markdownify bundle (or a reused one of this very
  source) + one model call citing block/cell ids → every proposed value `kept` or `dropped` with reasons; a kept value
  carries `grounding` (its cell) and `raw_grounding` (the words printing it).
- `extract <source> --fields F --option 2 --out DIR` — one call on the raw source → values whose quotes the page prints.
- `--model claude|codex` — the logged-in CLI, headless, no tools (Codex read-only); prompt, argv, raw events kept in
  `DIR/llm/`. `--part-model P` picks one model's column/row. A failed call exits 1 with `run.json.llm_error`.
- `cli.extract(source, fields_path, option, backend, part_model, out, bundle=…)` → the run record (same as `run.json`).
- `cli.rejudge(out)` → re-checks a finished run's stored reply; no model call.

**Fields** — `fields.load(fields.json)` → `Field`s; labels are the consumer's plain words (case/hyphen-insensitive);
`fields.by_key`, `fields.label_found`.

**Copy as Spec**
- `extract as-spec <source id> [--home DIR] [--product ID]` → a robot_models source file on stdout; every `where` is a
  source_capture selector (`parse()`s). Unknown id / nothing kept → exit 1 with the reason.
- `--spec` → `"key": Spec(...)` lines, the `where` in each note.

**Sources app** — `extract serve [--port 0] [--home DIR] [--products …]` → HTTP API on 127.0.0.1, prints the URL,
state only in `--home`.

**Package** — `datasheet_extractor.TOOL`, `VERSION` (stamped into `values.json`'s `extractor`).

## Release gate

`tests/test_api.py` proves the API above with no model call and no network: the CLI is swapped for a stand-in binary
via `DATASHEET_EXTRACTOR_CLAUDE` / `_CODEX` that replays a reply recorded from a real run (`tests/fixtures/bundles/`).

| promise | test (`tests/test_api.py::…`) |
|---|---|
| Option 1: every proposed value kept or dropped, never left out | `test_option1_writes_every_proposed_value_kept_or_dropped_never_left_out` |
| Option 1 is deterministic on a recorded reply | `test_option1_matches_the_recorded_verdicts_on_the_recorded_reply` |
| a kept value cites its cell and its words | `test_option1_kept_values_cite_their_cell_and_the_words_that_print_them` |
| `--bundle` must be of this source | `test_option1_refuses_a_bundle_made_from_another_source` |
| headless, no tools, call kept | `test_the_model_runs_headless_with_no_tools_and_the_call_is_kept` |
| Option 2 checks quotes against the raw page | `test_option2_checks_the_models_quotes_against_the_raw_source` |
| `--model codex` read-only | `test_model_codex_drives_the_codex_cli_read_only` |
| a failed call exits 1 | `test_a_failed_model_call_exits_1_and_says_why` |
| `cli.extract` from Python | `test_extract_from_python_returns_the_run_record` |
| `cli.rejudge` asks no model | `test_rejudge_rechecks_the_stored_reply_without_a_model_call` |
| fields are any consumer's words | `test_fields_are_the_consumers_words_not_robot_parts` |
| `as-spec` wheres parse with source_capture (PDF, HTML) | `test_as_spec_prints_a_source_file_whose_every_where_parses_with_source_capture` |
| extract → as-spec end to end | `test_as_spec_on_a_fresh_extract_run_end_to_end` |
| `as-spec --spec` lines | `test_as_spec_spec_flag_prints_spec_lines_with_where_in_the_note` |
| `as-spec` unknown id exits 1 | `test_as_spec_on_an_unknown_source_exits_1_and_lists_the_known_ones` |
| `serve` on localhost, state in `--home` | `test_serve_listens_on_localhost_prints_its_url_and_keeps_state_in_home` |
| `TOOL` / `VERSION` match the release | `test_the_package_names_itself_and_its_version_matches_the_release` |

Full suite: 159 passed (141 before the gate + 18 in `test_api.py`). Rerun:

```bash
uv run --directory /home/bam/datasheet-extractor pytest -q
```
