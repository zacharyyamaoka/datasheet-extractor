"""The consumer's field list (CONTRACT §7 `fields.json`) and the unit spellings the checker reads.

WHY plain-string labels compiled back into patterns: the contract hands the extractor words ("Rated torque",
"额定扭矩"), not regexes, so any consumer can write a fields.json. A label matches case-insensitively with any run
of spaces or hyphens where it has one ("no load speed" reads "No-Load Speed"), an optional dot where it has one, and
— for a label that starts with an ASCII letter — only at the start of a word, which is robotparts' vocab.py rule
(review F1 there: 'ratio' matched inside 'Operation'). A label of three letters or fewer ('kv', 'od', 'can') must
also end a word.

`UNIT_FORMS` and `DIAMETER_MARKS` are copied from robotparts' tools/ingestor/vocab.py: they are spellings of
units and signs, not knowledge about robot parts, and the copied binder (bind.py) reads them.
"""

from __future__ import annotations

import dataclasses
import json
import pathlib
import re
import unicodedata

_SEP = r"\s*[·.*•⋅∙\-]?\s*"
_SQ = r"\s*(?:²|\^?2)"
# Surface forms of the unit labels. Lookarounds keep "Nm" from matching inside "Nm/A" or "mNm",
# and "g" from matching inside "kg" or "g·cm²". (robotparts vocab.py UNIT_FORMS, verbatim.)
UNIT_FORMS: dict[str, str] = {
    "N·m": rf"(?<![A-Za-zμµ])N{_SEP}[mM](?![A-Za-z/])",
    "mN·m": rf"(?<![A-Za-z])mN{_SEP}m(?![A-Za-z/])",
    "rpm": r"(?i)(?<![a-z])(?:rpm|r/min|rev/min|r\.p\.m\.?)(?![a-z])|转/分",
    "rad/s": r"(?i)(?<![a-z])rad\s*/\s*s(?![a-z])",
    "deg/s": r"(?i)(?:(?<![a-z])deg|[°˚º])\s*/\s*s(?![a-z])",
    ":1": r"\d\s*[:：]\s*\d",
    "kg": r"(?i)(?<![a-z])kg(?![a-z])|千克|公斤",
    "g": rf"(?<![A-Za-z])[gG](?![A-Za-z]|{_SEP}[cm]m)|(?i:(?<![a-z])grams?(?![a-z]))|克",
    "mm": r"(?i)(?<![a-z])mm(?![a-z²]|\^?2)|毫米",
    "m": r"(?<![A-Za-z])m(?![A-Za-z/²]|\^?2)",
    "V": r"(?<![A-Za-z])V(?:DC|dc|AC|ac)?(?![A-Za-z0-9])|\(\s*v\s*\)|(?<=\d)\s?v(?![A-Za-z0-9])|伏",
    "W": r"(?<![A-Za-z])W(?![A-Za-z0-9])|瓦",
    "arcmin": r"(?i)arc\s*-?\s*min|′|(?<=\d)\s*'|角分|弧分",
    "deg": r"(?i)(?<![a-z])deg(?:rees?)?(?![a-z/])|[°˚º](?!\s*/|\s*[CF])",
    "rad": r"(?i)(?<![a-z])rad(?![a-z/])",
    "mrad": r"(?i)(?<![a-z])mrad(?![a-z/])",
    "kg·m²": rf"(?i)(?<![a-z])kg{_SEP}m{_SQ}",
    "kg·cm²": rf"(?i)(?<![a-z])kg{_SEP}cm{_SQ}",
    "kg·mm²": rf"(?i)(?<![a-z])kg{_SEP}mm{_SQ}",
    "g·cm²": rf"(?i)(?<![a-z])g{_SEP}cm{_SQ}",
    "g·mm²": rf"(?i)(?<![a-z])g{_SEP}mm{_SQ}",
    "rpm/V": r"(?i)rpm\s*/\s*v(?![a-z])|(?<![a-z])kv(?![a-z])",
    "Ω": r"(?<![mkMμµ])Ω|(?i:(?<![a-z])ohms?(?![a-z]))|欧",
    "mΩ": r"mΩ|(?i:(?<![a-z])m\s*ohms?(?![a-z])|milliohms?)|毫欧",
    # Added 2026-12-10 for consumers beyond actuators (robot_part_maker: drivers, grippers, arms, cameras, adapters).
    # Each is anchored to a number or a bracketed unit cell, so a capital 'A' or 'N' in prose is never a unit.
    "A": r"(?<=\d)\s?A(?![A-Za-z])|\(\s*A\s*\)|安",
    "mA": r"(?<=\d)\s?mA(?![A-Za-z])|\(\s*mA\s*\)|毫安",
    "Hz": r"(?<![kKMG])Hz(?![A-Za-z])|赫兹",
    "kHz": r"(?i)(?<![a-z])khz(?![a-z])",
    "MHz": r"MHz(?![A-Za-z])",
    "N": r"(?<=\d)\s?N(?!\s*[·.*•⋅∙\-]?\s*[mM](?![A-Za-z])|[A-Za-z])|\(\s*N\s*\)|牛",
    "kN": r"(?<=\d)\s?kN(?![A-Za-z])|\(\s*kN\s*\)",
    "ms": r"(?<=\d)\s?ms(?![A-Za-z])|\(\s*ms\s*\)",
    "mm/s": r"(?i)mm\s*/\s*s(?![a-z])",
    "m/s": r"(?i)(?<![a-z])m\s*/\s*s(?![a-z])",
    "%": r"%",
    "Mbit/s": r"(?i)(?<![a-z])(?:mbit/s|mbps|mb/s)(?![a-z])",
    "kbit/s": r"(?i)(?<![a-z])(?:kbit/s|kbps|kb/s)(?![a-z])",
    "fps": r"(?i)(?<![a-z])fps(?![a-z])",
    "µm": r"µm|μm|(?i:(?<![a-z])um(?![a-z]))",
    "°C": r"°\s*C|℃",
    "mH": r"(?i)(?<![a-z])mh(?![a-z])",
    # Added 2026-12-10 for the golden gate's motor drawings and gearbox sheets (tests/golden/): a torque constant, a
    # back-EMF constant, a life in hours and a noise level, each as the source prints its unit ('(Nm/A)', '(v/krpm)',
    # 'LIFE(h)', '60 dB').
    "N·m/A": rf"(?<![A-Za-zμµ])N{_SEP}[mM]\s*/\s*A(?![A-Za-z])",
    "V/krpm": r"(?i)(?<![a-z])v\s*/\s*k\s*rpm(?![a-z])",
    "h": r"(?<=\d)\s?h(?![A-Za-z0-9])|\(\s*h\s*\)",
    "dB": r"(?<![A-Za-z])dB(?:\(?A\)?)?(?![A-Za-z])",
    # Imperial spellings a maker prints beside the metric value ('5 kg / 11 lbs', '850 mm / 33.5 in'): known as units so
    # such a cell reads as one value in two units (bind.py `dual`), never as values at several conditions.
    "lb": r"(?<=\d)\s?lbs?(?![A-Za-z])",
    "in": r"(?<=\d)\s?(?:in(?:ch(?:es)?)?|\")(?![A-Za-z])",
    "ft": r"(?<=\d)\s?ft(?![A-Za-z])",
    "oz": r"(?<=\d)\s?oz(?![A-Za-z])",
    "°F": r"°\s*F(?![A-Za-z])|℉",
}
DIAMETER_MARKS = "ΦφФф⌀Øø"

