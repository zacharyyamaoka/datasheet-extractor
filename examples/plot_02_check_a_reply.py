"""
02 · Check a model's reply
==========================

Option 1: the model read the datasheet as Markdownify's tagged markdown and cited a block or table-cell id for each
value. Code, not the model, then checks every row against the bundle: the id exists, `raw` is inside that cell, the
value is printed in `raw`, and the cell's row or column header carries one of the field's labels. Every row comes back
with a verdict; a dropped one says why.
"""

import json
from pathlib import Path

from datasheet_extractor import fields, option1

ROOT = next(d for d in (Path.cwd(), *Path.cwd().parents) if (d / "tests/fixtures/bundles").is_dir())
BUNDLES = ROOT / "tests/fixtures/bundles"   # committed Markdownify bundles + recorded replies
ACTUATOR = ROOT / "fields/actuator.json"

case = BUNDLES / "12-full-datasheet-pdf"                 # a synthetic actuator datasheet, as a PDF
bundle = option1.Bundle.load(case)
reply = json.loads((case / "reply.json").read_text())    # recorded from a real Claude run (case.json says which)
verdicts, part = option1.judge(reply, fields.load(ACTUATOR), bundle, "KM45-10")

print("part:", part["model"]["value"], part["model"]["verdict"])
for verdict in verdicts:
    cite = verdict.cite or {}
    where = f"{cite.get('row', '')} · {cite.get('column', '')}".strip(" ·")
    print(f"{verdict.key:<20} {str(verdict.value):>8} {verdict.unit or '':<6} "
          f"{'kept' if verdict.kept else 'DROPPED: ' + '; '.join(verdict.reasons)}  [{where}]")

# A reply the checker must refuse: a value that is not what the cited cell prints.
forged = {"values": [dict(reply["values"][0], value="99", raw="99 V")]}
bad, _ = option1.judge(forged, fields.load(ACTUATOR), bundle, "KM45-10")
print("forged:", bad[0].key, bad[0].value, "->", bad[0].reasons)
