"""
06 · Source in, datasheet .py out
=================================

The whole package in one call: `extract_datasheet(Source, fields)` takes a saved source (a `source_capture.Source`)
and a field list, asks the model once, checks every value against the source, and returns the robotparts source file
those checked values make: `source = Source(...)` pinning the raw bytes by sha256, then
`datasheet = Datasheet(source, key=Spec(value, unit, raw="label as printed", at=PageBox(...)))`.

Here the model's reply is a recorded one (`reply=`), so the example runs with no model and no network; drop `reply=`
to call the logged-in `claude` CLI. `result.write(part / "sources")` would save it beside a copy of the raw file.
"""

from pathlib import Path

from source_capture import Source

from datasheet_extractor import compare_datasheets, extract_datasheet

ROOT = next(d for d in (Path.cwd(), *Path.cwd().parents) if (d / "tests/fixtures/bundles").is_dir())
case = ROOT / "tests/fixtures/bundles/12-full-datasheet-pdf"     # a PDF, its Markdownify bundle, a recorded reply

result = extract_datasheet(Source.from_file(case / "source.pdf"), ROOT / "fields/actuator.json",
                           part_model="KM45-10", bundle=case, reply=case / "reply.json")
print(f"{result.name}.py: {len(result.rows)} kept, {len(result.dropped)} dropped (Option {result.option})")
print(result.text)

# %%
# Every dropped value says why: the checker, not the model, decides what reaches the file.
for row in result.dropped:
    print(f"dropped {row['key']} = {row['value']!r}: {row['reasons'][0]}")

# %%
# The golden gate's measure: `compare_datasheets` reads two source files statically and sorts every key into agree,
# differ, missing and extra. Against itself, the file agrees on every key.
comparison = compare_datasheets(result.text, result.text)
print(f"agreement {comparison.agreement:.2f}: {len(comparison.agree)} agree, {len(comparison.differ)} differ")

# %%
# The file, as robotparts reads it: one `Spec` per kept value (the first ten here).
import ast

import matplotlib.pyplot as plt

module = ast.parse(result.text)
datasheet = next(node.value for node in module.body if isinstance(node, ast.Assign)
                 and node.targets[0].id == "datasheet")
shown = datasheet.keywords[:10]
figure, axes = plt.subplots(figsize=(6.4, 4))   # 16:10, the shape of a gallery card
axes.axis("off")
axes.set_xlim(0, 1)
axes.set_ylim(0, 1)
axes.text(0, 1, f"{result.name}.py", fontsize=16, weight="bold", va="top", family="monospace")
axes.text(0, 0.9, "datasheet = Datasheet(", fontsize=12, family="monospace", va="top", color="#868e96")
for index, keyword in enumerate(shown):
    # WHY by name, not position: Spec(value, unit, raw=..., at=...) gives the label as `raw=` and may omit the unit.
    value, *unit = [ast.literal_eval(argument) for argument in keyword.value.args]
    named = {item.arg: item.value for item in keyword.value.keywords}
    raw = ast.literal_eval(named["raw"]) if "raw" in named else ""
    y = 0.81 - index * 0.075
    axes.text(0.04, y, keyword.arg, fontsize=11.5, family="monospace", va="top")
    axes.text(0.46, y, f"{value} {(unit[0] if unit else '') or ''}", fontsize=11.5, va="top", weight="bold")
    axes.text(0.66, y, f'"{raw}"' if raw else "", fontsize=10.5, va="top", color="#1971c2")
axes.text(0, 0.81 - len(shown) * 0.075, ")", fontsize=12, family="monospace", va="top", color="#868e96")
figure.tight_layout()
