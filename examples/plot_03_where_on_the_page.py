"""
03 · Where each value is printed
================================

A kept value is first grounded on the cell or block it was cited from (`grounding`), then narrowed to the words that
print its `raw` (`raw_grounding`, from the bundle's word index, no model call). `locate.where` writes it as one
source_capture selector: `page=N&xywh=percent:x,y,w,h` on a PDF. Each red box is a
selector parsed back and drawn on the page render.
"""

import json
from pathlib import Path

import matplotlib.pyplot as plt
import pypdfium2
from matplotlib.patches import Rectangle
from source_capture import parse

from datasheet_extractor import fields, locate, option1

ROOT = next(d for d in (Path.cwd(), *Path.cwd().parents) if (d / "tests/fixtures/bundles").is_dir())
BUNDLES = ROOT / "tests/fixtures/bundles"   # committed Markdownify bundles + recorded replies
ACTUATOR = ROOT / "fields/actuator.json"

case = BUNDLES / "12-full-datasheet-pdf"
bundle = option1.Bundle.load(case)
reply = json.loads((case / "reply.json").read_text())
verdicts, _ = option1.judge(reply, fields.load(ACTUATOR), bundle, "KM45-10")
kept = [verdict for verdict in verdicts if verdict.kept]

pdf = pypdfium2.PdfDocument(str(case / "source.pdf"))
page = pdf[0].render(scale=4).to_pil()
pdf.close()
width, height = page.size

figure, axes = plt.subplots(figsize=(6.4, 4), dpi=125)   # 16:10, the shape of a gallery card
axes.imshow(page)
for verdict in kept[:6]:
    found = locate.where(verdict.to_dict(), bundle)
    box = parse(found.selector)                            # back to a PageBox: fractions of the page
    print(f"{verdict.key:<20} {verdict.raw!r:<12} {found.marks:<5} {found.selector}")
    axes.add_patch(Rectangle((box.x * width, box.y * height), box.w * width, box.h * height,
                             fill=False, edgecolor="red", linewidth=2.2))
axes.set_xlim(width * -0.03, width * 0.41)                 # the spec table and its heading, centred at 16:10
axes.set_ylim(height * 0.345, height * 0.13)
axes.axis("off")
figure.tight_layout()                                      # the gallery's scraper saves the open figure
