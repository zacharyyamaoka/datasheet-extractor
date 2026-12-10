"""The golden gate's cases (tests/golden/<case>/): derive one from a human-verified robotparts source file, record its
real model reply, and score every case — replayed (no model call) or live.

    uv run python tools/golden.py derive --golden actuators/servo/bldc/jmc-60asm400-5-1024c/sources/jmc_drawing.py \\
        --case jmc-60asm400-drawing-pdf --part-model 60ASM400-5-1024C-H --option 1
    uv run python tools/golden.py record jmc-60asm400-drawing-pdf      # Markdownify + ONE real model call
    uv run python tools/golden.py score                                 # every case, replayed: the scorecard
    uv run python tools/golden.py score --live                          # every case, a fresh real model call each

A case folder holds `case.toml` (what the frozen ruler reads: golden, raw, raw_sha256, reply, bundle, fields,
part_model, option, accepted), `fields.json` (derived from the golden: its keys, its printed labels, its units, plus
fields/actuator.json's labels and definitions for the same key), `reply.json` (the model's recorded reply) and, for
Option 1, `bundle/` (Markdownify's document.md, index.json, ledger.json, kpis.json and a trimmed source.json). Never
the raw bytes: robotparts' raw files are private by default (its PEP 0005) and this repo is public; the tests read
them from the robotparts checkout ($ROBOTPARTS_ROOT, default /home/bam/robotparts).

`score --live` is not part of pytest (it calls the model): run it by hand after a prompt, checker or model change.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import pathlib
import re
import shutil
import sys
import tempfile
import tomllib

ROOT = pathlib.Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "tests" / "golden"
ACTUATOR = ROOT / "fields" / "actuator.json"
ROBOTPARTS = pathlib.Path(os.environ.get("ROBOTPARTS_ROOT", "/home/bam/robotparts"))
PARTS = ROBOTPARTS / "user" / "parts"
BUNDLE_FILES = ("document.md", "index.json", "ledger.json", "kpis.json")

sys.path.insert(0, str(ROOT / "src"))

# Text fields whose names are a closed, general list (never the golden's own value).
ALLOWED = {
    "ip_rating": [f"ip{a}{b}" for a in "0123456" for b in "0123456789"] + ["ip69k"],
    "protection_grade": [f"ip{a}{b}" for a in "0123456" for b in "0123456789"] + ["ip69k"],
    "insulation_class": ["a", "b", "e", "f", "h"],
}
DIAMETER = "(?:Φ|φ|Ф|ф|⌀|Ø|ø)"
CJK = r"[㐀-鿿]"


# --- reading a golden source file -----------------------------------------------------------------------------------

def golden_rows(text: str) -> list[dict]:
    """[{key, value, unit, as_written, where}] of the file's `datasheet = Datasheet(...)`, statically."""
    for node in ast.parse(text).body:
        if isinstance(node, ast.Assign) and [t.id for t in node.targets if isinstance(t, ast.Name)] == ["datasheet"]:
            rows = []
            for keyword in node.value.keywords:
                call = keyword.value
                args = [ast.literal_eval(arg) for arg in call.args]
                named = {kw.arg: kw.value for kw in call.keywords}
                # WHY both forms: robotparts source files are `Spec(value, unit, raw=..., at=PageBox(...))` since
                # PEP 0012's second revision (2026-12-10); a golden written before it is `Stated(value, unit,
                # as_written, where="...")`. Either reads as the same row, `where` as the selector's compact string.
                where = None
                if "at" in named:
                    from datasheet_extractor.sources.spec import read_selector
                    where = read_selector(named["at"]).compact()
                elif "where" in named:
                    where = ast.literal_eval(named["where"])
                as_written = ast.literal_eval(named["raw"]) if "raw" in named else args[2] if len(args) > 2 else None
                rows.append({"key": keyword.arg, "value": args[0] if args else None,
                             "unit": args[1] if len(args) > 1 else None, "as_written": as_written, "where": where})
            return rows
    raise ValueError("no `datasheet = Datasheet(...)` in the golden")


def labels_of(as_written: str | None) -> tuple[list[str], list[str]]:
    """(labels, marks) a printed label gives: the whole label, its CJK run and its Latin run, each without bracketed
    units ('额定电压Rated Voltage(V)' -> '额定电压', 'Rated Voltage'). A label that is a printed value ('Ø14.00h6',
    '78.00±1.00', 'L=1600MM': a drawing callout) gives no label; one that starts with a diameter sign gives the mark."""
    text = (as_written or "").strip()
    if not text:
        return [], []
    marks = [DIAMETER] if re.match(DIAMETER, text) else []
    if re.match(rf"^(?:{DIAMETER}|\d|L\s*=)", text):
        return [], marks
    bare = re.sub(r"[\(（\[][^\)）\]]*[\)）\]]", " ", text)
    labels = [text] if bare.strip() != text else []
    labels.append(" ".join(bare.split()))
    for run in re.findall(rf"{CJK}+|[^㐀-鿿]+", bare):
        run = " ".join(run.strip(" @.:-").split())
        if len(re.sub(r"[^A-Za-z㐀-鿿]", "", run)) >= 2 and run not in labels:
            labels.append(run)
    return [label for label in dict.fromkeys(labels) if label], marks


