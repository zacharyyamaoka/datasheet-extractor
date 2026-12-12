# Release gate

What holds each promise of the API, and which of it runs with no model.

```mermaid
flowchart LR
  call["extract_datasheet(Source, fields)"] --> api["API gate<br/>file shape, same bytes, never overwrites"]
  call --> syn["Synthetic hidden truth<br/>oracle model in, lying model out"]
  call --> gold["Golden, human-verified<br/>five robotparts files regenerated"]
  api --> ok(["pytest -q: no model, no network"])
  syn --> ok
  gold --> ok
  call -.->|"by hand"| live["Live scorecard<br/>real model, today"]
```

## Source in, datasheet .py out: four gates

`extract_datasheet(Source, fields)` ([PEP 0002](../peps/0002-source-in-datasheet-out.md)) is held by four gates. The
first three run in `uv run pytest -q` with no model call and no network; the fourth calls the real model and is run by
hand.

| gate | what it proves | what it cannot prove | rerun |
|---|---|---|---|
| **API** — `tests/acceptance/test_source_in_datasheet_out.py` (frozen) | the file's shape (`src = Source(...)` pinning the sha256, `datasheet = Datasheet(key=Spec(..., src=src))`, never a model type, every `at=` a source_capture selector); the same Source + reply give the same bytes; `extract datasheet` prints the same text; `.write` never overwrites | that the values are right | `uv run pytest -q tests/acceptance/test_source_in_datasheet_out.py` |
| **Synthetic hidden truth** — same file, plus `tests/test_format_invariance.py` | on a page printed from numbers the test draws, an oracle model gets every value back exactly and a lying model (a number, a unit or a quote not printed) gets none in; the same truth as HTML and as a born-digital PDF gives the same datasheet | a real datasheet's mess (OCR, drawings, two-column layouts); the model's own reading | `uv run pytest -q tests/test_format_invariance.py` |
| **Golden, human-verified** — `tests/golden/<case>/` | five robotparts source files a human checked are regenerated from their raw file and a recorded model reply, and `compare_datasheets` finds no value that differs and none missing, except each case's `accepted` list (key + reason); values pinned in the ruler can never be accepted away | a new model's reply (the reply is recorded); a source unlike the five | `uv run pytest -q tests/acceptance/test_source_in_datasheet_out.py -k golden` |
| **Live scorecard** — `tools/golden.py score --live` | the real model, today, on every golden case: agreement per case, and which keys differ or go missing | nothing on its own: it is a measurement, not a test, and a model's reply varies | `uv run python tools/golden.py score --live -v` |

The golden cases need the robotparts checkout ($ROBOTPARTS_ROOT, default `/home/bam/robotparts`) for the golden files
and their raw bytes, which are never committed here (robotparts' raw files are private by default, its PEP 0005).
`tools/golden.py derive` makes a case from a golden file, `record` runs Markdownify and the real model once to record
its reply, `score` prints the scorecard (replayed, or `--live`).

**Live scorecard, 2026-12-10** (claude-opus-5-5 through the logged-in `claude` CLI, one fresh call per case; the
replayed scorecard is identical). Agreement is agree / the golden's keys; every `missing` key is in its case's
`accepted` list, and no value differs:

| case | source | option | agree | differ | missing | agreement |
|---|---|---|---|---|---|---|
| `jmc-60asm200-drawing-jpg` | JMC 60ASM200 drawing (JPEG, OCR) | 1 | 14 | 0 | 10 | 0.58 |
| `jmc-60asm400-drawing-pdf` | JMC 60ASM400 drawing (PDF of pictures, read as its page image) | 1 | 13 | 0 | 10 | 0.57 |
| `jmc-60asm400-17bch-drawing-pdf` | JMC 60ASM400-17BCH drawing (PDF, text layer) | 1 | 13 | 0 | 10 | 0.57 |
| `stepperonline-ad60-datasheet-pdf` | StepperOnline AD60 gearbox sheet (PDF) | 2 | 11 | 0 | 6 | 0.65 |
| `smc-powers-gim4305-drawing-jpg` | SMC Powers GIM4305 drawing (JPEG, OCR) | 1 | 0 | 0 | 4 | 0.00 |

What the `accepted` lists hold, by kind: drawing callouts with no printed label (`60.00`, `Ø14.00h6`, `L=1600MM`,
`81.5`), which a checker that binds values to printed labels cannot attribute; values a human inferred or composed
(kg·cm² for a printed KG.M², `0.68x10-4` read as 0.68, `4 × Ø5.5 on Ø70`, an English translation of `17位单圈磁编`);
and two layout limits (a two-column PDF whose text layer splits a label from its value; a signed range,
`-10°C~+90°C`). The smc-powers case is all callouts: it holds the line that nothing unprintable gets in (0 extra).

## The API promises

`tests/test_api.py` proves the [API](../reference/index.md#api) with no model call and no network: the CLI is swapped for a stand-in binary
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

Full suite: 236 passed (2026-12-10, v0.3.0: 21 in the frozen `tests/acceptance/test_source_in_datasheet_out.py`, five of them golden cases; 17 in `test_datasheet_api.py`; 3 in `test_format_invariance.py`). Rerun:

```bash
uv run --directory /home/bam/datasheet-extractor pytest -q
```