# A table cell that is only a unit ('V', 'N.M', 'N.M/A', 'rpm/v', 'arcmin', 'Pairs', 'kg·cm²', 'mH'), or the '/' a
# unit column prints for 'no unit'. WHY a shape and not UNIT_FORMS: UNIT_FORMS lists the units the consumer's fields
# take; a spec table's unit column also carries units no field asks for ('A', 'mH', 'dB', 'Pairs'), and every one of
# them must be known as a unit, or it is read as a label (SteadyWin's 'label | unit | value' rows). A short symbol's
# case matters ('Mass', 'Max', 'As' are no units); a unit word ('RPM', 'Pairs', 'Bit') reads in any case, and only a
# listed one is a unit.
_UNIT_ATOM = (r"(?:[nµμmkMGcd]?(?:N[·.*•]?[mM]|[NmgVvAWΩsH]|Hz|Ah|Wh|dB)|(?i:rpm|r/min|bits?|pairs|pcs|arcmin|arcsec|"
              r"ohms?|rad|deg|hz)|°C|℃|°|%)(?:\^?-?\d|[²³])?")
UNIT_CELL = re.compile(rf"^(?:[/\-–—]|\(?{_UNIT_ATOM}(?:\s*[·./*⋅]\s*{_UNIT_ATOM})*\)?)$")


def unit_only(text: str) -> bool:
    """The cell's text is only a unit (or '/', '-', 'no unit'), never a label."""
    return bool(UNIT_CELL.match(text.strip()))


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


