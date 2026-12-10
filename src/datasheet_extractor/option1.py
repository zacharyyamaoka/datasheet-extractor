"""Option 1: the raw source through Markdownify, then the model cites block and cell ids, and code checks them.

The model sees `document.md` with every block and table cell tagged by its index.json id, and returns
`{key, value, unit, raw, condition, id}`. Code, not the model, then:

1. finds the id in index.json (a closed set: the model cannot point at nothing) and refuses a whole table, a figure
   or a block Markdownify did not convert;
2. checks `raw` is inside the cited block's or cell's own text, and `value` is printed in `raw` as a number of its
   own (no conversion), at its key's place in the cell ('Ø51×24.5' is diameter × length, '18–52 V' a range);
3. for a table cell, reads the row header and the column header from the index's row/col grid — never from the
   model — and requires one of them to carry one of the field's labels, the unit to be printed at the number or in
   that header, and, in a table with one column (or row) per model, the other header to name `--part-model`;
4. for a prose block, holds the block's own text to robotparts' binding rule (bind.py): the label sits right before
   the number (or right after it, in prose) with no other number or quantity between them;
5. copies the grounding from index.json.

WHY cite ids (research note 2026-10-29 `2-grounding.md`): a quote grounds a string, not a table relation; in a
comparison table the model's header (which model) sits rows above the number, and small models pick the right
column only 30% of the time against 72% for the row. So the model names the cell and code names the column.

WHY the tag is `⟦id⟧` at the start of each block's and cell's range: the id is the very string index.json and
values.json carry, so no alias table can drift; the brackets never occur in a datasheet, so the checker strips them
unambiguously and the model cannot mistake them for source text; and one tag per cell keeps a GFM row on one line,
so the model still reads the table as a table.
"""

from __future__ import annotations

import dataclasses
import hashlib
import html
import json
import pathlib
import re
import subprocess
import time

from . import bind
from .fields import (Field, by_key, check_match, label_found, loose_label_found, sheet_field, unit_found,
                     unit_only)
from .values import Verdict, cross_check, normal, parse_value, squash, value_problems

MARKDOWNIFY = pathlib.Path("/home/bam/markdownify")
TAG_OPEN, TAG_CLOSE = "⟦", "⟧"
UNCITABLE = {"table", "figure", "plot", "diagram"}

# A cell that states a value: it starts with a number (after a sign, a comparison or a diameter mark).
_VALUE_CELL = re.compile(r"^[\s≤≥<>~≈±+\-−]*[" + bind.DIAMETER_MARKS + r"]?\s*\d")
# A model name that starts with a digit: the whole cell is one word, digits then two or more capitals glued to a digit
# ('60ASM200-1024C/2500C', '86HS45'). WHY: JMC's selection list has one row per model; read as a value cell, its
# model column was no header column, so no row had a label and the checker could not tell which model a row owns.
# A unit glued to its number ('48VDC', '150mVp-p', '24VAC/48VAC') never has a digit right after its capitals.
_MODEL_NAME = re.compile(r"^\d+[A-Z]{2,}\d[\w.\-/]*$")
# A model designation: one to three letters (and maybe a dash and two more) then a digit ('KM80-9', 'AK10-9',
# 'AKE40-6', 'V3.0', 'KV60', 'DM-J8009-2EC'). WHY not any word with a digit: a footnote marker glued to a label
# ('Rated torque2', 'Peak torque1') is a label, and stripping it as a designation hid the label.
_DESIGNATION = re.compile(r"(?<![\w.\-/])[A-Za-z]{1,3}(?:-?[A-Za-z]{1,2})?\d[\w.\-]*")
# A label-only block right before a value-only block ('Peak Torque' then '19.94Nm', two paragraphs): its row label.
MAX_LABEL_BLOCK = 60
# `Bundle.label_left_of`: two blocks are on one line when their boxes overlap vertically by half the shorter height; a
# label ends at most LINE_SLACK past the value's left edge (OCR boxes touch) and at most MAX_LABEL_GAP before it.
SAME_LINE = 0.5
LINE_SLACK = 0.002
MAX_LABEL_GAP = 0.15


def _single_box(block: dict) -> tuple[int, list[float]] | None:
    """(page, [x0, y0, x1, y1]) of a block grounded on exactly one box, else None."""
    grounding = block.get("grounding") or []
    if len(grounding) != 1 or not isinstance(grounding[0], dict):
        return None
    box, page = grounding[0].get("box"), grounding[0].get("page")
    if not (isinstance(box, list) and len(box) == 4 and isinstance(page, int)):
        return None
    return page, box


# A one-page PDF whose text layer holds fewer words than this prints its words as outlines (vector art: a CAD drawing
# exported with text as curves), and is read as its page image instead (`run_markdownify`).
SPARSE_TEXT_WORDS = 30
RENDER_DPI = 300


def _text_layer_words(pdf: pathlib.Path) -> tuple[int, int]:
    """(pages, words in the text layer), by pdfinfo + pdftotext."""
    info = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True, check=False).stdout
    pages = int(re.search(r"^Pages:\s+(\d+)", info, re.M).group(1)) if re.search(r"^Pages:\s+\d+", info, re.M) else 0
    text = subprocess.run(["pdftotext", str(pdf), "-"], capture_output=True, text=True, check=False).stdout
    return pages, len(text.split())


def _images(pdf: pathlib.Path) -> int:
    """How many raster images the PDF draws (`pdfimages -list`)."""
    listing = subprocess.run(["pdfimages", "-list", str(pdf)], capture_output=True, text=True, check=False).stdout
    return sum(1 for line in listing.splitlines()[2:] if line.strip())


