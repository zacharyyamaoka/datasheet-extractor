# Option 1 vs Option 2

```mermaid
flowchart LR
  subgraph one["Option 1"]
    b["Markdownify bundle<br/>an id per block and cell"] --> m1{{"model cites an id"}} --> c1["code: id real · raw in the cell<br/>· headers carry the label"]
  end
  subgraph two["Option 2"]
    r["raw source<br/>page images or page text"] --> m2{{"model quotes the page"}} --> c2["code: quote on the page<br/>· label bound to the number"]
  end
  c1 --> v[("values.json: kept or dropped")]
  c2 --> v
```

Two ways to get checked values out of one model call:

- **Option 1:** the source through Markdownify; the model reads the tagged markdown (`⟦id⟧` starts every block and
  table cell) and cites an id per value. Code, not the model, then finds the id (a closed set), checks `raw` is in
  that cell and the value is printed in `raw`, and reads the row and column headers from the index's grid — requiring
  one of them to carry the field's label and, in a comparison table, the other to name `--part-model`.
- **Option 2:** one model call on the raw source (page images, or the page text for HTML), checked like robotparts'
  `check.py`: the quote must be on the page and the label bound to the number.

**Why cite ids** (research note 2026-10-29): a quote grounds a string, not a table relation. In a comparison table the
header that names the model sits rows above the number, and small models pick the right column only 30 % of the time
against 72 % for the row. So the model names the cell and code names the column.

## Results (2026-10-29)

![Coverage and location per option, model and format: Option 1 keeps 0.94-0.98 of the truth rows and boxes all of them on their words; Option 2 keeps 0.35-0.40 and none from a PNG](../assets/option1-vs-option2.png)

**Option 1 beats Option 2 on the synthetic set at equal precision (1.0 both): coverage 0.968 vs 0.25–0.27, location
1.0 vs 0.91–0.94.** On robotparts' real pages (R0) Option 2 reproduces robotparts slightly better (recall 0.98–1.0 vs
0.96–0.98) — robotparts' values were made by that very Option 2 pipeline — while Option 1 adds 39–41 values robotparts
did not have, 15 of them from comparison tables. So "strictly better" holds on coverage and location, not on R0 recall.

Option 2 can never keep a value from a PNG: there is nothing to check its quote or box against. The full tables, where
each option won and the checker's drop reasons: [eval/RESULTS.md](https://github.com/zacharyyamaoka/datasheet-extractor/blob/main/eval/RESULTS.md). How to rerun it:
[Run the evaluation](../how-to/run-the-evaluation.md).
