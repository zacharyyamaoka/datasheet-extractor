"""The docs site's figures (docs/assets/*.png), drawn from the package's REAL output on the committed fixtures:

    uv run --group docs python tools/docs_media.py

- hero.png — the home page's hero: a datasheet page with every value the checker kept boxed where it is printed
  (the `where` selector parsed back), beside the values themselves, the dropped ones with the checker's reason;
- where-printed.png — a value in a paragraph: the block the model cited vs the words `locate` narrowed it to;
- option1-vs-option2.png — the evaluation's coverage and location per option, model and format (eval/results/);
- source-in-datasheet-out.png — `extract_datasheet`'s answer for a fixture PDF: the robotparts source file it returns,
  keyword by keyword, beside the page with each `where` drawn on it.

WHY generated, not screenshotted (Zach, 2026-12-10: "A picture is worth 1000 words … aim to have a hero
video/image/diagram on each home page that really at a glance tells you what you want to see"): every mark is the
package's own answer on a recorded model reply (tests/fixtures/bundles/, no model call, no network), so a rerun after
a checker change redraws the truth. Never a mock-up.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pypdfium2  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Rectangle  # noqa: E402
from source_capture import parse  # noqa: E402

from datasheet_extractor import fields, locate, option1  # noqa: E402
from datasheet_extractor.sources.spec import read_selector  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
BUNDLES = ROOT / "tests" / "fixtures" / "bundles"
ACTUATOR = ROOT / "fields" / "actuator.json"
ASSETS = ROOT / "docs" / "assets"

KEPT = "#e8590c"       # the boxes and their numbers: one colour that reads on a white page
CITED = "#1971c2"
INK = "#212529"
MUTED = "#868e96"
MONO = "DejaVu Sans Mono"


def judged(case: str):
    folder = BUNDLES / case
    bundle = option1.Bundle.load(folder)
    reply = json.loads((folder / "reply.json").read_text())
    part_model = json.loads((folder / "case.json").read_text()).get("part_model")
    verdicts, _ = option1.judge(reply, fields.load(ACTUATOR), bundle, part_model)
    return folder, bundle, verdicts


def page_image(pdf_path: Path, scale: float = 4):
    pdf = pypdfium2.PdfDocument(str(pdf_path))
    image = pdf[0].render(scale=scale).to_pil()
    pdf.close()
    return image


def hero() -> Path:
    folder, bundle, verdicts = judged("12-full-datasheet-pdf")
    page = page_image(folder / "source.pdf")
    width, height = page.size

    figure = plt.figure(figsize=(12, 5.2), dpi=110)
    figure.patch.set_facecolor("white")
    left = figure.add_axes((0.01, 0.04, 0.43, 0.84))
    right = figure.add_axes((0.46, 0.04, 0.53, 0.84))
    figure.text(0.01, 0.94, "A datasheet in", fontsize=15, weight="bold", color=INK)
    figure.text(0.46, 0.94, "typed values out, each pointing at where it is printed", fontsize=15, weight="bold",
                color=INK)

    left.imshow(page)
    rows = []
    number = 0
    for verdict in verdicts:
        if not verdict.kept:
            rows.append((None, verdict))
            for location in verdict.to_dict().get("grounding") or []:   # where the dropped value was cited
                x0, y0, x1, y1 = location["box"]
                left.add_patch(Rectangle((x0 * width - 6, y0 * height - 6), (x1 - x0) * width + 12,
                                         (y1 - y0) * height + 12, fill=False, edgecolor=MUTED, linewidth=1.4,
                                         linestyle="--"))
            continue
        number += 1
        found = locate.where(verdict.to_dict(), bundle)
        box = parse(found.selector)
        x, y, w, h = box.x * width, box.y * height, box.w * width, box.h * height
        left.add_patch(Rectangle((x - 6, y - 6), w + 12, h + 12, fill=False, edgecolor=KEPT, linewidth=2.2))
        left.text(x + w + 34, y + h / 2, str(number), color="white", fontsize=9, weight="bold", ha="center",
                  va="center", bbox={"boxstyle": "circle,pad=0.25", "facecolor": KEPT, "edgecolor": "none"})
        rows.append((number, verdict, found.selector))
    left.set_xlim(width * 0.04, width * 0.62)
    left.set_ylim(height * 0.45, height * 0.06)
    left.axis("off")
    left.add_patch(Rectangle((0, 0), 1, 1, transform=left.transAxes, fill=False, edgecolor="#ced4da", linewidth=1))

    right.axis("off")
    right.set_xlim(0, 1)
    right.set_ylim(0, 1)
    right.text(0.0, 0.97, "field", fontsize=10, color=MUTED, family=MONO, va="top")
    right.text(0.30, 0.97, "value", fontsize=10, color=MUTED, family=MONO, va="top")
    right.text(0.50, 0.97, "where  (a source_capture selector)", fontsize=10, color=MUTED, family=MONO, va="top")
    step = 0.088
    y = 0.97 - step
    for row in rows:
        if row[0] is None:
            verdict = row[1]
            right.text(0.0, y, f"✕ {verdict.key}", fontsize=10.5, color=MUTED, family=MONO, va="top")
            right.text(0.30, y, f"{verdict.raw}", fontsize=10.5, color=MUTED, family=MONO, va="top")
            reason = verdict.reasons[0]
            reason = "no field label in its block" if "carries none of" in reason else reason[:40] + "…"
            right.text(0.50, y, f"dropped: {reason}", fontsize=10, color=MUTED, style="italic", va="top")
        else:
            number, verdict, selector = row
            value = ", ".join(verdict.value) if isinstance(verdict.value, list) else verdict.value
            unit = f" {verdict.unit}" if verdict.unit else ""
            right.text(0.0, y + 0.002, str(number), color="white", fontsize=8.5, weight="bold", ha="center",
                       va="top", bbox={"boxstyle": "circle,pad=0.25", "facecolor": KEPT, "edgecolor": "none"})
            right.text(0.03, y, verdict.key, fontsize=10.5, color=INK, family=MONO, va="top")
            right.text(0.30, y, f"{value}{unit}", fontsize=10.5, color=INK, family=MONO, va="top", weight="bold")
            right.text(0.50, y, selector, fontsize=9, color=CITED, family=MONO, va="top")
        y -= step
    path = ASSETS / "hero.png"
    figure.savefig(path, facecolor="white")
    plt.close(figure)
    return path


def where_printed() -> Path:
    folder, bundle, verdicts = judged("01-prose-spec-pdf")
    page = page_image(folder / "source.pdf")
    width, height = page.size
    figure, axes = plt.subplots(figsize=(10, 2.9), dpi=110)
    axes.imshow(page)
    drawn_blocks = set()
    for verdict in verdicts:
        if not verdict.kept:
            continue
        row = verdict.to_dict()
        for location in row["grounding"]:
            x0, y0, x1, y1 = location["box"]
            if (x0, y0) not in drawn_blocks:
                drawn_blocks.add((x0, y0))
                axes.add_patch(Rectangle((x0 * width - 8, y0 * height - 8), (x1 - x0) * width + 16,
                                         (y1 - y0) * height + 16, fill=False, edgecolor=CITED, linewidth=1.6,
                                         linestyle="--"))
        box = parse(locate.where(row, bundle).selector)
        axes.add_patch(Rectangle((box.x * width - 4, box.y * height - 4), box.w * width + 8, box.h * height + 8,
                                 fill=False, edgecolor=KEPT, linewidth=2.2))
    axes.set_xlim(width * 0.05, width * 0.95)
    axes.set_ylim(height * 0.23, height * 0.097)
    axes.axis("off")
    axes.legend(handles=[Rectangle((0, 0), 1, 1, fill=False, edgecolor=CITED, linestyle="--", label="grounding: the block the model cited"),
                         Rectangle((0, 0), 1, 1, fill=False, edgecolor=KEPT, linewidth=2, label="raw_grounding: the words that print the value")],
              loc="lower center", bbox_to_anchor=(0.5, -0.22), ncol=2, frameon=False, fontsize=10)
    figure.tight_layout()
    path = ASSETS / "where-printed.png"
    figure.savefig(path, facecolor="white")
    plt.close(figure)
    return path


def option1_vs_option2() -> Path:
    summary = json.loads((ROOT / "eval" / "results" / "synthetic.json").read_text())["summary"]
    formats = ["pdf", "png", "html"]
    arms = [("option1", "claude"), ("option1", "codex"), ("option2", "claude"), ("option2", "codex")]
    colours = {"option1": ("#1971c2", "#74c0fc"), "option2": ("#e8590c", "#ffa94d")}
    figure, axes = plt.subplots(1, 2, figsize=(10, 3.4), dpi=110, sharey=True)
    for panel, (metric, title) in zip(axes, [("coverage", "coverage: truth rows kept"),
                                               ("location_correct", "location: kept value boxed on its words")]):
        bar = 0.2
        for index, (option, model) in enumerate(arms):
            values = [summary[f"{option}/{model}/{fmt}"][metric] for fmt in formats]
            heights = [0 if value is None else value for value in values]
            colour = colours[option][0 if model == "claude" else 1]
            positions = [i + (index - 1.5) * bar for i in range(len(formats))]
            panel.bar(positions, heights, bar * 0.92, color=colour, label=f"{option.replace('option', 'Option ')} · {model}")
            for x, value in zip(positions, values):
                panel.text(x, (value or 0) + 0.02, "—" if value is None else f"{value:.2f}", ha="center", fontsize=7.5,
                           color=INK)
        panel.set_xticks(range(len(formats)), [fmt.upper() for fmt in formats])
        panel.set_title(title, fontsize=11, color=INK)
        panel.set_ylim(0, 1.12)
        panel.spines[["top", "right"]].set_visible(False)
    handles, labels = axes[0].get_legend_handles_labels()
    figure.legend(handles, labels, fontsize=9, frameon=False, loc="lower center", ncol=4)
    figure.suptitle("Synthetic set, 2026-10-29 · precision 1.0 for every arm that kept anything · PNG: Option 2 has "
                    "nothing to check a quote against", fontsize=9.5, color=MUTED)
    figure.tight_layout(rect=(0, 0.07, 1, 1))
    path = ASSETS / "option1-vs-option2.png"
    figure.savefig(path, facecolor="white")
    plt.close(figure)
    return path


def source_in_datasheet_out() -> Path:
    """The file `extract_datasheet` returns for the 12-full-datasheet PDF (its recorded reply), and the page with each
    `at=` it wrote drawn on it: every box is parsed back from the file's own text."""
    import ast

    from source_capture import Source

    from datasheet_extractor import extract_datasheet
    folder = BUNDLES / "12-full-datasheet-pdf"
    result = extract_datasheet(Source.from_file(folder / "source.pdf"), ACTUATOR, part_model="KM45-10",
                               bundle=folder, reply=folder / "reply.json")
    page = page_image(folder / "source.pdf")
    width, height = page.size
    datasheet = next(node.value for node in ast.parse(result.text).body if isinstance(node, ast.Assign)
                     and node.targets[0].id == "datasheet")
    figure = plt.figure(figsize=(16, 7.2))
    left = figure.add_axes([0.0, 0.02, 0.44, 0.96])
    left.imshow(page)
    left.set_xlim(0.02 * width, 0.36 * width)       # the spec table and the wiring list, where every value is
    left.set_ylim(0.45 * height, 0.13 * height)
    left.axis("off")
    right = figure.add_axes([0.46, 0.0, 0.54, 1.0])
    right.axis("off")
    right.set_xlim(0, 1)
    right.set_ylim(0, 1)
    right.text(0, 0.97, f"{result.name}.py", fontsize=17, weight="bold", family=MONO, va="top", color=INK)
    right.text(0, 0.89, "datasheet = Datasheet(", fontsize=13, family=MONO, va="top", color=MUTED)
    for index, keyword in enumerate(datasheet.keywords):
        named = {kw.arg: kw.value for kw in keyword.value.keywords}
        args = [ast.literal_eval(arg) for arg in keyword.value.args]
        y = 0.81 - index * 0.085
        number = index + 1
        right.text(0.02, y, f"{number}", fontsize=12, weight="bold", color="white", va="top", ha="center",
                   bbox=dict(boxstyle="circle,pad=0.25", facecolor=KEPT, edgecolor="none"))
        raw = f", raw={ast.literal_eval(named['raw'])!r}" if "raw" in named else ""
        right.text(0.05, y, f"{keyword.arg}=Spec({', '.join(repr(a) for a in args)}, src=src{raw}, at=…)", fontsize=12,
                   family=MONO, va="top", color=INK)
        selector = read_selector(named["at"]) if "at" in named else None
        if selector is not None and hasattr(selector, "w"):
            x, y_box, w, h = selector.x, selector.y, selector.w, selector.h      # fractions of the page
            left.add_patch(Rectangle((x * width, y_box * height), w * width, h * height, fill=False,
                                     edgecolor=KEPT, linewidth=2.2))
            left.text((x + w) * width + 14, y_box * height + h * height / 2, f"{number}", color="white",
                      fontsize=10, weight="bold", ha="left", va="center",
                      bbox=dict(boxstyle="circle,pad=0.2", facecolor=KEPT, edgecolor="none"))
    right.text(0, 0.81 - len(datasheet.keywords) * 0.085, ")", fontsize=13, family=MONO, va="top", color=MUTED)
    right.text(0, 0.03, f"{len(result.rows)} kept · {len(result.dropped)} dropped by the checker (not in the file)",
               fontsize=12, color=MUTED)
    path = ASSETS / "source-in-datasheet-out.png"
    figure.savefig(path, dpi=110)
    plt.close(figure)
    return path


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    for path in (hero(), where_printed(), option1_vs_option2(), source_in_datasheet_out()):
        print(f"{path.relative_to(ROOT)}  {path.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
