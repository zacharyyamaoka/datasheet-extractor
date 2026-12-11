"""What to read: a field list, as typed Python.

    from datasheet_extractor.fields import ACTUATOR, Field

    MY_FIELDS = (
        Field("rated_power", ["rated power", "output power", "额定功率"], units=["W"]),
        Field("cooling", ["cooling"], kind="text", allowed=["fan", "natural"]),
    )

A `Field` names a key, the labels a sheet may print it under, its units and what kind of value it is. The labels are
plain words in any language or spelling (English, Chinese, abbreviations such as "Max. torque"); the checker compiles
them into tolerant patterns itself (`label_pattern`).

WHY Python, not a JSON file (Zach, 2026-12-10): "more pythonic to import the data directly instead of having to read a
file path ... more Pythonic and typed instead of importing a random JSON file". A field list is a module you import
(`fields/actuator.py`); `fields.json` (Markdownify CONTRACT §7) stays the interchange format for consumers that are
not Python: `load(path)` reads one into the same `Field`s and `to_json(fields)` writes one. The repo's
`fields/actuator.json` is generated from `ACTUATOR` (tests/test_concise_api.py holds them equal).

WHY plain-word labels compiled back into patterns: any consumer can write words ("Rated torque", "额定扭矩"), not
regexes. A label matches case-insensitively with any run of spaces or hyphens where it has one ("no load speed" reads
"No-Load Speed"), an optional dot where it has one, and — for a label that starts with an ASCII letter — only at the
start of a word, which is robotparts' vocab.py rule (review F1 there: 'ratio' matched inside 'Operation'). A label of
three letters or fewer ('kv', 'od', 'can') must also end a word. Labels in other scripts (Chinese) match anywhere: a
CJK label has no spaces to start a word at.
"""

from __future__ import annotations

import dataclasses
import functools
import json
import pathlib
import re
import unicodedata
from collections.abc import Iterable, Sequence

from .units import DIAMETER_MARKS, UNIT_CELL, UNIT_FORMS, canonical_unit, unit_found, unit_only

__all__ = ["ACTUATOR", "ADAPTER", "BLDC_MOTOR", "CAMERA", "COMPUTE", "CONNECTOR", "FAMILIES", "FOC_CONTROLLER",
           "GEARBOX", "INTEGRATED_SERVO", "POWER", "for_family", "DIAMETER_MARKS", "MATCHES", "UNIT_CELL", "UNIT_FORMS", "Field", "FieldList", "by_key",
           "canonical_unit", "check_match", "dump", "label_found", "label_pattern", "load", "loose_label_found",
           "resolve", "sheet_field", "slug", "to_json", "unit_found", "unit_only"]


def label_pattern(label: str) -> str:
    """One plain label as a tolerant, case-insensitive pattern (see the module docstring)."""
    out = []
    for char in label.strip():
        if char.isspace() or char == "-":
            if not out or out[-1] != r"[\s\-]*":
                out.append(r"[\s\-]*")
        elif char == ".":
            out.append(r"\.?")
        else:
            out.append(re.escape(char))
    pattern = "".join(out)
    if re.match(r"[A-Za-z]", label):
        pattern = rf"(?<![A-Za-z]){pattern}"
        if len(re.sub(r"[^A-Za-z]", "", label)) <= 3:
            pattern += r"(?![A-Za-z])"
    return pattern


def _strings(value: str | Iterable[str] | None) -> tuple[str, ...]:
    return (value,) if isinstance(value, str) else tuple(value or ())


@dataclasses.dataclass(frozen=True)
class Field:
    """One key to read.

    - `labels`: the words a sheet may print it under, any language or spelling ("peak torque", "Max. torque", "峰值扭矩").
    - `units`: the unit labels it may be given in (`UNIT_FORMS` keys); `("",)` for none.
    - `kind`: "number", "range" or "text"; a text field's value is a list of `allowed` names.
    - `per_model`: a comparison table prints it once per model; `integer`: a whole number (pole pairs).
    - `guidance` / `definition`: what the model must check before giving it (shown in the prompt).
    - `marks`: regexes for signs inside a value cell that name the key ('Φ98*61.7mm' is a diameter).
    - `sheet`: made from what the sheet prints (`sheet_field`), not from a field list: its one label is the label the
      model cited, and a unit outside UNIT_FORMS is found by its printed spelling (`unit_found(..., literal=True)`).
    Lists are accepted anywhere a tuple is shown and stored as tuples.
    """

    key: str
    labels: tuple[str, ...]
    units: tuple[str, ...] = ("",)
    kind: str = "number"
    per_model: bool = False
    integer: bool = False
    guidance: str = ""
    definition: str = ""
    marks: tuple[str, ...] = ()
    allowed: tuple[str, ...] = ()
    sheet: bool = False

    def __post_init__(self) -> None:
        for name in ("labels", "units", "marks", "allowed"):
            object.__setattr__(self, name, _strings(getattr(self, name)))
        if not self.units:
            object.__setattr__(self, "units", ("",))

    @functools.cached_property
    def patterns(self) -> tuple[str, ...]:
        """The labels compiled (`label_pattern`): what bind.py and the checkers search with."""
        return tuple(label_pattern(label) for label in self.labels)

    @property
    def is_text(self) -> bool:
        return self.kind == "text"


FieldList = tuple[Field, ...]


