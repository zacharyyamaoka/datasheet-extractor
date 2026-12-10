# Release gate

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

Full suite: 160 passed (141 before the gate, 18 in `test_api.py`, 1 README quick start in `test_readme.py`). Rerun:

```bash
uv run --directory /home/bam/datasheet-extractor pytest -q
```
