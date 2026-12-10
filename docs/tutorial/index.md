# Tutorial

Learn it by doing, from the simplest use to the most complex. Each step is one example in the
[gallery](../gallery/index.md), in order. The examples are `examples/plot_NN_*.py` and run on every docs build against
the committed fixtures (Markdownify bundles of synthetic datasheets and the model reply recorded for each), so what you
see is what the code printed and drew — with no model call and no network.

1. **[A field list](../gallery/plot_01_fields.md)** — what to read is a Python list you import: keys, labels in any language, units.
2. **[Check a model's reply](../gallery/plot_02_check_a_reply.md)** — code checks every cited value; kept, or dropped with its reason.
3. **[Where each value is printed](../gallery/plot_03_where_on_the_page.md)** — each kept value's words as a source_capture selector, boxed on the page by source-highlighter.
4. **[A web page](../gallery/plot_04_a_web_page.md)** — the same on saved HTML: a text quote checked to match one place.
5. **[No field list, or one](../gallery/plot_05_no_field_list.md)** — the list is optional: none reads everything the sheet prints under its own names; `match=` sets how tightly a label must sit.
6. **[Source in, datasheet .py out](../gallery/plot_06_source_in_datasheet_out.md)** — all of it in one call: `extract_datasheet(source, fields)` returns the robotparts source file.

Then run it on a real datasheet: [Source in, datasheet .py out](../how-to/source-in-datasheet-out.md).