def derive_fields(rows: list[dict]) -> list[dict]:
    """fields.json for a golden: one field per key, its labels and units from the golden, merged with
    fields/actuator.json's field of the same key (its labels, units, guidance and definition), never the value."""
    actuator = {row["key"]: row for row in json.loads(ACTUATOR.read_text(encoding="utf-8"))}
    fields = []
    for row in rows:
        known = actuator.get(row["key"], {})
        labels, marks = labels_of(row["as_written"])
        value = row["value"]
        kind = "text" if isinstance(value, str) else "range" if isinstance(value, tuple) else known.get("kind", "number")
        unit = row["unit"] if row["unit"] is not None else ""
        field = {"key": row["key"],
                 "labels": list(dict.fromkeys(labels + list(known.get("labels") or []))),
                 "units": list(dict.fromkeys([unit] + list(known.get("units") or []))),
                 "kind": kind, "per_model": bool(known.get("per_model", True))}
        if isinstance(value, int) and not isinstance(value, bool) and unit == "":
            field["integer"] = True
        words = row["key"].replace("_", " ")
        field["guidance"] = known.get("guidance") or f"the part's {words}"
        if known.get("definition"):
            field["definition"] = known["definition"]
        marks = list(dict.fromkeys(marks + list(known.get("marks") or [])))
        if marks:
            field["marks"] = marks
        if kind == "text":
            field["units"] = [""]
            allowed = ALLOWED.get(row["key"]) or known.get("allowed")
            if allowed:
                field["allowed"] = list(allowed)
        fields.append(field)
    return fields


# --- case folders --------------------------------------------------------------------------------------------------

def load_case(name: str) -> tuple[pathlib.Path, dict]:
    folder = GOLDEN / name
    return folder, tomllib.loads((folder / "case.toml").read_text(encoding="utf-8"))


def _toml_value(value) -> str:
    return json.dumps(value, ensure_ascii=False) if not isinstance(value, bool) else str(value).lower()


def write_case(folder: pathlib.Path, case: dict) -> None:
    lines = [f"# A golden case: tools/golden.py (derive, record, score). The frozen ruler reads it.", ""]
    for key in ("golden", "raw", "raw_sha256", "reply", "bundle", "fields", "part_model", "option"):
        if case.get(key) is not None:
            lines.append(f"{key} = {_toml_value(case[key])}")
    accepted = case.get("accepted") or []
    lines.append("")
    if not accepted:
        lines.append("accepted = []")
    for entry in accepted:
        lines += ["[[accepted]]", f"key = {_toml_value(entry['key'])}", f"reason = {_toml_value(entry['reason'])}", ""]
    (folder / "case.toml").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def derive(golden: str, name: str, part_model: str | None, option: int) -> pathlib.Path:
    golden_py = PARTS / golden
    text = golden_py.read_text(encoding="utf-8")
    raw_name = re.search(r'file=\(?"([^"]+)"', text).group(1)
    raw = golden_py.parent / raw_name
    folder = GOLDEN / name
    folder.mkdir(parents=True, exist_ok=True)
    rows = golden_rows(text)
    (folder / "fields.json").write_text(json.dumps(derive_fields(rows), ensure_ascii=False, indent=2) + "\n",
                                        encoding="utf-8")
    old = tomllib.loads((folder / "case.toml").read_text(encoding="utf-8")) if (folder / "case.toml").is_file() else {}
    case = {"golden": golden, "raw": raw_name, "raw_sha256": hashlib.sha256(raw.read_bytes()).hexdigest(),
            "reply": "reply.json", "bundle": "bundle" if option == 1 else None, "fields": "fields.json",
            "part_model": part_model, "option": option, "accepted": old.get("accepted") or []}
    write_case(folder, case)
    return folder


