"""
04 · A web page
===============

The same checker on a saved HTML page. There are no pages to box, so a kept value's words are written as a text
quote, `text=prefix-,exact,-suffix`, grown until it matches exactly one place on the saved page; where no quote is
unique, as a code-point range into the pinned bytes (`char=a,b`).
"""

import json
from pathlib import Path

from source_capture import parse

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

# %%
# The saved page itself, redrawn from its HTML (its heading, note and table, as printed), with a box on every place
# a kept value's text quote matches. The note's "24 V" is not boxed: the quote's prefix `voltage` rules it out.
from html.parser import HTMLParser

import matplotlib.pyplot as plt


class Printed(HTMLParser):
    """The body's text nodes in order (the string a text quote is matched in), each with the element printing it."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.text, self.nodes, self.tags, self.row = "", [], [], -1

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.row += tag == "tr"

    def handle_endtag(self, tag):
        while self.tags and self.tags.pop() != tag:
            pass

    def handle_data(self, data):
        if "head" in self.tags:
            return
        if data.strip():
            self.nodes.append((len(self.text), len(self.text) + len(data), self.tags[-1], self.row, data.strip()))
        self.text += data


page = Printed()
page.feed(locate.source_file(bundle).read_text(encoding="utf-8"))
assert page.text == locate.Page.load(locate.source_file(bundle)).text   # the same string the quotes were made unique in


def squeeze(text: str) -> str:
    return "".join(text.split())


def quote_lands(quote) -> int:
    """Where on the page the quote's exact text starts (prefix and suffix compared without whitespace, as the
    highlighter does)."""
    at = page.text.find(quote.exact)
    while at != -1:
        if squeeze(page.text[:at]).endswith(squeeze(quote.prefix)) and \
                squeeze(page.text[at + len(quote.exact):]).startswith(squeeze(quote.suffix)):
            return at
        at = page.text.find(quote.exact, at + 1)
    raise ValueError(quote)


boxed = {}   # the node a kept value's quote lands in -> its field key
for verdict in verdicts:
    if verdict.kept:
        at = quote_lands(parse(locate.where(verdict.to_dict(), bundle).selector))
        boxed[next(node for node in page.nodes if node[0] <= at < node[1])] = verdict.key

figure, axes = plt.subplots(figsize=(6.4, 4))   # 16:10, the shape of a gallery card
axes.axis("off")
axes.set_xlim(0, 1)
axes.set_ylim(0, 1)
cells = [node for node in page.nodes if node[2] in ("td", "th")]
rows = max(node[3] for node in cells) + 1
step = 0.8 / rows
widths = (0.36, 0.25)
for node in page.nodes:
    start, end, tag, row, text = node
    if tag == "h1":
        axes.text(0.0, 1.0, text, fontsize=16, weight="bold", va="top")
        continue
    if tag == "p":
        axes.text(0.0, 0.905, text, fontsize=11, va="top", color="#495057")
        continue
    column = 0 if node == next(cell for cell in cells if cell[3] == row) else 1
    x, y = (0.0, widths[0])[column], 0.82 - row * step
    axes.add_patch(plt.Rectangle((x, y - step), widths[column], step, fill=tag == "th", facecolor="#eef1f5",
                                 edgecolor="#999", linewidth=0.8))
    axes.text(x + 0.012, y - step / 2, text, fontsize=12.5, va="center", weight="bold" if tag == "th" else "normal")
    if node in boxed:
        axes.add_patch(plt.Rectangle((x + 0.004, y - step + 0.007), widths[1] - 0.008, step - 0.014, fill=False,
                                     edgecolor="#e8590c", linewidth=2.4))
        axes.text(sum(widths) + 0.03, y - step / 2, boxed[node], fontsize=12, family="monospace", va="center",
                  color="#e8590c")
figure.tight_layout()
