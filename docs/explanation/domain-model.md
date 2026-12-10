# Domain model

The types this package speaks, with their fields and functions: first as Python stubs (what you'd type
to use them; bodies are `...`), then as blocks. Both are drawn
from the code on every docs build (`tools/mkdocs_hooks/domain_model.py`), so they can't drift. Arrows: `<|--` the
other type is a kind of this one, `-->` a field holds the other type, `..>` a function or method returns it. Boxes
group the types by module.

How one becomes the next, for one source:

- A **`Field`** is one thing to read (`fields.load` reads a field list): its key, the labels a datasheet prints it
  under, its units and kind.
- A **`Bundle`** is the source after Markdownify: the markdown, and the index of every block, table cell and word with
  its box. A **`Grid`** is one table of it laid out by row and column, so code (not the model) reads the headers.
- `llm.extract` asks the model once and returns an **`LlmResult`**: the proposed rows, as the model said them.
- `option1.judge` checks each proposed row against the bundle and the fields and returns a **`Verdict`** per row:
  `kept`, or dropped with its `reasons`; a kept one carries its `grounding` (the cited cell) and `raw_grounding`.
- `locate.where` turns a kept verdict into a **`Where`**: one source_capture selector for the words that print the
  value, and whether it marks the words, the line or only the cell. `values.document` writes the verdicts as
  values.json.
- `extract_datasheet` runs all of it for one `Source` and returns an **`ExtractedDatasheet`**: the robotparts source
  file's text, its name, the kept and dropped rows, and `.write(folder)`. `compare_datasheets` holds such a file to a
  human-verified one and returns a **`Comparison`**: the keys that agree, differ, are missing or extra.

Only the extraction core is drawn here: the Sources app's types (`Store`, `Queue`, `App`) are its HTTP server and its
state on disk, described in the [contract](contract.md).

<!-- domain-model modules="datasheet_extractor.fields datasheet_extractor.llm datasheet_extractor.option1 datasheet_extractor.values datasheet_extractor.locate datasheet_extractor.datasheet datasheet_extractor.compare" -->
