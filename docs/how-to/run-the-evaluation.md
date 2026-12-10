# Run the evaluation

Both options over both evaluation sets; every run keeps its values.json, run.json and raw event stream.

```bash
uv run python eval/run.py [--set synthetic,r0] [--option 1,2] [--model claude,codex] [--jobs 6] [--only SUBSTR]
uv run python eval/score.py
```

- **synthetic:** the 12 Markdownify harness cases, each rendered as PDF, PNG and HTML, once per model the truth names.
- **r0:** robotparts' 20 ingested parts, each read from its cached bytes, with the part's atlas model as `--part-model`.

Runs go to `~/.cache/datasheet-extractor/eval/` (or `$DATASHEET_EXTRACTOR_CACHE/eval`), outside git: they hold copies
of makers' datasheets, which are mostly not redistributable. A run whose values.json exists is skipped, so a rerun only
fills gaps; `--rejudge` re-checks stored replies with no new model calls. The full run is 340 LLM calls.

![Coverage and location per option, model and format on the synthetic set](../assets/option1-vs-option2.png)

Scores land in `eval/results/*.json` (the chart above is drawn from `eval/results/synthetic.json` by
`tools/docs_media.py`); the write-up is [eval/RESULTS.md](https://github.com/zacharyyamaoka/datasheet-extractor/blob/main/eval/RESULTS.md), summarised in
[Option 1 vs Option 2](../explanation/option1-vs-option2.md).
