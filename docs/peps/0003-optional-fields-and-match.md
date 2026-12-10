---
type: decision
id: "0003"
title: "The field list is optional context, and how tightly a value must sit by its label is a knob"
package: datasheet-extractor
status: accepted
date: 2026-12-10
decided_by: Zach
supersedes:
superseded_by:
related: ["[[0002-source-in-datasheet-out]]"]
tags: [decision]
---

# 0003 · The field list is optional context, and how tightly a value must sit by its label is a knob

## Context

Until now the field list (`fields/actuator.json`: key, labels and their synonyms, units, kind) did two jobs at once:
it told the model what to look for, and it gated the checker. A value was kept only when one of *its field's* labels
sat beside it in the source. So nothing outside the list could ever come out, and a value printed without a listed
label (the KM45-10 sheet's wiring line "Red: V+ (18-28 V)") was always dropped.

Zach, 2026-12-10 (condensed in the brief): extract everything you see on the sheet; the field list is optional
context, "if we kind of know what we're looking for… look for these things"; give the option to be as little or as
specific as you want; maybe options for whether to get fields not in the list, and how tightly to match (substring
matching etc).

## Options

- **Keep the list mandatory; grow the lists.** Every new part category needs a fields.json before its first read, and
  whatever a sheet prints beyond the list is lost. This is what the Sources app's open mode
  (`sources/open_mode.py`, Option 1 only) already worked around for categories with no list.
- **Make the list optional by asking the model and trusting its key.** Simple, but the key is a claim about what the
  value is, and nothing would check it.
- **Optional list, values outside it checked against the label the sheet prints (chosen)**, plus one knob for how
  tight that check is.

For the knob, a boolean "strict / lenient" lost to three named levels: "loose" (a label near it) and "value_only"
(just printed) answer different questions, and a reader of the file must be able to tell which one let a value in.

## Decision

`extract_datasheet(source, fields=None, *, ..., keep_unlisted=False, match="label")`
(`src/datasheet_extractor/datasheet.py`); the CLI is `extract datasheet <file> [--fields F] [--keep-unlisted]
[--match label|loose|value_only]`.

- **`fields=None`** (the default): the model reports every value with the label it is printed under; the checker
  makes a field from that label (`fields.sheet_field`: key = the label's snake_case slug, plus `_min` / `_max` for the
  two ends of a printed range, never the model's own name for it; unit canonical when UNIT_FORMS knows it) and checks
  the value against it exactly as it checks a listed field: printed verbatim in the cited block or quote, the label
  beside it by the binding rule, the unit printed, and an `at=` location.
- **`keep_unlisted=True`** with a field list: listed keys are checked against their fields as today; any other key is
  checked as above and marked `"unlisted": true` in values.json.
- **`match`** (`fields.MATCHES`), in option1.py and option2.py: `"label"` is today's rule, untouched; `"loose"` wants a
  label (any synonym, any case, inside a word too: `fields.loose_label_found`) anywhere in the value's block or the
  block next to it (a table cell: its row or column headers), the unit printed near it, and the part-model column rule
  still applies; `"value_only"` wants only the value printed where the model says. Every level drops a value the
  source does not print, and every drop keeps its reason. A value kept below `"label"` carries `"match"` in values.json
  and a note on its `Spec` in the source file.

The defaults write exactly what they wrote before: the prompt, the schema, values.json and run.json gain keys only when
a non-default is used (`extractor.read`, `run.read`, `unlisted`, `match`).

## Consequences

- A new category needs no field list to start; a list is how you ask for names you already use, checked against your
  synonyms.
- Sheet-named keys are the sheet's words (`rated_voltage`, `weight`), not a vocabulary: mapping them onto robotparts'
  keys stays a later step, as `spec.*` keys from the Sources app's open mode do.
- `value_only` keeps values whose meaning nothing checked; the note on each such `Spec` says so, and it is never the
  default.
- Known limits: a sheet value must still be a positive number or a name (no signed temperatures yet), and the
  Sources app's open mode keeps its own, older checker; folding it onto `sheet_field` is a later change.
- Evidence: `tests/test_open_and_match.py` (written first, 14 of 15 failing before the change) covers `None`,
  `keep_unlisted` and each level on synthetic web pages and on the KM45-10 fixture, where "Red: V+ (18-28 V)" is
  dropped under "label" and "loose" and kept under "value_only". The goldens and acceptance tests are unchanged and
  green. Gallery: `examples/plot_07_no_field_list.py` (`plot_05_no_field_list.py` since v0.4).
