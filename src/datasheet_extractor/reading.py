"""Source → (bundle) → reply → checked values: the pipeline `extract_datasheet` and the `extract` command share.

    bundle = bundle_for(raw, given, cache_root, scratch)         # Option 1: Markdownify's bundle (given, cached or made)
    values, run = read_values(raw, fields, option, bundle=..., ...) # one model call (or a recorded / cached reply),
                                                                    # then the checker at `match`: values.json's document

Option 1 shows the model Markdownify's tagged markdown and checks the ids it cites (option1.py); Option 2 shows it the
raw source and checks its quotes (option2.py). With no field list the model reads every value printed, each checked
against its own printed label (fields.sheet_field); `keep_unlisted` asks for the rest beside a list; `match` is how
tightly a label must sit (docs/peps/0003-optional-fields-and-match.md).
"""

from __future__ import annotations

import json
import pathlib
import shutil
import time

from . import cache, llm, option1, option2
from .fields import Field, check_match
from .values import document, sha256_of, source_record


def _with_raw(bundle: pathlib.Path, raw: pathlib.Path, scratch: pathlib.Path) -> pathlib.Path:
    """`bundle` itself when it holds its `source.<ext>`, else a copy of its files beside the raw bytes.
    WHY: a bundle committed without its raw file (robotparts' raw files are private by default, robotparts PEP 0005,
    and tests/golden/ is public) still needs them for locate.py's ink and text-layer reads, or a value's `where`
    would depend on which copy of the bundle ran."""
    if any(path.suffix != ".json" for path in bundle.glob("source.*")):
        return bundle
    joined = scratch / "bundle-with-raw"
    joined.mkdir(parents=True, exist_ok=True)
    for path in bundle.iterdir():
        if path.is_file():
            shutil.copyfile(path, joined / path.name)
    rendered = json.loads((bundle / "source.json").read_text(encoding="utf-8")).get("rendered_from")
    if rendered:
        # a bundle of an outlined PDF's page image (option1.run_markdownify): the page is rendered again, the same way
        option1.render_page(raw, joined / "source.png", int(rendered.get("dpi") or option1.RENDER_DPI))
    else:
        shutil.copyfile(raw, joined / f"source{raw.suffix.lower()}")
    return joined


def bundle_for(raw: pathlib.Path, given: pathlib.Path | None, cache_root: pathlib.Path | None,
               scratch: pathlib.Path, *, join_raw: bool = True) -> tuple[pathlib.Path, dict]:
    """Option 1's Markdownify bundle of `raw` and what making it took ({bundle} or {markdownify_seconds, markdownify}):
    `given` (it must have been made from these very bytes), else the cached one, else Markdownify run now."""
    sha256 = sha256_of(raw)
    if given is not None:
        made = json.loads((given / "source.json").read_text(encoding="utf-8"))
        if not option1.made_from(made, sha256):
            raise ValueError(f"{given} was made from {made.get('sha256')}, not this source ({sha256})")
        return (_with_raw(given, raw, scratch) if join_raw else given), {"bundle": str(given)}
    made = {}

    def make(folder: pathlib.Path) -> None:
        made["markdownify_seconds"], made["markdownify"] = option1.run_markdownify(raw, folder)

    if cache_root is not None:
        return cache.bundle(cache_root, sha256, make), made
    make(scratch / "bundle")
    return scratch / "bundle", made


