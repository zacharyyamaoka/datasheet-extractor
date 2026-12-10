"""
07 · No field list, or one: as little or as specific as you want
===============================================================

The field list is optional. With none, `extract_datasheet(Source)` reads every value the sheet prints, each under the
sheet's own name (the printed label as a snake_case key), and keeps it only when that label is printed right beside
it. With `fields/actuator.json`, it reads those keys first, each checked against its own labels and synonyms
(`keep_unlisted=True` keeps the rest too).

Both runs below are the same KM45-10 PDF, each replaying a real model reply recorded for it (`reply=`): the list's
reply from the eval run of 2026-10-29, the no-list reply recorded 2026-12-10 (claude-opus-5-5,
`tests/fixtures/bundles/12-full-datasheet-pdf/reply-open.json`). No model call, no network.
"""

from pathlib import Path

from source_capture import Source

from datasheet_extractor import extract_datasheet

ROOT = next(d for d in (Path.cwd(), *Path.cwd().parents) if (d / "tests/fixtures/bundles").is_dir())
case = ROOT / "tests/fixtures/bundles/12-full-datasheet-pdf"     # a PDF, its Markdownify bundle, recorded replies
source = Source.from_file(case / "source.pdf")

everything = extract_datasheet(source, part_model="KM45-10", bundle=case, reply=case / "reply-open.json")
listed = extract_datasheet(source, ROOT / "fields/actuator.json", part_model="KM45-10", bundle=case,
                           reply=case / "reply.json")
print(f"no field list:        {len(everything.rows)} kept, {len(everything.dropped)} dropped")
print(f"fields/actuator.json: {len(listed.rows)} kept, {len(listed.dropped)} dropped")

# %%
# With no list, the file's keys are the sheet's words: `weight` where the list says `mass`, `rated_voltage` where it
# says `nominal_voltage`, and values no list asked for (the wiring line's `V+` range, the factory `CAN ID`).
print(everything.text)

# %%
# With the list, the same sheet's "Red: V+ (18-28 V)" is offered as `voltage_min` / `voltage_max` and dropped: no
# voltage label of that field sits beside it. How tightly a label must sit is the `match` knob; each level keeps a
# different set, and every drop keeps its reason.
for match in ("label", "loose", "value_only"):
    result = extract_datasheet(source, ROOT / "fields/actuator.json", part_model="KM45-10", bundle=case,
                               reply=case / "reply.json", match=match)
    print(f"match={match!r:13} {len(result.rows)} kept", *(f"\n    dropped {row['key']}: {row['reasons'][0]}"
                                                      for row in result.dropped))

# %%
# Side by side: every key either run kept, and its value.
import matplotlib.pyplot as plt

left = {row["key"]: row for row in everything.rows}
right = {row["key"]: row for row in listed.rows}


def shown(row) -> str:
    value = row["value"]
    value = ", ".join(value) if isinstance(value, list) else value
    unit = row.get("unit") or ""
    return f"{value}{unit}" if unit.startswith(":") else f"{value} {unit}".strip()


# pair the rows that are the same printed value under two names (same cited block), then the rest of each side
cited = {(row.get("cite") or {}).get("id"): key for key, row in right.items()}
pairs = []
for key, row in left.items():
    other = cited.get((row.get("cite") or {}).get("id"))
    pairs.append((key, other if other in right else None))
pairs += [(None, key) for key in right if key not in {other for _, other in pairs}]

figure, axes = plt.subplots(figsize=(6.4, 4))   # 16:10, the shape of a gallery card
axes.axis("off")
axes.set_xlim(0, 1)
axes.set_ylim(0, 1)
axes.text(0, 1, "no field list", fontsize=13, weight="bold", va="top")
axes.text(0.54, 1, "fields/actuator.json", fontsize=13, weight="bold", va="top", family="monospace")
step = 0.86 / max(len(pairs), 1)
for index, (a, b) in enumerate(pairs):
    y = 0.9 - index * step
    if a:
        axes.text(0, y, a, fontsize=10, family="monospace", va="top", color="#1971c2" if not b else "black")
        axes.text(0.3, y, shown(left[a]), fontsize=10, va="top", weight="bold")
    if b:
        axes.text(0.54, y, b, fontsize=10, family="monospace", va="top", color="#e8590c" if not a else "black")
        axes.text(0.84, y, shown(right[b]), fontsize=10, va="top", weight="bold")
    if not b:
        axes.text(0.54, y, "not asked for", fontsize=9.5, va="top", color="#868e96", style="italic")
    if not a:
        axes.text(0, y, "not reported", fontsize=9.5, va="top", color="#868e96", style="italic")
figure.tight_layout()