def label_found(field: Field, text: str) -> bool:
    """The text names the field somewhere: a label, or a mark in a cell."""
    return any(re.search(pattern, text, re.IGNORECASE) for pattern in field.patterns + field.marks)


def by_key(fields: Iterable[Field]) -> dict[str, Field]:
    return {field.key: field for field in fields}


# -- fields.json: the interchange form (Markdownify CONTRACT §7) -------------------------------------------------------

def load(path: str | pathlib.Path) -> FieldList:
    """A fields.json file as `Field`s (the same fields a Python list would give)."""
    rows = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    return tuple(Field(key=row["key"], labels=row["labels"], units=row.get("units") or ("",),
                       kind=row.get("kind", "number"), per_model=bool(row.get("per_model", False)),
                       integer=bool(row.get("integer", False)), guidance=row.get("guidance", ""),
                       definition=row.get("definition", ""), marks=row.get("marks") or (),
                       allowed=row.get("allowed") or ()) for row in rows)


def dump(fields: Iterable[Field]) -> list[dict]:
    """Fields as fields.json rows (`load`'s inverse)."""
    rows = []
    for field in fields:
        row = {"key": field.key, "labels": list(field.labels), "units": list(field.units), "kind": field.kind,
               "per_model": field.per_model}
        if field.integer:
            row["integer"] = True
        for name in ("guidance", "definition"):
            if getattr(field, name):
                row[name] = getattr(field, name)
        for name in ("marks", "allowed"):
            if getattr(field, name):
                row[name] = list(getattr(field, name))
        rows.append(row)
    return rows


def to_json(fields: Iterable[Field]) -> str:
    """Fields as the text of a fields.json file."""
    return json.dumps(dump(fields), ensure_ascii=False, indent=2) + "\n"


def resolve(fields: str | pathlib.PurePath | Sequence[Field] | None) -> FieldList | None:
    """What the API accepts as a field list, as `Field`s: a sequence of them, a fields.json path, or None (no list:
    read every value the sheet prints)."""
    if fields is None:
        return None
    if isinstance(fields, (str, pathlib.PurePath)):
        return load(pathlib.Path(fields))
    return tuple(fields)


# -- reading without a field list, and how tightly a label must sit (docs/peps/0003-optional-fields-and-match.md) -----

MATCHES = ("label", "loose", "value_only")


def check_match(match: str) -> str:
    """`match` itself, or ValueError naming the three levels."""
    if match not in MATCHES:
        raise ValueError(f"match is one of {', '.join(MATCHES)}, not {match!r}")
    return match


def slug(label: str) -> str:
    """A printed label as a snake_case key: its ASCII words when it has any ('额定电压Rated Voltage(V)' →
    `rated_voltage`), else its own words; a unit in brackets is dropped ('Rated Torque (N·m)' → `rated_torque`), a
    bracketed word is kept ('RIPPLE & NOISE (max.)' → `ripple_noise_max`)."""
    text = unicodedata.normalize("NFKC", label or "")
    text = re.sub(r"[(\[（]([^)\]）]*)[)\]）]", lambda m: " " if unit_only(m.group(1)) or not m.group(1).strip()
                  else f" {m.group(1)} ", text)
    words = re.findall(r"[a-z0-9]+", text.lower())
    if not words:
        words = re.findall(r"\w+", text.lower())
    return "_".join(words) or "unnamed"


def sheet_field(row: dict) -> tuple[Field | None, str | None]:
    """The field a value outside the field list stands for, made from what the model says the sheet prints: (field,
    None), or (None, why not). Its key is the cited label's `slug` (plus `_min` / `_max` when the model's key ends so:
    the two ends of a printed range), never the model's own name for it; its one label is the cited label; its unit
    the model's, canonical (`canonical_unit`); a value with a letter in it is a name (kind text), else a number.
    WHY the key from the label: a key is a claim about what the value is, and only the label is checked against the
    source; the model calling 'Weight' `mass` would be a claim nothing checked."""
    label = " ".join(str(row.get("label") or "").split())
    if not label:
        return None, "no label: a value outside the field list needs the label the source prints beside it"
    key = slug(label)
    named = str(row.get("key") or "")
    for end in ("_min", "_max"):
        if named.endswith(end) and not key.endswith(end):
            key += end
    printed = str(row.get("value", "")).strip()
    text = bool(re.search(r"[^\W\d_]", printed))
    return Field(key=key, labels=(label,), units=(canonical_unit(row.get("unit")),),
                 kind="text" if text else "number", sheet=True), None


def _flat(text: str) -> str:
    return re.sub(r"[\s\-_.·:]+", "", unicodedata.normalize("NFKC", text or "").lower())


def loose_label_found(field: Field, text: str) -> bool:
    """match="loose": one of the field's labels (any synonym) inside the text, in any case, spaces, hyphens, dots and
    colons ignored, inside a word too ('weight' in 'Motorweight'), or one of its marks."""
    flat = _flat(text)
    return any(_flat(label) and _flat(label) in flat for label in field.labels) or \
        any(re.search(mark, text) for mark in field.marks)


from .actuator import ACTUATOR  # noqa: E402  (WHY last: actuator.py imports Field from this module)
from .families import (ADAPTER, BLDC_MOTOR, CAMERA, COMPUTE, CONNECTOR, FAMILIES, FOC_CONTROLLER, GEARBOX,  # noqa: E402
                       INTEGRATED_SERVO, POWER, for_family)
