"""Format invariance: the same hidden truth printed as a web page and as a born-digital PDF gives the same datasheet.

The synthetic gate (tests/acceptance/test_source_in_datasheet_out.py) draws the truth and prints it as HTML; here the
very same rows are also printed as a one-page PDF (written by hand below: no PDF library, no new dependency), and an
oracle model answers each page what it prints (on the PDF, with the page and the box the text layer puts the value
in). `compare_datasheets` must find the two files agree on every key: the checker and the writer read a value the same
way whichever format carries it. No model call, no network.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import pathlib
import random

import pdfplumber
import pytest
from source_capture import Source

from datasheet_extractor import compare_datasheets, extract_datasheet

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIELDS = ROOT / "fields" / "actuator.json"
_spec = importlib.util.spec_from_file_location("_api_helpers", ROOT / "tests" / "test_api.py")
api_helpers = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(api_helpers)

LABELS = {"nominal_voltage": ("Rated voltage", "V"), "rated_torque": ("Rated torque", "N·m"),
          "peak_torque": ("Peak torque", "N·m"), "rated_speed": ("Rated speed", "rpm"), "mass": ("Weight", "kg")}


def _truth(seed: int) -> dict[str, str]:
    rng = random.Random(seed)
    return {"nominal_voltage": str(rng.choice([12, 24, 36, 48])), "rated_torque": f"{rng.uniform(0.3, 9):.2f}",
            "peak_torque": f"{rng.uniform(10, 30):.1f}", "rated_speed": str(rng.randrange(500, 4000, 50)),
            "mass": f"{rng.uniform(0.2, 3):.2f}"}


def _lines(truth: dict[str, str]) -> list[str]:
    return ["Acme ZX-12 servo"] + [f"{LABELS[key][0]} {value} {LABELS[key][1]}" for key, value in truth.items()]


def _html(truth: dict[str, str]) -> str:
    rows = "".join(f"<p>{line}</p>" for line in _lines(truth)[1:])
    return f"<html><body><h1>Acme ZX-12 servo</h1>{rows}</body></html>"


def _pdf(lines: list[str]) -> bytes:
    """A one-page born-digital PDF (A4, Helvetica, WinAnsi) printing `lines` top to bottom: a real text layer."""
    def escaped(text: str) -> bytes:
        return text.encode("cp1252").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")

    stream = b"BT /F1 14 Tf 72 770 Td 22 TL " + b" ".join(b"(" + escaped(line) + b") '" for line in lines) + b" ET"
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
               b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> "
               b"/Contents 5 0 R >>",
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
               b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream"]
    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets)
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


def _box(pdf: pathlib.Path, raw: str) -> list[float]:
    """The 0–1 box of the words that spell `raw` on page 1, read from the text layer (the oracle knows the page)."""
    with pdfplumber.open(pdf) as document:
        page = document.pages[0]
        words = page.extract_words()
        wanted = raw.split()
        for start in range(len(words) - len(wanted) + 1):
            run = words[start:start + len(wanted)]
            if [word["text"] for word in run] == wanted:
                return [min(w["x0"] for w in run) / page.width, min(w["top"] for w in run) / page.height,
                        max(w["x1"] for w in run) / page.width, max(w["bottom"] for w in run) / page.height]
    raise AssertionError(f"{raw!r} is not on the page")


def _reply(truth: dict[str, str], pdf: pathlib.Path | None) -> dict:
    rows = []
    for key, value in truth.items():
        label, unit = LABELS[key]
        row = {"key": key, "value": value, "unit": unit, "raw": f"{value} {unit}", "condition": "",
               "quote": f"{label} {value} {unit}"}
        if pdf is not None:
            row.update({"page": 1, "box": _box(pdf, row["raw"])})
        rows.append(row)
    return {"part": {"manufacturer": {"value": "Acme", "quote": "Acme ZX-12 servo"},
                     "model": {"value": "ZX-12", "quote": "Acme ZX-12 servo"}}, "values": rows}


def _extract(tmp_path, monkeypatch, path: pathlib.Path, reply: dict):
    fake = api_helpers.FakeCli(tmp_path / f"fake-{path.suffix[1:]}", "claude", reply)
    from datasheet_extractor import llm
    monkeypatch.setattr(llm, "CLAUDE_BIN", fake.env["DATASHEET_EXTRACTOR_CLAUDE"])
    return extract_datasheet(Source.from_file(path), FIELDS, part_model="ZX-12", option=2)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_the_same_truth_as_html_and_as_a_pdf_gives_the_same_datasheet(tmp_path, monkeypatch, seed):
    truth = _truth(seed)
    page, pdf = tmp_path / "zx12.html", tmp_path / "zx12.pdf"
    page.write_text(_html(truth), encoding="utf-8")
    pdf.write_bytes(_pdf(_lines(truth)))
    from_html = _extract(tmp_path, monkeypatch, page, _reply(truth, None))
    from_pdf = _extract(tmp_path, monkeypatch, pdf, _reply(truth, pdf))
    assert len(from_html.rows) == len(from_pdf.rows) == len(truth), (from_html.dropped, from_pdf.dropped)
    comparison = compare_datasheets(from_html.text, from_pdf.text)
    assert comparison.agreement == 1.0 and not comparison.extra, comparison.lines()
    stated = {node.arg: node.value for node in next(n.value for n in ast.parse(from_pdf.text).body
                                                       if isinstance(n, ast.Assign)
                                                       and n.targets[0].id == "datasheet").keywords}
    for key, value in truth.items():
        assert float(ast.literal_eval(stated[key].args[0])) == float(value)
    assert json.dumps(sorted(comparison.agree)) == json.dumps(sorted(truth))
