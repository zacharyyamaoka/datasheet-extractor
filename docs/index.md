# datasheet-extractor

<!-- WHY a hero (Zach, 2026-12-10: "a hero video/image/diagram on each home page that really at a glance tells you what
you want to see"). The package's own output on a committed fixture (tools/mkdocs_hooks/hero.py copies it from the first gallery example). -->
<figure class="hero" markdown>
![The first gallery example's result: every place the actuator field list's labels are printed on a real datasheet, boxed by source-highlighter](assets/hero.png)
<figcaption>Real output, refreshed on every docs build from the first gallery example (a committed fixture, no model call):
each label of the actuator field list is boxed where the sheet prints it.
How the parts fit: <a href="explanation/system/">System</a>.</figcaption>
</figure>

--8<-- "README.md:overview"

## Install

--8<-- "docs/how-to/install.md:install"

## Quick start

--8<-- "README.md:quickstart"

## Scope

--8<-- "docs/explanation/scope.md:scope"

## Where to go next

| | |
|---|---|
| [Tutorial](tutorial/index.md) | learn it by doing, simple → complex (the [gallery](gallery/index.md), in order) |
| [How-to](how-to/index.md) | recipes for one goal each: install it, extract a datasheet, run the Sources app, copy as spec, write a field list, run the bridge demo, run the evaluation, use the agent skill |
| [Reference](reference/index.md) | the API, generated from the code, and the CLI |
| [Explanation](explanation/index.md) | why: the [system](explanation/system.md) (a diagram of the parts), the [domain model](explanation/domain-model.md), the [contract](explanation/contract.md), the [scope](explanation/scope.md), Option 1 vs Option 2, where a value is printed, the release gate, the repo's folders, the [decisions](peps/index.md) |
| [Changelog](changelog.md) | what changed in each version; how versions are numbered: [versioning](explanation/versioning.md) |