@dataclasses.dataclass(frozen=True)
class Field:
    key: str
    labels: tuple[str, ...]          # compiled-from-words patterns (bind.py reads `labels` and `marks`)
    words: tuple[str, ...]           # the labels as fields.json gives them
    units: tuple[str, ...]
    kind: str                        # number | range | text
    per_model: bool
    integer: bool = False
    guidance: str = ""
    definition: str = ""
    marks: tuple[str, ...] = ()
    allowed: tuple[str, ...] = ()    # for a text field: the names a value may use
    # A field made from what the sheet prints (`sheet_field`), not from a field list: its one label is the label the
    # model cited, and a unit outside UNIT_FORMS is found by its printed spelling (`unit_found(..., literal=True)`).
    sheet: bool = False

    @property
    def is_text(self) -> bool:
        return self.kind == "text"


def load(path: pathlib.Path) -> tuple[Field, ...]:
    rows = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    fields = []
    for row in rows:
        words = tuple(row["labels"])
        fields.append(Field(key=row["key"], labels=tuple(label_pattern(word) for word in words), words=words,
                            units=tuple(row.get("units") or [""]), kind=row.get("kind", "number"),
                            per_model=bool(row.get("per_model", False)), integer=bool(row.get("integer", False)),
                            guidance=row.get("guidance", ""), definition=row.get("definition", ""),
                            marks=tuple(row.get("marks") or ()), allowed=tuple(row.get("allowed") or ())))
    return tuple(fields)


def dump(fields: tuple[Field, ...]) -> list[dict]:
    """Fields back as fields.json rows (`load`'s inverse): the words, not the compiled patterns."""
    rows = []
    for field in fields:
        row = {"key": field.key, "labels": list(field.words), "units": list(field.units), "kind": field.kind,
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


def unit_found(unit: str, text: str, literal: bool = False) -> bool:
    """The text prints `unit` (one of UNIT_FORMS' spellings). `literal` (a sheet field's unit): a unit UNIT_FORMS does
    not know is found by its own spelling, not glued to letters on either side ('VAC' in '90-132 VAC')."""
    if unit == "":
        return True
    pattern = UNIT_FORMS.get(unit)
    if pattern is None and literal:
        pattern = r"(?<![A-Za-z])" + re.escape(unit) + r"(?![A-Za-z])"
    return bool(pattern and re.search(pattern, text))


def label_found(field: Field, text: str) -> bool:
    """The text names the field somewhere: a label, or a mark in a cell."""
    return any(re.search(label, text, re.IGNORECASE) for label in field.labels + field.marks)


def by_key(fields: tuple[Field, ...]) -> dict[str, Field]:
    return {field.key: field for field in fields}


# --- reading without a field list, and how tightly a label must sit (docs/peps/0003-optional-fields-and-match.md) ---

MATCHES = ("label", "loose", "value_only")


def check_match(match: str) -> str:
    """`match` itself, or ValueError naming the three levels."""
    if match not in MATCHES:
        raise ValueError(f"match is one of {', '.join(MATCHES)}, not {match!r}")
    return match


def canonical_unit(unit: str) -> str:
    """The UNIT_FORMS name a printed unit spells ('Nm' → 'N·m', 'VDC' → 'V', '℃' → '°C'), else the unit as given.
    WHY: a sheet field's unit is the model's copy of what is printed; the checker and robotparts read the canonical
    names, and a unit that is one of them reads the same whichever spelling the sheet uses."""
    unit = (unit or "").strip()
    if not unit or unit in UNIT_FORMS:
        return unit
    for name, pattern in UNIT_FORMS.items():
        if re.fullmatch(pattern, unit):
            return name
    return unit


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
    return Field(key=key, labels=(label_pattern(label),), words=(label,), units=(canonical_unit(row.get("unit")),),
                 kind="text" if text else "number", per_model=False, sheet=True), None


def _flat(text: str) -> str:
    return re.sub(r"[\s\-_.·:]+", "", unicodedata.normalize("NFKC", text or "").lower())


def loose_label_found(field: Field, text: str) -> bool:
    """match="loose": one of the field's words (any synonym) inside the text, in any case, spaces, hyphens, dots and
    colons ignored, inside a word too ('weight' in 'Motorweight'), or one of its marks."""
    flat = _flat(text)
    return any(_flat(word) and _flat(word) in flat for word in field.words) or \
        any(re.search(mark, text) for mark in field.marks)
