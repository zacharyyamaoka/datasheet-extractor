# Copy as Spec

The Sources app's review tab copies the kept rows paste-ready; from a terminal the same text is

```bash
uv run extract as-spec <source id> [--home DIR] [--product ID] [--spec]
```

- **Copy as Spec** (default): a whole robot_models source file for robotparts `user/parts/<id>/sources/<name>.py`: a
  `Source(...)` header pinning the raw file by sha256, then `values = <Type>(key=Stated(value, unit, "label as
  printed", where="page=1&xywh=percent:…" | "text=prefix-,exact,-suffix"), ...)`. The type is the one the part's own
  file resolves with (`<Type>.from_sources`), else the actuator type covering most fields (marked `# TODO`). The
  answer names the file to save and the bundle file to copy beside it as the raw file.
- **Spec lines** (`--spec`): `"key": Spec(...)` lines for a catalogue `parts/<id>` file's `specs={...}`. robotparts'
  `Spec` has no `where` field yet, so the selector rides in the note (`where page=1&xywh=…`) until it does.

`source_kind` comes from robotparts' `makers.toml` (read at each call): a host on a maker's domain is `manufacturer`,
a known shop (aifitlab, alibaba, aliexpress, omc-stepperonline) a `retailer`, anything else keeps a `# TODO`.

The app never writes a part file: Zach's part files are the single source of truth for a part, so it hands over text
to paste. From Python, `datasheet_extractor.sources.spec.as_stated` and `as_spec` are pure functions:
[gallery example 05](../gallery/plot_05_copy_as_spec.md).
