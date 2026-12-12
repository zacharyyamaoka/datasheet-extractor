# Install it

```mermaid
flowchart LR
  pip["pip install<br/>datasheet-extractor"] --> need["to read a NEW sheet:<br/>logged-in claude or codex CLI<br/>+ poppler"]
  pip --> replay["to replay a recorded reply:<br/>nothing else"]
  need -.->|"optional"| mk["Markdownify checkout:<br/>PDFs and page images read better"]
  pip -.->|"[show] extra"| sh["source-highlighter:<br/>result.highlight()"]
```

<!-- --8<-- [start:install] -->
```bash
pip install "datasheet-extractor @ git+https://github.com/zacharyyamaoka/datasheet-extractor"
```

To read a new sheet it also needs a logged-in `claude` (or `codex`) CLI and poppler (`pdftotext`, `pdftoppm`). With a
[Markdownify](https://github.com/zacharyyamaoka/markdownify) checkout on the machine, PDFs and page images go through
it first, which reads tables better; without one, PDFs and web pages are read directly. Replaying a recorded reply
(the quick start below) needs none of them. `result.highlight()` draws with the `show` extra
(`datasheet-extractor[show]`: source-highlighter).
<!-- --8<-- [end:install] -->
