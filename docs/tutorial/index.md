# Tutorial

Learn it by doing, from the simplest use to the most complex. Each step is one example in the
[gallery](../gallery/index.md), in order. The examples are `examples/plot_NN_*.py` and run on every docs build against
the committed fixtures (Markdownify bundles of synthetic datasheets and the model reply recorded for each), so what you
see is what the code printed and drew — with no model call and no network.

1. **[A field list](../gallery/plot_01_fields.md)** — what to read is the caller's: keys, labels, units.
2. **[Check a model's reply](../gallery/plot_02_check_a_reply.md)** — code checks every cited row; kept, or dropped with its reasons.
3. **[Where each value is printed](../gallery/plot_03_where_on_the_page.md)** — from the cited cell to the words, as a source_capture selector, drawn on the page.
4. **[A web page](../gallery/plot_04_a_web_page.md)** — the same on saved HTML: a text quote checked to match one place.
5. **[Copy as Spec](../gallery/plot_05_copy_as_spec.md)** — the kept rows as a paste-ready robot_models source file.
6. **[Source in, datasheet .py out](../gallery/plot_06_source_in_datasheet_out.md)** — all of it in one call: `extract_datasheet(Source, fields)` returns the robotparts source file.
7. **[No field list, or one](../gallery/plot_07_no_field_list.md)** — the list is optional: none reads everything the sheet prints under its own names; `match=` sets how tightly a label must sit.

Then run it on a real datasheet: [Source in, datasheet .py out](../how-to/source-in-datasheet-out.md).
