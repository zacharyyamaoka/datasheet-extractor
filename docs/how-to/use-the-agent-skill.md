# Use the agent skill

[`skills/datasheet-extractor/SKILL.md`](https://github.com/zacharyyamaoka/datasheet-extractor/blob/main/skills/datasheet-extractor/SKILL.md) is the agent skill (a stub, v0): how an
AI agent runs the extractor and what it gets back. Zach (2026-10-29): "it will likely be a skill for the AI agent".

Link it into an agent's skills folder, e.g. `ln -s <checkout>/skills/datasheet-extractor ~/.claude/skills/`. The
skill tells the agent to fetch a URL first, pass the part number, use Option 1, and show only `kept` values — the same
rules as [Extract a datasheet](extract-a-datasheet.md).
