---
type: decision
id: "0004"
title: "Field lists are typed Python; the call converts and caches; the result draws itself"
package: datasheet-extractor
status: accepted
date: 2026-12-10
decided_by: Zach
supersedes:
superseded_by:
related: ["[[0002-source-in-datasheet-out]]", "[[0003-optional-fields-and-match]]"]
tags: [decision]
---

# 0004 · Field lists are typed Python; the call converts and caches; the result draws itself

## Context

Zach, 2026-12-10, reading the v0.3 code and gallery:

- "I don't like how in the code you need to do this… `ACTUATOR = ROOT / "fields/actuator.json"` … more pythonic to
  import the data directly instead of having to read a file path", "an actual Python file that you can just import …
  more Pythonic and typed instead of importing a random JSON file."
- "the idea of fields is good but you just need to be wary as often you have Chinese and a bunch of different things."
- "You should have helper functions for all of this standard plotting. we don't need to see all of this matplotlib
  code", and example 03 "should be using source highlighter to show the results, instead you did your own custom viz".
- "this should really look cleaner its just Source in Result Out. all the markdown conversion stuff happens
  internally. and you can add functional caching if you want."

Optional field lists and the `match=` knob are [PEP 0003](0003-optional-fields-and-match.md)'s; this record is the
rest of that day's ask.

## Options

- **Field lists: keep JSON as the source of truth** (one format for every consumer) **or make Python the truth
  (chosen)** and generate the JSON for consumers that are not Python. Python gives imports, types and a docstring per
  list; the JSON stays the Markdownify CONTRACT §7 interchange.
- **Conversion: the caller makes the Markdownify bundle, or the call makes it (chosen)** and caches it with the reply.
  A cache keyed on what the result is a function of (the bytes, the exact prompt, the model, the version), never a
  store that could go stale under its inputs.
- **Pictures: hand-drawn matplotlib per example, or source-highlighter (chosen)**, the package that already draws a
  selector on its source, through one method on the result.

## Decision

1. **A field list is a Python module.** `datasheet_extractor.fields` holds `Field` (a frozen dataclass: `key`,
   `labels`, `units`, `kind`, `per_model`, `integer`, `guidance`, `definition`, `marks`, `allowed`, `sheet`) and the
   unit tables (`fields/units.py`); `fields/actuator.py` holds `ACTUATOR`, re-exported as
   `from datasheet_extractor.fields import ACTUATOR`. Labels are plain words in any language or spelling ("峰值扭矩",
   "Max. torque"), compiled by the same rules as before (word-start; a label of three letters or fewer also ends a
   word) into `Field.patterns`. `fields/actuator.json` is generated (`python -m datasheet_extractor.fields actuator`)
   and a test holds it equal; `fields.load(path)` still reads any fields.json. Everywhere a list is taken, a `Field`
   sequence or a path is accepted.
2. **Source in, result out.** `extract_datasheet` makes the Markdownify bundle when Option 1 needs one; the bundle
   and the model reply are cached on disk (`$XDG_CACHE_HOME/datasheet-extractor`, keyed by the source's sha256, the
   exact prompt, schema and model, and the package version; `cache=False` bypasses it). `bundle=` and `reply=` stay as
   overrides. The call reads top to bottom (reading.py): bundle → reply → checker → values → the file's text, with no
   run folder chained between commands; `extract` (the CLI) runs the same pipeline.
3. **The result draws itself.** `result.highlight()` is a source-highlighter `Highlighted` of every kept value
   (`dropped=True` adds where each dropped one was cited), in the `show` extra. The gallery draws every picture with
   it (mkdocs-gallery scraper `datasheet_extractor.show`, cropped to the marks); no example plots by hand.

## Consequences

- The frozen ruler (tests/acceptance/test_source_in_datasheet_out.py, tests/test_api.py) passes unchanged, and the
  golden replay reproduces v0.3's scorecard exactly.
- `Field.labels` is now the plain words (v0.3's `words`); the compiled patterns are `Field.patterns`.
  `scripts/make_fields.py` (robotparts' vocab.py → JSON) is gone: the Python is the truth, and git keeps the importer.
- The docs build needs Chromium (Playwright) for the one HTML example; CI installs it. `tools/docs_media.py` (the
  explanation pages' composite figures) still draws with matplotlib.
