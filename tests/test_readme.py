"""The README's quick start is run, not trusted: it is the first thing anyone copies (package standard). It replays a
committed fixture's recorded model reply, so it needs no model, no Markdownify and no network."""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
README = REPO / "README.md"


def test_quickstart_runs(capsys, monkeypatch):
    monkeypatch.chdir(REPO)  # its paths are written as a reader in a checkout types them
    section = README.read_text(encoding="utf-8").split("[start:quickstart]")[1].split("[end:quickstart]")[0]
    code = re.search(r"```python\n(.*?)```", section, re.S).group(1)
    exec(compile(code, "README quick start", "exec"), {})
    out = capsys.readouterr().out
    assert "datasheet = Datasheet(" in out and 'where="page=1&xywh=percent:' in out, \
        "the quick start should print the source file, every kept value with its where"
    assert "7 kept, 2 dropped" in out
