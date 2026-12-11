"""The unit spellings the checker reads: `UNIT_FORMS` (a unit label -> the ways a sheet prints it, in any script),
`DIAMETER_MARKS`, and the shape of a table cell that is only a unit.

`UNIT_FORMS` and `DIAMETER_MARKS` are copied from robotparts' tools/ingestor/vocab.py: they are spellings of
units and signs, not knowledge about robot parts, and the copied binder (bind.py) reads them.
"""

from __future__ import annotations

import re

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
    # Added 2026-12-11 for the family field lists (families.py: motors, drives, cameras, compute boxes): each anchored
    # to a number or a bracketed unit cell, as the 2026-12-10 additions are.
    "mN·m/A": rf"(?<![A-Za-z])mN{_SEP}m\s*/\s*A(?![A-Za-z])",
    "N·m/arcmin": rf"(?<![A-Za-zμµ])N{_SEP}[mM]\s*/\s*(?:arc\s*-?\s*min|′|')",
    "N·m/rad": rf"(?<![A-Za-zμµ])N{_SEP}[mM]\s*/\s*rad(?![A-Za-z])",
    "µH": r"(?<=\d)\s?[µμu]H(?![A-Za-z])|\(\s*[µμu]H\s*\)",
    "H": r"(?<=\d)\s?H(?![A-Za-z0-9])|\(\s*H\s*\)",
    "µs": r"(?<=\d)\s?[µμu]s(?![A-Za-z])|\(\s*[µμu]s\s*\)",
    "s": r"(?<=\d)\s?s(?:ec(?:onds?)?)?(?![A-Za-z])|\(\s*s\s*\)",
    "px": r"(?i)(?<![a-z])(?:px|pixels?)(?![a-z])",
    "GHz": r"(?i)(?<![a-z])ghz(?![a-z])",
    "TB": r"(?<=\d)\s?TB(?![A-Za-z])",
    "GB": r"(?<=\d)\s?GB(?![A-Za-z/])",
    "MB": r"(?<=\d)\s?MB(?![A-Za-z/])",
    "KB": r"(?<=\d)\s?[kK]B(?![A-Za-z/])",
    "bit/s": r"(?i)(?<![a-z])(?:bit/s|bps|baud)(?![a-z])",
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


def unit_found(unit: str, text: str, literal: bool = False) -> bool:
    """The text prints `unit` (one of UNIT_FORMS' spellings); no unit is always printed. `literal` (a sheet field's
    unit): a unit UNIT_FORMS does not know is found by its own spelling, not glued to letters on either side ('VAC' in
    '90-132 VAC')."""
    if unit == "":
        return True
    pattern = UNIT_FORMS.get(unit)
    if pattern is None and literal:
        pattern = r"(?<![A-Za-z])" + re.escape(unit) + r"(?![A-Za-z])"
    return bool(pattern and re.search(pattern, text))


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