def _ask(system: str, prompt: str, schema: dict, images: list, *, sha256: str, backend: str, llm_model: str | None,
         reply: dict | None, cache_root: pathlib.Path | None, run_dir: pathlib.Path) -> tuple[llm.LlmResult, bool]:
    """(the model's reply, whether the model was called): a recorded `reply` (no call), a cached one, or one call."""
    def answered(output: dict, model: str | None, version: str | None) -> llm.LlmResult:
        # WHY the prompt still written: the run shows what the model read, recorded reply or not
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "prompt.txt").write_text(prompt, encoding="utf-8")
        (run_dir / "output.json").write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return llm.LlmResult(backend, model, output, None, run_dir, version, 0.0)

    if reply is not None:
        return answered(reply, None, None), False
    stored = None
    if cache_root is not None:
        stored = cache.reply_path(cache_root, sha256, system, prompt, schema, backend,
                                  llm_model or llm.DEFAULT_MODELS[backend])
        hit = cache.load_reply(stored)
        if hit is not None:
            return answered(hit["output"], hit.get("model"), hit.get("cli_version")), False
    result = llm.extract(backend, system, prompt, schema, run_dir, llm_model, images)
    if stored is not None and result.error is None and result.output is not None:
        cache.save_reply(stored, result.output, result.model, result.cli_version)
    return result, True


def read_values(raw: pathlib.Path, fields: tuple[Field, ...] | None, option: int, *, bundle: pathlib.Path | None = None,
                part_model: str | None = None, keep_unlisted: bool = False, match: str = "label",
                backend: str = "claude", llm_model: str | None = None, reply: dict | None = None,
                cache_root: pathlib.Path | None = None, work: pathlib.Path) -> tuple[dict, dict]:
    """(values.json's document, the run record) for one source. `bundle`: Option 1's (`bundle_for`); `work`: where the
    model call's files (and Option 2's page images) go. No `fields` reads every printed value under its own name, and
    `keep_unlisted` the rest beside a list; `match` is how tightly a label must sit (docs/peps/0003). The run record
    and values.json name them only when not the defaults, so a default run writes what it always did."""
    start = time.time()
    check_match(match)
    fields = tuple(fields or ())
    unlisted = keep_unlisted or not fields
    read = None
    if unlisted or match != "label":
        read = {"fields": "none" if not fields else "listed+unlisted" if keep_unlisted else "listed", "match": match}
    media_type = option2.media_type_of(raw)
    if option == 1:
        checked = option1.Bundle.load(bundle)
        system, images = option1.SYSTEM_PROMPT, []
        prompt = option1.build_prompt(checked, fields, part_model, unlisted)
        schema = option1.output_schema(fields, unlisted)
    elif option == 2:
        checked = option2.Source(raw, media_type)
        if media_type == "text/html":
            images, page_text = [], checked.pages[0]
        elif media_type == "application/pdf":
            images, page_text = option2.render_pages(raw, work / "pages"), None
        else:
            images, page_text = [raw.resolve()], None
        system = option2.SYSTEM_PROMPT
        prompt = option2.build_prompt(fields, part_model, page_text, len(images), unlisted)
        schema = option2.output_schema(fields, bool(images), unlisted)
    else:
        raise ValueError(f"option is 1 or 2, not {option!r}")
    record = source_record(raw)
    result, called = _ask(system, prompt, schema, images, sha256=record["sha256"], backend=backend,
                          llm_model=llm_model, reply=reply, cache_root=cache_root, run_dir=work / "llm")
    judge = option1.judge if option == 1 else option2.judge
    verdicts, part = judge(result.output, fields, checked, part_model, match=match, unlisted=unlisted)
    model_name = f"{result.model} via {result.cli_version}" if result.model else None
    values = document(record, f"option{option}", model_name, part, verdicts, checked if option == 2 else None, read)
    kept = sum(verdict.kept for verdict in verdicts)
    run = {"source": str(raw), "media_type": media_type, "option": option, "backend": backend,
           "part_model": part_model, "llm_calls": int(called), **({"read": read} if read else {}),
           "llm_seconds": result.seconds, "llm_error": result.error, "llm_model": result.model,
           "events": str(result.run_dir / "events.jsonl"), "proposed": len(verdicts), "kept": kept,
           "dropped": len(verdicts) - kept, "seconds": round(time.time() - start, 2)}
    if unlisted:
        run["unlisted"] = sum(1 for verdict in verdicts if verdict.kept and verdict.unlisted)
    return values, run
