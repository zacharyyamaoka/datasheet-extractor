# datasheet-extractor

<!-- WHY this README is light (Zach, 2026-12-10, package standard): it is the repo's map of content — what it is, how
to start, where everything else lives. Its links go to the published docs pages, so they work on GitHub and on the
docs home alike. The depth lives in docs/; the docs home includes the marked sections below verbatim
(pymdownx.snippets), so they are written once. Headings are the package standard: keep them. -->

<!-- --8<-- [start:overview] -->
**A source in, checked values out — each pointing at the words in the source that print it.**

Give it a datasheet (a PDF, a page image or a saved web page) and get back its specs as typed values (a number and its
unit), each linked to the exact spot on the page where it is printed.

**Why trust it**

- An AI model reads the sheet and proposes values. It doesn't get the last word.
- Plain code then checks that every value is actually printed in the source, next to its label. Any that isn't gets
  dropped, with the reason.
- Example: a sheet prints "Red: V+ (18-28 V)" in its wiring list. The model offers it as `voltage_min` /
  `voltage_max`; the check drops both, because no "voltage" label sits beside it. Nothing unverified gets through.

**What you tell it:** optionally, a field list. None: everything the sheet prints, each under its own printed name. A
list (a Python list you import, e.g. `ACTUATOR` for robot actuators, labels in any language): those fields first,
each checked against its labels and synonyms; `keep_unlisted=True` keeps the rest too.

**How strict:** `match="label"` (default: the label right beside the value) · `"loose"` (a label anywhere near it,
any case) · `"value_only"` (the value just has to be printed).

**Ways to use it**

- **In Python or the terminal** — `extract_datasheet(Source.from_file(path))`, or `extract datasheet <file>`:
  one datasheet in, its checked values out as a ready-to-save Python file.
- **The Sources app** — `extract serve`: add files and URLs, then review each value beside its highlighted spot on the
  page before you publish.
- **Copy as Spec** — `extract as-spec`: the checked values as paste-ready Python, each one a `Spec(value, unit)` that
  remembers where it is printed.
