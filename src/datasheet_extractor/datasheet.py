"""Source in, robotparts datasheet source file out: `extract_datasheet(source, fields)`, the one call.

    result = extract_datasheet(Source.from_file("jmc_drawing.pdf"), ACTUATOR, part_model="60ASM400")
    result.text          # the whole `sources/<name>.py`: `source = Source(...)` + `datasheet = Datasheet(source, ...)`
    result.highlight()   # every kept value boxed on its source (a source_highlighter Highlighted: .show(), .save())
    result.write(part_folder / "sources")      # <name>.py beside a copy of the raw bytes, <name><ext>; never overwrites

Inside, top to bottom: the Markdownify bundle (Option 1; made and cached here when none is given), one model call (or a
recorded or cached reply), the checker, then the kept rows as the source file's text. `fields` is optional: without a
list every printed value is read under the sheet's own name for it.

WHY one call (Zach, Daily Note 2026-12-10): "make sure we can like point it at a source and it can correctly create the
py file"; and later that day: "this should really look cleaner its just Source in Result Out. all the markdown
conversion stuff happens internally". The gates that hold it are in tests/acceptance/test_source_in_datasheet_out.py
and docs/explanation/release-gate.md; the decisions are docs/peps/0002, 0003 and 0004.
"""

from __future__ import annotations

import dataclasses
import json
import pathlib
import shutil
import tempfile
from typing import Literal

from . import cache as cache_module, locate, option1
from . import fields as fields_module
from .option2 import media_type_of
from .reading import bundle_for, read_values


@dataclasses.dataclass(frozen=True)
class ExtractedDatasheet:
    """One source's robotparts source file, and what went into it.

    - `text`: the whole file (`source = Source(...)` pinning the raw bytes by sha256, then
      `datasheet = Datasheet(source, key=Spec(value, unit, raw=..., at=PageBox(...)))`, free-form keys).
    - `name`: the file stem, robotparts' `<who>_<what>` pattern (`jmc_datasheet`, `steadywin_page`).
    - `rows`: the values the checker kept (values.json rows), in the file's order.
    - `dropped`: the values the model proposed and the checker dropped, each with its `reasons`.
    - `raw`: the source's bytes on disk; `extension` its suffix (`.pdf`), the name the file pins them under.
    - `option`: 1 (Markdownify bundle + cited ids) or 2 (one shot on the raw source), the one that ran.
    - `source`: the Source it was read from; `locations`: each kept row's `at` (a source_capture selector, None when
      it was not located), in `rows`' order.
    """

    text: str
    name: str
    rows: tuple[dict, ...]
    dropped: tuple[dict, ...]
    raw: pathlib.Path
    extension: str
    option: int
    source: object = None
    locations: tuple[str | None, ...] = ()

    def highlight(self, style=None, *, dropped: bool = False, **options):
        """Every kept value marked on its source: a source_highlighter `Highlighted` (`.show()`, `.save(path)`; a
        notebook or the docs gallery draws it inline). `dropped=True` adds, in red, the place each dropped value was
        cited from. Needs the `show` extra (source-highlighter)."""
        marked = self.source.highlight([at for at in self.locations if at], style, **options)
        if dropped:
            cited = [locate.cell_selector(row.get("grounding")) for row in self.dropped]
            marked = marked.highlight([at for at in cited if at], style or "box", color="#e03131", label="dropped")
        return marked

    def write(self, folder: str | pathlib.Path) -> pathlib.Path:
        """`<name>.py` and a copy of the raw bytes as `<name><extension>` into `folder` (a part's `sources/`); the
        .py's path. Raises FileExistsError, writing nothing, when either file is already there.
        WHY never overwrite (Zach, 2026-12-10): a source file there may carry a human's edits or an earlier read."""
        folder = pathlib.Path(folder)
        py, raw = folder / f"{self.name}.py", folder / f"{self.name}{self.extension}"
        for path in (py, raw):
            if path.exists():
                raise FileExistsError(f"{path} exists; not overwritten (move it aside to write a fresh one)")
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(self.raw, raw)
        py.write_text(self.text, encoding="utf-8")
        return py


