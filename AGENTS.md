# datasheet-extractor: for agents

This repo follows Zach's package standard (github.com/zacharyyamaoka/package_template). Its shape is the contract
between packages, so keep it:

- **README is the map, docs/ is the content.** README sections between `--8<-- [start:x]` / `[end:x]` markers are
  included into the docs home verbatim; write them once, in the README. Everything deeper goes in docs/.
- **docs/ has four kinds** (Diátaxis): tutorial/ (learning, simple → complex), how-to/ (one goal each), reference/
  (generated from docstrings — write docstrings, not pages), explanation/ (contract.md, why). Decisions are
  docs/peps/NNNN-slug.md, shown under the Explanation tab (see the "Record decisions" block below). Plus the gallery,
  built from `examples/plot_NN_*.py` on the committed fixtures in tests/fixtures/bundles/ (recorded replies: no model
  call, no network), run on every docs build.
- **One language, so its files sit at the root:** src/, tests/, examples/, pyproject.toml. eval/, fields/, scripts/
  and skills/ are this package's own and stay where they are (docs/explanation/repo-layout.md says what each holds).
- **package.toml holds facts about this package only.** Built on is generated from it; Used by is generated from the
  other packages' built_on (`python3 tools/package_graph.py --write --roots ~`). Never hand-edit either table.
- **Reports** (HTML about work done, and their builders) go in reports/, never docs/.

Run: `uv run pytest -q` · docs: `uv run --group docs mkdocs serve`

<!-- decisions:begin -->
## Record decisions

This package keeps one markdown file per decision in `docs/peps/NNNN-slug.md` — numbered,
append-only, readable as an Obsidian Base (vault `Decisions/BASE - Decisions.base`).

- **When:** a call with a real alternative that lost — an API shape, a dependency, a data
  format, a default, a trade-off Zach stated. Not a bug fix, not a rename. Tiny calls stay as an
  inline `WHY:` comment; a call that must survive a rewrite gets a record.
- **How:** `python3 ~/zach_brain/Settings/Scripts/decisions.py new <this repo> "<the decision as a sentence>"`,
  then fill it in: context (quote Zach verbatim when he made the call), options, decision, consequences.
- **Link it:** `related:` and the body use wikilinks — `[[0003-slug]]` for this repo's records,
  `[[Decisions/<repo>/0001-slug|<repo> 0001]]` for another package's, `[[PROJECT - X]]` for vault notes.
  Point the code at it: `# WHY: <one line> — see docs/peps/NNNN-slug.md`.
- **Never rewrite an old record to match new code.** A reversed call is a new record with
  `supersedes: "[[NNNN-old]]"`; set the old one's `status: superseded` and `superseded_by:`.
- Name the new record in your handoff in one line.
<!-- decisions:end -->
