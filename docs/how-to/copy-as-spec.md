# Copy as Spec

The Sources app's review tab copies the kept rows paste-ready; from a terminal the same text is

```bash
uv run extract as-spec <source id> [--home DIR] [--product ID] [--spec]
uv run extract as-spec <source id> --products robotparts:<repo> --product <id> --write
```

- **Copy as Spec** (default): a whole robotparts.datasheet source file for robotparts `user/parts/<id>/sources/<name>.py`
  (`from robotparts.datasheet import Datasheet, Source, Stated`): a `source = Source(...)` header pinning the raw file by
  sha256, then `datasheet = Datasheet(key=Stated(value, unit, "label as
  printed", where="page=1&xywh=percent:…" | "text=prefix-,exact,-suffix"), ...)`, the incomplete datasheet this one
  source states. It is always a free-form `Datasheet`: one keyword per field key, never a model type and never
  `extra=`; an open-mode label that is not a Python name becomes one (`spec.Noise level (A)` → `noise_level_a`) and
  keeps the printed label in `as_written`. The part's own file assembles its sources with
  `Datasheet.from_sources(...)`; binding that into a model type (`BldcMotor`, a gearbox, a servo) is a later step,
  robot_models' `<Type>.from_part(datasheet, mapping=...)`. The answer names the file to save and the bundle file to
  copy beside it as the raw file.
- **Write it** (`--write`, with `--product` an own part of a robotparts provider): the extractor writes the source
  file and copies the raw file into the part's `sources/` itself. It never overwrites: if the .py exists it says so,
  exits 1 and changes nothing.
- **Spec lines** (`--spec`): `"key": Spec(...)` lines for a catalogue `parts/<id>` file's `specs={...}`. robotparts'
  `Spec` has no `where` field yet, so the selector rides in the note (`where page=1&xywh=…`) until it does.

`source_kind` comes from robotparts' `makers.toml` (read at each call): a host on a maker's domain is `manufacturer`,
a known shop (aifitlab, alibaba, aliexpress, omc-stepperonline) a `retailer`, anything else keeps a `# TODO`.

The app never writes a part file: Zach's part files are the single source of truth for a part, so it hands over text
to paste. From Python, `datasheet_extractor.sources.spec.as_stated` and `as_spec` are pure functions:
[gallery example 05](../gallery/plot_05_copy_as_spec.md).