def markdownify_available() -> bool:
    """Markdownify's checkout is on this machine (Option 1 can make a bundle)."""
    return (option1.MARKDOWNIFY / "pyproject.toml").is_file() and shutil.which("uv") is not None


def choose_option(media_type: str, bundle: pathlib.Path | None = None) -> int:
    """The option for a source when none is given:

    - a Markdownify bundle given → 1, whatever the source (the bundle is Option 1's input);
    - a web page → 2: robotparts' page text is checkable without Markdownify;
    - a PDF or an image with Markdownify on this machine → 1;
    - a PDF without either → 2 (its text layer is what the checker reads);
    - an image without either → ValueError: Option 2 drops every value of an image (no text layer to check a quote
      against), so it would answer an empty file and look like a source that states nothing.
    """
    if bundle is not None:
        return 1
    if media_type == "text/html":
        return 2
    if markdownify_available():
        return 1
    if media_type == "application/pdf":
        return 2
    raise ValueError(f"an image ({media_type}) needs Option 1, and Markdownify is not at {option1.MARKDOWNIFY} and no "
                     "bundle was given: Option 2 would drop every value (an image has no text layer to check against)")


def source_file(values: dict, bundle: option1.Bundle | None, *, url: str | None, media_type: str = "",
                form: str = "stated", retrieved_at: str | None = None, makers_path: pathlib.Path | None = None, name: str | None = None,
                extension: str | None = None, empty: bool = False) -> dict:
    """values.json's document as paste-ready text: {text, count, form, rows, dropped, name, media_type, part, wheres}.
    `form` "stated" is a whole robotparts source file, "spec" `"key": Spec(...)` lines; `wheres` maps each kept row's
    id to its `locate.Where`. `empty`: a file with an empty `Datasheet()` when nothing is kept (else the text is "")."""
    from .sources import effective as effective_module
    from .sources import spec as spec_module
    if form not in ("spec", "stated"):
        raise ValueError(f"form is spec or stated, not {form!r}")
    rows = spec_module.kept_rows(effective_module.effective(values, None, None))
    dropped = [row for row in values.get("values") or [] if row.get("verdict") == "dropped"]
    made, part = values.get("source") or {}, values.get("part") or {}
    media = made.get("media_type") or media_type
    manufacturer = (part.get("manufacturer") or {}).get("value")
    model = (part.get("model") or {}).get("value")
    makers = spec_module.load_makers(makers_path) if makers_path is not None else None
    name = name or spec_module.file_name(url, manufacturer, media)
    wheres = {row["id"]: locate.where(row, bundle) for row in rows}
    if form == "spec":
        texts = {row["cite"]["id"]: bundle.printed(bundle.blocks[row["cite"]["id"]]) for row in rows
                 if bundle is not None and (row.get("cite") or {}).get("id") in bundle.blocks}
        text = spec_module.as_spec(rows, source_url=url, sha256=made.get("sha256"), retrieved_at=retrieved_at,
                                   manufacturer=manufacturer, paged=media == "application/pdf"
                                   or media.startswith("image/"), texts=texts, makers=makers, wheres=wheres)
    else:
        text = spec_module.as_stated(rows, source_url=url, sha256=made.get("sha256"), retrieved_at=retrieved_at,
                                     manufacturer=manufacturer, model=model, media_type=media, name=name,
                                     extension=extension, wheres=wheres, extractor=values.get("extractor"),
                                     makers=makers, empty=empty)
    return {"text": text, "count": len(rows), "form": form, "rows": rows, "dropped": dropped, "name": name,
            "media_type": media, "part": {"manufacturer": manufacturer, "model": model}, "wheres": wheres}


