"""Copy as Spec: a source's kept rows as paste-ready robotparts lines, in one of two forms. Pure functions: no disk, no
clock; `server.App.as_spec` and `extract as-spec` feed them.

- **Source file** (`as_stated`, the default): a whole `user/parts/<id>/sources/<name>.py`, robotparts.datasheet's form
  (robotparts PEP 0012, revised again 2026-12-10): a `Source(...)` header that pins the raw file by sha256, then
  `datasheet = Datasheet(key=Spec(value, unit, src=src, raw="as printed", at=PageBox(...)|TextQuote(...), note=...))`,
  the incomplete datasheet this one source states, free-form keys, every value a robotparts `Spec` carrying its source
  (the part file assembles them with `Datasheet.combine`; binding one into a model type, `BldcMotor` and the like, is
  robot_models' `from_part`, a later step). `raw` is the label as the source prints it; `at` is the source_capture
  selector, written as its constructor, for the words that print the value (locate.py), or for the cited cell when
  they were not located, and the value's note says so.
- **Spec lines** (`as_spec`, `--spec`): `"key": Spec(...)` entries for a catalogue `parts/<id>/part.py`'s
  `specs={...}`. The selector rides in the note (`where page=1&…`): robotparts' `Spec.to_dict()` leaves `at` out of
  the catalogue JSON, so a catalogue value would lose it there.

WHY the app's job ends here (Zach, 2026-11-16): his part files under robotparts/user/parts/ are the single source of
truth for a part, so the Sources app never writes one; it hands over text he pastes in, each value carrying where it
was read.
"""

from __future__ import annotations

import ast
import dataclasses
import json
import math
import pathlib
import re
import textwrap
import tomllib
from keyword import iskeyword
from urllib.parse import urlsplit

from .. import locate  # noqa: F401  WHY first: it puts source_capture on the path when this environment lacks it
from .effective import publishable
from source_capture import SELECTORS
from source_capture import parse as parse_selector


def kept_rows(record: dict, product: str | None = None) -> list[dict]:
    """The rows Publish would carry: not rejected, a human row or one the checker kept. `product` narrows them to the
    rows assigned to that product."""
    return [row for row in record["values"] if publishable(row) and (product is None or product in row["products"])]


def _text(value: str) -> str:
    """A Python string literal. WHY json: it escapes quotes, backslashes and control characters, keeps '·' and 'Ω'
    as they are, and every escape it writes (\\n, \\t, \\", \\\\, \\u00XX) means the same in Python."""
    return json.dumps(value, ensure_ascii=False)