- **A whole robotparts part** — `extract part-sources <part folder> --write` (or `--all user/parts`): every document
  source of the part captured, extracted with its family's field list (`fields.for_family`: motor, gearbox, FOC drive,
  servo, power, camera, adapter, compute, connector) and written back; hand values it cannot read stay in
  `<name>_manual.py` with the reason ([decision 0005](https://github.com/zacharyyamaoka/datasheet-extractor/blob/main/docs/peps/0005-a-part-s-sources-are-regenerated-by-extract.md)).

It runs on your logged-in `claude` or `codex` CLI, no API key. How the pieces fit:
[How it works](https://zacharyyamaoka.github.io/datasheet-extractor/explanation/system/).

📖 **[Docs](https://zacharyyamaoka.github.io/datasheet-extractor/)** · [Gallery](https://zacharyyamaoka.github.io/datasheet-extractor/gallery/) · [Contract](https://zacharyyamaoka.github.io/datasheet-extractor/explanation/contract/) · [Decisions](https://zacharyyamaoka.github.io/datasheet-extractor/peps/)
<!-- --8<-- [end:overview] -->

## Install

<!-- --8<-- [start:install] -->
```bash
pip install "datasheet-extractor @ git+https://github.com/zacharyyamaoka/datasheet-extractor"
```

To read a new sheet it also needs a logged-in `claude` (or `codex`) CLI and poppler (`pdftotext`, `pdftoppm`). With a
[Markdownify](https://github.com/zacharyyamaoka/markdownify) checkout on the machine, PDFs and page images go through
it first, which reads tables better; without one, PDFs and web pages are read directly. Replaying a recorded reply
(the quick start below) needs none of them. `result.highlight()` draws with the `show` extra
(`datasheet-extractor[show]`: source-highlighter).
<!-- --8<-- [end:install] -->

## Quick start

<!-- --8<-- [start:quickstart] -->
**One call: a source in, its datasheet file out.** It converts the source when it needs to, asks the model once (the
same call again is answered from a cache), checks every value against the source, and returns a ready-to-save
Python file:

```py
from source_capture import Source

from datasheet_extractor import extract_datasheet

result = extract_datasheet(Source.from_file("datasheet.pdf"))    # every value the sheet prints
print(result.text)
```

Ask for your own names with a field list (`from datasheet_extractor.fields import ACTUATOR`), and pick how strict the
check is: `extract_datasheet(Source.from_file("datasheet.pdf"), ACTUATOR, keep_unlisted=True, match="loose")`.

**Try it with no model.** This replays a recorded reply for a sample sheet (`reply=`), so it runs offline:

```python
from pathlib import Path

from source_capture import Source

from datasheet_extractor import extract_datasheet
from datasheet_extractor.fields import ACTUATOR

case = Path("tests/fixtures/bundles/12-full-datasheet-pdf")    # a PDF, its Markdownify bundle, a recorded reply
result = extract_datasheet(Source.from_file(case / "source.pdf"), ACTUATOR, part_model="KM45-10",
                           bundle=case, reply=case / "reply.json")
print(result.text)                                             # the source file: every value with its `at=` location
print(len(result.rows), "kept,", len(result.dropped), "dropped")
# result.highlight().show()                                    # every kept value boxed on the page ([show] extra)
# result.write(part_folder / "sources")                        # <name>.py beside a copy of the raw file
```

It prints the file: the source pinned by its sha256, then one `Spec` per checked value, with the label as printed
and where on the page it is:

```python
src = Source(
    "KM45-10 — PDF",
    kind="manufacturer",
    role="datasheet",
    file="source_datasheet.pdf",
    sha256="a7a86c0290a740509879e2623dc8099df0152112a8ee03b36068b83c5d365802",
)

datasheet = Datasheet(
    nominal_voltage=Spec(24, "V", src=src, raw="Rated voltage", at=PageBox(1, .2218, .1941, .0355, .0124)),
    peak_torque=Spec(4.8, "N·m", src=src, raw="Peak torque", at=PageBox(1, .2218, .2424, .0621, .0124)),
    mass=Spec(185, "g", src=src, raw="Weight", at=PageBox(1, .2218, .3163, .0445, .0124)),
    ...
)
7 kept, 2 dropped
```

From the shell: `extract datasheet datasheet.pdf` (add `--fields`, `--keep-unlisted`, `--match`, `--write DIR`).
<!-- --8<-- [end:quickstart] -->

## Scope

<!-- --8<-- [start:scope] -->
**In scope:**

- Reading the values a datasheet states, for a field list or (with none) everything it prints, each checked against
  the source by code and kept or dropped with its reasons — never silently left out.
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
- [0005 · A part's sources are regenerated by extract part-sources; hand values it cannot read move to <name>_manual.py, never dropped](docs/peps/0005-a-part-s-sources-are-regenerated-by-extract.md) — accepted, 2026-12-11
- [0004 · Field lists are typed Python; the call converts and caches; the result draws itself](docs/peps/0004-fields-are-python-the-call-converts-and-caches.md) — accepted, 2026-12-10
- [0003 · The field list is optional context, and how tightly a value must sit by its label is a knob](docs/peps/0003-optional-fields-and-match.md) — accepted, 2026-12-10
<!-- /package-graph:decisions -->

## Built on

<!-- --8<-- [start:built-on] -->
<!-- package-graph:built-on — generated from package.toml by tools/package_graph.py; edit package.toml -->
| Part | Kind | Used for |
|---|---|---|
| [source_capture](https://github.com/zacharyyamaoka/source_capture) | ours | the compact selectors every `where` is written with (v0.3, core only; formerly source_msgs) |
| [markdownify](https://github.com/zacharyyamaoka/markdownify) | ours | Option 1's bundle (markdown + block/cell index + word boxes) and `markdownify capture` for URLs; run as a CLI |
| [source-highlighter](https://github.com/zacharyyamaoka/source-highlighter) | ours | drawing a read: `result.highlight()` and every gallery picture (Python, `show` extra, v0.2), and the Sources app's source pane (ES module, vendored) |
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
