# datasheet-extractor

<!-- WHY this README is light (Zach, 2026-12-10, package standard): it is the repo's map of content — what it is, how
to start, where everything else lives. Its links go to the published docs pages, so they work on GitHub and on the
docs home alike. The depth lives in docs/; the docs home includes the marked sections below verbatim
(pymdownx.snippets), so they are written once. Headings are the package standard: keep them. -->

<!-- --8<-- [start:overview] -->
**A field list in, checked values out — each pointing at the words in the source that print it.**

Markdownify's CONTRACT §7 seam (`fields.json` → `values.json`) for datasheets: a PDF, a page image or a saved web
page. A model proposes values; code, not the model, checks each one against the source and keeps it only if it is
printed there under the field's label, then narrows its location to the exact words (a source_capture selector). It
knows nothing about robot parts: the consumer supplies the fields (`fields/actuator.json` is robotparts' vocabulary).

- **`extract_datasheet(Source.from_file(path), fields)`** (`extract datasheet <file>`) — the one call: a source in,
  its robotparts source file out, held by three gates (API, synthetic hidden truth, human-verified goldens).
- **`extract`** — the step under it: one source, one model call, Option 1 (Markdownify bundle, the model cites block
  and cell ids) or Option 2 (one shot on the raw source), with the logged-in `claude` or `codex` CLI. No API keys.
- **The Sources app** (`extract serve`) — add files and URLs, watch the queue, review each value beside its
  highlighted source, publish one datasheet per product.
- **Copy as Spec** (`extract as-spec`) — the kept rows as a paste-ready robotparts.datasheet source file, every value a
  robotparts `Spec` with where it is printed: `datasheet = Datasheet(source, key=Spec(..., at=PageBox(...)), ...)`,
  free-form keys. It never picks a model type; binding the
  assembled datasheet into one (`BldcMotor`, ...) is robot_models' `from_part`.

📖 **[Docs](https://zacharyyamaoka.github.io/datasheet-extractor/)** · [Gallery](https://zacharyyamaoka.github.io/datasheet-extractor/gallery/) · [Contract](https://zacharyyamaoka.github.io/datasheet-extractor/explanation/contract/) · [Decisions](https://zacharyyamaoka.github.io/datasheet-extractor/peps/)
<!-- --8<-- [end:overview] -->

## Install

<!-- --8<-- [start:install] -->
```bash
pip install "datasheet-extractor @ git+https://github.com/zacharyyamaoka/datasheet-extractor"
```

From a checkout: `uv sync`. Running an extraction also needs poppler (`pdftotext`, `pdftoppm`), a logged-in
`claude` or `codex` CLI, and, for Option 1, a [Markdownify](https://github.com/zacharyyamaoka/markdownify) checkout
at `/home/bam/markdownify`. Checking a recorded reply (below) needs none of them.
<!-- --8<-- [end:install] -->

## Quick start

<!-- --8<-- [start:quickstart] -->
**The way in: a source and a field list in, its robotparts source file out.** `extract_datasheet` asks the model once,
checks every value against the source, and returns the file (`source = Source(...)` pinning the raw bytes by sha256,
then `datasheet = Datasheet(source, key=Spec(value, unit, raw="label as printed", at=PageBox(...)))`). Here the model's reply is a
recorded one (`reply=`, a committed fixture), so it runs with no model and no network; drop `reply=` to ask the
logged-in `claude` CLI:

```python
from pathlib import Path

from source_capture import Source

from datasheet_extractor import extract_datasheet

case = Path("tests/fixtures/bundles/12-full-datasheet-pdf")    # a PDF, its Markdownify bundle, a recorded reply
result = extract_datasheet(Source.from_file(case / "source.pdf"), "fields/actuator.json", part_model="KM45-10",
                           bundle=case, reply=case / "reply.json")
print(result.text)                                             # the source file: every value with its `at=` location
print(len(result.rows), "kept,", len(result.dropped), "dropped")
# result.write(part_folder / "sources")                        # <name>.py beside a copy of the raw file
```

On a new source, from the shell (Option 1 or 2 is picked from the file's type; `--write DIR` saves it):
`uv run extract datasheet datasheet.pdf --fields fields/actuator.json --part-model KM45-10`.
<!-- --8<-- [end:quickstart] -->

## Scope

<!-- --8<-- [start:scope] -->
**In scope:**

- Reading the values a datasheet states for a given field list, each checked against the source by code and kept
  or dropped with its reasons — never silently left out.
- Locating each kept value: the cited cell or block, then the words that print it (`raw_grounding`), written as a
  [source_capture](https://github.com/zacharyyamaoka/source_capture) selector.
- The Sources app: queue, review beside the source, publish per product; Copy as Spec for robotparts.
- The evaluation of Option 1 against Option 2 (`eval/`).

**Out of scope, and where to look instead:**

- **Converting a source to markdown, capturing a URL.** [Markdownify](https://github.com/zacharyyamaoka/markdownify)
  (`markdownify`, `markdownify capture`); this package calls it.
- **Drawing a value on its source.** [source-highlighter](https://github.com/zacharyyamaoka/source-highlighter),
  vendored into the Sources app.
- **The `Source` type and the selectors.** [source_capture](https://github.com/zacharyyamaoka/source_capture).
- **What a part is, and its file.** [robotparts](https://robotparts.dev) owns the part files; the app hands over
  text to paste, never writes one.
<!-- --8<-- [end:scope] -->

## Docs

<!-- --8<-- [start:docs-map] -->
| | |
|---|---|
| [Tutorial](https://zacharyyamaoka.github.io/datasheet-extractor/tutorial/) | learn it by doing, simple → complex (the gallery, in order) |
| [How-to](https://zacharyyamaoka.github.io/datasheet-extractor/how-to/) | recipes for one goal each: extract a datasheet, run the Sources app, copy as spec, write a field list, run the bridge demo, run the evaluation, use the agent skill |
| [Reference](https://zacharyyamaoka.github.io/datasheet-extractor/reference/) | the API, generated from the code, and the CLI |
| [Explanation](https://zacharyyamaoka.github.io/datasheet-extractor/explanation/) | why: the [system](https://zacharyyamaoka.github.io/datasheet-extractor/explanation/system/) (a diagram of the parts), the [domain model](https://zacharyyamaoka.github.io/datasheet-extractor/explanation/domain-model/), the [contract](https://zacharyyamaoka.github.io/datasheet-extractor/explanation/contract/), Option 1 vs Option 2, where a value is printed, the release gate, the repo's folders, the [decisions](https://zacharyyamaoka.github.io/datasheet-extractor/peps/) |
<!-- --8<-- [end:docs-map] -->

## Decisions

One record per real decision, in [`docs/peps/`](docs/peps/) (newest first; all of them on the
[docs site](https://zacharyyamaoka.github.io/datasheet-extractor/peps/)).

<!-- package-graph:decisions — generated from docs/peps frontmatter by tools/package_graph.py -->
- [0002 · Source in, datasheet .py out: one call, held by three gates](docs/peps/0002-source-in-datasheet-out.md) — accepted, 2026-12-10
- [0001 · datasheet-extractor follows the package standard (package_template)](docs/peps/0001-adopt-the-package-standard.md) — accepted, 2026-12-10
<!-- /package-graph:decisions -->

## Built on

<!-- --8<-- [start:built-on] -->
<!-- package-graph:built-on — generated from package.toml by tools/package_graph.py; edit package.toml -->
| Part | Kind | Used for |
|---|---|---|
| [source_capture](https://github.com/zacharyyamaoka/source_capture) | ours | the compact selectors every `where` is written with (v0.3, core only; formerly source_msgs) |
| [markdownify](https://github.com/zacharyyamaoka/markdownify) | ours | Option 1's bundle (markdown + block/cell index + word boxes) and `markdownify capture` for URLs; run as a CLI |
| [source-highlighter](https://github.com/zacharyyamaoka/source-highlighter) | ours | the Sources app's source pane: a value spotlit on its source (ES module, vendored) |
| [pdfplumber](https://github.com/jsvine/pdfplumber) | stock | a PDF's words and their boxes (MIT) |
| [pypdfium2 (PDFium)](https://github.com/pypdfium2-team/pypdfium2) | stock | rendering a PDF page to read an OCR'd page's ink (Apache-2.0 / BSD-3-Clause) |
| [Pillow](https://python-pillow.org/) | stock | page images: the ink a value's box is read off (MIT-CMU) |
| [poppler-utils (pdftotext, pdftoppm)](https://poppler.freedesktop.org/) | stock | Option 2's page text and page images, robotparts' reader (GPL, run as a CLI) |
| [Claude Code / Codex CLI](https://docs.claude.com/en/docs/claude-code/overview) | stock | the one model call per source, through the logged-in CLI (no API keys) |
| [PDF.js (pdfjs-dist 6.4.299, vendored)](https://mozilla.github.io/pdf.js/) | stock | PDF rendering in the Sources app (Apache-2.0) |
| [pytest (dev only)](https://docs.pytest.org/) | stock | the tests (MIT) |
| [MkDocs Material + mkdocs-gallery + mkdocstrings (docs only)](https://squidfunk.github.io/mkdocs-material/) | stock | this docs site and its gallery |
<!-- /package-graph:built-on -->
<!-- --8<-- [end:built-on] -->

## Used by

<!-- --8<-- [start:used-by] -->
<!-- package-graph:used-by — generated from the other packages' built_on by tools/package_graph.py; never hand-edit -->
_No package under the scanned roots lists this one in its `built_on` yet._
<!-- /package-graph:used-by -->

Not yet on the package standard (no `package.toml`), so listed by hand until they are:

| Project | Uses it for |
|---|---|
| [robotparts.dev](https://robotparts.dev) | filling a part's specs from its maker's datasheet (Copy as Spec into `user/parts/<id>/sources/`); its products feed the Sources app |
<!-- --8<-- [end:used-by] -->

## License

MIT
