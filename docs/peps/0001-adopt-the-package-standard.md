---
type: decision
id: "0001"
title: "datasheet-extractor follows the package standard (package_template)"
package: datasheet-extractor
status: accepted
date: 2026-12-10
decided_by: Zach
supersedes:
superseded_by:
related: ["[[Package Decisions — Standard (2026-12-10)]]", "[[Standard Software Package Git Templates]]"]
tags: [decision]
---

# 0001 · datasheet-extractor follows the package standard (package_template)

## Context

Zach, 2026-12-10 (zach_brain "Standard Software Package Git Templates"): "all of my packages it would be nice if I get
a standard format for them … so all the software I am making kinda has the same shape."

Before this, the README carried the whole manual (options, where a value is printed, Copy as Spec, the bridge demo),
CONTRACT.md sat at the root, and there was no docs site, no gallery and no record of which packages this one stands on.

## Options

- Keep the hand-made layout: every repo in the family (source_capture, source-highlighter, dataclass_values, this
  one) read differently.
- A stock generator template unchanged (scientific-python/cookie): no Diátaxis folders, no gallery, no dependency graph.
- **package_template** (copier): Diátaxis docs on MkDocs Material, a light README map, a gallery from
  `examples/plot_NN_*.py`, generated Built on / Used by from `package.toml`, and these decision records.

## Decision

Migrated onto github.com/zacharyyamaoka/package_template's shape by hand, following source-highlighter's migration
(36d8940): README reduced to the standard headings; its long sections moved to docs/how-to and docs/explanation;
CONTRACT.md → `docs/explanation/contract.md` (the root file points there); `package.toml` (package/1); the gallery
replays the committed fixtures' recorded replies, so the docs build needs no model and no network. No Python module
moved or was renamed; `eval/`, `fields/`, `scripts/` and `skills/` stay where they are.

## Consequences

Every package reads the same way and restyles together; changes to the shape go into the template, never one repo.
`tests/test_readme.py` runs the README quick start, so it cannot rot. Docs build on Python 3.13 (`.python-version`)
until mkdocs-gallery runs on 3.14.
