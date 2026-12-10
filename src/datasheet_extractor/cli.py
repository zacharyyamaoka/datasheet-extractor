"""`extract <source> --fields fields/actuator.json --option 1|2 [--model claude|codex] [--part-model P] --out DIR`

Writes DIR/values.json (CONTRACT §7) and DIR/run.json (timings, LLM calls, where the raw event stream is). Every
proposed value is in values.json: `verdict: kept`, or `verdict: dropped` with the checker's reasons — never silently
left out.

- Option 1: `uv run --directory /home/bam/markdownify markdownify <source> --out DIR/bundle`, then one model call over the
  tagged markdown, then the id checker (option1.py).
- Option 2: one model call on the raw source only (page images for a PDF or an image, robotparts' page text for
  HTML), then robotparts' quote checker (option2.py).

DIR/llm/ keeps the call's prompt, schema, argv, raw events.jsonl and the parsed output.

`extract serve [--port 0] [--home DIR] [--products …]` runs the Sources app instead (CONTRACT.md; sources/server.py).
`extract as-spec <source id> [--home DIR] [--product ID] [--spec] [--write]` prints a source's kept rows, paste-ready: a
whole robotparts.datasheet source file (`source = Source(...)` + `datasheet = Datasheet(source, key=Spec(..., raw=...,
at=PageBox(...)))`, free-form keys, for robotparts user/parts), or with `--spec` `Spec(...)` lines for a catalogue part
file. `--write` (with `--product`, an own part of a robotparts provider) writes the source file and copies its raw file
into that part's `sources/` instead; it refuses, changing nothing, when the .py already exists.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time

from . import fields as fields_module
from . import llm, option1, option2
from .values import document, source_record


def _ask(reply: dict | None, backend: str, system_prompt: str, prompt: str, schema: dict, run_dir: pathlib.Path,
         llm_model: str | None, images: list | None = None) -> llm.LlmResult:
    """The model call, or, given a recorded `reply`, that reply in its place (no call; the prompt is still written
    to run_dir so the run shows what the model would have read)."""
    if reply is None:
        return llm.extract(backend, system_prompt, prompt, schema, run_dir, llm_model, images)
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "prompt.txt").write_text(prompt, encoding="utf-8")
    (run_dir / "output.json").write_text(json.dumps(reply, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return llm.LlmResult(backend, None, reply, None, run_dir, None, 0.0)


def extract(source: pathlib.Path, fields_path, option: int, backend: str, part_model: str | None,
            out: pathlib.Path, llm_model: str | None = None, bundle: pathlib.Path | None = None,
            reply: dict | None = None, *, keep_unlisted: bool = False, match: str = "label") -> dict:
    """One source, one option, one model call (none when a recorded `reply` is given: it is checked in the model's
    place). `bundle` (Option 1): a Markdownify bundle already made from this
    very source, reused instead of running markdownify again (its sha256 must match). `fields_path`: a fields.json
    path, or fields already loaded (`fields.load`), which are then written to DIR/fields.json so the run stays
    self-contained (`rejudge` reads them back from there); None reads every value the source prints, under its own
    printed names. `keep_unlisted`: with a field list, also every other value, checked against its printed label.
    `match`: how tightly a value's label must sit (fields.MATCHES; docs/peps/0003-optional-fields-and-match.md).
    run.json and values.json name `keep_unlisted`, `match` and a missing field list only when they are not the
    defaults, so a default run writes what it always did."""
    start = time.time()
    fields_module.check_match(match)
    out.mkdir(parents=True, exist_ok=True)
    if fields_path is None:
        fields = ()
    elif isinstance(fields_path, (str, pathlib.PurePath)):
        fields = fields_module.load(pathlib.Path(fields_path))
    else:
        fields = tuple(fields_path)
        fields_path = out / "fields.json"
        fields_path.write_text(json.dumps(fields_module.dump(fields), ensure_ascii=False, indent=2) + "\n",
                               encoding="utf-8")
    record = source_record(source)
    media_type = option2.media_type_of(source)
    run = {"source": str(source), "media_type": media_type, "option": option, "backend": backend,
           "part_model": part_model, "fields": str(fields_path) if fields_path is not None else None, "llm_calls": 0,
           "markdownify_seconds": None}
    unlisted = keep_unlisted or not fields
    read = None
    if unlisted or match != "label":
        read = {"fields": "none" if not fields else "listed+unlisted" if keep_unlisted else "listed", "match": match}
        run["read"] = read
    if option == 1:
        if bundle is not None:
            made = json.loads((bundle / "source.json").read_text(encoding="utf-8"))
            if not option1.made_from(made, record["sha256"]):
                raise ValueError(f"{bundle} was made from {made.get('sha256')}, not this source ({record['sha256']})")
            run["bundle"] = str(bundle)
            bundle_dir = bundle
        else:
            bundle_dir = out / "bundle"
            run["markdownify_seconds"], run["markdownify"] = option1.run_markdownify(source, bundle_dir)
        bundle = option1.Bundle.load(bundle_dir)
        prompt = option1.build_prompt(bundle, fields, part_model, unlisted)
        result = _ask(reply, backend, option1.SYSTEM_PROMPT, prompt, option1.output_schema(fields, unlisted),
                      out / "llm", llm_model)
        run["llm_calls"] += reply is None
        verdicts, part = option1.judge(result.output, fields, bundle, part_model, match=match, unlisted=unlisted)
        pipeline = "option1"
    elif option == 2:
        checked = option2.Source(source, media_type)
        if media_type == "text/html":
            images, page_text = [], checked.pages[0]
        elif media_type == "application/pdf":
            images, page_text = option2.render_pages(source, out / "pages"), None
        else:
            images, page_text = [source.resolve()], None
        prompt = option2.build_prompt(fields, part_model, page_text, len(images), unlisted)
        result = _ask(reply, backend, option2.SYSTEM_PROMPT, prompt,
                      option2.output_schema(fields, bool(images), unlisted), out / "llm", llm_model, images)
        run["llm_calls"] += reply is None
        verdicts, part = option2.judge(result.output, fields, checked, part_model, match=match, unlisted=unlisted)
        pipeline = "option2"
    else:
        raise ValueError(f"--option is 1 or 2, not {option!r}")
    model_name = f"{result.model} via {result.cli_version}" if result.model else None
    values = document(record, pipeline, model_name, part, verdicts, checked if option == 2 else None, read)
    (out / "values.json").write_text(json.dumps(values, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    kept = sum(1 for verdict in verdicts if verdict.kept)
    run.update({"llm_seconds": result.seconds, "llm_error": result.error, "llm_model": result.model,
                "events": str(result.run_dir / "events.jsonl"), "proposed": len(verdicts), "kept": kept,
                "dropped": len(verdicts) - kept, "seconds": round(time.time() - start, 2)})
    if unlisted:
        run["unlisted"] = sum(1 for verdict in verdicts if verdict.kept and verdict.unlisted)
    (out / "run.json").write_text(json.dumps(run, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return run


def as_spec_main(argv: list[str]) -> int:
    """`extract as-spec <source id> [--home DIR] [--product ID] [--products SPEC] [--spec] [--write]`: the Copy as Spec
    text on stdout (the same text the Sources app's buttons copy), for an agent or a pipe; where to save it on stderr.
    Exit 1 with the reason on stderr when there is no such source or nothing is kept. `--write` (needs `--product`, an
    own part of a robotparts provider) writes the text to `save_as["py"]` and copies `save_as["raw_from"]` to
    `save_as["raw"]` instead of printing; it refuses ("... exists", exit 1, nothing changed) when the .py is there."""
    from .sources.server import ApiError, App
    from .sources.store import default_home
    parser = argparse.ArgumentParser(prog="extract as-spec", description="A source's kept rows (not rejected, kept by "
                                     "the checker, or added by hand), paste-ready: a robotparts.datasheet source file for "
                                     "robotparts user/parts/<id>/sources/<name>.py (default), or `\"key\": Spec(...)` "
                                     "lines for a catalogue part file's `specs={...}` (--spec). Every value carries "
                                     "where the source prints it.")
    parser.add_argument("source", help="the source id (first 12 hex of its sha256)")
    parser.add_argument("--home", type=pathlib.Path, default=default_home(),
                        help="the Sources app's state (default: $DATASHEET_EXTRACTOR_HOME or "
                        "~/.local/share/datasheet-extractor/)")
    parser.add_argument("--product", help="only the rows assigned to this product id")
    parser.add_argument("--products", help="robotparts:<repo> | file:<path>/products.json, as for `extract serve`")
    parser.add_argument("--spec", action="store_true", help="robotparts Spec(...) lines (a catalogue parts/<id> file) "
                        "instead of a source file")
    parser.add_argument("--write", action="store_true", help="write the source file and a copy of its raw file into "
                        "the --product's robotparts user/parts folder (sources/<name>.py + sources/<name>.<ext>); "
                        "refuses, changing nothing, when the .py exists")
    arguments = parser.parse_args(argv)
    if arguments.write and arguments.spec:
        print("extract as-spec: --write writes a source file; it does not take --spec", file=sys.stderr)
        return 2
    if arguments.write and not arguments.product:
        print("extract as-spec: --write needs --product <id>, the robotparts user/parts part to write into",
              file=sys.stderr)
        return 2
    try:
        app = App(arguments.home, arguments.products)
        answer = app.as_spec(arguments.source, arguments.product, "spec" if arguments.spec else "stated")
    except (ApiError, ValueError) as error:
        print(f"extract as-spec: {error}", file=sys.stderr)
        if isinstance(error, ApiError) and error.status == 404:
            known = [source["id"] for source in app.store.sources()]
            print(f"  sources in {arguments.home}: {', '.join(known) or 'none'}", file=sys.stderr)
        return 1
    if not answer["count"]:
        print(f"extract as-spec: no kept rows in source {arguments.source}"
              + (f" for product {arguments.product}" if arguments.product else ""), file=sys.stderr)
        return 1
    if arguments.write:
        return _write_source_file(app, arguments.product, answer)
    sys.stdout.write(answer["text"])
    save_as = answer.get("save_as")
    if save_as:
        print(f"extract as-spec: save as {save_as['py']}", file=sys.stderr)
        if save_as.get("raw_from"):
            print(f"  beside the raw file {save_as['raw']} (a copy of {save_as['raw_from']})", file=sys.stderr)
    return 0


def _write_source_file(app, product: str, answer: dict) -> int:
    """`as-spec --write`: the source file to `save_as["py"]` and its raw file copied to `save_as["raw"]`.
    WHY (Zach, 2026-12-10): "The extractor is the only thing that writes source files" — so it writes them itself,
    but never over one already there (a hand edit or an earlier read would be lost); exit 1 and change nothing."""
    import shutil

    from .sources.products import RobotParts
    entry = app.catalog.get(product) or {}
    save_as = answer.get("save_as") or {}
    if entry.get("provider") != RobotParts.USER or not entry.get("folder"):
        print(f"extract as-spec: --write needs a robotparts user/parts part; {product!r} has no part folder "
              f"(provider {entry.get('provider') or 'none'}; pass --products robotparts:<repo>)", file=sys.stderr)
        return 1
    py, raw = pathlib.Path(save_as["py"]), pathlib.Path(save_as["raw"])
    raw_from = pathlib.Path(save_as["raw_from"]) if save_as.get("raw_from") else None
    if py.exists():
        print(f"extract as-spec: {py} exists; not overwritten (move it aside to write a fresh one)", file=sys.stderr)
        return 1
    if raw_from is None or not raw_from.is_file():
        print("extract as-spec: the source's raw file is not readable (no bundle), so its source file cannot pin it; "
              "nothing written", file=sys.stderr)
        return 1
    if raw.exists() and raw.read_bytes() != raw_from.read_bytes():
        print(f"extract as-spec: {raw} exists with other bytes; not overwritten, nothing written", file=sys.stderr)
        return 1
    py.parent.mkdir(parents=True, exist_ok=True)
    if not raw.exists():
        shutil.copyfile(raw_from, raw)
    py.write_text(answer["text"], encoding="utf-8")
    print(f"extract as-spec: wrote {py} ({answer['count']} values) beside {raw.name}", file=sys.stderr)
    return 0


def as_spec_run(out: pathlib.Path, url: str | None, form: str = "spec", retrieved_at: str | None = None,
                makers_path: pathlib.Path | None = None) -> dict:
    """Copy as Spec for one finished `extract` run directory (its values.json, and its bundle when Option 1 made one),
    without the Sources app's home: {text, count, form}. The same pure functions the app's button calls (spec.py).

    WHY (2026-12-10, robot_part_maker's write stage): a pipeline extracts a source it captured itself and wants the
    paste-ready text for that run, cited to the URL it fetched; the app's state folder would be a second copy of the
    same run. `makers_path` judges `source_kind` against a given makers.toml (a scratch robotparts tree)."""
    answer = run_text(out, url, form, retrieved_at, makers_path)
    return {"text": answer["text"], "count": answer["count"], "form": answer["form"]}


def run_text(out: pathlib.Path, url: str | None, form: str = "spec", retrieved_at: str | None = None,
             makers_path: pathlib.Path | None = None, *, name: str | None = None, extension: str | None = None,
             empty: bool = False) -> dict:
    """`as_spec_run`'s work, shared with `extract_datasheet` (datasheet.py): {text, count, form, rows, dropped, name,
    media_type, part}. `name` / `extension` name the source file pair (`<name>.py` beside `<name><extension>`);
    `empty` gives a source file with an empty `Datasheet()` when nothing is kept (else the text is "")."""
    from .sources import effective as effective_module
    from .sources import spec as spec_module
    from . import locate
    if form not in ("spec", "stated"):
        raise ValueError(f"form is spec or stated, not {form!r}")
    values = json.loads((out / "values.json").read_text(encoding="utf-8"))
    record = effective_module.effective(values, None, None)
    rows = spec_module.kept_rows(record)
    dropped = [row for row in values.get("values") or [] if row.get("verdict") == "dropped"]
    made = values.get("source") or {}
    loaded = None
    bundle = out / "bundle" if (out / "bundle").is_dir() else None
    run_record = out / "run.json"
    if bundle is None and run_record.is_file():
        named = json.loads(run_record.read_text(encoding="utf-8")).get("bundle")
        bundle = pathlib.Path(named) if named else None
    texts = {}
    if bundle is not None:
        try:
            loaded = option1.Bundle.load(bundle)
            texts = {row["cite"]["id"]: loaded.printed(loaded.blocks[row["cite"]["id"]]) for row in rows
                     if (row.get("cite") or {}).get("id") in loaded.blocks}
        except (OSError, ValueError, KeyError):
            loaded = None
    wheres = {row["id"]: locate.where(row, loaded) for row in rows}
    run_media = json.loads(run_record.read_text(encoding="utf-8")).get("media_type") if run_record.is_file() else None
    media = made.get("media_type") or run_media or ""
    part = values.get("part") or {}
    manufacturer = (part.get("manufacturer") or {}).get("value")
    model = (part.get("model") or {}).get("value")
    makers = spec_module.load_makers(makers_path) if makers_path is not None else None
    name = name or spec_module.file_name(url, manufacturer, media)
    if form == "spec":
        text = spec_module.as_spec(rows, source_url=url, sha256=made.get("sha256"), retrieved_at=retrieved_at,
                                   manufacturer=manufacturer, paged=media == "application/pdf"
                                   or media.startswith("image/"), texts=texts, makers=makers, wheres=wheres)
    else:
        text = spec_module.as_stated(rows, source_url=url, sha256=made.get("sha256"), retrieved_at=retrieved_at,
                                     manufacturer=manufacturer, model=model, media_type=media, name=name,
                                     extension=extension, wheres=wheres, extractor=values.get("extractor"),
                                     makers=makers, empty=empty)
    return {"text": text, "count": len(rows), "form": form, "rows": rows, "dropped": dropped, "name": name,
            "media_type": media, "part": {"manufacturer": manufacturer, "model": model}}


def as_spec_run_main(argv: list[str]) -> int:
    """`extract as-spec-run <run dir> [--url URL] [--retrieved-at ISO] [--makers makers.toml] [--stated]`."""
    parser = argparse.ArgumentParser(prog="extract as-spec-run", description="Copy as Spec for one finished extract "
                                     "run directory: `\"key\": Spec(...)` lines (default) or a robotparts.datasheet source "
                                     "file (--stated), each value cited to --url.")
    parser.add_argument("run", type=pathlib.Path, help="an `extract ... --out DIR` directory")
    parser.add_argument("--url", help="the URL the source was fetched from (what each value cites)")
    parser.add_argument("--retrieved-at", help="when it was fetched (ISO 8601)")
    parser.add_argument("--makers", type=pathlib.Path, help="the makers.toml that judges source_kind")
    parser.add_argument("--stated", action="store_true", help="a robotparts.datasheet source file instead of Spec lines")
    arguments = parser.parse_args(argv)
    answer = as_spec_run(arguments.run, arguments.url, "stated" if arguments.stated else "spec",
                         arguments.retrieved_at, arguments.makers)
    if not answer["count"]:
        print(f"extract as-spec-run: no kept rows in {arguments.run}", file=sys.stderr)
        return 1
    sys.stdout.write(answer["text"])
    return 0


def datasheet_main(argv: list[str]) -> int:
    """`extract datasheet <file> [--fields F [--keep-unlisted]] [--match label|loose|value_only] [--part-model M]
    [--option 1|2] [--bundle DIR] [--write DIR]`: the robotparts source file for one source on stdout
    (`extract_datasheet`, datasheet.py). Without `--fields`, every value the source prints, under its own names.
    `--write DIR` also writes it as DIR/<name>.py beside a copy of the raw file, refusing (exit 1, nothing written)
    when either is there."""
    from source_capture import Source

    from .datasheet import extract_datasheet
    parser = argparse.ArgumentParser(prog="extract datasheet", description="Source in, robotparts datasheet source "
                                     "file out: one model call, the checker, then `source = Source(...)` + "
                                     "`datasheet = Datasheet(source, key=Spec(...))` on stdout.")
    parser.add_argument("source", type=pathlib.Path, help="a local PDF, PNG/JPEG/WebP or HTML file")
    parser.add_argument("--fields", type=pathlib.Path, help="fields.json (CONTRACT §7): read these first, each "
                        "checked against its labels (default: none, every value the source prints, under its own "
                        "printed names)")
    parser.add_argument("--keep-unlisted", action="store_true", help="with --fields, also keep every other value the "
                        "source prints, checked against its printed label and marked unlisted")
    parser.add_argument("--match", choices=fields_module.MATCHES, default="label", help="how tightly a value's label "
                        "must sit: label (default: a label right beside it), loose (a label anywhere in its block or "
                        "the next, any case, inside a word too), value_only (the value just has to be printed)")
    parser.add_argument("--part-model", help="the part number to pick in a table with one column (or row) per model")
    parser.add_argument("--option", type=int, choices=(1, 2), help="1: Markdownify bundle + cited ids; 2: single "
                        "shot on the raw source (default: chosen from the source's type)")
    parser.add_argument("--bundle", type=pathlib.Path, help="Option 1: a Markdownify bundle of these very bytes")
    parser.add_argument("--model", choices=("claude", "codex"), default="claude", help="which logged-in CLI")
    parser.add_argument("--llm-model", help="override the CLI's model")
    parser.add_argument("--url", help="the URL the file was fetched from (the Source's origin: url= and read_on=)")
    parser.add_argument("--out", type=pathlib.Path, help="keep the run (values.json, run.json, llm/) in this folder")
    parser.add_argument("--write", type=pathlib.Path, metavar="DIR", help="also write DIR/<name>.py beside a copy of "
                        "the raw file; refuses when either exists")
    arguments = parser.parse_args(argv)
    try:
        source = Source.from_file(arguments.source, origin=arguments.url)
        result = extract_datasheet(source, arguments.fields, part_model=arguments.part_model, option=arguments.option,
                                   bundle=arguments.bundle, model=arguments.model, out=arguments.out,
                                   llm_model=arguments.llm_model, keep_unlisted=arguments.keep_unlisted,
                                   match=arguments.match)
    except (OSError, ValueError, RuntimeError) as error:
        print(f"extract datasheet: {error}", file=sys.stderr)
        return 1
    sys.stdout.write(result.text)
    print(f"extract datasheet: {len(result.rows)} kept, {len(result.dropped)} dropped (Option {result.option}); "
          f"save as {result.name}.py beside {result.name}{result.extension}", file=sys.stderr)
    if arguments.write is not None:
        try:
            written = result.write(arguments.write)
        except FileExistsError as error:
            print(f"extract datasheet: {error}", file=sys.stderr)
            return 1
        print(f"extract datasheet: wrote {written}", file=sys.stderr)
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "datasheet":
        return datasheet_main(argv[1:])
    if argv and argv[0] == "as-spec-run":
        return as_spec_run_main(argv[1:])
    if argv and argv[0] == "serve":
        from .sources import server
        return server.main(argv[1:])
    if argv and argv[0] == "as-spec":
        return as_spec_main(argv[1:])
    parser = argparse.ArgumentParser(prog="extract", description="A datasheet and a field list in, checked values "
                                     "out (Markdownify CONTRACT §7).")
    parser.add_argument("source", type=pathlib.Path, help="a local PDF, PNG/JPEG or HTML file")
    parser.add_argument("--fields", type=pathlib.Path, required=True, help="fields.json (CONTRACT §7)")
    parser.add_argument("--option", type=int, choices=(1, 2), required=True,
                        help="1: Markdownify bundle + cited ids; 2: single shot on the raw source")
    parser.add_argument("--model", choices=("claude", "codex"), default="claude", help="which logged-in CLI")
    parser.add_argument("--llm-model", help="override the CLI's model (default: claude-opus-5-5 / gpt-6.1-sol)")
    parser.add_argument("--part-model", help="the part number to pick in a table with one column (or row) per model")
    parser.add_argument("--out", type=pathlib.Path, required=True, help="output directory")
    parser.add_argument("--bundle", type=pathlib.Path, help="Option 1: reuse a Markdownify bundle of this source")
    arguments = parser.parse_args(argv)
    run = extract(arguments.source, arguments.fields, arguments.option, arguments.model, arguments.part_model,
                  arguments.out, arguments.llm_model, arguments.bundle)
    print(json.dumps(run, ensure_ascii=False, indent=2))
    return 0 if run["llm_error"] is None else 1



def rejudge(out: pathlib.Path) -> dict:
    """Re-run the checker on a finished run's stored model reply (DIR/llm/output.json): no new LLM call. WHY: a
    checker fix must be measurable on the very replies it was judged against, as robotparts' `ingest rejudge` does."""
    run = json.loads((out / "run.json").read_text(encoding="utf-8"))
    values = json.loads((out / "values.json").read_text(encoding="utf-8"))
    output = json.loads((out / "llm" / "output.json").read_text(encoding="utf-8"))
    fields = () if run["fields"] is None else \
        fields_module.load(pathlib.Path(run["fields"]) if pathlib.Path(run["fields"]).is_absolute()
                           else pathlib.Path(__file__).resolve().parents[2] / run["fields"])
    read = run.get("read")
    how = {"match": (read or {}).get("match", "label"),
           "unlisted": not fields or (read or {}).get("fields") == "listed+unlisted"}
    source = pathlib.Path(run["source"])
    checked = None
    if run["option"] == 1:
        bundle = option1.Bundle.load(pathlib.Path(run.get("bundle") or out / "bundle"))
        verdicts, part = option1.judge(output, fields, bundle, run["part_model"], **how)
    else:
        checked = option2.Source(source, run["media_type"])
        verdicts, part = option2.judge(output, fields, checked, run["part_model"], **how)
    fresh = document(values["source"], values["extractor"]["pipeline"], values["extractor"]["model"], part, verdicts,
                     checked, read)
    (out / "values.json").write_text(json.dumps(fresh, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    kept = sum(1 for verdict in verdicts if verdict.kept)
    run.update({"proposed": len(verdicts), "kept": kept, "dropped": len(verdicts) - kept, "rejudged": True})
    (out / "run.json").write_text(json.dumps(run, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return run


if __name__ == "__main__":
    sys.exit(main())
