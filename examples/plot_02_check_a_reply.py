"""
02 · Check a model's reply
==========================

The model proposes; code decides. For each value the model cites a block or table cell of the sheet, and the checker
keeps it only when that cell prints it, with one of the field's labels as its row or column header. Every row comes
back kept, or dropped with the reason. Here the reply is one recorded from a real Claude run (`reply=`), so nothing is
asked of a model.
"""

import json
from pathlib import Path

from PIL import Image
from source_capture import Source

from datasheet_extractor import extract_datasheet, show
from datasheet_extractor.fields import ACTUATOR

CASE = Path("../tests/fixtures/bundles/12-full-datasheet-pdf")      # a PDF, its Markdownify bundle, a recorded reply
source = Source.from_file(CASE / "source.pdf")

result = extract_datasheet(source, ACTUATOR, part_model="KM45-10", bundle=CASE, reply=CASE / "reply.json")
for row in result.rows:
    print(f"kept     {row['key']:<16} {row['value']} {row['unit']}")
for row in result.dropped:
    print(f"dropped  {row['key']:<16} {row['value']} {row['unit']}  ({row['reasons'][0]})")

# %%
# A forged reply — 99 V where the cell prints 24 V — is refused.
forged = json.loads((CASE / "reply.json").read_text())
forged["values"][0].update(value="99", raw="99 V")
print(extract_datasheet(source, ACTUATOR, part_model="KM45-10", bundle=CASE, reply=forged).dropped[0]["reasons"])

# %%
# Kept values in green; in red, where each dropped one was cited: the wiring list prints "18-28 V" with no voltage
# label beside it, so neither end of the range is kept.
verdicts = result.highlight("box", color="#2b8a3e", dropped=True)

# %%
# The picture above as a PIL image (the PNG the gallery shows, cropped to its marks): its size in pixels.
page: Image.Image = show.image(verdicts)
print(page.size)
