# Extract a datasheet

One source, one option, one model call, through the logged-in CLI (no API keys):

```bash
uv run extract <source> --fields fields/actuator.json --option 1|2 [--model claude|codex] [--part-model P] --out DIR
```

- `<source>`: a local file — a PDF, a PNG/JPEG of a digital page, or a saved HTML page. Fetch a URL first
  (`markdownify capture`, or robotparts' ingest cache) so the bytes a value cites are kept.
- `--fields`: what to read ([write a field list](write-a-field-list.md)).
- `--option 1` (use it): the source through Markdownify; the model cites block and cell ids; code checks them and
  reads the row and column headers from the span index (`src/datasheet_extractor/option1.py`). Needs a Markdownify
  checkout at `/home/bam/markdownify`. `--bundle DIR` reuses a bundle already made from this very source.
- `--option 2`: one model call on the raw source only (page images for a PDF or an image, the page text for HTML),
  checked like robotparts' `check.py` (`option2.py`). The comparison baseline:
  [Option 1 vs Option 2](../explanation/option1-vs-option2.md).
- `--part-model`: always pass the part number when the page may compare several models — a value from a table with
  one column (or row) per model is kept only from the column that names it.
- `--model claude|codex` picks the CLI; `--llm-model` overrides its model.

## What you get

- `DIR/values.json` (the [contract](../explanation/contract.md), Markdownify CONTRACT §7): every proposed value, `verdict: kept`, or `verdict: dropped`
  with the checker's reasons — never silently left out. A kept value carries `value` in the source's own unit (never
  converted), `raw` (the printed text), `grounding` (the cited cell or block) and, for Option 1, `raw_grounding`
  (the words: see [where a value is printed](../explanation/where-a-value-is-printed.md)).
- `cite.row` / `cite.column`: the headers code read from the table structure, not the model's words.
- `DIR/run.json`: seconds, LLM calls, where the raw event stream is; `DIR/llm/` keeps the prompt, schema, argv,
  `events.jsonl` and the parsed output.

Show only `verdict: "kept"` values as a part's specs; show dropped ones collapsed, for review.