def outlined_pdf(source: pathlib.Path) -> bool:
    """A one-page PDF that prints its words as pictures: its text layer holds almost none (SPARSE_TEXT_WORDS) and it
    draws raster images. WHY both: a short born-digital page (a two-line synthetic sheet) is sparse too, and its text
    layer is its text; only a page that also draws pictures can be printing the rest of its words in them."""
    source = pathlib.Path(source)
    if not source.read_bytes()[:5].startswith(b"%PDF"):
        return False
    pages, words = _text_layer_words(source)
    return pages == 1 and words < SPARSE_TEXT_WORDS and _images(source) > 0


def render_page(pdf: pathlib.Path, png: pathlib.Path, dpi: int = RENDER_DPI) -> pathlib.Path:
    """Page 1 of `pdf` as a PNG at `dpi` (`pdftoppm -singlefile`): the same 0–1 page coordinates as the PDF."""
    png.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["pdftoppm", "-r", str(dpi), "-png", "-singlefile", "-f", "1", "-l", "1", str(pdf),
                    str(png.with_suffix(""))], check=True, capture_output=True)
    return png


def made_from(bundle_source: dict, sha256: str) -> bool:
    """The bundle (its source.json) was made from the bytes `sha256`: directly, or from a page image rendered from
    them (`rendered_from`)."""
    return bundle_source.get("sha256") == sha256 or (bundle_source.get("rendered_from") or {}).get("sha256") == sha256


