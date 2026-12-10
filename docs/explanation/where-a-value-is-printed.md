# Where a value is printed

Zach (2026-11-24): "when I click that I want to basically be taken directly not just to the page, but see highlighted
the exact text that you got that information from."

Option 1 (and open mode) narrow a kept value from its cited cell or paragraph to the words that print its `raw`, from
the bundle's word index (`src/datasheet_extractor/locate.py`, no model call), and values.json keeps both:

![A paragraph of a datasheet: the whole cited block outlined dashed, and inside it the few words that print each value boxed](../assets/where-printed.png)

- `grounding` — the cited cell or block;
- `raw_grounding` — the words: a `{page, box}` per line, or a web page's byte range plus a text quote checked to match
  exactly one place on the saved page.

Printed twice in its cell, or not found, a value keeps `raw_grounding: null` and is marked by its cell, which its note
says — the highlighter's rule: several matches are reported, never picked from.

**OCR'd pages.** On an image or a scanned PDF the word boxes are OCR's character-count estimates, which can miss a
glyph, so the box is read off the page's ink instead (`ink.py`): the value's own ink when the line's ink splits
cleanly into its words, the line's ink when the value is the whole line. A line whose words the ink cannot tell apart
is marked as the line, and its note says so.

**As a selector.** Copy as Spec writes each `where` as one
[source_capture](https://github.com/zacharyyamaoka/source_capture) compact selector (source-highlighter PEP 0001 §9;
formerly source_msgs), so it parses wherever robotparts checks one:

| Selector | When |
|---|---|
| `page=N&xywh=percent:x,y,w,h` | a PDF or image: the words' box, rounded outward to 0.01 % |
| `text=prefix-,exact,-suffix` | a web page: the checked quote |
| `char=a,b` | a web page whose quote is not unique: code points into the pinned bytes |
| the OCR line's box | an OCR'd page whose words could not be told apart (with a note) |
| the cited cell's box or `xpath=` | the words were not located (with a note) |

`locate.where(row, bundle)` returns it as a `Where(selector, marks, note)`; see the
[gallery](../gallery/plot_03_where_on_the_page.md) and the [contract](contract.md) §7.
