"""Pictures of a read, drawn by source-highlighter (the `show` extra): never hand-made plots.

    result.highlight()                       # ExtractedDatasheet: every kept value marked on its source
    labels(source, ACTUATOR, bundle)         # every place a field list's labels are printed on a sheet

and the docs gallery's image scraper (mkdocs.yml `image_scrapers: [matplotlib, datasheet_extractor.show]`): every
`Highlighted` an example makes is drawn into its page, cropped to its marks.

WHY (Zach, 2026-12-10): "You should have helper functions for all of this standard plotting. we don't need to see all
of this matplotlib code", and example 03 "should be using source highlighter to show the results, instead you did your
own custom viz". WHY the scraper lives here and not in source-highlighter: that package is not this repo's to change;
it belongs there (as `source_highlighter._get_sg_image_scraper`) once it grows one.
"""

from __future__ import annotations

import pathlib
import re

from . import locate, option1
from .fields import Field

MARGIN = 0.06          # of the page, around the marks a gallery picture is cropped to
CARD = 1.6             # a gallery card's width / height


def labels(source, fields: tuple[Field, ...], bundle, style=None, **options):
    """Every place `fields`' labels are printed on `source` (one mark per block or cell that prints one), as a
    source_highlighter `Highlighted`. `bundle`: the source's Markdownify bundle (a folder), whose words say where."""
    bundle = option1.Bundle.load(pathlib.Path(bundle))
    found = []
    for block in bundle.index["blocks"]:
        if block["type"] in option1.UNCITABLE:
            continue
        text = bundle.printed(block)
        hits = [match for field in fields for pattern in field.patterns + field.marks
                for match in [re.search(pattern, text, re.IGNORECASE)] if match]
        if not hits:
            continue
        hit = max(hits, key=lambda match: len(match.group(0)))      # 'gear ratio', not the 'ratio' inside it
        located = locate.locate(bundle, block, hit.group(0))
        found.append(locate.selector(located.words, located.quote_checked).selector if located.words
                     else locate.cell_selector(block.get("grounding")))
    return source.highlight([at for at in found if at], style, **options)


# -- the docs gallery ---------------------------------------------------------------------------------------------------

_drawn: dict[str, set[int]] = {}


def _get_sg_image_scraper():
    """mkdocs-gallery's hook (`image_scrapers: [datasheet_extractor.show]`)."""
    return scrape


def scrape(block, script) -> str:
    """Draw every `Highlighted` the example has made since the last block into the gallery's images."""
    from mkdocs_gallery.scrapers import figure_md_or_html
    from source_highlighter import Highlighted

    seen = _drawn.setdefault(str(script.src_py_file), set())
    paths = []
    for value in list(script.run_vars.example_globals.values()):
        if isinstance(value, Highlighted) and id(value) not in seen:
            seen.add(id(value))
            path = pathlib.Path(next(script.run_vars.image_path_iterator))
            draw(value, path)
            paths.append(path)
    return figure_md_or_html(paths, script) if paths else ""


def image(highlighted):
    """`highlighted` as the PIL Image the gallery shows: drawn by `draw`, cropped to its marks."""
    import tempfile

    from PIL import Image

    with tempfile.TemporaryDirectory() as folder:
        path = draw(highlighted, pathlib.Path(folder) / "picture.png")
        with Image.open(path) as drawn:
            return drawn.copy()


def draw(highlighted, path: pathlib.Path) -> pathlib.Path:
    """`highlighted` saved as one PNG at `path`, cropped to its marks (plus MARGIN) at about a card's shape, so a
    value's box is big enough to see; the whole page when nothing was marked."""
    from PIL import Image

    result = highlighted.save(path)
    first = pathlib.Path(result.outputs[0])
    if first != path:
        first.replace(path)
    page = min((mark.page for mark in result.marks), default=None)
    rects = [mark.rect for mark in result.marks if mark.page == page]
    if not rects:
        return path
    image = Image.open(path)
    width, height = image.size
    margin = MARGIN * max(width, height)
    x0, y0 = min(r.x0 for r in rects) - margin, min(r.y0 for r in rects) - margin
    x1, y1 = max(r.x1 for r in rects) + margin, max(r.y1 for r in rects) + margin
    if (x1 - x0) < CARD * (y1 - y0):                   # widen (or heighten) about the centre to a card's shape
        grow = (CARD * (y1 - y0) - (x1 - x0)) / 2
        x0, x1 = x0 - grow, x1 + grow
    else:
        grow = ((x1 - x0) / CARD - (y1 - y0)) / 2
        y0, y1 = y0 - grow, y1 + grow
    box = (max(0, round(x0)), max(0, round(y0)), min(width, round(x1)), min(height, round(y1)))
    image.crop(box).save(path)
    return path
