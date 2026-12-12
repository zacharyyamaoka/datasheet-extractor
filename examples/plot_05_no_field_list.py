"""
05 · No field list, or one: as little or as specific as you want
================================================================

The field list is optional. With none, `extract_datasheet(source)` reads every value the sheet prints, each under the
sheet's own name (the printed label as a snake_case key), and keeps it only when that label is printed beside it.
With a list, it reads those keys, each checked against its own labels and synonyms (`keep_unlisted=True` keeps the
rest too). `match=` sets how tightly a label must sit: `"label"` (beside the value), `"loose"` (anywhere near it) or
`"value_only"` (the value just has to be printed); every drop keeps its reason.

Both reads replay real replies recorded for this PDF: with no list (claude-opus-5-5, 2026-12-10, `reply-open.json`)
and with the actuator list (`reply.json`).
"""

from pathlib import Path

from PIL import Image
from source_capture import Source

from datasheet_extractor import extract_datasheet, show
from datasheet_extractor.fields import ACTUATOR

CASE = Path("../tests/fixtures/bundles/12-full-datasheet-pdf")
source = Source.from_file(CASE / "source.pdf")

everything = extract_datasheet(source, part_model="KM45-10", bundle=CASE, reply=CASE / "reply-open.json")
print(everything.text[everything.text.index("datasheet = "):])

# %%
# With the list, the wiring line "Red: V+ (18-28 V)" is offered as `voltage_min` / `voltage_max`: no voltage label
# sits beside it, so only `match="value_only"` keeps it.
for match in ("label", "loose", "value_only"):
    listed = extract_datasheet(source, ACTUATOR, part_model="KM45-10", bundle=CASE, reply=CASE / "reply.json",
                               match=match)
    print(f"{match:<10} kept {len(listed.rows)}; dropped", [row["key"] for row in listed.dropped])

# %%
# Everything the sheet prints, each value boxed where it is printed.
picture = everything.highlight("box")

# %%
# The picture above as a PIL image (the PNG the gallery shows, cropped to its marks): its size in pixels.
page: Image.Image = show.image(picture)
print(page.size)
