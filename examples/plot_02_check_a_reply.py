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

# %%
# Every row of the reply with the checker's verdict: kept in black, dropped in grey with its reason, and the forged
# row refused in red.
import matplotlib.pyplot as plt


def short(reason: str) -> str:
    """The checker's reason, cut to fit a card (the full text is printed above)."""
    if "carries none of" in reason:
        return "no field label in its block"
    if "is not inside" in reason:
        return "forged: not the cell's text"
    return reason[:28] + "…"


rows = verdicts + [bad[0]]
kept_count = sum(verdict.kept for verdict in verdicts)
figure, axes = plt.subplots(figsize=(6.4, 4))   # 16:10, the shape of a gallery card
axes.axis("off")
axes.set_xlim(0, 1)
axes.set_ylim(0, 1)
axes.text(0, 1, f"{part['model']['value']}: {kept_count} kept, {len(verdicts) - kept_count} dropped", fontsize=17,
          weight="bold", va="top")
for index, verdict in enumerate(rows):
    y = 0.86 - index * 0.087
    colour = "#212529" if verdict.kept else ("#c92a2a" if verdict is bad[0] else "#868e96")
    value = ", ".join(verdict.value) if isinstance(verdict.value, list) else verdict.value
    axes.text(0.0, y, "✓" if verdict.kept else "✕", fontsize=13, va="top", weight="bold",
              color="#2b8a3e" if verdict.kept else colour)
    axes.text(0.05, y, verdict.key, fontsize=13, family="monospace", color=colour, va="top")
    axes.text(0.43, y, f"{value} {verdict.unit or ''}".strip(), fontsize=13, color=colour, va="top",
              weight="bold" if verdict.kept else "normal")
    if not verdict.kept:
        axes.text(0.6, y, short(verdict.reasons[0]), fontsize=12, color=colour, va="top", style="italic")
figure.tight_layout()
