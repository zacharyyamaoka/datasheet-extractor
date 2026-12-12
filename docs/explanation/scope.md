# Scope

What this package does, and what it leaves to others. Moved here from the README (Zach, 2026-12-11: "really slim it
down... most of the stuff should be in the documentation"); the docs home includes the marked section.

```mermaid
flowchart LR
  src(["PDF · page image · saved web page"]) --> pkg["datasheet-extractor<br/>read · check · locate"]
  pkg --> out(["checked values, each with the words<br/>that print it, or dropped with a reason"])
  mk["markdownify<br/>convert · capture a URL"] -.->|"out of scope: called"| pkg
  sh["source-highlighter<br/>draw a value on its source"] -.->|"out of scope: called"| pkg
  sc["source_capture<br/>Source type · selectors"] -.->|"out of scope: called"| pkg
  rp["robotparts<br/>owns the part files"] -.->|"out of scope: receives pasted text"| out
```

<!-- --8<-- [start:scope] -->
**In scope:**

- Reading the values a datasheet states, for a field list or (with none) everything it prints, each checked against
  the source by code and kept or dropped with its reasons — never silently left out.
- Locating each kept value: the cited cell or block, then the words that print it (`raw_grounding`), written as a
  [source_capture](https://github.com/zacharyyamaoka/source_capture) selector.
- The Sources app: queue, review beside the source, publish per product; Copy as Spec for robotparts.
- The evaluation of Option 1 against Option 2 (`eval/`).

**Out of scope, and where to look instead:**

- **Converting a source to markdown, capturing a URL.** [Markdownify](https://github.com/zacharyyamaoka/markdownify)
  (`markdownify`, `markdownify capture`); this package calls it.
- **Drawing a value on its source.** [source-highlighter](https://github.com/zacharyyamaoka/source-highlighter),
  vendored into the Sources app.
- **The `Source` type and the selectors.** [source_capture](https://github.com/zacharyyamaoka/source_capture).
- **What a part is, and its file.** [robotparts](https://robotparts.dev) owns the part files; the app hands over
  text to paste, never writes one.
<!-- --8<-- [end:scope] -->
