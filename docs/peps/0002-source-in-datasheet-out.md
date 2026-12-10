---
type: decision
id: "0002"
title: "Source in, datasheet .py out: one call, held by three gates"
package: datasheet-extractor
status: accepted
date: 2026-12-10
decided_by: Zach
supersedes:
superseded_by:
related: ["[[0001-adopt-the-package-standard]]"]
tags: [decision]
---

# 0002 · Source in, datasheet .py out: one call, held by three gates

## Context

Zach, Daily Note 2026-12-10 ("Datasheet extractor"): "make sure we can like point it at a source and it can correctly
create the py file ... please clearly define the gates (I thought like doing it for sytehtically generated things
could work, or doing it for like known verified things that A human verifies are correct, and then making sure you can
always keep thoose) ... So like the jmc things etc if you assume they are correct right now, than in the future right
you need to be able to regenreate the same thing".

Before this, the step was two commands a caller had to chain and know the shape of: `extract <file> --option 1|2
--out DIR` (values.json), then `extract as-spec-run DIR --stated` (the robotparts source file). Nothing held the file
itself to a truth: the tests checked the checker's verdicts, not the file a human would keep.

## Options

- **Keep the two commands, document the chain.** Every caller (robot_part_maker, an agent, Zach) re-learns the
  option choice, the run folder and the flags; no single thing to gate.
- **One call that also writes into robotparts.** Convenient, but it would overwrite a source file a human edited, and
  the extractor would need to know robotparts' layout.
- **One call that returns the file (chosen), plus `.write(folder)` that never overwrites.** The caller decides where
  it goes; the extractor stays robotparts-agnostic (it never imports robotparts).

For the gate, the alternatives were: synthetic pages only (a truth the test controls, but never a real drawing's
mess), human-verified files only (real, but few and slow to grow), or both.

## Decision

`datasheet_extractor.extract_datasheet(source: source_capture.Source, fields, *, part_model, option, bundle, model,
out, reply) -> ExtractedDatasheet` (`src/datasheet_extractor/datasheet.py`), with `.text`, `.name`, `.rows`,
`.dropped` and `.write(folder)`; the CLI is `extract datasheet <file>`. It chains the existing functions
(`cli.extract`, then `cli.run_text`, which `as-spec-run` now also calls), so both older commands are unchanged.
`option=None` picks: a bundle given → 1; a web page → 2; a PDF or an image with Markdownify on the machine → 1; a PDF
without it → 2; an image without it → an error, since Option 2 drops every image value. The text is deterministic:
no clock and no local path in it (`url` and `read_on` only when the Source's origin is a web URL).

Three gates hold it (docs/explanation/release-gate.md has the table):

1. **API** — the shape of the file, byte-for-byte determinism, the CLI printing the same text, `.write` never
   overwriting (tests/acceptance/test_source_in_datasheet_out.py, frozen before the change).
2. **Synthetic hidden truth** — a page printed from numbers the test draws: an oracle model gets every value back
   exactly, a lying model gets none of its lies in; the same truth as HTML and as a born-digital PDF gives the same
   file (tests/test_format_invariance.py).
3. **Golden, human-verified** — robotparts source files Zach checked are the truth (`tests/golden/<case>/case.toml`),
   regenerated from their raw file and a recorded model reply, compared key by key with `compare_datasheets`
   (`src/datasheet_extractor/compare.py`, a static AST read; units equal after the checker's own unit forms). A
   difference passes only when it is frozen in the case's `accepted` list with a reason; a few values per golden are
   pinned in the ruler and can never be accepted away. `tools/golden.py score --live` re-asks the real model on every
   case: a scorecard, not a test.

## Consequences

- A caller has one call and one command; the source file is what a test now holds to a truth.
- Golden cases commit the Markdownify bundle and the model reply, never the raw bytes (robotparts PEP 0005: raw files
  are private by default; this repo is public). The tests read the raw from the robotparts checkout, so a machine
  without it skips the golden cases; this one must not.
- Building the goldens moved the checker, generally: a value beside its label on the same line of an OCR'd page now
  binds to it (`Bundle.label_left_of`), the Option 1 prompt lists an OCR'd page's lines, and a one-page PDF that prints
  its words as pictures is read as its page image (`option1.outlined_pdf`). Drawing callouts with no printed label
  (`60.00`, `Ø14.00h6`) remain out of reach of a checker that binds values to labels: they are `accepted` as missing,
  each with its reason, and the scorecard keeps them visible.
