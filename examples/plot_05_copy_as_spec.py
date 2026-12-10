"""
05 · Copy as Spec
=================

The Sources app's last step: a source's kept rows, paste-ready as a robotparts.datasheet source file for robotparts'
`user/parts/<id>/sources/<name>.py`. A `Source(...)` header pins the raw file by sha256; then
`datasheet = Datasheet(key=Stated(value, unit, "label as printed", where=...), ...)`, free-form keys (model typing
is robot_models' `from_part`, a later step). Pure functions: here fed straight from values.json.
"""

import json
from pathlib import Path

from datasheet_extractor import fields, locate, option1
from datasheet_extractor.sources import spec
from datasheet_extractor.values import document

ROOT = next(d for d in (Path.cwd(), *Path.cwd().parents) if (d / "tests/fixtures/bundles").is_dir())
BUNDLES = ROOT / "tests/fixtures/bundles"   # committed Markdownify bundles + recorded replies
ACTUATOR = ROOT / "fields/actuator.json"

case = BUNDLES / "12-full-datasheet-pdf"
bundle = option1.Bundle.load(case)
made = json.loads((case / "source.json").read_text())
reply = json.loads((case / "reply.json").read_text())
verdicts, part = option1.judge(reply, fields.load(ACTUATOR), bundle, "KM45-10")
values = document({"sha256": made["sha256"], "url": None, "retrieved_at": None}, "option1", "claude-opus-5-5", part, verdicts)

rows = [row for row in values["values"] if row["verdict"] == "kept"][:6]
print(spec.as_stated(rows, source_url=None, sha256=made["sha256"], manufacturer=None, model="KM45-10",
                     media_type="application/pdf", extension=".pdf", makers={},
                     wheres={row["id"]: locate.where(row, bundle) for row in rows}))