def _number(value):
    """The value as a number when it is one or parses as one (a hand-typed '0.150'), else None."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value if math.isfinite(value) else None
    if isinstance(value, str):
        text = value.strip()
        if re.fullmatch(r"[+-]?\d+", text):
            return int(text)
        if re.fullmatch(r"[+-]?(?:\d+\.\d*|\.\d+)(?:[eE][+-]?\d+)?|[+-]?\d+[eE][+-]?\d+", text):
            return float(text)
    return None


def _value(value) -> str:
    number = _number(value)
    if number is not None:
        return repr(number)
    if isinstance(value, str):
        return _text(value)
    if isinstance(value, list) and len(value) == 1 and isinstance(value[0], str):
        return _text(value[0])
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return "[" + ", ".join(_text(item) for item in value) + "]"
    return repr(value)


def _alnum(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (text or "").lower())


# robotparts' registry of each maker's own web domains, read at every call (never copied: a domain Zach adds there
# counts at the next Copy as Spec). WHY: a part file's `source_kind="manufacturer"` must cite one of its maker's
# domains (robotparts SCHEMA2.md §2), so that file, not a guess from the printed maker name, is the judge.
MAKERS_TOML = pathlib.Path("/home/bam/robotparts/makers.toml")
# Shops that sell other makers' parts: a page there is a `retailer` page, unless the maker printed on it is the shop
# itself (makers.toml lists StepperOnline's own domain: its own gearbox there is its own page).
SHOPS = ("aifitlab.com", "alibaba.com", "aliexpress.com", "omc-stepperonline.com")


def load_makers(path: pathlib.Path | None = None) -> dict[str, dict]:
    """{maker slug: {name, domains}} from makers.toml, or {} when the file is missing or unreadable."""
    try:
        with open(path or MAKERS_TOML, "rb") as handle:
            table = tomllib.load(handle)
    except (OSError, tomllib.TOMLDecodeError):
        return {}
    return {slug: {"name": entry.get("name") or slug, "domains": [str(d).lower() for d in entry.get("domains") or []]}
            for slug, entry in table.items() if isinstance(entry, dict)}


def _on(host: str, domain: str) -> bool:
    return host == domain or host.endswith("." + domain)


def _is_maker(printed: str | None, slug: str, maker: dict) -> bool:
    """The maker name the datasheet printed is this registry maker (by slug or name), whole words aside."""
    name = _alnum(printed or "")
    return len(name) >= 3 and any(len(own) >= 3 and (own in name or name in own)
                                  for own in (_alnum(slug), _alnum(maker["name"])))


def source_kind(source_url: str | None, manufacturer: str | None,
                makers: dict[str, dict] | None = None) -> tuple[str, bool]:
    """(`manufacturer` | `retailer`, assumed). In order:
    1. a web host on a shop (SHOPS) is a `retailer`, unless the maker the datasheet printed is the maker that owns that
       domain in makers.toml (StepperOnline's own gearbox on omc-stepperonline.com);
    2. a host on any maker's domain in makers.toml is `manufacturer`;
    3. else the app knows the maker only as the name the datasheet printed (values.json `part.manufacturer`): a host
       that carries that name (or a word of it) is the maker's page, any other host a retailer;
    4. with no maker name, or a saved file with no host, it says `manufacturer` and `assumed`.
    `makers` is the registry (`load_makers`); None reads makers.toml now, and a missing file is no maker at all."""
    host = urlsplit(source_url or "").hostname if (source_url or "").startswith(("http://", "https://")) else None
    host = host.lower() if host else None
    if not host:
        return "manufacturer", True
    registry = load_makers() if makers is None else makers
    owner = next(((slug, maker) for slug, maker in registry.items() if any(_on(host, d) for d in maker["domains"])), None)
    if any(_on(host, shop) for shop in SHOPS):
        return ("manufacturer" if owner and _is_maker(manufacturer, *owner) else "retailer"), False
    if owner:
        return "manufacturer", False
    if not _alnum(manufacturer or ""):
        return "manufacturer", True
    name, words = _alnum(manufacturer), [_alnum(word) for word in re.split(r"\W+", manufacturer)]
    mine = name in _alnum(host) or any(len(word) >= 4 and word in _alnum(host) for word in words)
    return ("manufacturer" if mine else "retailer"), False


def _quote(row: dict, texts: dict[str, str] | None) -> str | None:
    """The row's quote: the cited cell's printed text (else `raw`), led by its row label when the cell lacks it."""
    cite = row.get("cite") or {}
    cell = " ".join(((texts or {}).get(cite.get("id")) or row.get("raw") or "").split())
    if not cell:
        return None
    label = " ".join((cite.get("row") or "").split())
    return f"{label} {cell}" if label and label.lower() not in cell.lower() else cell


def _printed_quote(row: dict) -> str | None:
    """The words an Option 2 row quoted, as the checker found them: an html grounding's text quote, else the
    proposal's quote."""
    grounding = row.get("grounding") or []
    for item in grounding if isinstance(grounding, list) else [grounding]:
        exact = ((item or {}).get("html") or {}).get("text_quote", {}).get("exact") if isinstance(item, dict) else None
        if exact:
            return " ".join(exact.split())
    quote = (row.get("proposed") or {}).get("quote")
    return " ".join(quote.split()) if isinstance(quote, str) and quote.strip() else None


def _page(row: dict) -> int | None:
    grounding = row.get("grounding") or []
    grounding = grounding if isinstance(grounding, list) else [grounding]
    page = next((g.get("page") for g in grounding if isinstance(g, dict) and isinstance(g.get("page"), int)), None)
    return page


def _column_names(rows: list[dict]) -> dict[str, str]:
    """{column header as cited: the name a note gives it}, only when the rows come from more than one column (a
    variant table), else {}. WHY the shared leading headers are cut: Markdownify cites a column as its whole header
    path ('GIM4305-10 / Y / GDZ34'); the note needs only what tells the columns apart ('GDZ34')."""
    columns = {" ".join(((row.get("cite") or {}).get("column") or "").split()) for row in rows} - {""}
    if len(columns) < 2:
        return {}
    paths = {column: column.split(" / ") for column in columns}
    shared = 0
    while all(len(path) > shared + 1 for path in paths.values()) and len({path[shared] for path in paths.values()}) == 1:
        shared += 1
    return {column: " / ".join(path[shared:]) for column, path in paths.items()}


def as_spec(rows: list[dict], *, source_url: str | None, sha256: str | None, retrieved_at: str | None = None,
            manufacturer: str | None = None, paged: bool = False, texts: dict[str, str] | None = None,
            makers: dict[str, dict] | None = None, wheres: dict | None = None) -> str:
    """One `    "key": Spec(value, "unit", source_url=…, source_kind=…, raw=…, quote=…, page=…, note=…),` line per
    row, ready to paste inside `specs={...}`; "" when there are no rows.

    - `texts`: the printed text of each cited cell or block, by cite id (the bundle's), for the quote.
    - `paged`: the source is pages (a PDF or image), so `page` means something; a web page has none.
    - the note carries, in order: the column the value came from (only when the rows came from more than one column of
      a table, i.e. a variant table), the row's condition, a reviewer's note, then `captured <day> sha256 <12 hex>`.
    - a key given twice keeps its first line; later ones are commented out, since a dict literal would drop them
      silently.
    - `source_kind` is `manufacturer` or `retailer` (`source_kind`, judged by robotparts' makers.toml, or `makers`);
      when it had to assume `manufacturer`, the block starts with a `# TODO` comment saying so.
    - `wheres`: {row id: locate.Where}; the selector goes in the note (`where page=1&xywh=…`), before the capture
      date. WHY the note and not `at=`: robotparts' `Spec.to_dict()` leaves `at` out of the catalogue JSON (it is a
      source file's field, PEP 0012), so a catalogue part would publish its values with no location.
    """
    if not rows:
        return ""
    kind, assumed = source_kind(source_url, manufacturer, makers)
    names = _column_names(rows)
    captured = " ".join(part for part in (f"captured {retrieved_at[:10]}" if retrieved_at else "",
                                          f"sha256 {sha256[:12]}" if sha256 else "") if part)
    lines = []
    if assumed:
        lines.append(f'    # TODO: source_kind "manufacturer" is a guess (no maker name is known for this source); '
                     f'use "retailer" if this is a shop page')
    seen: set[str] = set()
    for row in rows:
        column = names.get(" ".join(((row.get("cite") or {}).get("column") or "").split()))
        found = (wheres or {}).get(row.get("id"))
        where_note = ""
        if found is not None and found.selector:
            where_note = f"where {found.selector}" + (f" ({found.note})" if found.note else "")
        note = "; ".join(part for part in (f"{column} column" if column else "", row.get("condition") or "",
                                           row.get("note") or "", where_note, captured) if part)
        quote = _quote(row, texts)
        page = _page(row) if paged else None
        arguments = [_value(row.get("value")), _text(row.get("unit") or ""), f"source_url={_text(source_url or '')}",
                     f"source_kind={_text(kind)}"]
        if row.get("raw"):
            arguments.append(f"raw={_text(row['raw'])}")
        if quote:
            arguments.append(f"quote={_text(quote)}")
        if page is not None:
            arguments.append(f"page={page}")
        if note:
            arguments.append(f"note={_text(note)}")
        line = f"{_text(row['key'])}: Spec({', '.join(arguments)}),"
        if row["key"] in seen:
            lines.append(f"    # duplicate key, pick one: {line}")
        else:
            seen.add(row["key"])
            lines.append(f"    {line}")
    return "\n".join(lines) + "\n"


# --- the source-file form (robotparts.datasheet: Datasheet(source, key=Spec(..., at=<selector>))) ----------------------

DATASHEET_MODULE = "robotparts.datasheet"
# A Datasheet's own attributes: a spec under one of these names would be shadowed by it (robotparts datasheet.py).
RESERVED = frozenset({"specs", "source", "sources", "prefer", "picks", "why", "reasons"})

# Each selector's leading arguments, written positionally as Zach writes them (`PageBox(1, .2218, .2188, .0621, .0124)`,
# `TextQuote("CAN H", prefix="Yellow: -,")`); every other field is a keyword, and only when it is not its default.
_POSITIONAL = {"TextQuote": ("exact",), "TextPosition": ("start", "end"), "PageBox": ("page", "x", "y", "w", "h"),
               "Page": ("page",), "XPath": ("path",), "Css": ("selector",), "TableCell": ("row", "col"), "Note": ()}


def _fraction(value: float, compact) -> str:
    """The shortest decimal (`.2218`, `0` and `1` as they are) that `compact` reads as `value` does. WHY short: a
    source file is read by a person; nine places of a page fraction is noise, and the round-trip test pins that no
    shortening moves the box."""
    target = compact(value)
    for places in range(1, 10):
        text = f"{round(value, places):.{places}f}".rstrip("0").rstrip(".")
        if compact(float(text)) == target:
            break
    else:
        text = repr(value)
    if text.startswith("0."):
        text = text[1:]
    elif text.startswith("-0."):
        text = "-" + text[2:]
    return text if text not in ("", "-0") else "0"


def selector_literal(selector) -> str:
    """A source_capture selector as the Python that builds it: `PageBox(1, .2218, .2188, .0621, .0124)`,
    `TextQuote("CAN H", prefix="Yellow: -,")`. Its `compact()` equals the selector's (the round-trip test)."""
    name = type(selector).__name__
    positional = _POSITIONAL.get(name, ())
    defaults = {item.name: item.default for item in dataclasses.fields(selector)}

    def literal(field: str, value) -> str:
        if isinstance(value, float):
            # WHY the box's own compact form is the judge: x 0.22184 and 0.2218 are one box if they print the same
            return _fraction(value, lambda number: format(round(number, 9) * 100, ".7f").rstrip("0").rstrip("."))
        if isinstance(value, str):
            return _text(value)
        return repr(value)

    arguments = [literal(field, getattr(selector, field)) for field in positional]
    for item in dataclasses.fields(selector):
        value = getattr(selector, item.name)
        if item.name in positional or value == defaults[item.name]:
            continue
        arguments.append(f"{item.name}={literal(item.name, value)}")
    return f"{name}({', '.join(arguments)})"


def keyword_of(key: str) -> str:
    """A field key as a Python keyword for `Datasheet(...)`: a field key (`peak_torque`) as it is; an open-mode label
    (`spec.Noise level (A)`) in lower snake case (`noise_level_a`). The printed label stays in `raw=`."""
    bare = key[len("spec."):] if key.startswith("spec.") else key
    if not (bare.isidentifier() and not bare.startswith("_")):
        bare = re.sub(r"[^0-9a-z]+", "_", bare.lower()).strip("_") or "spec"
        if bare[0].isdigit():
            bare = f"spec_{bare}"
    return f"{bare}_" if iskeyword(bare) or bare in RESERVED else bare


def file_name(source_url: str | None, manufacturer: str | None, media_type: str | None) -> str:
    """A name for the source's pair of files (`<name>.py` beside `<name>.<ext>`), robotparts' pattern: who printed it,
    then what it is (`steadywin_page`, `aifitlab_page`, `meanwell_datasheet`)."""
    host = urlsplit(source_url or "").hostname if (source_url or "").startswith(("http://", "https://")) else None
    who = ""
    if host:
        parts = [part for part in host.lower().split(".") if part not in ("www", "en", "m", "shop", "store")]
        who = parts[-2] if len(parts) >= 2 else (parts[0] if parts else "")
    who = re.sub(r"[^a-z0-9]+", "_", (who or manufacturer or "source").lower()).strip("_") or "source"
    what = "page" if (media_type or "").startswith("text/html") else \
        "image" if (media_type or "").startswith("image/") else "datasheet"
    name = f"{who}_{what}"
    return name if name[0].isalpha() else f"source_{name}"


def read_selector(node: ast.expr):
    """An `at=` literal (`PageBox(1, .2218, ...)`) parsed back to its source_capture selector, without running the
    file: only a call to a selector type with literal arguments is read; anything else raises ValueError."""
    types = {kind.__name__: kind for kind in SELECTORS}
    if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in types):
        raise ValueError(f"not a source_capture selector: {ast.unparse(node)}")
    return types[node.func.id](*(ast.literal_eval(arg) for arg in node.args),
                               **{k.arg: ast.literal_eval(k.value) for k in node.keywords})


