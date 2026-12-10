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
