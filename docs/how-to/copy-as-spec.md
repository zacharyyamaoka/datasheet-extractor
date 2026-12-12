# Copy as Spec

The Sources app's review tab copies the kept rows paste-ready; from a terminal the same text is

```mermaid
flowchart LR
  vals[("values.json + review.json")] --> eff["effective kept rows"]
  eff --> cmd["extract as-spec &lt;source id&gt;"]
  cmd -->|"default: print"| text(["a robotparts source file:<br/>src = Source(...)<br/>datasheet = Datasheet(...)"])
  cmd -->|"--write, own part"| part[("user/parts/&lt;id&gt;/sources/<br/>.py + raw file")]
```

```bash
uv run extract as-spec <source id> [--home DIR] [--product ID] [--spec]
uv run extract as-spec <source id> --products robotparts:<repo> --product <id> --write
```

```python
from robotparts import Spec
from robotparts.datasheet import Datasheet, Source
from source_capture import PageBox

src = Source("KM45-10 — PDF (example.com)", kind="manufacturer", role="datasheet",
             file="example_datasheet.pdf", sha256="a7a86c02…", read_on="2026-10-29")

datasheet = Datasheet(
    rated_torque=Spec(1.6, "N·m", src=src, raw="Rated torque1", at=PageBox(1, .2218, .2188, .0621, .0124),
                      note="at 25 °C ambient, housing on aluminium plate"),
    buses=Spec("can", src=src, at=PageBox(1, .1642, .4167, .0513, .0124)),
)
```

- **Copy as Spec** (default): a whole robotparts.datasheet source file for robotparts `user/parts/<id>/sources/<name>.py`
  (robotparts PEP 0012, revised again 2026-12-10): a `src = Source(...)` header pinning the raw file by sha256,
  then `datasheet = Datasheet(key=Spec(value, unit, src=src, raw="label as printed", at=<selector>, note=...), ...)`,
  the incomplete datasheet this one source states, every value a robotparts `Spec` that carries its source. `at=` is
  the value's location as a typed source_capture selector, written as its constructor: `PageBox(page, x, y, w, h)`
  (fractions of the page) on a PDF or image, `TextQuote("exact", prefix=..., suffix=...)` on a web page, and
  `TextPosition` / `XPath` where a quote is not unique; the file imports only the selector types it uses. A value
  marked only by its OCR line or cell says so in its note; one with no location has no `at=`. It is always a
  free-form `Datasheet`: one keyword per field key, never a model type and never `extra=`; an open-mode label that is
  not a Python name becomes one (`spec.Noise level (A)` → `noise_level_a`) and keeps the printed label in `raw=`. The
  part's own file assembles its sources with `Datasheet.combine(...)`; binding that into a model type (`BldcMotor`, a gearbox, a servo) is a later step,
  robot_models' `<Type>.from_part(datasheet, mapping=...)`. The answer names the file to save and the bundle file to
  copy beside it as the raw file.
- **Write it** (`--write`, with `--product` an own part of a robotparts provider): the extractor writes the source
  file and copies the raw file into the part's `sources/` itself. It never overwrites: if the .py exists it says so,
  exits 1 and changes nothing.
- **Spec lines** (`--spec`): `"key": Spec(...)` lines for a catalogue `parts/<id>` file's `specs={...}`. The selector
  rides in the note (`where page=1&xywh=…`): robotparts' `Spec.to_dict()` leaves `at` out of the catalogue JSON.

`source_kind` comes from robotparts' `makers.toml` (read at each call): a host on a maker's domain is `manufacturer`,
a known shop (aifitlab, alibaba, aliexpress, omc-stepperonline) a `retailer`, anything else keeps a `# TODO`.

The app never writes a part file: Zach's part files are the single source of truth for a part, so it hands over text
to paste. From Python, `datasheet_extractor.sources.spec.as_stated` and `as_spec` are pure functions;
`extract_datasheet` returns the same file in one call ([gallery example 06](../gallery/plot_06_source_in_datasheet_out.md)).