def specs_of(text: str) -> dict[str, ast.Call]:
    """{key: the `Spec(...)` call} of every keyword of a source file's `datasheet = Datasheet(...)`, read from its text
    (no imports run): what a test or the bridge demo reads a pasted file by."""
    out = {}
    for node in ast.parse(text).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "datasheet" for t in node.targets) \
                and isinstance(node.value, ast.Call):
            out.update({k.arg: k.value for k in node.value.keywords
                        if k.arg and isinstance(k.value, ast.Call) and getattr(k.value.func, "id", None) == "Spec"})
    return out


def ats_of(text: str) -> dict[str, str]:
    """{key: the compact selector of its `at=`} for every Spec in a source file's datasheet that has one."""
    out = {}
    for key, call in specs_of(text).items():
        at = next((k.value for k in call.keywords if k.arg == "at"), None)
        if at is not None:
            out[key] = read_selector(at).compact()
    return out


MATCH_NOTES = {"loose": "kept at match=loose: a label near it, not bound to it",
               "value_only": "kept at match=value_only: printed, its label not checked"}


def as_stated(rows: list[dict], *, source_url: str | None, sha256: str | None, retrieved_at: str | None = None,
              manufacturer: str | None = None, model: str | None = None, media_type: str | None = None,
              name: str | None = None, extension: str | None = None, wheres: dict | None = None,
              extractor: dict | None = None, makers: dict[str, dict] | None = None, empty: bool = False) -> str:
    """A whole robotparts.datasheet source file for the kept `rows`, ready to save as `sources/<name>.py` beside the raw
    file `<name><extension>` (the bundle's `source.<ext>`, the bytes `sha256` pins); "" when there are no rows.

    - always `datasheet = Datasheet(key=Spec(value, unit, src=src, raw=..., at=..., note=...), ...)`, one keyword per
      key (`keyword_of`), never a model type and never `extra=`. WHY (Zach, 2026-12-10): "the datasheet should be type
      Datasheet. and it just holds free form spec. you shouldn't directly fill in the Bldc motor from here. thats a
      later step" -- robot_models' `<Type>.from_part` binds it; and "A datasheet should just be a bunch of
      specifications ... Each Spec, carries it source" (robotparts PEP 0012, revised again 2026-12-10).
    - `wheres`: {row id: locate.Where}. `at=` is its selector as the constructor that builds it (`selector_literal`):
      `PageBox(...)`, `TextQuote(...)`, ...; the file imports from source_capture only the selector types it uses. A
      value marked by its OCR line or its cell only says so in its note; one with no location has no `at`, and its
      note says why.
    - `raw=` is the label the checker read, as the source prints it (`cite.label`); an open-mode label key made into a
      keyword keeps its printed label there when the cite has none; a value whose label is inside its own sentence
      has none. The unit is left out when there is none.
    - a key given twice (after `keyword_of`) keeps its first line; later ones are commented out, as in `as_spec`.
    - `empty`: with no rows, still the whole file, with an empty `Datasheet()` (`extract_datasheet`'s answer when
      the checker kept nothing), instead of "".
    """
    if not rows and not empty:
        return ""
    kind, assumed = source_kind(source_url, manufacturer, makers)
    name = name or file_name(source_url, manufacturer, media_type)
    extension = extension or ""
    names = _column_names(rows)
    web = (source_url or "").startswith(("http://", "https://"))
    host = urlsplit(source_url).hostname if web else None
    what = "web page" if (media_type or "").startswith("text/html") else \
        "image" if (media_type or "").startswith("image/") else "PDF" if media_type == "application/pdf" else "file"
    subject = " ".join(filter(None, (manufacturer, model))) or "this part"
    title = f"{subject} — {what}" + (f" ({host})" if host else "")
    tool = extractor or {}
    by = " ".join(filter(None, (tool.get("tool") or "datasheet-extractor", tool.get("version"))))
    read_with = f" ({tool['model']})" if tool.get("model") else ""
    about = (f"Read by {by}{read_with}: every value checked against the source by its checker and not rejected in "
             f"review (the Sources app's Copy as Spec). Each `at` marks the words that print the value in "
             f"{name}{extension}, the file the sha256 below pins (a source_capture selector); a value marked only by "
             f"its line or cell says so in its note.")
    specs, seen, used = [], set(), set()
    for row in rows:
        key = row["key"]
        column = names.get(" ".join(((row.get("cite") or {}).get("column") or "").split()))
        found = (wheres or {}).get(row.get("id"))
        notes = [f"{column} column" if column else "", row.get("condition") or "", row.get("note") or "",
                 found.note if found is not None and found.note else ""]
        # WHY say it in the file (docs/peps/0003-optional-fields-and-match.md): a value kept below match="label" was
        # not tied to its label by the binding rule, and whoever reads the Spec later must be able to tell
        notes.append(MATCH_NOTES.get(row.get("match"), ""))
        value = row.get("value")
        unit = row.get("unit")
        keyword = keyword_of(key)
        bare = key[len("spec."):] if key.startswith("spec.") else key
        # WHY the quote next (2026-12-11): Option 2 cites no cell, only the words it quoted ("Mass: 2.5g"), which the
        # checker found in the source; they are what the source prints for the value, so they are its `raw`
        label = (row.get("cite") or {}).get("label") or _printed_quote(row) or (bare if keyword != bare else None)
        arguments = [_value(value)] + ([_text(unit)] if unit else []) + ["src=src"]
        if label:
            arguments.append(f"raw={_text(label)}")
        if found is not None and found.selector:
            selector = parse_selector(found.selector)
            used.add(type(selector).__name__)
            arguments.append(f"at={selector_literal(selector)}")
        note = "; ".join(part for part in notes if part)
        if note:
            arguments.append(f"note={_text(note)}")
        lead = "# duplicate key, pick one: " if keyword in seen else ""
        seen.add(keyword)
        specs.extend(_wrapped(f"{lead}{keyword}=Spec(", arguments, "),"))
    lines = ['"""' + f"{subject}, as the {what}" + (f" on {host}" if host else "") + " prints it.", "",
             *textwrap.wrap(about, 116), '"""']
    lines.append("from robotparts import Spec")
    lines.append(f"from {DATASHEET_MODULE} import Datasheet, Source")
    if used:
        lines.append(f"from source_capture import {', '.join(sorted(used))}")
    lines += ["", "src = Source(", f"    {_text(title)},"]
    if assumed:
        lines.append('    # TODO: "manufacturer" is a guess (no maker name is known for this source); "retailer" '
                     "if this is a shop page")
    lines.append(f"    kind={_text(kind)},")
    lines.append(f"    role={_text('product_page' if what == 'web page' else 'datasheet')},")
    if web:
        lines.append(f"    url={_text(source_url)},")
    lines.append(f"    file={_text(name + extension)},")
    if sha256:
        lines.append(f"    sha256={_text(sha256)},")
    if retrieved_at:
        lines.append(f"    read_on={_text(retrieved_at[:10])},")
    lines += [")", ""]
    # WHY `datasheet =` (Zach, 2026-12-10): a source file holds its Source and the incomplete datasheet it states;
    # WHY `src=src` on every Spec and no positional on Datasheet (robotparts PEP 0012, revised a fourth time): every
    # Spec carries its own source; the loader and literal checker refuse the older `Datasheet(source, ...)` form
    lines.append("datasheet = Datasheet(")
    lines += [f"    {line}" for line in specs]
    lines.append(")")
    return "\n".join(lines) + "\n"


def _wrapped(opening: str, arguments: list[str], closing: str, width: int = 116) -> list[str]:
    """`opening` + the arguments + `closing`, on one line when it fits in `width`, else broken between arguments with
    each continuation lined up under the first argument, as Zach's own source files are."""
    one = opening + ", ".join(arguments) + closing
    if len(one) <= width or len(arguments) < 2:
        return [one]
    # a commented-out duplicate stays commented on every line
    indent = ("#" + " " * (len(opening) - 1)) if opening.startswith("#") else " " * len(opening)
    lines, current = [], opening + arguments[0]
    for argument in arguments[1:]:
        if len(current) + 2 + len(argument) <= width:
            current += ", " + argument
        else:
            lines.append(current + ",")
            current = indent + argument
    lines.append(current + closing)
    return lines