def _trim_bundle(made: pathlib.Path, bundle: pathlib.Path) -> None:
    """Markdownify's bundle without the raw bytes: document.md, index.json, ledger.json, kpis.json (JSON minified)
    and source.json trimmed to sha256, bytes, media_type (and rendered_from)."""
    if bundle.exists():
        shutil.rmtree(bundle)
    bundle.mkdir(parents=True)
    for name in BUNDLE_FILES:
        if not (made / name).is_file():
            continue
        if name.endswith(".json"):
            data = json.loads((made / name).read_text(encoding="utf-8"))
            (bundle / name).write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n",
                                       encoding="utf-8")
        else:
            shutil.copyfile(made / name, bundle / name)
    source = json.loads((made / "source.json").read_text(encoding="utf-8"))
    kept = {key: source[key] for key in ("sha256", "bytes", "media_type", "rendered_from") if key in source}
    (bundle / "source.json").write_text(json.dumps(kept, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def _raw_of(case: dict) -> pathlib.Path:
    return (PARTS / case["golden"]).parent / case["raw"]


def regenerate(folder: pathlib.Path, case: dict, live: bool, model: str = "claude", out: pathlib.Path | None = None):
    """The case's source file regenerated: replaying reply.json (no model call), or `live` (one real call)."""
    from source_capture import Source

    from datasheet_extractor import extract_datasheet
    raw = _raw_of(case)
    bundle = folder / case["bundle"] if case.get("bundle") else None
    kwargs = dict(part_model=case.get("part_model"), option=case.get("option"), bundle=bundle, model=model, out=out)
    reply = None if live else folder / case["reply"]
    return extract_datasheet(Source.from_file(raw), folder / case.get("fields", "fields.json"), reply=reply, **kwargs)


def record(name: str, model: str = "claude") -> None:
    """Markdownify (Option 1, when the case has no bundle yet) and ONE real model call; reply.json from its output."""
    from datasheet_extractor import option1
    folder, case = load_case(name)
    raw = _raw_of(case)
    if hashlib.sha256(raw.read_bytes()).hexdigest() != case["raw_sha256"]:
        raise SystemExit(f"{raw}: not the bytes the case pins ({case['raw_sha256']})")
    with tempfile.TemporaryDirectory(prefix="golden-record-") as scratch:
        scratch = pathlib.Path(scratch)
        if case.get("option") == 1 and not (folder / case["bundle"] / "index.json").is_file():
            seconds, line = option1.run_markdownify(raw, scratch / "made")
            print(f"markdownify: {seconds} s  {line.splitlines()[-1] if line else ''}", file=sys.stderr)
            _trim_bundle(scratch / "made", folder / case["bundle"])
        result = regenerate(folder, case, live=True, model=model, out=scratch / "run")
        output = json.loads((scratch / "run" / "llm" / "output.json").read_text(encoding="utf-8"))
        (folder / case["reply"]).write_text(json.dumps(output, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"{name}: {len(result.rows)} kept, {len(result.dropped)} dropped", file=sys.stderr)


def score(live: bool, names: list[str] | None = None, verbose: bool = False) -> int:
    from datasheet_extractor import compare_datasheets
    cases = sorted(path.parent.name for path in GOLDEN.glob("*/case.toml"))
    print(f"{'case':38} {'agree':>6} {'differ':>6} {'missing':>7} {'extra':>5} {'agreement':>9}  not accepted")
    failing = 0
    for name in names or cases:
        folder, case = load_case(name)
        golden_text = (PARTS / case["golden"]).read_text(encoding="utf-8")
        result = regenerate(folder, case, live=live)
        comparison = compare_datasheets(golden_text, result.text)
        accepted = {entry["key"] for entry in case.get("accepted") or []}
        open_keys = sorted((set(comparison.differ) | set(comparison.missing)) - accepted)
        failing += bool(open_keys)
        print(f"{name:38} {len(comparison.agree):>6} {len(comparison.differ):>6} {len(comparison.missing):>7} "
              f"{len(comparison.extra):>5} {comparison.agreement:>9.2f}  {', '.join(open_keys) or '-'}")
        if verbose:
            for line in comparison.lines():
                print(f"    {line}")
            for row in result.dropped:
                print(f"    dropped {row['key']}: {'; '.join(row.get('reasons') or [])[:200]}")
            if comparison.where_off:
                print(f"    where off (informational): {', '.join(comparison.where_off)}")
    return 1 if failing else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tools/golden.py", description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("derive", help="a case folder from a robotparts golden source file")
    make.add_argument("--golden", required=True, help="path under robotparts user/parts")
    make.add_argument("--case", required=True)
    make.add_argument("--part-model")
    make.add_argument("--option", type=int, choices=(1, 2), required=True)
    take = commands.add_parser("record", help="Markdownify + one real model call -> reply.json")
    take.add_argument("case")
    take.add_argument("--model", choices=("claude", "codex"), default="claude")
    card = commands.add_parser("score", help="every case regenerated and compared with its golden")
    card.add_argument("cases", nargs="*")
    card.add_argument("--live", action="store_true", help="a fresh real model call per case (not part of pytest)")
    card.add_argument("-v", "--verbose", action="store_true")
    arguments = parser.parse_args(argv)
    if arguments.command == "derive":
        print(derive(arguments.golden, arguments.case, arguments.part_model, arguments.option))
        return 0
    if arguments.command == "record":
        record(arguments.case, arguments.model)
        return 0
    return score(arguments.live, arguments.cases, arguments.verbose)


if __name__ == "__main__":
    sys.exit(main())
