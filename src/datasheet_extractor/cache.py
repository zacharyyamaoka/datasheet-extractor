"""A pure on-disk cache for the two slow, deterministic-enough steps: Markdownify's bundle and the model's reply.

    $XDG_CACHE_HOME/datasheet-extractor/   (else ~/.cache/datasheet-extractor; $DATASHEET_EXTRACTOR_CACHE overrides)
        bundles/<key>/    a Markdownify bundle, keyed by the source's sha256 and the package VERSION
        replies/<key>.json  a model reply, keyed by the source's sha256, the exact prompt, schema and system prompt
                            (so the field list, the part model and the option), the CLI and model, and VERSION

The same inputs give the same file without a second model call. Nothing in an entry depends on where or when it was
written, so it is safe to delete any of it at any time. `extract_datasheet(..., cache=False)` bypasses it;
`cache=<folder>` puts it elsewhere.

WHY (Zach, 2026-12-10): "all the markdown conversion stuff happens internally. and you can add functional caching if
you want" — a value of a function of its inputs, never state that could go stale under them.
"""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import shutil
import tempfile
from collections.abc import Callable

from . import VERSION


def folder(cache: bool | str | os.PathLike | None) -> pathlib.Path | None:
    """The cache folder `cache` names: None for False/None, a given folder, else the default one."""
    if cache is None or cache is False:
        return None
    if cache is not True:
        return pathlib.Path(cache)
    named = os.environ.get("DATASHEET_EXTRACTOR_CACHE")
    if named:
        return pathlib.Path(named)
    base = os.environ.get("XDG_CACHE_HOME") or pathlib.Path.home() / ".cache"
    return pathlib.Path(base) / "datasheet-extractor"


def key(*parts) -> str:
    """One hash of `parts` (any JSON-able values) and the package VERSION."""
    text = json.dumps([VERSION, *parts], ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def bundle(root: pathlib.Path, sha256: str, make: Callable[[pathlib.Path], object]) -> pathlib.Path:
    """The Markdownify bundle of the bytes `sha256` from the cache at `root`; on a miss `make(folder)` fills a fresh
    folder, which is then moved in whole (a half-written bundle is never seen)."""
    target = root / "bundles" / key("markdownify", sha256)
    if (target / "index.json").is_file():
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    work = pathlib.Path(tempfile.mkdtemp(prefix="bundle-", dir=target.parent))
    try:
        make(work / "bundle")
        if not target.exists():
            (work / "bundle").rename(target)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return target


def reply_path(root: pathlib.Path, *parts) -> pathlib.Path:
    return root / "replies" / f"{key('reply', *parts)}.json"


def load_reply(path: pathlib.Path) -> dict | None:
    """A cached reply: {output, model, cli_version}, or None."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def save_reply(path: pathlib.Path, output: dict, model: str | None, cli_version: str | None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    scratch = path.with_suffix(f".{os.getpid()}.tmp")
    scratch.write_text(json.dumps({"output": output, "model": model, "cli_version": cli_version}, ensure_ascii=False,
                                  indent=1) + "\n", encoding="utf-8")
    scratch.replace(path)