def extract_datasheet(source, fields=None, *, part_model: str | None = None, keep_unlisted: bool = False,
                      match: Literal["label", "loose", "value_only"] = "label", option: int | None = None,
                      model: str = "claude", llm_model: str | None = None, cache=True,
                      bundle: str | pathlib.Path | None = None, reply: dict | str | pathlib.Path | None = None,
                      out: str | pathlib.Path | None = None) -> ExtractedDatasheet:
    """A saved `source_capture.Source` in; its robotparts source file out (`ExtractedDatasheet`).

    - `fields`: what to read, optional. None (the default) reads every value the source prints, under the source's
      own names (the printed label as a snake_case key), each kept only when its printed label is checked beside it,
      as a listed field's labels are. A field list — `datasheet_extractor.fields.ACTUATOR`, any `Field`s, or a
      fields.json path: those keys, each checked against its field's labels (synonyms, any language).
    - `keep_unlisted`: with a field list, also keep every other value the model finds, checked as with no list and
      marked `unlisted` in values.json.
    - `match`: how tightly a value's label must sit. "label" (the default): a label right beside the value, by the
      binding rule; "loose": a label (any synonym, any case, inside a word too) anywhere in the value's block or the
      block next to it; "value_only": the value just has to be printed where the model says. Every level keeps the
      value printed in the source; every drop keeps its reason; a value kept below "label" says so in its note.
      WHY optional and a knob (Zach, 2026-12-10): extract everything on the sheet; a field list is context "if we
      kind of know what we're looking for"; as little or as specific as you want. docs/peps/0003-optional-fields-and-
      match.md.
    - `part_model`: the model to read in a table with one column (or row) per model.
    - `option`: 1 (Markdownify's bundle, ids cited; Markdownify runs inside) or 2 (the raw source, quotes); None
      picks (`choose_option`).
    - `model`: which logged-in CLI, `claude` or `codex`; `llm_model` overrides its model.
    - `cache`: True (`$XDG_CACHE_HOME/datasheet-extractor`), a folder, or False: the bundle and the model's reply are
      reused for the same inputs, so the same call twice asks the model once (cache.py).
    - `bundle` / `reply`: a Markdownify bundle of these very bytes, a recorded model reply (a dict or its JSON file),
      used in place of making or asking for one (fixtures: the gallery, the README and tools/golden.py replay so).
    - `out`: keep the run (values.json, run.json, llm/) in that folder; None runs in a temporary one.

    Deterministic: the same Source and the same model reply give the same text, byte for byte. The text carries no
    clock and no local path: `read_on` and `url` appear only when the Source's origin is a web URL."""
    if source.path is None:
        raise ValueError(f"{source.origin}: a link only; capture it first (Source.capture()) so its bytes can be pinned")
    raw = pathlib.Path(source.path)
    fields_module.check_match(match)
    fields = fields_module.resolve(fields)            # a bad field list fails here, before any model call
    bundle = pathlib.Path(bundle) if bundle is not None else None
    option = option or choose_option(media_type_of(raw), bundle)
    if isinstance(reply, (str, pathlib.PurePath)):
        reply = json.loads(pathlib.Path(reply).read_text(encoding="utf-8"))
    web = source.origin.startswith(("http://", "https://"))
    cache_root = cache_module.folder(cache)
    with tempfile.TemporaryDirectory(prefix="extract-datasheet-") as scratch:
        scratch = pathlib.Path(scratch)
        work = pathlib.Path(out) if out is not None else scratch / "run"
        work.mkdir(parents=True, exist_ok=True)
        made = bundle_for(raw, bundle, cache_root, scratch)[0] if option == 1 else None
        values, run = read_values(raw, fields, option, bundle=made, part_model=part_model,
                                  keep_unlisted=keep_unlisted, match=match, backend=model, llm_model=llm_model,
                                  reply=reply, cache_root=cache_root, work=work)
        if run["llm_error"]:
            raise RuntimeError(f"the model call failed: {run['llm_error']} (events: {run['events']})")
        loaded = option1.Bundle.load(made) if made is not None else None
        answer = source_file(values, loaded, url=source.origin if web else None, media_type=run["media_type"],
                             retrieved_at=source.retrieved_at if web else None, extension=raw.suffix.lower(),
                             empty=True)
    if out is not None:
        for name, content in (("values.json", values), ("run.json", run),
                              ("datasheet.json", {"name": answer["name"], "option": option})):
            (work / name).write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (work / "datasheet.py").write_text(answer["text"], encoding="utf-8")
    return ExtractedDatasheet(text=answer["text"], name=answer["name"], rows=tuple(answer["rows"]),
                              dropped=tuple(answer["dropped"]), raw=raw, extension=raw.suffix.lower(), option=option,
                              source=source, locations=tuple(answer["wheres"][row["id"]].selector
                                                             for row in answer["rows"]))
