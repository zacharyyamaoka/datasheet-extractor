"""
04 · A web page
===============

The same call on a saved HTML page. A page has no boxes, so a kept value's words are written as a text quote,
`text=prefix-,exact,-suffix`, grown until it matches exactly one place on the page (where none is unique, as a
code-point range into the pinned bytes, `char=a,b`). This page prints "24 V" twice; the quote's prefix picks the table's.
"""

from pathlib import Path

from source_capture import Source

from datasheet_extractor import extract_datasheet
from datasheet_extractor.fields import ACTUATOR

CASE = Path("../tests/fixtures/bundles/03-simple-table-html")
result = extract_datasheet(Source.from_file(CASE / "source.html"), ACTUATOR, part_model="KM70-10", bundle=CASE,
                           reply=CASE / "reply.json")
for row, at in zip(result.rows, result.locations):
    print(f"{row['key']:<16} {row['raw']!r:<12} {at}")

quotes = result.highlight("box")
