# Write a field list

A field list is what to read: a tuple of `Field`s in a Python module you import. The extractor knows nothing about
robot parts; the caller supplies the list. It is optional — with none, every value the sheet prints is read under the
sheet's own name for it ([Source in, datasheet .py out](source-in-datasheet-out.md)).

```mermaid
flowchart LR
  py["Field(key, labels, units, kind) tuples<br/>in a Python module"] --> call["extract_datasheet(Source, fields)"]
  py -->|"generated"| js["fields/&lt;category&gt;.json<br/>for tools that are not Python"]
  js --> app["Sources app · extract --fields"]
```

```python
from datasheet_extractor.fields import ACTUATOR, Field

PSU = (
    Field("rated_power", ["rated power", "output power", "额定功率", "Max. power"], units=["W"]),
    Field("efficiency", ["efficiency", "效率"], units=["%"]),
    Field("cooling", ["cooling"], kind="text", allowed=["fan", "natural"]),
)
```

Each `Field` carries:

- `key` — the keyword the source file uses;
- `labels` — the words a sheet may print it under, **in any language or spelling**: English, Chinese, abbreviations
  ("Max. torque", "峰值扭矩", "额定扭矩"). Add a new spelling straight to the list. They are plain words, not regexes:
  a label matches whatever the case, with any run of spaces or hyphens where it has one and an optional dot where it
  has one; a Latin label only at the start of a word ('ratio' never matches inside 'Operation'), and one of three
  letters or fewer also only at a word's end. A label in another script matches anywhere;
- `units` — the unit labels it may be given in, first the SI-nearest (`UNIT_FORMS` knows how each is printed,
  including 转/分, 千克, 毫米);
- `kind` — `number` (default), `range` or `text` (a text value is a list of `allowed` names); `integer=True` for
  counts like pole pairs; `per_model=True` when a comparison table prints it once per model;
- `guidance`, `definition` — what the model must check before giving the key; `marks` — regexes for signs in a cell
  that name the key (`Φ98*61.7mm` is a diameter).

`ACTUATOR` (`datasheet_extractor/fields/actuator.py`) is the list for robot actuators: robotparts' Ingestor
vocabulary, its labels expanded into the words they match.

## fields.json: the interchange form

Tools that are not Python read and write the same list as JSON (Markdownify CONTRACT §7 `fields.json`). The repo's
`fields/actuator.json` is generated from the Python and a test holds them equal:

```bash
cd ~/datasheet-extractor && uv run python -m datasheet_extractor.fields actuator > fields/actuator.json
```

`fields.load(path)` reads any fields.json into the same `Field`s, and every API that takes a list also takes a path
(`extract_datasheet(source, "psu.json")`, `extract datasheet FILE --fields psu.json`). From the shell, a Python list
is named `module:NAME`: `--fields datasheet_extractor.fields:ACTUATOR`.

## How strictly a label is checked

`match=` on `extract_datasheet`: `"label"` (the default) wants a label right beside the value (heading its cell, or
bound to it in prose); `"loose"` wants one of its labels, in any case, anywhere in its block or the next; `"value_only"`
checks only that the value is printed. With no list, each value is checked against the label the sheet prints for it.
`keep_unlisted=True` keeps the sheet's other values beside the listed ones, marked unlisted. See the
[gallery, example 05](../gallery/plot_05_no_field_list.md) and [PEP 0003](../peps/0003-optional-fields-and-match.md).
