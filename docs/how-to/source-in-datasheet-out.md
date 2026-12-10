# Source in, datasheet .py out

**Goal:** point the extractor at one source (a PDF, a page image or a saved web page) and get the robotparts source
file it states: `source = Source(...)` pinning the raw bytes by sha256, then
`datasheet = Datasheet(key=Stated(value, unit, "label as printed", where=...))`, one keyword per value the checker
kept.

<figure markdown>
![The file extract_datasheet returns for a fixture PDF, beside the page with each where drawn on it](../assets/source-in-datasheet-out.png)
<figcaption>The real answer for <code>tests/fixtures/bundles/12-full-datasheet-pdf</code> (its recorded reply): each
numbered <code>Stated</code> on the right, its <code>where</code> parsed back and drawn on the page on the left. Rebuilt
by <code>tools/docs_media.py</code>.</figcaption>
</figure>

## From Python

```python
from pathlib import Path

from source_capture import Source

from datasheet_extractor import extract_datasheet

result = extract_datasheet(Source.from_file("jmc_drawing.pdf"), "fields/actuator.json", part_model="60ASM400")
print(result.text)                      # the whole sources/<name>.py
print(result.name, len(result.rows), "kept,", len(result.dropped), "dropped")
result.write(Path("~/robotparts/user/parts/<part>/sources").expanduser())   # <name>.py + <name>.pdf, never over one
```

- **`fields`** — a fields.json path or fields already loaded; the keys the file may hold
  ([Write a field list](write-a-field-list.md)).
- **`part_model`** — the model to read in a table with one column (or row) per model.
- **`option`** — left out, it is picked: a Markdownify `bundle` given → 1; a web page → 2; a PDF or an image with
  Markdownify on this machine → 1; a PDF without it → 2; an image without it is refused (Option 2 drops every image
  value: there is no text layer to check a quote against).
- **`reply`** — a recorded model reply checked in the model's place: no model, no network (the gallery and the golden
  gate replay this way). Leave it out to ask the logged-in `claude` CLI (`model="codex"` for Codex).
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
`--out DIR` to keep the run, `--option 1|2` and `--bundle DIR` to pin the option or reuse a Markdownify bundle.

## A real output

JMC's 60ASM400 outline drawing (robotparts' `jmc-60asm400-5-1024c/sources/jmc_drawing.pdf`, a golden case): its
words are pictures in the PDF, so it was read as its page image, by OCR. An excerpt of the regenerated file, every
value equal to the one a human verified:

```python
datasheet = Datasheet(
    nominal_voltage=Stated(36, "V", "额定电压Rated Voltage(V)", where="page=1&xywh=percent:20.06,76.33,0.95,2.28"),
    rated_power=Stated(400, "W", "额定功率Rated Power(W)", where="page=1&xywh=percent:19.95,79.03,1.55,2.35"),
    rated_torque=Stated(1.27, "N·m", "额定转矩Rated Torque(N.M)", where="page=1&xywh=percent:20.26,81.59,2.01,2.49"),
    peak_torque=Stated(2.5, "N·m", "最大转矩TORQUE MAX (NM)", where="page=1&xywh=percent:20.21,84.14,1.49,2.57"),
    rated_phase_current=Stated(14.5, "A", "额定电流Rated Current(A)", where="page=1&xywh=percent:19.69,89.25,1.95,2.71"),
    kt=Stated(0.09, "N·m/A", "转矩系数Torque Coefficient (Nm/A)", where="page=1&xywh=percent:49.45,78.89,2.07,2.49"),
    resistance_line_to_line=Stated(0.14, "Ω", "线电阻Line Resistant (Ω)", where="page=1&xywh=percent:49.8,81.3,2.06,2.5"),
    back_emf_constant=Stated(5.6, "V/krpm", "线反电势常数Line Back EMF Contant (v/krpm)", where="page=1&xywh=percent:49.34,86.7,1.49,2.56"),
    pole_pairs=Stated(5, "", "电机极对数 Pole—pairs", where="page=1&xywh=percent:20.26,94.58,0.38,2.28"),
    ...
)
```

What it leaves out, and why, is the [release gate](../explanation/release-gate.md)'s golden scorecard: drawing
callouts with no printed label (`60.00`, `Ø14.00h6`) and values a human inferred rather than read.
