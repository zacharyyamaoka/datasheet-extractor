"""
04 · A web page
===============

The same checker on a saved HTML page. There are no pages to box, so a kept value's words are written as a text
quote, `text=prefix-,exact,-suffix`, grown until it matches exactly one place on the saved page; where no quote is
unique, as a code-point range into the pinned bytes (`char=a,b`).
"""

import json
from pathlib import Path

from datasheet_extractor import fields, locate, option1

ROOT = next(d for d in (Path.cwd(), *Path.cwd().parents) if (d / "tests/fixtures/bundles").is_dir())
BUNDLES = ROOT / "tests/fixtures/bundles"   # committed Markdownify bundles + recorded replies
ACTUATOR = ROOT / "fields/actuator.json"

case = BUNDLES / "03-simple-table-html"
bundle = option1.Bundle.load(case)
reply = json.loads((case / "reply.json").read_text())
verdicts, _ = option1.judge(reply, fields.load(ACTUATOR), bundle, json.loads((case / "case.json").read_text())["part_model"])

for verdict in verdicts:
    found = locate.where(verdict.to_dict(), bundle)
    print(f"{verdict.key:<18} {verdict.raw!r:<12} {found.marks:<5} {found.selector}")