def run_markdownify(source: pathlib.Path, bundle_dir: pathlib.Path) -> tuple[float, str]:
    """`uv run --directory /home/bam/markdownify markdownify <source> --out <bundle_dir>`: (seconds, stderr tail).

    A one-page PDF whose words are outlines (`outlined_pdf`) goes through as its page image, rendered at RENDER_DPI,
    and the bundle's source.json says so: `rendered_from: {sha256, media_type, page, dpi}` of the PDF.
    WHY (2026-12-10, JMC's 60ASM400 drawing): its text layer is three dimension labels; Markdownify's PDF path reads
    the text layer only (OCR is off for a born-digital PDF), so the whole specification block was missing from the
    bundle and Option 1 could cite nothing. Rendered, it is read like the same drawing's JPEG on the 200 W page: by
    OCR, checked against the OCR words, with `where` in the same page percentages."""
    start = time.time()
    source = pathlib.Path(source).resolve()
    rendered = None
    target = source
    if outlined_pdf(source):
        target = render_page(source, bundle_dir.parent / "rendered" / "page-1.png")
        rendered = {"sha256": hashlib.sha256(source.read_bytes()).hexdigest(), "media_type": "application/pdf",
                    "page": 1, "dpi": RENDER_DPI}
    run = subprocess.run(["uv", "run", "--directory", str(MARKDOWNIFY), "markdownify", str(target),
                          "--out", str(bundle_dir.resolve())], capture_output=True, text=True, check=False)
    seconds = time.time() - start
    (bundle_dir.parent / "markdownify-stderr.txt").write_text(run.stderr, encoding="utf-8")
    if run.returncode != 0 or not (bundle_dir / "index.json").is_file():
        raise RuntimeError(f"markdownify failed ({run.returncode}): {run.stderr[-600:]}")
    if rendered is not None:
        made = json.loads((bundle_dir / "source.json").read_text(encoding="utf-8"))
        made["rendered_from"] = rendered
        (bundle_dir / "source.json").write_text(json.dumps(made, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return round(seconds, 2), run.stdout.strip()


def plain(text: str) -> str:
    """A block's markdown as the words it prints: no HTML tags, no link targets, no escapes, no emphasis marks, and
    HTML entities read as the characters they print.
    WHY entities here, once: Markdownify writes a table with merged cells as an HTML <table>, so its cells carry
    '&#126;' for '~' and '&amp;' for '&' (LRS-350); a model may copy either spelling, both mean the same printed text,
    and every checker (Option 1, open mode) reads cell, block and raw text through this one function. Tags go first,
    so an entity's '<' is text, never the start of a tag."""
    text = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\\([^\w\s])", r"\1", text)
    text = text.replace("**", "").replace("`", "")
    text = re.sub(re.escape(TAG_OPEN) + r"[^" + re.escape(TAG_CLOSE) + r"]*" + re.escape(TAG_CLOSE), " ", text)
    return normal(html.unescape(text))


def is_value_cell(text: str) -> bool:
    """A cell's plain text states a value: it starts with a number, and is not a model name that starts with one."""
    return bool(_VALUE_CELL.match(text)) and not _MODEL_NAME.match(text)


@dataclasses.dataclass
class Bundle:
    directory: pathlib.Path
    markdown: str
    index: dict
    blocks: dict

    @classmethod
    def load(cls, directory: pathlib.Path) -> "Bundle":
        markdown = (directory / "document.md").read_text(encoding="utf-8")
        index = json.loads((directory / "index.json").read_text(encoding="utf-8"))
        return cls(directory, markdown, index, {block["id"]: block for block in index["blocks"]})

    def text(self, block: dict) -> str:
        span = block.get("range")
        return self.markdown[span["start"]:span["end"]] if span else ""

    def printed(self, block: dict) -> str:
        """The block's or cell's text as it prints (`plain` of its document.md range): what every check reads."""
        return plain(self.text(block))

    def label_before(self, block: dict) -> dict | None:
        """The block right before `block` in the markdown, when it is a short label with no number of its own."""
        prior = [b for b in self.index["blocks"] if b.get("range") and b["type"] in ("paragraph", "list_item", "heading")
                 and b["range"]["end"] <= block["range"]["start"]]
        if not prior:
            return None
        label = max(prior, key=lambda b: b["range"]["end"])
        text = self.printed(label)
        between = self.markdown[label["range"]["end"]:block["range"]["start"]]
        if len(text) > MAX_LABEL_BLOCK or re.search(r"\d", text) or between.strip():
            return None
        return label

    def label_left_of(self, block: dict) -> dict | None:
        """The block printed right before `block` on the same line of the page, when it is a short label with no
        number of its own: a spec table OCR'd as loose words ('额定电压Rated Voltage(V)' and, a cell to its right,
        '36'), where the markdown order is the OCR's reading order, not the table's.

        Read off the blocks' own boxes (index.json grounding): the nearest block whose box ends left of this one's,
        on the same page, overlapping it vertically by SAME_LINE of the shorter height, at most MAX_LABEL_GAP of the
        page width away. Any nearer block on that line (a label or not) ends the walk, so a value never takes the
        label of the cell before its neighbour.
        WHY (2026-12-10, JMC's drawings): their specification block is a ruled table drawn as vector art; Markdownify
        OCRs it into one paragraph per cell, and half the values (the right column's: inertia, resistance,
        inductance, back-EMF) follow other cells in the markdown, so `label_before` found no label for them."""
        own = _single_box(block)
        if own is None:
            return None
        page, (x0, y0, x1, y1) = own
        nearest, gap = None, None
        for other in self.index["blocks"]:
            if other is block or other["type"] not in ("paragraph", "list_item", "heading"):
                continue
            box = _single_box(other)
            if box is None or box[0] != page:
                continue
            ox0, oy0, ox1, oy1 = box[1]
            overlap = min(y1, oy1) - max(y0, oy0)
            if overlap < SAME_LINE * min(y1 - y0, oy1 - oy0) or ox1 > x0 + LINE_SLACK:
                continue
            distance = x0 - ox1
            if gap is None or distance < gap:
                nearest, gap = other, distance
        if nearest is None or gap > MAX_LABEL_GAP:
            return None
        text = self.printed(nearest)
        if len(text) > MAX_LABEL_BLOCK or re.search(r"\d", text):
            return None
        return nearest

    def page_lines(self) -> list[list[dict]]:
        """The blocks that sit side by side on one line of a page, left to right, for every line with two or more
        (blocks grounded on one box only; a block joins a line when its vertical middle is inside the line's first
        block and that block's middle is inside it, so one tall block, a border letter, never chains rows together).
        Top to bottom, page by page."""
        placed = sorted(((box[0], (box[1][1] + box[1][3]) / 2, box[1], block) for block in self.index["blocks"]
                         if block["type"] in ("paragraph", "list_item", "heading") and block.get("range")
                         for box in [_single_box(block)] if box is not None), key=lambda item: (item[0], item[1]))
        lines: list[list[tuple]] = []
        for page, _, box, block in placed:
            middle = (box[1] + box[3]) / 2
            line = next((line for line in reversed(lines[-8:]) if line[0][0] == page
                         and line[0][2][1] <= middle <= line[0][2][3]
                         and box[1] <= (line[0][2][1] + line[0][2][3]) / 2 <= box[3]), None)
            if line is not None:
                line.append((page, None, box, block))
                continue
            lines.append([(page, None, box, block)])
        return [[item[3] for item in sorted(line, key=lambda item: item[2][0])] for line in lines if len(line) > 1]

    def labels_near(self, block: dict) -> list[dict]:
        """The label-only blocks that may name `block`'s value: the one right before it in the markdown
        (`label_before`), then the one right before it on its line of the page (`label_left_of`)."""
        found = [self.label_before(block), self.label_left_of(block)]
        return [label for n, label in enumerate(found) if label is not None and label not in found[:n]]

    def neighbours(self, block: dict) -> list[dict]:
        """The text blocks (paragraph, list item, heading, table cell) right before and right after `block` in the
        markdown: match="loose"'s adjacent blocks."""
        texts = sorted((b for b in self.index["blocks"] if b.get("range")
                        and b["type"] in ("paragraph", "list_item", "heading", "table_cell")),
                       key=lambda b: (b["range"]["start"], b["range"]["end"]))
        at = next((n for n, b in enumerate(texts) if b["id"] == block["id"]), None)
        if at is None:
            return []
        return [texts[n] for n in (at - 1, at + 1) if 0 <= n < len(texts)]

    def table_of(self, cell_id: str) -> dict | None:
        return next((block for block in self.index["blocks"]
                     if block["type"] == "table" and cell_id in (block.get("children") or [])), None)

    def tagged(self) -> str:
        """document.md with `⟦id⟧ ` at the start of every block and cell range (outer blocks first)."""
        marks = sorted(((block["range"]["start"], -(block["range"]["end"] - block["range"]["start"]), block["id"])
                        for block in self.index["blocks"] if block.get("range")), key=lambda m: (m[0], m[1]))
        out, cursor = [], 0
        for start, _, block_id in marks:
            out.append(self.markdown[cursor:start])
            out.append(f"{TAG_OPEN}{block_id}{TAG_CLOSE} ")
            cursor = start
        out.append(self.markdown[cursor:])
        return "".join(out)


@dataclasses.dataclass
class Grid:
    """A table as index.json lays it out: (row, col) → cell, spans filled in."""
    cells: list[dict]
    texts: dict                   # cell id → plain text
    at: dict                      # (row, col) → cell
    header_rows: int
    header_cols: int

    @classmethod
    def of(cls, bundle: Bundle, table: dict) -> "Grid":
        cells = [bundle.blocks[child] for child in table.get("children") or [] if child in bundle.blocks]
        texts = {cell["id"]: bundle.printed(cell) for cell in cells}
        at = {}
        for cell in cells:
            for row in range(cell["row"], cell["row"] + cell.get("rowspan", 1)):
                for col in range(cell["col"], cell["col"] + cell.get("colspan", 1)):
                    at.setdefault((row, col), cell)
        rows = max((r for r, _ in at), default=-1) + 1
        cols = max((c for _, c in at), default=-1) + 1

        def is_value(cell):
            return is_value_cell(texts[cell["id"]])

        header_rows = 0
        for row in range(rows):
            line = [at[(row, col)] for col in range(cols) if (row, col) in at]
            if any(cell.get("kind") == "columnHeader" for cell in line) or \
                    (line and not any(is_value(cell) for cell in line if texts[cell["id"]])):
                header_rows = row + 1
            else:
                break
        header_rows = min(header_rows, rows - 1) if rows > 1 else 0
        header_cols = 0
        for col in range(cols):
            line = [at[(row, col)] for row in range(header_rows, rows) if (row, col) in at]
            if any(cell.get("kind") in ("rowHeader", "stubHead") for cell in line) or \
                    (line and not any(is_value(cell) for cell in line if texts[cell["id"]])):
                header_cols = col + 1
            else:
                break
        header_cols = min(header_cols, cols - 1) if cols > 1 else 0
        return cls(cells, texts, at, header_rows, header_cols)

    def _label_like(self, cell) -> bool:
        text = self.texts[cell["id"]]
        return bool(text) and not is_value_cell(text) and not unit_only(text)

    def own_label(self, cell: dict) -> str | None:
        """The nearest label-like cell to the left of `cell` in its row: its row label ('Weight g' in a two-pair
        row 'Weight g | 140 | Insulation Class | F', never the row's first label 'Size mm').
        WHY a cell that is only a unit is no label (SteadyWin's GIM4305-10: 'Nominal Voltage | V | 24 | 24'): a unit
        column sits between the label and the value, and the nearest non-value cell was the unit, so every row of the
        page read 'V', 'N.M', 'RPM' as its label and the checker dropped all of them. Only a unit is skipped, never a
        word: 'Noise' in 'Weight g | 140 | Noise | 60' still ends the walk, so the 60 is not the weight."""
        label = self.own_label_cell(cell)
        return self.texts[label["id"]] if label is not None else None

    def own_label_cell(self, cell: dict) -> dict | None:
        """The cell `own_label` reads, or None."""
        row, col = cell["row"], cell["col"]
        for c in range(col - 1, -1, -1):
            other = self.at.get((row, c))
            if other and other is not cell and self._label_like(other):
                return other
        return None

    def own_units(self, cell: dict) -> list[str]:
        """The unit cells of `cell`'s row that print its unit: those between it and its label on the left ('label |
        unit | value'), and the one right after it ('label | value | unit'). Whatever they print is read, not
        trusted: the unit must still be one of the field's and match what the cell says."""
        row, col = cell["row"], cell["col"]
        units = []
        for c in range(col - 1, -1, -1):
            other = self.at.get((row, c))
            if other is None or other is cell:
                continue
            if self._label_like(other):
                break
            if unit_only(self.texts[other["id"]]):
                units.append(self.texts[other["id"]])
        after = self.at.get((row, col + cell.get("colspan", 1)))
        if after is not None and unit_only(self.texts[after["id"]]):
            units.append(self.texts[after["id"]])
        return units

    def row_headers(self, cell: dict) -> list[str]:
        """Every row header of `cell`, read from the grid: its row's header columns and its own label. The model
        check reads all of them ('AK Series Robotic Actuator / AK10-9 V3.0 KV60')."""
        row, col = cell["row"], cell["col"]
        out = []
        for c in range(min(self.header_cols, col)):
            other = self.at.get((row, c))
            if other and self.texts[other["id"]] and self.texts[other["id"]] not in out:
                out.append(self.texts[other["id"]])
        own = self.own_label(cell)
        if own is not None and own not in out:
            out.append(own)
        return out

    def column_headers(self, cell: dict) -> list[str]:
        """The column header cells over `cell`, top-down (a merged 'Torque' over 'Rated')."""
        return [self.texts[other["id"]] for other in self.column_header_cells(cell)]

    def column_header_cells(self, cell: dict) -> list[dict]:
        """The cells `column_headers` reads, top-down."""
        out, seen = [], set()
        for col in range(cell["col"], cell["col"] + cell.get("colspan", 1)):
            for row in range(min(self.header_rows, cell["row"])):
                other = self.at.get((row, col))
                if other and other["id"] not in seen and self.texts[other["id"]]:
                    seen.add(other["id"])
                    out.append(other)
        return out

    def designations(self, axis: str) -> set[str]:
        """The distinct model designations along the model axis: the header row(s) across the columns
        (axis 'column') or the header column(s) down the rows (axis 'row')."""
        names = set()
        for (row, col), cell in self.at.items():
            if (axis == "column" and row < self.header_rows and col >= self.header_cols) or \
                    (axis == "row" and col < self.header_cols and row >= self.header_rows):
                text = self.texts[cell["id"]]
                names.update(_norm(m) for m in _DESIGNATION.findall(text))
                if _MODEL_NAME.match(text):
                    names.add(_norm(text))
        return names


def _norm(name: str) -> str:
    return re.sub(r"[^0-9a-z]", "", name.lower())


def model_named(part_model: str, texts: list[str]) -> bool:
    """`part_model` is named in one of `texts` as a whole designation ('AK80-6' is not inside 'AK80-64')."""
    words = [re.escape(word) for word in re.split(r"[\s\-]+", part_model.strip()) if word]
    pattern = r"(?<![a-z0-9])" + r"[\s\-]*".join(words) + r"(?![a-z0-9]|\.\d)"
    return any(re.search(pattern, text, re.IGNORECASE) for text in texts)


def _strip_designations(text: str) -> str:
    return _DESIGNATION.sub(" ", text)


def header_label(field: Field, texts: list[str]) -> str | None:
    """The header text (or merged-header path) that names the field, or None. A header that names another
    quantity besides the label ('Max Torque Density' is no peak torque) does not count; designations
    ('KV60' in 'AK10-9 V3.0 KV60') are not labels."""
    candidates = list(texts)
    if len(texts) > 1:
        candidates += [" ".join(texts), " ".join(reversed(texts))]
    for text in candidates:
        bare = _strip_designations(text)
        if not label_found(field, bare):
            continue
        rest = bare
        for pattern in field.patterns + field.marks:
            rest = re.sub(pattern, " ", rest, flags=re.IGNORECASE)
        rest = bind._strip_units(bind._strip_parens(rest))
        if bind._OTHER.search(rest):
            continue
        return text
    return None


def _cell_value_problems(field: Field, value, unit: str, condition: str, raw: str, label_text: str) -> list[str]:
    """The number's place in the cell and the unit printed at it (or in its header)."""
    text = plain(raw)
    for cell in bind.cells_in(text):
        for number in cell.numbers:
            if float(value) not in number.options:
                continue
            problem = bind._place_problem(field.key, number, cell, condition or "", text)
            if problem:
                return [problem]
            printed = sorted(cell.units[cell.numbers.index(number)])
            if field.key == "gear_ratio" or unit == "":
                return []
            if printed:
                return [] if unit in printed else [f"the number prints {printed[0]!r}, not the unit {unit!r}"]
            if unit_found(unit, label_text, field.sheet) or unit_found(unit, text, field.sheet):
                return []
            return [f"the unit {unit!r} is printed neither at the number nor in its header {label_text!r}"]
    return [f"no number of raw {raw!r} is {value!r}"]


def check_value(row: dict, fields: dict[str, Field], bundle: Bundle, part_model: str | None,
                grids: dict, match: str = "label", sheet: Field | None = None) -> Verdict:
    """One proposed value's verdict. `sheet`: the field a value outside the field list stands for
    (fields.sheet_field), checked in its place: its key and canonical unit replace the model's. `match`
    (fields.MATCHES) is how tightly its label must sit: "label" is the rule below; "loose" and "value_only" are
    `_loose` and the early return after the value checks."""
    key, printed = row.get("key"), str(row.get("value", "")).strip()
    unit, raw, condition = row.get("unit"), row.get("raw") or "", (row.get("condition") or "").strip() or None
    if sheet is not None:
        key, unit, fields = sheet.key, sheet.units[0], {**fields, sheet.key: sheet}
    block_id = (row.get("id") or "").strip()
    reasons: list[str] = []
    cite, grounding, value = {"id": block_id}, [], None
    field = fields.get(key)
    if field is None:
        return Verdict(str(key), printed, unit, raw, condition, cite, [], [f"{key!r} is not a requested field"], row)
    try:
        value = parse_value(printed, field)
    except ValueError as error:
        reasons.append(str(error))
    if unit not in field.units:
        reasons.append(f"unit {unit!r} is not one of {list(field.units)}")
    block = bundle.blocks.get(block_id)
    if block is None:
        reasons.append(f"{block_id!r} is not an id in index.json")
        return Verdict(key, value, unit, raw, condition, cite, [], reasons, row)
    grounding = block.get("grounding") or []
    if block["type"] in UNCITABLE:
        reasons.append(f"{block_id} is a whole {block['type']}; a value cites the cell or block that prints it")
    if block.get("represented") is False:
        reasons.append(f"{block_id} was not converted by Markdownify (represented: false)")
    own = bundle.printed(block)
    if not plain(raw):
        reasons.append("empty raw")
    elif plain(raw) not in own:
        reasons.append(f"raw {raw!r} is not inside {block_id}'s text {own[:120]!r}")
    if value is not None:
        reasons += value_problems(field, value, printed, plain(raw))
    if reasons or match == "value_only":
        # WHY value_only stops here (Zach, 2026-12-10: "how tightly to match"): the value is printed, in the cited
        # block, as a number of its own; nothing says which quantity it is, and the row says it was not asked
        return Verdict(key, value, unit, raw, condition, cite, grounding, reasons, row)
    if match == "loose":
        return _loose(field, key, value, unit, raw, condition, cite, grounding, row, block, bundle, part_model, grids)
    if field.is_text:
        if not label_found(field, own) and not label_found(field, plain(raw)):
            # WHY the label-only block before it too (2026-12-10, JMC's 17-bit drawing: 'Insulation Class' then 'F',
            # two cells of one row): a name is bound to its label the way a number is (`labels_near`), never by
            # the model's say-so alone.
            label = next((near for near in bundle.labels_near(block) if label_found(field, bundle.printed(near))),
                         None)
            if label is None:
                reasons.append(f"{block_id}'s text carries none of {key!r}'s labels, nor does a label-only block "
                               "right before it (in the text or on its line)")
            else:
                cite["label_id"] = label["id"]
                cite["row"] = bundle.printed(label)
                grounding = (label.get("grounding") or []) + grounding
        return Verdict(key, value, unit, raw, condition, cite, grounding, reasons, row)
    if block["type"] == "table_cell":
        table = bundle.table_of(block_id)
        if table is None:
            reasons.append(f"{block_id} belongs to no table in index.json")
            return Verdict(key, value, unit, raw, condition, cite, grounding, reasons, row)
        grid = grids.setdefault(table["id"], Grid.of(bundle, table))
        row_texts, col_texts = grid.row_headers(block), grid.column_headers(block)
        own_label = grid.own_label(block)
        cite.update({"row": " / ".join(row_texts) or None, "column": " / ".join(col_texts) or None})
        # WHY only the nearest label on the row axis: in 'Rated Torque N·m | 1.8 | Backlash arcmin | 9' the 9's
        # label is 'Backlash arcmin'; the row's first cell names the 1.8.
        on_row = header_label(field, [own_label]) if own_label else None
        on_col = header_label(field, col_texts)
        marked = any(re.search(mark, own) for mark in field.marks)
        # WHY the label's cells are named in the cite (`label_ids`): a source file Spec's `raw=` is the label as the
        # source prints it (locate.attach reads it from these cells), never the checker's normalised text
        header_cells = grid.column_header_cells(block)
        own_cell = grid.own_label_cell(block)
        if on_row is not None:
            label_text, model_axes = on_row, [("column", col_texts)]
            cite["label_ids"] = [own_cell["id"]]
        elif on_col is not None:
            label_text, model_axes = on_col, [("row", row_texts)]
            one = [other["id"] for other in header_cells if grid.texts[other["id"]] == on_col]
            cite["label_ids"] = one[:1] or [other["id"] for other in header_cells]
        elif marked or (own_label and col_texts and (header_label(field, [" ".join([own_label] + col_texts)])
                                                       or header_label(field, [" ".join(col_texts + [own_label])]))):
            # WHY: a diameter sign labels its own cell ('Ø51×24.5' in a 'Size mm' row), and a label split over both
            # headers ('Stall' row, 'Torque' column) is the cell's head n-grams, as Fonduer reads them. Either way
            # neither axis is spent on the label alone, so any axis that lists models must name this one.
            label_text = " ".join([own] + row_texts + col_texts)
            model_axes = [("row", row_texts), ("column", col_texts)]
            ids = ([own_cell["id"]] if own_cell else []) + ([] if marked else [other["id"] for other in header_cells])
            if ids:
                cite["label_ids"] = ids
        else:
            reasons.append(f"neither the row label {own_label!r} nor the column header "
                           f"{' / '.join(col_texts)!r} carries one of {key!r}'s labels")
            return Verdict(key, value, unit, raw, condition, cite, grounding, reasons, row)
        # WHY the unit cells of the row and the column headers too: the unit sits in its own column ('N.M' between
        # 'Stall Torque' and '3.82'), after the value, or in a header row of its own, not always in the label.
        reasons += _cell_value_problems(field, value, unit, condition, raw,
                                        " ".join([label_text] + grid.own_units(block) + col_texts))
        for model_axis, model_texts in model_axes:
            if len(grid.designations(model_axis)) < 2:
                continue
            cite["multi_model"] = True
            if not part_model:
                reasons.append(f"{table['id']} has one {model_axis} per model and no --part-model was given")
            elif not model_named(part_model, model_texts):
                reasons.append(f"{table['id']} has one {model_axis} per model, and this cell's {model_axis} header "
                               f"{' / '.join(model_texts)!r} does not name {part_model!r}")
        return Verdict(key, value, unit, raw, condition, cite, grounding, reasons, row)
    # A prose block: robotparts' binding rule on the block's own text.
    if not label_found(field, own):
        # WHY: a spec sheet laid out as label and value in two blocks ('Peak Torque', then '19.94Nm', as DEEP
        # Robotics' page prints it) is a definition list; its label is the label-only block right before it, in the
        # markdown or on its line of the page (an OCR'd table: `Bundle.label_left_of`). The pair is read as one
        # text, so the binding rule still holds (no other number between them).
        label = next((near for near in bundle.labels_near(block) if label_found(field, bundle.printed(near))), None)
        if label is None:
            reasons.append(f"{block_id}'s text carries none of {key!r}'s labels, nor does a label-only block "
                           "right before it (in the text or on its line)")
            return Verdict(key, value, unit, raw, condition, cite, grounding, reasons, row)
        cite["label_id"] = label["id"]
        cite["row"] = bundle.printed(label)
        own = cite["row"] + " " + own
        grounding = (label.get("grounding") or []) + grounding
    reasons += bind.read(key, value, unit, condition, plain(raw), own, None, tuple(fields.values()), None,
                         part_model).problems
    return Verdict(key, value, unit, raw, condition, cite, grounding, reasons, row)


def _loose(field: Field, key: str, value, unit: str, raw: str, condition: str | None, cite: dict, grounding: list,
           row: dict, block: dict, bundle: Bundle, part_model: str | None, grids: dict) -> Verdict:
    """match="loose": a label of the field (`loose_label_found`: any synonym, any case, inside a word too) anywhere in
    the value's own block, its label-only blocks (`labels_near`) or the blocks right before and after it
    (`neighbours`); for a table cell, anywhere in its row or its column headers. The unit, when it has one, printed
    in any of those; in a table with one column (or row) per model, the cell's other header still names the part.
    The binding rule (label right before the number, no other number between) is not applied."""
    reasons: list[str] = []
    own = bundle.printed(block)
    if block["type"] == "table_cell" and bundle.table_of(block["id"]) is not None:
        table = bundle.table_of(block["id"])
        grid = grids.setdefault(table["id"], Grid.of(bundle, table))
        row_texts, col_texts = grid.row_headers(block), grid.column_headers(block)
        cite.update({"row": " / ".join(row_texts) or None, "column": " / ".join(col_texts) or None})
        line = [grid.texts[other["id"]] for (r, _), other in sorted(grid.at.items()) if r == block["row"]
                and other is not block]
        on_row, on_col = any(loose_label_found(field, text) for text in line), \
            any(loose_label_found(field, text) for text in col_texts)
        if not (on_row or on_col or loose_label_found(field, own)):
            reasons.append(f"no label of {key!r} (any of {list(field.labels)[:4]}, loosely) in {block['id']}'s row "
                           f"{' | '.join(line)!r} or its column header {' / '.join(col_texts)!r}")
            return Verdict(key, value, unit, raw, condition, cite, grounding, reasons, row, match="loose")
        nearby = [own] + line + col_texts
        axes = [("column", col_texts)] if on_row and not on_col else [("row", row_texts)] if on_col and not on_row \
            else [("row", row_texts), ("column", col_texts)]
        for model_axis, model_texts in axes:
            if len(grid.designations(model_axis)) < 2:
                continue
            cite["multi_model"] = True
            if not part_model:
                reasons.append(f"{table['id']} has one {model_axis} per model and no --part-model was given")
            elif not model_named(part_model, model_texts):
                reasons.append(f"{table['id']} has one {model_axis} per model, and this cell's {model_axis} header "
                               f"{' / '.join(model_texts)!r} does not name {part_model!r}")
    else:
        near = bundle.labels_near(block) + [b for b in bundle.neighbours(block) if b not in bundle.labels_near(block)]
        named = next((b for b in near if loose_label_found(field, bundle.printed(b))), None)
        if not loose_label_found(field, own) and named is None:
            reasons.append(f"no label of {key!r} (any of {list(field.labels)[:4]}, loosely) in {block['id']}'s text "
                           "or the blocks right before and after it")
            return Verdict(key, value, unit, raw, condition, cite, grounding, reasons, row, match="loose")
        nearby = [own] + [bundle.printed(b) for b in near]
        if named is not None and not loose_label_found(field, own):
            cite["label_id"], cite["row"] = named["id"], bundle.printed(named)
    if unit and key != "gear_ratio" and not field.is_text and \
            not any(unit_found(unit, text, field.sheet) for text in [plain(raw)] + nearby):
        reasons.append(f"the unit {unit!r} is printed neither in raw {raw!r} nor near it")
    return Verdict(key, value, unit, raw, condition, cite, grounding, reasons, row, match="loose")


def check_part(row: dict | None, bundle: Bundle) -> dict | None:
    """The part's manufacturer or model as the source names it: raw must be inside the cited block."""
    if not row or not (row.get("value") or "").strip():
        return None
    block = bundle.blocks.get((row.get("id") or "").strip())
    reasons = []
    if block is None:
        reasons.append(f"{row.get('id')!r} is not an id in index.json")
    elif plain(row.get("raw") or "") not in bundle.printed(block) or not plain(row.get("raw") or ""):
        reasons.append(f"raw {row.get('raw')!r} is not inside {row.get('id')}'s text")
    elif normal(row["value"]).lower() not in plain(row.get("raw") or "").lower():
        reasons.append(f"value {row['value']!r} is not printed in raw {row.get('raw')!r}")
    return {"value": row["value"], "raw": row.get("raw"), "cite": {"id": row.get("id")},
            "grounding": block.get("grounding") if block else [], "verdict": "dropped" if reasons else "kept",
            "reasons": reasons}


def _verdict(row: dict, lookup: dict[str, Field], bundle: Bundle, part_model: str | None, grids: dict, match: str,
             unlisted: bool) -> Verdict:
    """`check_value` for a listed key; for any other key, with `unlisted`, against its `sheet_field`."""
    if row.get("key") in lookup or not unlisted:
        verdict = check_value(row, lookup, bundle, part_model, grids, match)
    else:
        sheet, why = sheet_field(row)
        if sheet is None:
            verdict = Verdict(str(row.get("key")), str(row.get("value", "")).strip(), row.get("unit"),
                              row.get("raw") or "", (row.get("condition") or "").strip() or None,
                              {"id": (row.get("id") or "").strip()}, [], [why], row)
        else:
            verdict = check_value(row, lookup, bundle, part_model, grids, match, sheet)
        verdict.unlisted = True
    verdict.match = match
    return verdict


SYSTEM_PROMPT = """You read manufacturers' datasheets. The datasheet below was converted to markdown, and every \
block and every table cell starts with its id in ⟦…⟧ brackets, e.g. "⟦table_cell-41⟧ 20 Nm". You point at values \
by id; a program then checks every one against the cited block or cell and throws away anything it cannot confirm. \
It reads a table cell's row and column headers itself, from the table's structure. So:

- Report only values the text states for EXACTLY the part named below. In a table with one column (or one row) per \
model, cite only the cell in this model's column (or row). When you cannot tell which model a value belongs to, leave \
it out.
- `id`: the id of the smallest block or table cell that prints the number. For a table value that is the cell \
holding the number — never the table, and never the row or column header cell.
- `raw`: the part of that block's or cell's text that states the value, copied verbatim without the ⟦…⟧ tag, e.g. \
"22Nm", "9:1", "Ф98*38.5", "18–52 V". In a cell, raw is text of that cell only.
- `value`: the number exactly as printed in `raw` (decimal point or comma as printed, no thousands separators added, \
no arithmetic, no unit conversion). A value in grams stays in grams.
- `unit`: the label from the key's list that names the unit the source uses for that number — printed in the cell, \
or in its row or column header.
- `condition`: a few words when a stated condition matters ("at 48 V", "upper bound (≤)", "with driver"), else "".
- Each key at most once. If the source gives one key at several conditions (24 V and 48 V), pick the one at the rated \
voltage and say the condition.
- When a key's definition does not match what the source means (a motor-side speed for an output-side key, a pole \
count for pole pairs), leave the key out. Leaving a value out is always better than a doubtful value.
- `part`: how the source names the part's manufacturer and model, each with the id of a block that prints it and \
the raw text; "" when the source does not say.
Reply with the JSON object only."""


def output_schema(fields: tuple[Field, ...], unlisted: bool = False) -> dict:
    """The reply's JSON schema. `unlisted` (or no fields): any key and any unit, and each value's printed `label`."""
    units = sorted({unit for field in fields for unit in field.units})
    named = {"type": "object", "additionalProperties": False, "required": ["value", "raw", "id"],
             "properties": {"value": {"type": "string"}, "raw": {"type": "string"}, "id": {"type": "string"}}}
    if unlisted or not fields:
        return open_schema(named, {"id": {"type": "string"}})
    return {
        "type": "object", "additionalProperties": False, "required": ["part", "values"],
        "properties": {
            "part": {"type": "object", "additionalProperties": False, "required": ["manufacturer", "model"],
                     "properties": {"manufacturer": named, "model": named}},
            "values": {"type": "array", "items": {
                "type": "object", "additionalProperties": False,
                "required": ["key", "value", "unit", "raw", "condition", "id"],
                "properties": {
                    "key": {"type": "string", "enum": [field.key for field in fields]},
                    "value": {"type": "string"},
                    "unit": {"type": "string", "enum": units},
                    "raw": {"type": "string"},
                    "condition": {"type": "string"},
                    "id": {"type": "string"},
                }}},
        }}


def open_schema(named: dict, where: dict) -> dict:
    """The reply schema of a read without a field list, or with `keep_unlisted`: `label` beside every value, `key` and
    `unit` free strings. `where` is the option's own location properties (Option 1 `id`; Option 2 `quote`, and `page`
    and `box` on images)."""
    value = {name: {"type": "string"} for name in ("key", "label", "value", "unit", "raw", "condition")}
    value.update(where)
    return {"type": "object", "additionalProperties": False, "required": ["part", "values"],
            "properties": {
                "part": {"type": "object", "additionalProperties": False, "required": ["manufacturer", "model"],
                         "properties": {"manufacturer": named, "model": named}},
                "values": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                                      "required": sorted(value), "properties": value}}}}


