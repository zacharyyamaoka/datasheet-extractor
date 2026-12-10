# System

A datasheet and a field list go in; one model call proposes values; code, not the model, checks each one against the
source and keeps it only where it is printed, then narrows it to the exact words. Everything downstream (the Sources
app, Copy as Spec, the evaluation) reads the same `values.json`. Drawn by hand from the code; keep it true.

<!-- --8<-- [start:diagram] -->
```mermaid
flowchart TB
  src(["Datasheet: PDF · PNG · saved HTML · URL"]) -->|"markdownify<br/>(capture a URL, convert)"| bundle["Markdownify bundle<br/>markdown + every block, cell, word box"]
  fl(["Field list (optional)<br/>fields.ACTUATOR"])
  bundle -->|"Option 1: an id per block and cell"| llm{{"One model call<br/>claude or codex CLI, no tools"}}
  src -.->|"Option 2: page images or text"| llm
  fl --> llm
  llm -->|"proposed rows: key · value · unit · raw · id"| check["Checker: code, not the model<br/>id real · raw in the cell · label in the header"]
  fl --> check
  check -->|"kept (Option 1)"| locate["locate.where<br/>the words that print it,<br/>a source_capture selector"]
  check -->|"dropped, with reasons<br/>(Option 2 kept: its box or quote)"| values
  locate --> values[("values.json<br/>every row kept or dropped")]
  values --> app["Sources app<br/>extract serve: queue, review<br/>beside the source, publish"]
  values --> spec["Copy as Spec<br/>extract as-spec:<br/>Spec(value, unit, raw=label, at=PageBox(…))"]
  values --> eval["eval/score.py<br/>Option 1 vs Option 2"]
  app --> spec
  spec -.->|"pasted, or written by as-spec"| rp[("robotparts<br/>user/parts/&lt;id&gt;/sources/")]
  one["extract_datasheet(Source, fields)<br/>extract datasheet: the one call<br/>(extract, then the source file)"] -.->|"runs"| llm
  values -.->|"kept rows"| one
  one -.->|".write(sources/)"| rp
  rp -.->|"golden, human-verified"| cmp["compare_datasheets<br/>golden vs regenerated:<br/>agree · differ · missing"]
```
<!-- --8<-- [end:diagram] -->

Solid arrows are what `extract … --option 1` and the Sources app's queue run (the queue always runs Option 1, or open
mode for a category with no field list); the dotted Option 2 path is the evaluation's baseline
([Option 1 vs Option 2](option1-vs-option2.md)). The tests, the gallery and the README quick start enter at the
checker: they replay a model reply recorded in `tests/fixtures/bundles/`, so nothing in the docs build calls a model.

## The parts

| Part | Job | Code |
|---|---|---|
| Field list | what to read (optional): keys, labels as plain words in any language, units, kind | `src/datasheet_extractor/fields/` (Python; `ACTUATOR`), `fields/*.json` generated from it |
| Markdownify | a source → a bundle: markdown with an id per block and table cell, and every word's box (PDF, image) or byte range (HTML); `markdownify capture` keeps a URL's bytes | run as a CLI from `option1.run_markdownify`, `sources/jobs.py` |
| The model call | one call per source (per part model in a comparison table), headless, no tools, raw event stream kept | `src/datasheet_extractor/llm.py` |
| Option 1 checker | the cited id is in the index, `raw` is in its text, the value is printed in `raw`, the row or column header carries the field's label (and names the part model) | `src/datasheet_extractor/option1.py`, `values.py` |
| Option 2 checker | robotparts' rule: the quote is on the page, the label is tied to the number | `src/datasheet_extractor/option2.py`, `bind.py`, `text.py` |
| Open mode | a category with no field list: every specification the source states, keyed by its printed label | `src/datasheet_extractor/sources/open_mode.py` |
| Locate | from the cited cell to the words that print the value; on an OCR'd page, read off the ink | `src/datasheet_extractor/locate.py`, `ink.py` |
| values.json | the contract every consumer reads (Markdownify CONTRACT §7) | `values.document`, `cli.extract` |
| Sources app | add files and URLs, the queue, review beside the highlighted source, publish one datasheet per product | `src/datasheet_extractor/sources/` (`server.py`, `jobs.py`, `effective.py`, `web/`) |
| Copy as Spec | the kept rows as a robotparts.datasheet source file, every value with its `where` | `src/datasheet_extractor/sources/spec.py` |
| Source in, datasheet .py out | the one call: `extract` then the source file, `.write` never over one | `src/datasheet_extractor/datasheet.py` (`extract_datasheet`), `cli.run_text` |
| Golden gate | a regenerated source file held to a human-verified one, key by key | `src/datasheet_extractor/compare.py`, `tools/golden.py`, `tests/golden/` |
| Evaluation | Option 1 vs Option 2 over the synthetic set and robotparts' parts | `eval/run.py`, `eval/score.py` |
