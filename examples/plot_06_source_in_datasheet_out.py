"""
06 · Source in, datasheet .py out
=================================

The whole package in one call: a saved source (a `source_capture.Source`) and what to read in; the robotparts source
file out — `source = Source(...)` pinning the raw bytes by sha256, then
`datasheet = Datasheet(source, key=Spec(value, unit, raw="label as printed", at=...))`. Markdownify's conversion runs
inside when it is needed, and the bundle and the model's reply are cached, so the same call twice asks the model once.

Here the source is a page image (OCR'd by Markdownify, the bundle committed) and the reply a recorded one; drop
`bundle=` and `reply=` to run it for real. `result.write(part / "sources")` saves the file beside a copy of the raw.
"""

from pathlib import Path

from source_capture import Source

from datasheet_extractor import compare_datasheets, extract_datasheet
from datasheet_extractor.fields import ACTUATOR

CASE = Path("../tests/fixtures/bundles/12-full-datasheet-png")
result = extract_datasheet(Source.from_file(CASE / "source.png"), ACTUATOR, part_model="KM45-10", bundle=CASE,
                           reply=CASE / "reply.json")
print(f"{result.name}.py: {len(result.rows)} kept, {len(result.dropped)} dropped (Option {result.option})")
print(result.text)

# %%
# The golden gate's measure: `compare_datasheets` sorts every key of two files into agree, differ, missing and extra.
print(compare_datasheets(result.text, result.text).agreement)

picture = result.highlight()