def open_prompt(fields: tuple[Field, ...]) -> list[str]:
    """The prompt's lines for reading values outside a field list: all of them (no fields), or the others beside the
    listed keys (`keep_unlisted`)."""
    from .fields import UNIT_FORMS
    units = ", ".join(repr(unit) for unit in UNIT_FORMS)
    if fields:
        lines = ["", "# Other values", "Beyond the keys above, also report every other value the source states for "
                 "this part, one row per value, under its own name. For a key above, `label` is \"\"."]
    else:
        lines = ["# What to read: everything the source states", "No field list: report EVERY value the source "
                 "states for this part (electrical, mechanical, thermal, environmental, interfaces, ratings), one "
                 "row per value."]
    return lines + [
        "- `label`: the value's name exactly as the source prints it beside the value: the row label or column "
        "header of its cell, or the words right before it (\"Rated Torque\", \"额定电压Rated Voltage(V)\"). A "
        "program checks it is printed there; a value with no printed name is left out.",
        "- `key`: that label in snake_case (\"rated_torque\"); for the two ends of a printed range, `<key>_min` and "
        "`<key>_max` (two rows).",
        f"- `unit`: one of these unit labels when it names the printed unit: {units}; else the unit exactly as "
        "printed; \"\" for none.",
        "- `value`: one number exactly as printed (no sign, no arithmetic, no unit conversion), or for a value that "
        "is a name (\"CAN\", \"IP54\"), the name as printed."]


