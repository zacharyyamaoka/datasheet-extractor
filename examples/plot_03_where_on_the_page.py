"""
03 · Where each value is printed
================================

A kept value points at the very words that print it: the checker's cited cell, narrowed to the words of its `raw`
(the bundle's word index, no model call), written as one source_capture selector — `page=N&xywh=percent:x,y,w,h` on a
PDF. `result.highlight()` hands those selectors to source-highlighter, which boxes them on the page.
"""

from pathlib import Path

from source_capture import Source

from datasheet_extractor import extract_datasheet
from datasheet_extractor.fields import ACTUATOR

CASE = Path("../tests/fixtures/bundles/12-full-datasheet-pdf")
result = extract_datasheet(Source.from_file(CASE / "source.pdf"), ACTUATOR, part_model="KM45-10", bundle=CASE,
                           reply=CASE / "reply.json")
for row, at in zip(result.rows, result.locations):
    print(f"{row['key']:<16} {row['raw']!r:<12} {at}")

boxes = result.highlight("box")
