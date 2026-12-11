# Source in, datasheet .py out

**Goal:** point the extractor at one source (a PDF, a page image or a saved web page) and get the robotparts source
file it states: `src = Source(...)` pinning the raw bytes by sha256, then
`datasheet = Datasheet(key=Spec(value, unit, src=src, raw="label as printed", at=PageBox(...)))`, one keyword per value the checker
kept.

<figure markdown>
![The file extract_datasheet returns for a fixture PDF, beside the page with each at= drawn on it](../assets/source-in-datasheet-out.png)
<figcaption>The real answer for <code>tests/fixtures/bundles/12-full-datasheet-pdf</code> (its recorded reply): each
numbered <code>Spec</code> on the right, its <code>at=</code> parsed back and drawn on the page on the left. Rebuilt
by <code>tools/docs_media.py</code>.</figcaption>
</figure>

## From Python

```python
from pathlib import Path

from source_capture import Source

from datasheet_extractor import extract_datasheet
from datasheet_extractor.fields import ACTUATOR

result = extract_datasheet(Source.from_file("jmc_drawing.pdf"), ACTUATOR, part_model="60ASM400")
print(result.text)                      # the whole sources/<name>.py
print(result.name, len(result.rows), "kept,", len(result.dropped), "dropped")
result.highlight().show()               # every kept value boxed on the page (the `show` extra: source-highlighter)
result.write(Path("~/robotparts/user/parts/<part>/sources").expanduser())   # <name>.py + <name>.pdf, never over one
```

- **`fields`** — optional. Left out (`None`), every value the sheet prints, each under its printed label as a
  snake_case key and kept only when that label is printed beside it. A field list (`ACTUATOR`, your own `Field`s, or a
  fields.json path): those keys, each checked against its labels and synonyms ([Write a field list](write-a-field-list.md));
  `keep_unlisted=True` keeps the rest too, marked `unlisted` in values.json.
- **`match`** — how tightly a value's label must sit: `"label"` (default: right beside it, by the binding rule),
  `"loose"` (a label anywhere in its block or the next, any case, inside a word too), `"value_only"` (the value just
  has to be printed where the model says; its `Spec` note says so). Gallery: [05 · No field list, or
  one](../gallery/plot_05_no_field_list.md); decision: [PEP 0003](../peps/0003-optional-fields-and-match.md).
- **`part_model`** — the model to read in a table with one column (or row) per model.
- **`option`** — left out, it is picked: a Markdownify `bundle` given → 1; a web page → 2; a PDF or an image with
  Markdownify on this machine → 1; a PDF without it → 2; an image without it is refused (Option 2 drops every image
  value: there is no text layer to check a quote against). Option 1 runs Markdownify itself.
- **`cache`** — the bundle and the model's reply are cached in `$XDG_CACHE_HOME/datasheet-extractor`, keyed by the
  source's bytes, the exact prompt and model, and the package version: the same call twice asks the model once.
  `cache=False` always asks; `cache=<folder>` keeps it elsewhere.
- **`bundle` / `reply`** — a Markdownify bundle or a recorded model reply used in place of making or asking for one:
  no model, no network (the gallery and the golden gate replay this way). Leave `reply` out to ask the logged-in
  `claude` CLI (`model="codex"` for Codex).
- **`out`** — keep the run (values.json, run.json, llm/, datasheet.py) in a folder.

`result.dropped` holds every value the model proposed that the checker refused, each with its `reasons`; nothing
dropped reaches the file. The text is deterministic: the same Source and the same reply give the same bytes (no clock,
no local path; `url=` and `read_on=` only when the Source's origin is a web URL).

## From the shell

```bash
uv run --directory ~/datasheet-extractor extract datasheet ~/Downloads/jmc_drawing.pdf --fields fields/actuator.json --part-model 60ASM400
```

The file goes to stdout, a one-line summary to stderr. Add `--write DIR` to save `DIR/<name>.py` beside a copy of the
raw file (it refuses, writing nothing, when either is there), `--url URL` when the file was fetched from the web,
`--out DIR` to keep the run, `--no-cache` to ask the model again, `--option 1|2` and `--bundle DIR` to pin the
option or reuse a Markdownify bundle. Leave out `--fields` to read every printed value, or name a Python list:
`--fields datasheet_extractor.fields:ACTUATOR`; `--keep-unlisted` and `--match` as above.

## A real output

JMC's 60ASM400 outline drawing (robotparts' `jmc-60asm400-5-1024c/sources/jmc_drawing.pdf`, a golden case): its
words are pictures in the PDF, so it was read as its page image, by OCR. An excerpt of the regenerated file, every
value equal to the one a human verified:

```python
datasheet = Datasheet(
    nominal_voltage=Spec(36, "V", src=src, raw="额定电压Rated Voltage(V)", at=PageBox(1, .2006, .7633, .0095, .0228)),
    rated_power=Spec(400, "W", src=src, raw="额定功率Rated Power(W)", at=PageBox(1, .1995, .7903, .0155, .0235)),
    rated_torque=Spec(1.27, "N·m", src=src, raw="额定转矩Rated Torque(N.M)", at=PageBox(1, .2026, .8159, .0201, .0249)),
    peak_torque=Spec(2.5, "N·m", src=src, raw="最大转矩TORQUE MAX (NM)", at=PageBox(1, .2021, .8414, .0149, .0257)),
    rated_phase_current=Spec(14.5, "A", src=src, raw="额定电流Rated Current(A)", at=PageBox(1, .1969, .8925, .0195, .0271)),
    kt=Spec(0.09, "N·m/A", src=src, raw="转矩系数Torque Coefficient (Nm/A)", at=PageBox(1, .4945, .7889, .0207, .0249)),
    resistance_line_to_line=Spec(0.14, "Ω", src=src, raw="线电阻Line Resistant (Ω)", at=PageBox(1, .498, .813, .0206, .025)),
    back_emf_constant=Spec(5.6, "V/krpm", src=src, raw="线反电势常数Line Back EMF Contant (v/krpm)", at=PageBox(1, .4934, .867, .0149, .0256)),
    pole_pairs=Spec(5, src=src, raw="电机极对数 Pole—pairs", at=PageBox(1, .2026, .9458, .0038, .0228)),
    ...
)
```

What it leaves out, and why, is the [release gate](../explanation/release-gate.md)'s golden scorecard: drawing
callouts with no printed label (`60.00`, `Ø14.00h6`) and values a human inferred rather than read.