def fields_prompt(fields: tuple[Field, ...]) -> list[str]:
    lines = []
    for field in fields:
        units = ", ".join(repr(unit) for unit in field.units)
        labels = ", ".join(repr(word) for word in field.labels[:8])
        what = field.guidance or field.definition
        definition = f" Definition: {field.definition}" if field.definition and field.guidance else ""
        if field.is_text:
            lines.append(f"- `{field.key}` — {what}.{definition} Labels: {labels}. `value` is a comma-separated list "
                         f"of these names: {', '.join(field.allowed)}; unit ''.")
        else:
            lines.append(f"- `{field.key}` — {what}.{definition} Labels: {labels}. Unit labels: {units}.")
    return lines


def build_prompt(bundle: Bundle, fields: tuple[Field, ...], part_model: str | None, unlisted: bool = False) -> str:
    """The prompt. `unlisted` (or no fields): the reading-without-a-list lines (`open_prompt`) too."""
    lines = ["# The part", f"- model: {part_model or 'the one this datasheet describes'}", ""]
    if fields:
        lines += ["# The keys (give only those the text states, in the unit labels listed)"]
        lines += fields_prompt(fields)
    if unlisted or not fields:
        lines += open_prompt(fields)
    lines += ["", "# The datasheet (markdown; ⟦id⟧ starts each block and table cell)", "", bundle.tagged()]
    from . import locate                          # WHY here: locate reads Bundle, so it imports this module
    if locate.ocr(bundle):
        # WHY (2026-12-10, JMC's drawings): an OCR'd page's markdown follows OCR's reading order, so a ruled table's
        # right column comes out as all its labels, then all its values ('Line Resistant (Ω)', 'Line Inductance
        # (mh)', …, '0.4', '0.7', '5.5'), and the model rightly left them out as unattributable. The page's own lines
        # say which value stands beside which label; the checker reads the same lines (`Bundle.label_left_of`).
        rows = bundle.page_lines()
        if rows:
            lines += ["", "# The page's lines (the page was OCR'd, so the markdown above follows OCR's reading order; "
                      "these are the blocks that sit side by side on one line of the page, left to right)", ""]
            lines += ["- " + " │ ".join(f"{TAG_OPEN}{block['id']}{TAG_CLOSE} {bundle.printed(block)}" for block in row)
                      for row in rows]
    return "\n".join(lines) + "\n"


