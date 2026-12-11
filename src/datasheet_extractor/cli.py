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
whole robotparts.datasheet source file (`src = Source(...)` + `datasheet = Datasheet(source, key=Spec(..., raw=...,
at=PageBox(...)))`, free-form keys, for robotparts user/parts), or with `--spec` `Spec(...)` lines for a catalogue part
file. `--write` (with `--product`, an own part of a robotparts provider) writes the source file and copies its raw file
into that part's `sources/` instead; it refuses, changing nothing, when the .py already exists.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

from . import fields as fields_module
from . import option1, option2
from .datasheet import source_file
from .reading import bundle_for, read_values
from .values import document


def extract(source: pathlib.Path, fields_path, option: int, backend: str, part_model: str | None,
            out: pathlib.Path, llm_model: str | None = None, bundle: pathlib.Path | None = None,
            reply: dict | None = None, *, keep_unlisted: bool = False, match: str = "label") -> dict:
    """One source, one option, one model call (none when a recorded `reply` is given: it is checked in the model's
    place), written to `out` as values.json and run.json (reading.read_values does the work). `bundle` (Option 1): a
    Markdownify bundle already made from this very source, reused instead of running markdownify again (its sha256
    must match). `fields_path`: a fields.json path, or `Field`s, which are then written to DIR/fields.json so the run
    stays self-contained (`rejudge` reads them back from there); None reads every value the source prints, under its
    own printed names. `keep_unlisted`, `match`: as `extract_datasheet`'s (docs/peps/0003-optional-fields-and-match.md)."""
    fields_module.check_match(match)
    out.mkdir(parents=True, exist_ok=True)
    fields = fields_module.resolve(fields_path)
    if fields_path is not None and not isinstance(fields_path, (str, pathlib.PurePath)):
        fields_path = out / "fields.json"
        fields_path.write_text(fields_module.to_json(fields), encoding="utf-8")
    made, how = bundle_for(source, bundle, None, out, join_raw=False) if option == 1 else (None, {})
    values, run = read_values(source, fields, option, bundle=made, part_model=part_model, keep_unlisted=keep_unlisted,
                              match=match, backend=backend, llm_model=llm_model, reply=reply, work=out)
    run = {**run, "fields": str(fields_path) if fields_path is not None else None, "markdownify_seconds": None, **how}
    (out / "values.json").write_text(json.dumps(values, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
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
    """`as_spec_run`'s work: a finished run folder's values.json (and its bundle) through `datasheet.source_file`."""
    values = json.loads((out / "values.json").read_text(encoding="utf-8"))
    run = json.loads((out / "run.json").read_text(encoding="utf-8")) if (out / "run.json").is_file() else {}
    folder = out / "bundle" if (out / "bundle").is_dir() else (pathlib.Path(run["bundle"]) if run.get("bundle") else None)
    try:
        bundle = option1.Bundle.load(folder) if folder is not None else None
    except (OSError, ValueError, KeyError):
        bundle = None
    return source_file(values, bundle, url=url, media_type=run.get("media_type") or "", form=form,
                       retrieved_at=retrieved_at, makers_path=makers_path, name=name, extension=extension, empty=empty)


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


def _field_list(named: str | None):
    """`--fields`: a fields.json path, `package.module:NAME` (a Python field list), or None."""
    if named is None or ":" not in named or pathlib.Path(named).exists():
        return named
    import importlib
    module, name = named.split(":", 1)
    return getattr(importlib.import_module(module), name)


def datasheet_main(argv: list[str]) -> int:
    """`extract datasheet <file> [--fields F [--keep-unlisted]] [--match label|loose|value_only] [--part-model M]
    [--option 1|2] [--bundle DIR] [--write DIR]`: the robotparts source file for one source on stdout
    (`extract_datasheet`, datasheet.py). Without `--fields`, every value the source prints, under its own names.
    `--write DIR` also writes it as DIR/<name>.py beside a copy of the raw file, refusing (exit 1, nothing written)
    when either is there."""
    from source_capture import Source

    from .datasheet import extract_datasheet
    parser = argparse.ArgumentParser(prog="extract datasheet", description="Source in, robotparts datasheet source "
                                     "file out: one model call, the checker, then `src = Source(...)` + "
                                     "`datasheet = Datasheet(key=Spec(..., src=src))` on stdout.")
    parser.add_argument("source", type=pathlib.Path, help="a local PDF, PNG/JPEG/WebP or HTML file")
    parser.add_argument("--fields", help="a field list: fields.json (CONTRACT §7), or a Python list as `module:NAME` "
                        "(datasheet_extractor.fields:ACTUATOR); read these first, each checked against its labels "
                        "(default: none, every value the source prints, under its own printed names)")
    parser.add_argument("--keep-unlisted", action="store_true", help="with --fields, also keep every other value the "
                        "source prints, checked against its printed label and marked unlisted")
    parser.add_argument("--match", choices=fields_module.MATCHES, default="label", help="how tightly a value's label "
                        "must sit: label (default: a label right beside it), loose (a label anywhere in its block or "
                        "the next, any case, inside a word too), value_only (the value just has to be printed)")
    parser.add_argument("--part-model", help="the part number to pick in a table with one column (or row) per model")
    parser.add_argument("--option", type=int, choices=(1, 2), help="1: Markdownify bundle + cited ids; 2: single "
                        "shot on the raw source (default: chosen from the source's type)")
    parser.add_argument("--bundle", type=pathlib.Path, help="Option 1: a Markdownify bundle of these very bytes")
    parser.add_argument("--no-cache", action="store_true", help="make the bundle and ask the model again, even when "
                        "the cache holds them (cache.py)")
    parser.add_argument("--model", choices=("claude", "codex"), default="claude", help="which logged-in CLI")
    parser.add_argument("--llm-model", help="override the CLI's model")
    parser.add_argument("--url", help="the URL the file was fetched from (the Source's origin: url= and read_on=)")
    parser.add_argument("--out", type=pathlib.Path, help="keep the run (values.json, run.json, llm/) in this folder")
    parser.add_argument("--write", type=pathlib.Path, metavar="DIR", help="also write DIR/<name>.py beside a copy of "
                        "the raw file; refuses when either exists")
    arguments = parser.parse_args(argv)
    try:
        source = Source.from_file(arguments.source, origin=arguments.url)
        result = extract_datasheet(source, _field_list(arguments.fields), part_model=arguments.part_model,
                                   option=arguments.option, bundle=arguments.bundle, model=arguments.model,
                                   out=arguments.out, llm_model=arguments.llm_model,
                                   keep_unlisted=arguments.keep_unlisted, match=arguments.match,
                                   cache=not arguments.no_cache)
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


def part_sources_main(argv: list[str]) -> int:
    """`extract part-sources <part folder>... [--all ROOT] [--write] [--hold ID ...] [--only NAME ...] [--report F]`:
    regenerate a robotparts part's sources/*.py with source_capture -> extract_datasheet (part_sources.py). Without
    `--write` it reads and reports only. Prints one line per source; `--report` writes every value's verdict as JSON."""
    from . import part_sources
    parser = argparse.ArgumentParser(prog="extract part-sources", description="Regenerate a robotparts part's "
                                     "sources/*.py: capture each document, extract it with the family's field list, "
                                     "keep the hand header, move hand values the extractor did not keep to "
                                     "<name>_manual.py, and wire it into the part file's prefer.")
    parser.add_argument("folders", nargs="*", type=pathlib.Path, help="part folders (each holds sources/)")
    parser.add_argument("--all", type=pathlib.Path, help="every part folder with a sources/ under this root "
                        "(robotparts' user/parts)")
    parser.add_argument("--write", action="store_true", help="write the files (default: report only)")
    parser.add_argument("--hold", nargs="*", default=(), help="part ids a frozen acceptance test pins: their hand "
                        "values stay preferred (in <name>_manual.py) and the regenerated file stands beside them")
    parser.add_argument("--only", nargs="*", default=(), help="only these source names (file stems)")
    parser.add_argument("--match", choices=fields_module.MATCHES, default="label")
    parser.add_argument("--model", choices=("claude", "codex"), default="claude")
    parser.add_argument("--work", type=pathlib.Path, help="keep every run (values.json, the model's reply) here")
    parser.add_argument("--report", type=pathlib.Path, help="write the per-value report as JSON here")
    arguments = parser.parse_args(argv)
    folders = list(arguments.folders) + (part_sources.part_folders(arguments.all) if arguments.all else [])
    if not folders:
        parser.error("name a part folder or --all ROOT")
    results = []
    for folder in folders:
        result = part_sources.regenerate_part(folder, hold=folder.name in arguments.hold, match=arguments.match,
                                              model=arguments.model, write=arguments.write,
                                              only=tuple(arguments.only), work=arguments.work)
        results.append(result)
        for source in result["sources"]:
            if source["status"] == "skipped":
                continue
            print(f"{result['part']}/{source['name']}: {source['status']} {source['why']}".rstrip()
                  + (f" kept {source['kept']}, same {len(source['same'])}, changed {len(source['changed'])}, "
                     f"manual {len(source['manual'])}, new {len(source['new'])}" if source["status"] == "regenerated"
                     else ""))
        for change in result["wiring"]:
            print(f"{result['part']}: {change}")
    if arguments.report:
        arguments.report.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 1 if any(s["status"] == "failed" for r in results for s in r["sources"]) else 0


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
    if argv and argv[0] == "part-sources":
        return part_sources_main(argv[1:])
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
