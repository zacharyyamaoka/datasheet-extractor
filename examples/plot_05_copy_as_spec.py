"""
05 · Copy as Spec
=================

The Sources app's last step: a source's kept rows, paste-ready as a robotparts.datasheet source file for robotparts'
`user/parts/<id>/sources/<name>.py`. A `Source(...)` header pins the raw file by sha256; then
`datasheet = Datasheet(source, key=Spec(value, unit, raw="label as printed", at=PageBox(...)), ...)`, free-form keys,
every value a robotparts `Spec` carrying its source and a typed source_capture location (model typing is robot_models'
`from_part`, a later step). Pure functions: here fed straight from values.json.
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
written = spec.as_stated(rows, source_url=None, sha256=made["sha256"], manufacturer=None, model="KM45-10",
                         media_type="application/pdf", extension=".pdf", makers={},
                         wheres={row["id"]: locate.where(row, bundle) for row in rows})
print(written)

# %%
# The spec record it wrote, read back from that text (not retyped): the `Source` it pins and one `Spec` per kept
# value with the label as printed (each `at=` is in the printed text above).
import ast

import matplotlib.pyplot as plt

module = ast.parse(written)
calls = {node.targets[0].id: node.value for node in module.body if isinstance(node, ast.Assign)}
source, datasheet = calls["source"], calls["datasheet"]
pinned = {keyword.arg: ast.literal_eval(keyword.value) for keyword in source.keywords}

figure, axes = plt.subplots(figsize=(6.4, 4))   # 16:10, the shape of a gallery card
axes.axis("off")
axes.set_xlim(0, 1)
axes.set_ylim(0, 1)
axes.text(0, 1, f"Source({ast.literal_eval(source.args[0])!r})", fontsize=16, weight="bold", va="top",
          family="monospace")
axes.text(0, 0.885, f"{pinned['file']} · sha256 {pinned['sha256'][:10]}…", fontsize=12, color="#495057", va="top")
axes.text(0, 0.76, "Datasheet(", fontsize=13, family="monospace", va="top", color="#868e96")
for index, keyword in enumerate(datasheet.keywords):
    stated = [ast.literal_eval(argument) for argument in keyword.value.args] + [""]   # value, unit (when it has one)
    printed = {k.arg: k.value for k in keyword.value.keywords}
    y = 0.65 - index * 0.1
    axes.text(0.04, y, keyword.arg, fontsize=13.5, family="monospace", va="top")
    axes.text(0.45, y, f"{stated[0]} {stated[1]}".strip(), fontsize=13.5, va="top", weight="bold")
    if "raw" in printed:
        axes.text(0.66, y, f'"{ast.literal_eval(printed["raw"])}"', fontsize=12.5, va="top", color="#1971c2")
axes.text(0, 0.65 - len(datasheet.keywords) * 0.1, ")", fontsize=13, family="monospace", va="top", color="#868e96")
figure.tight_layout()
