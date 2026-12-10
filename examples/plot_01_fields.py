"""
01 · A field list
=================

What to read is the caller's: a `fields.json` (Markdownify CONTRACT §7) names each key, the labels it may be printed
under (English and Chinese), its units and whether a comparison table prints it once per model. `fields/actuator.json`
is robotparts' actuator vocabulary, generated from it by `scripts/make_fields.py`.
"""

from pathlib import Path

from datasheet_extractor import fields

ROOT = next(d for d in (Path.cwd(), *Path.cwd().parents) if (d / "tests/fixtures/bundles").is_dir())
ACTUATOR = ROOT / "fields/actuator.json"

actuator = fields.load(ACTUATOR)
print(len(actuator), "fields")
for field in actuator[:5]:
    print(f"{field.key:<16} {field.kind:<7} units={list(field.units)}  labels={list(field.words[:3])}")

# A label is matched tolerantly (case, spacing, punctuation), so the caller hands over words, not regexes.
peak = fields.by_key(actuator)["peak_torque"]
print(fields.label_found(peak, "Max. Torque (N·m)"), fields.label_found(peak, "Rated torque"))

# %%
# The field list as the checker sees it: the first keys and the labels each may be printed under, then the two label
# checks above as the checker answered them.
import matplotlib.pyplot as plt

shown = actuator[:5]
figure, axes = plt.subplots(figsize=(6.4, 4))   # 16:10, the shape of a gallery card, so the picture fills it
axes.axis("off")
axes.set_xlim(0, 1)
axes.set_ylim(0, 1)
axes.text(0, 1, f"fields/actuator.json: {len(actuator)} fields", fontsize=17, weight="bold", va="top")
for index, field in enumerate(shown):
    y = 0.84 - index * 0.105
    axes.text(0.0, y, field.key, fontsize=14, family="monospace", weight="bold", va="top")
    axes.text(0.47, y, ", ".join(field.words[:2]), fontsize=13, va="top", color="#495057")
axes.text(0.0, 0.84 - len(shown) * 0.105, f"… and {len(actuator) - len(shown)} more", fontsize=12, color="#868e96",
          va="top")
for y, label in [(0.11, "Max. Torque (N·m)"), (0.0, "Rated torque")]:
    found = fields.label_found(peak, label)
    axes.text(0.0, y, f'"{label}"', fontsize=13.5, family="monospace", va="bottom")
    axes.text(0.6, y, f"{'✓ is' if found else '✕ is not'} peak_torque", fontsize=13.5, va="bottom",
              color="#2b8a3e" if found else "#c92a2a", weight="bold")
figure.tight_layout()
