"""Source in, robotparts datasheet source file out: `extract_datasheet(Source, fields)`, the one call.

    result = extract_datasheet(Source.from_file("jmc_drawing.pdf"), "fields/actuator.json", part_model="60ASM400")
    result.text      # the whole `sources/<name>.py`: `source = Source(...)` + `datasheet = Datasheet(source, key=Spec(...))`
    result.write(part_folder / "sources")      # <name>.py beside a copy of the raw bytes, <name><ext>; never overwrites

It is `extract <file> --option 1|2 --out DIR` (cli.extract: one model call, then the checker) followed by
`extract as-spec-run DIR --stated` (cli.run_text: the kept rows as robotparts.datasheet text), in one call. Both CLI
commands stay as they are; this module only chains the functions they share.

WHY one call (Zach, Daily Note 2026-12-10): "make sure we can like point it at a source and it can correctly create the
py file". The gates that hold it to that are in tests/acceptance/test_source_in_datasheet_out.py and
docs/explanation/release-gate.md; the decision is docs/peps/0002-source-in-datasheet-out.md.
"""

from __future__ import annotations

import dataclasses
import json
import pathlib
import shutil
import tempfile
from typing import Literal

from . import cli, option1
from . import fields as fields_module
from .option2 import media_type_of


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
    """

    text: str
    name: str
    rows: tuple[dict, ...]
    dropped: tuple[dict, ...]
    raw: pathlib.Path
    extension: str
    option: int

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


def _bundle_with_raw(bundle: pathlib.Path, raw: pathlib.Path, out: pathlib.Path) -> pathlib.Path:
    """`bundle` itself when it holds its `source.<ext>`, else a copy of its files beside the raw bytes.
    WHY: a bundle committed without its raw file (robotparts' raw files are private by default, robotparts PEP 0005,
    and tests/golden/ is public) still needs them for locate.py's ink and text-layer reads, or a value's `where`
    would depend on which copy of the bundle ran."""
    if any(path.suffix != ".json" for path in bundle.glob("source.*")):
        return bundle
    joined = out / "bundle-with-raw"
    joined.mkdir(parents=True, exist_ok=True)
    for path in bundle.iterdir():
        if path.is_file():
            shutil.copyfile(path, joined / path.name)
    made = json.loads((bundle / "source.json").read_text(encoding="utf-8"))
    rendered = made.get("rendered_from")
    if rendered:
        # a bundle of an outlined PDF's page image (option1.run_markdownify): the page is rendered again, the same way
        option1.render_page(raw, joined / "source.png", int(rendered.get("dpi") or option1.RENDER_DPI))
    else:
        shutil.copyfile(raw, joined / f"source{raw.suffix.lower()}")
    return joined


def extract_datasheet(source, fields=None, *, part_model: str | None = None, option: int | None = None,
                      bundle: str | pathlib.Path | None = None, model: str = "claude",
                      out: str | pathlib.Path | None = None, llm_model: str | None = None,
                      reply: dict | str | pathlib.Path | None = None, keep_unlisted: bool = False,
                      match: Literal["label", "loose", "value_only"] = "label") -> ExtractedDatasheet:
    """A saved `source_capture.Source` in, and optionally a field list; its robotparts source file out
    (`ExtractedDatasheet`).

    - `fields`: None (the default) reads every value the source prints, under the source's own names (the printed
      label as a snake_case key); each is kept only when its printed label is checked beside it, as a listed field's
      labels are. A fields.json path, or fields already loaded (`fields.load`): those keys, each checked against its
      field's labels (synonyms included).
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
    - `option`: 1 or 2; None picks (`choose_option`).
    - `bundle`: a Markdownify bundle of these very bytes (Option 1), reused instead of running Markdownify.
    - `model`: which logged-in CLI, `claude` or `codex`; `llm_model` overrides its model.
    - `out`: keep the run (values.json, run.json, llm/) there; None runs in a temporary folder.
    - `reply`: a recorded model reply (a dict, or its JSON file) checked in place of a model call: no model, no
      network (the gallery, the README and tools/golden.py replay this way).

    Deterministic: the same Source and the same model reply give the same text, byte for byte. The text carries no
    clock and no local path: `read_on` and `url` appear only when the Source's origin is a web URL (a file read from
    disk was not retrieved from anywhere)."""
    if source.path is None:
        raise ValueError(f"{source.origin}: a link only; capture it first (Source.capture()) so its bytes can be pinned")
    raw = pathlib.Path(source.path)
    media_type = media_type_of(raw)
    bundle = pathlib.Path(bundle) if bundle is not None else None
    option = option or choose_option(media_type, bundle)
    fields_module.check_match(match)
    loaded = fields if fields is None or isinstance(fields, (str, pathlib.PurePath)) else tuple(fields)
    if isinstance(loaded, (str, pathlib.PurePath)):
        loaded = pathlib.Path(loaded)
        fields_module.load(loaded)                         # fail here, on a bad field list, before any model call
    web = source.origin.startswith(("http://", "https://"))
    url = source.origin if web else None
    retrieved_at = source.retrieved_at if web else None
    with tempfile.TemporaryDirectory(prefix="extract-datasheet-") as scratch:
        run_dir = pathlib.Path(out) if out is not None else pathlib.Path(scratch) / "run"
        run_dir.mkdir(parents=True, exist_ok=True)
        if option == 1 and bundle is not None:
            bundle = _bundle_with_raw(bundle, raw, pathlib.Path(scratch))
        if isinstance(reply, (str, pathlib.PurePath)):
            reply = json.loads(pathlib.Path(reply).read_text(encoding="utf-8"))
        run = cli.extract(raw, loaded, option, model, part_model, run_dir, llm_model, bundle, reply,
                          keep_unlisted=keep_unlisted, match=match)
        if run.get("llm_error"):
            raise RuntimeError(f"the model call failed: {run['llm_error']} (events: {run.get('events')})")
        answer = cli.run_text(run_dir, url, "stated", retrieved_at, extension=raw.suffix.lower(), empty=True)
        if out is not None:
            (run_dir / "datasheet.py").write_text(answer["text"], encoding="utf-8")
            (run_dir / "datasheet.json").write_text(json.dumps({"name": answer["name"], "option": option},
                                                               indent=2) + "\n", encoding="utf-8")
    return ExtractedDatasheet(text=answer["text"], name=answer["name"], rows=tuple(answer["rows"]),
                              dropped=tuple(answer["dropped"]), raw=raw, extension=raw.suffix.lower(), option=option)
