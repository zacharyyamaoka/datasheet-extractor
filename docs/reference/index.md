# Reference

Generated from the code's docstrings. The selectors a `where` is written with are
[source_capture](https://github.com/zacharyyamaoka/source_capture)'s; their reference lives there.

## API

The promises below are each proved by one test in `tests/test_api.py` (the [release gate](../explanation/release-gate.md)).

The Sources app's HTTP API and state on disk: the [contract](../explanation/contract.md). Value and review formats: Markdownify CONTRACT §7.

**Source in, datasheet .py out** (the one call; [PEP 0002](../peps/0002-source-in-datasheet-out.md))

- `extract_datasheet(source, fields=None, *, part_model=None, keep_unlisted=False, match="label", option=None,
  model="claude", llm_model=None, cache=True, bundle=None, reply=None, out=None)` → `ExtractedDatasheet` with `.text`
  (the whole robotparts source file), `.name` (its stem), `.rows` (kept), `.dropped` (with reasons), `.locations`
  (each kept row's selector), `.highlight(style=None, dropped=False)` (a source-highlighter `Highlighted`; the `show`
  extra) and `.write(folder)` (`<name>.py` + a copy of the raw bytes, FileExistsError when either is there).
  `fields`: a `Field` sequence (`fields.ACTUATOR`), a fields.json path, or None: every value the sheet prints under
  its own printed names; `keep_unlisted` keeps values outside a list too (marked `unlisted`); `match` is `"label"` |
  `"loose"` | `"value_only"` ([PEP 0003](../peps/0003-optional-fields-and-match.md), `tests/test_open_and_match.py`).
  Markdownify runs inside when Option 1 needs a bundle; the bundle and the reply are cached (`cache=False` bypasses;
  [PEP 0004](../peps/0004-fields-are-python-the-call-converts-and-caches.md), `tests/test_concise_api.py`).
  Deterministic on a recorded reply. Proved by `tests/acceptance/test_source_in_datasheet_out.py`.
- `extract datasheet <file> [--fields F | module:NAME] [--keep-unlisted] [--match label|loose|value_only]
  [--part-model M] [--option 1|2] [--bundle DIR] [--no-cache] [--write DIR]` → the same text on stdout.
- `compare_datasheets(golden_text, regenerated_text)` → `Comparison` with `.agree/.differ/.missing/.extra` (key lists),
  `.agreement` and `.where_off` (informational); a static read, units equal after their spellings are normalised.

**Extract** (a field list in → `values.json` + `run.json` out)

- `extract <source> --fields F --option 1 [--bundle B] --out DIR` — Markdownify bundle (or a reused one of this very
  source) + one model call citing block/cell ids → every proposed value `kept` or `dropped` with reasons; a kept value
  carries `grounding` (its cell) and `raw_grounding` (the words printing it).
- `extract <source> --fields F --option 2 --out DIR` — one call on the raw source → values whose quotes the page prints.
- `--model claude|codex` — the logged-in CLI, headless, no tools (Codex read-only); prompt, argv, raw events kept in
  `DIR/llm/`. `--part-model P` picks one model's column/row. A failed call exits 1 with `run.json.llm_error`.
- `cli.extract(source, fields_path, option, backend, part_model, out, bundle=…)` → the run record (same as `run.json`).
- `cli.rejudge(out)` → re-checks a finished run's stored reply; no model call.

**Fields** — a field list is Python: `from datasheet_extractor.fields import ACTUATOR, Field`; labels are plain words in
any language or spelling (case/hyphen-insensitive). `fields.load(fields.json)` / `fields.to_json(fields)` convert the
interchange form; `fields.by_key`, `fields.label_found`.

**Copy as Spec**

- `extract as-spec <source id> [--home DIR] [--product ID]` → a robotparts.datasheet source file on stdout; every `where` is a
  source_capture selector (`parse()`s). Unknown id / nothing kept → exit 1 with the reason.
- `--spec` → `"key": Spec(...)` lines, the `where` in each note.
- `--write` (with `--product`, a robotparts user/parts part) → writes `sources/<name>.py` and copies its raw file there
  instead of printing; an existing .py → exit 1, "… exists", nothing changed.
- `extract as-spec-run <run dir> [--url U] [--retrieved-at T] [--makers makers.toml] [--stated]` → the same text for
  one finished `extract --out DIR` run, with no Sources-app home: each value cited to `U`, `source_kind` judged by the
  given makers.toml (`cli.as_spec_run(...)` from Python). For a pipeline that captured the source itself.

**Sources app** — `extract serve [--port 0] [--home DIR] [--products …]` → HTTP API on 127.0.0.1, prints the URL,
state only in `--home`.

**Package** — `datasheet_extractor.TOOL`, `VERSION` (stamped into `values.json`'s `extractor`).

## CLI

```text
extract datasheet SOURCE [--fields FIELDS.json | module:NAME [--keep-unlisted]] [--match label|loose|value_only]
        [--part-model P] [--option 1|2] [--bundle DIR] [--model claude|codex] [--url URL] [--out DIR] [--no-cache]
        [--write DIR]
extract SOURCE --fields FIELDS.json --option 1|2 [--model claude|codex] [--llm-model M] [--part-model P]
        [--bundle DIR] --out DIR
extract serve [--port 0] [--home DIR] [--products robotparts:<repo> | file:<dir>/products.json]
extract as-spec SOURCE_ID [--home DIR] [--product ID] [--products …] [--spec] [--write]
```

See [Extract a datasheet](../how-to/extract-a-datasheet.md), [Run the Sources app](../how-to/run-the-sources-app.md)
and [Copy as Spec](../how-to/copy-as-spec.md).

## `datasheet` — source in, datasheet .py out

::: datasheet_extractor.datasheet.extract_datasheet

::: datasheet_extractor.datasheet.ExtractedDatasheet

::: datasheet_extractor.datasheet.choose_option

## `cache` — the bundle and the reply, reused

::: datasheet_extractor.cache
    options:
      members: [folder, key, bundle]

## `show` — pictures drawn by source-highlighter

::: datasheet_extractor.show
    options:
      members: [labels, draw]

## `compare` — a regenerated source file against a golden one

::: datasheet_extractor.compare.compare_datasheets

::: datasheet_extractor.compare.Comparison

## `cli` — one source, one option, one model call

::: datasheet_extractor.cli.extract

::: datasheet_extractor.cli.rejudge

## `fields` — the field list

::: datasheet_extractor.fields
    options:
      members: [Field, ACTUATOR, load, to_json, resolve, by_key, label_found, unit_found, sheet_field]

## `option1` — cite ids, code checks them

::: datasheet_extractor.option1
    options:
      members: [Bundle, judge, check_value, build_prompt]

## `option2` — one shot on the raw source

::: datasheet_extractor.option2
    options:
      members: [Source, judge, check_value, build_prompt]

## `values` — verdicts and values.json

::: datasheet_extractor.values
    options:
      members: [Verdict, document, source_record]

## `locate` — where a value is printed

::: datasheet_extractor.locate
    options:
      members: [Where, where, selector, cell_selector, raw_grounding, attach]

## `ink` — an OCR'd page's ink

::: datasheet_extractor.ink
    options:
      members: [extent, split, load_page, has_text_layer]

## `sources.spec` — Copy as Spec

::: datasheet_extractor.sources.spec
    options:
      members: [as_stated, keyword_of, as_spec, source_kind, load_makers]
