# The repo's folders

```mermaid
flowchart TB
  root(["datasheet-extractor"]) --> src["src/datasheet_extractor/<br/>the package and the Sources app"]
  root --> tests["tests/<br/>+ fixtures/bundles: recorded replies"]
  root --> examples["examples/<br/>the gallery"]
  root --> docs["docs/"]
  root --> eval["eval/<br/>Option 1 vs Option 2"]
  root --> fields["fields/<br/>fields.json, generated"]
  root --> scripts["scripts/<br/>bridge_demo.py"]
  root --> skills["skills/<br/>agent skill"]
  root --> tools["tools/<br/>package_graph, docs hooks, docs_media"]
```

One language, so it follows the package standard's flat shape: `src/`, `tests/`, `examples/` and `pyproject.toml`
at the root, `docs/` for these pages. Four folders are this package's own and stay where they are:

| Folder | What it holds |
|---|---|
| [`eval/`](https://github.com/zacharyyamaoka/datasheet-extractor/tree/main/eval) | the Option 1 vs Option 2 evaluation: `run.py` (runs), `score.py` (scores), `synthetic/` (truth rows), `results/` (scores), `RESULTS.md` (the write-up). Runs themselves live outside git ([Run the evaluation](../how-to/run-the-evaluation.md)) |
| [`fields/`](https://github.com/zacharyyamaoka/datasheet-extractor/tree/main/fields) | fields.json files generated from the Python field lists in `src/datasheet_extractor/fields/` (`actuator.json` from `ACTUATOR`), for the Sources app and tools that are not Python ([Write a field list](../how-to/write-a-field-list.md)) |
| [`scripts/`](https://github.com/zacharyyamaoka/datasheet-extractor/tree/main/scripts) | `bridge_demo.py` ([Run the bridge demo](../how-to/run-the-bridge-demo.md)) |
| [`skills/`](https://github.com/zacharyyamaoka/datasheet-extractor/tree/main/skills) | the agent skill ([Use the agent skill](../how-to/use-the-agent-skill.md)) |
| [`tests/fixtures/bundles/`](https://github.com/zacharyyamaoka/datasheet-extractor/tree/main/tests/fixtures/bundles) | Markdownify bundles of synthetic datasheets (PDF, PNG, HTML) with the model reply recorded for each: the tests, the gallery and the README quick start replay them, so none needs a model or the network |
| `src/datasheet_extractor/sources/` | the Sources app: server, jobs, store, Copy as Spec, and its framework-free web page (`web/`, vendored modules pinned in `VENDOR.json`) |
| `reports/` | HTML reports about work done, and their builders; never docs/ |
| `tools/` | the package standard's `package_graph.py`, the docs' hooks (decisions, domain model) and `docs_media.py`, which redraws the figures in `docs/assets/` from the fixtures |

`tests/sources_journey*.py` drive the Sources app in a headless browser; they are scripts, not part of the pytest run.