def judge(output: dict | None, fields: tuple[Field, ...], bundle: Bundle, part_model: str | None, *,
          match: str = "label", unlisted: bool = False) -> tuple[list[Verdict], dict]:
    """Every proposed value's verdict, and the part's names. `unlisted` (or no fields at all): a value whose key is
    not in the field list is checked against the label the sheet prints beside it (`sheet_field`) instead of being
    dropped as not requested; `match` how tightly its label must sit (fields.MATCHES)."""
    check_match(match)
    rows = list((output or {}).get("values") or [])
    from . import locate                          # WHY here: locate reads Bundle, so it imports this module
    lookup, grids = by_key(fields), {}
    verdicts = [_verdict(row, lookup, bundle, part_model, grids, match, unlisted or not fields) for row in rows]
    cross_check(verdicts)
    locate.attach(verdicts, bundle)
    for verdict in verdicts:
        # a sheet value's printed label is its `raw=` in the source file when no label cell was read
        if verdict.unlisted and verdict.cite is not None and not verdict.cite.get("label"):
            verdict.cite["label"] = " ".join(str(verdict.proposed.get("label") or "").split()) or None
    part = (output or {}).get("part") or {}
    return verdicts, {"manufacturer": check_part(part.get("manufacturer"), bundle),
                      "model": check_part(part.get("model"), bundle)}
