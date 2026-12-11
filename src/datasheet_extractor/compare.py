"""How a regenerated robotparts source file is held to a golden one: `compare_datasheets(golden, regenerated)`.

Both files are read statically (Python's `ast`), never imported: this package never imports robotparts, and a source
file is data. Each `datasheet = Datasheet(key=Spec(value, unit, src=src, ...))` keyword (or the older `Stated(...)`) is one key, sorted into:

- `agree`: in both, the same value and the same unit;
- `differ`: in both, another value or another unit;
- `missing`: in the golden only;
- `extra`: in the regenerated file only.

`agreement` is agree / golden keys. `where_off` lists the keys in both whose `where` boxes (page + percent box) do not
overlap: informational, never a failure (a box drawn by hand and one read off OCR words mark the same words with
different margins).

Values are equal as numbers when both read as one (`0.640` is `0.64`, `"3000"` is `3000`), else as text with case and
spacing ignored (`"ip54"` is `"IP54"`; the checker lower-cases names). Units are equal after their spellings are
normalised by the checker's own unit forms (fields.UNIT_FORMS: `Nm`, `N.m`, `N·m` are one unit), and a missing unit
(`None`) is the empty unit.
"""

from __future__ import annotations

import ast
import dataclasses
import math
import re
import unicodedata

from .fields import UNIT_FORMS


@dataclasses.dataclass(frozen=True)
class Comparison:
    agree: list[str]
    differ: list[str]
    missing: list[str]
    extra: list[str]
    where_off: list[str]
    golden: dict                 # key -> (value, unit, where) as read from the golden file
    regenerated: dict            # the same for the regenerated file

    @property
    def agreement(self) -> float:
        """agree / golden keys (1.0 for an empty golden)."""
        return len(self.agree) / len(self.golden) if self.golden else 1.0

    def lines(self) -> list[str]:
        """One line per key that is not `agree`: what the golden says, what was regenerated."""
        out = []
        for key in self.differ:
            out.append(f"differ  {key}: golden {_show(self.golden[key])}, regenerated {_show(self.regenerated[key])}")
        for key in self.missing:
            out.append(f"missing {key}: golden {_show(self.golden[key])}")
        for key in self.extra:
            out.append(f"extra   {key}: regenerated {_show(self.regenerated[key])}")
        return out


def _show(entry: tuple) -> str:
    value, unit, _ = entry
    return f"{value!r} {unit!r}"


def _literal(node: ast.AST | None):
    if node is None:
        return None
    try:
        return ast.literal_eval(node)
    except (ValueError, SyntaxError, TypeError):
        return ast.unparse(node)


def stated(text: str) -> dict[str, tuple]:
    """{key: (value, unit, where)} of the file's `datasheet = Datasheet(...)`; {} when it has none."""
    for node in ast.parse(text).body:
        if not (isinstance(node, ast.Assign) and isinstance(node.value, ast.Call)
                and [t.id for t in node.targets if isinstance(t, ast.Name)] == ["datasheet"]):
            continue
        out = {}
        for keyword in node.value.keywords:
            call = keyword.value
            if keyword.arg is None or not isinstance(call, ast.Call):
                continue
            named = {kw.arg: kw.value for kw in call.keywords}
            value = _literal(call.args[0] if call.args else named.get("value"))
            unit = _literal(call.args[1] if len(call.args) > 1 else named.get("unit"))
            # WHY both: a robotparts source file locates a value with `at=PageBox(...)` since PEP 0012's second
            # revision (2026-12-10); one written before it says `where="..."`. Both compare as the compact string.
            if "at" in named:
                from .sources.spec import read_selector  # WHY here: sources.spec imports this package
                where = read_selector(named["at"]).compact()
            else:
                where = _literal(named.get("where"))
            out[keyword.arg] = (value, unit, where if isinstance(where, str) else None)
        return out
    return {}


def _number(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str) and re.fullmatch(r"\s*[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?\s*", value):
        return float(value)
    return None


def _text(value: str) -> str:
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", value).casefold()).replace("×", "x")


def same_value(a, b) -> bool:
    """Equal as numbers when both read as one, else as text (case and spacing aside), element by element for a
    tuple or list, key by key for a column dict. A one-item list is its item (the checker writes ['ip54'])."""
    if isinstance(a, list) and len(a) == 1:
        a = a[0]
    if isinstance(b, list) and len(b) == 1:
        b = b[0]
    na, nb = _number(a), _number(b)
    if na is not None and nb is not None:
        return math.isclose(na, nb, rel_tol=1e-9, abs_tol=0.0)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(same_value(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same_value(a[k], b[k]) for k in a)
    if isinstance(a, str) and isinstance(b, str):
        return _text(a) == _text(b)
    return a == b


def unit_form(unit) -> str:
    """A unit's one spelling: the UNIT_FORMS label whose pattern reads the whole of it ('Nm', 'N.m', 'NM' → 'N·m'),
    else the text itself; None is ''."""
    text = unicodedata.normalize("NFKC", unit or "").strip()
    if not text:
        return ""
    if text in UNIT_FORMS:
        return text
    for label, pattern in UNIT_FORMS.items():
        if re.fullmatch(pattern, text):
            return label
    return text


def same_unit(a, b) -> bool:
    return unit_form(a) == unit_form(b)


def _box(where: str | None) -> tuple[int, tuple[float, float, float, float]] | None:
    found = re.fullmatch(r"page=(\d+)&xywh=percent:([\d.]+),([\d.]+),([\d.]+),([\d.]+)", where or "")
    if not found:
        return None
    x, y, w, h = (float(v) for v in found.groups()[1:])
    return int(found.group(1)), (x, y, x + w, y + h)


def boxes_overlap(a: str | None, b: str | None) -> bool | None:
    """Whether two `page=N&xywh=percent:…` selectors overlap; None when either is not such a box."""
    first, second = _box(a), _box(b)
    if first is None or second is None:
        return None
    if first[0] != second[0]:
        return False
    (ax0, ay0, ax1, ay1), (bx0, by0, bx1, by1) = first[1], second[1]
    return ax0 < bx1 and bx0 < ax1 and ay0 < by1 and by0 < ay1


def compare_datasheets(golden_text: str, regenerated_text: str) -> Comparison:
    """Every key of a golden source file against a regenerated one (see the module docstring)."""
    golden, regenerated = stated(golden_text), stated(regenerated_text)
    agree, differ, where_off = [], [], []
    for key, (value, unit, where) in golden.items():
        if key not in regenerated:
            continue
        other_value, other_unit, other_where = regenerated[key]
        if same_value(value, other_value) and same_unit(unit, other_unit):
            agree.append(key)
        else:
            differ.append(key)
        if boxes_overlap(where, other_where) is False:
            where_off.append(key)
    missing = [key for key in golden if key not in regenerated]
    extra = [key for key in regenerated if key not in golden]
    return Comparison(agree, differ, missing, extra, where_off, golden, regenerated)
