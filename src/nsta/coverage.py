"""Coverage check: does the extracted block list account for the text of the PDF?

Independent of the line-assignment logic that builds the blocks: it re-reads the PDF text layer and
looks every span up in the final block text.
  missing_text      a text-layer span that is in no block (and is not figure text or a header/footer)
  missing_numbers   a number that occurs more often in the PDF than in the blocks (short spans)
  table_duplicate   a text block lying inside a table region (table content extracted twice)
  repeated_block    two long blocks with identical text
Limit: text the PDF draws as vector outlines is NOT in the text layer, so this check cannot see it;
that part is covered by the OCR warnings recorded during extraction.
"""
from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import pymupdf

from .util import fix_ligatures

MARK = re.compile(r"\[\[/?[A-Z]+\]\]")
MIN_SPAN = 3      # shorter spans are too ambiguous for substring matching; their digits are counted instead


def _norm(s: str) -> str:
    return "".join(ch for ch in MARK.sub("", fix_ligatures(s)).lower() if ch.isalnum())


def block_strings(b: dict) -> list[str]:
    if b["type"] == "table":
        return [" ".join(row) for row in b.get("rows", [])]     # cells stay separate when counting numbers
    return [b.get("text", "")]


def inside_ratio(inner, outer) -> float:
    a = pymupdf.Rect(inner)
    r = a & pymupdf.Rect(outer)
    return 0.0 if r.is_empty or not a.get_area() else r.get_area() / a.get_area()


def check_coverage(pdf_path: Path, blocks: list[dict]) -> dict:
    from .extract import _is_folio, _is_furniture, _text_lines

    stream = "|".join(_norm(s) for b in blocks for s in block_strings(b) if s)
    block_numbers = Counter(n for b in blocks for s in block_strings(b) for n in re.findall(r"\d+", MARK.sub(" ", s)))
    pics, tables = {}, {}
    for b in blocks:
        if b["type"] in {"figure", "table"}:
            (pics if b["type"] == "figure" else tables).setdefault(b["page"], []).append(b["bbox"])

    res = {"spans_checked": 0, "spans_covered": 0, "excluded_figure": 0, "excluded_furniture": 0,
           "furniture_samples": [], "issues": []}
    pdf_numbers: Counter = Counter()
    doc = pymupdf.open(pdf_path)
    for pno, page in enumerate(doc, 1):
        for line in _text_lines(page):
            in_figure = any(inside_ratio(line["bbox"], p) > 0.5 for p in pics.get(pno, []))
            as_line = {"bbox": line["bbox"], "text": "".join(s["text"] for s in line["spans"]),
                       "size": max(s["size"] for s in line["spans"])}
            furniture = _is_furniture(line["bbox"], page, pno) or _is_folio(as_line, page)
            for sp in line["spans"]:
                text = sp["text"].strip()
                n = _norm(text)
                if not n:
                    continue
                found = n in stream
                if in_figure:
                    res["excluded_figure"] += 1
                    continue
                if furniture:
                    res["excluded_furniture"] += 1
                    if len(res["furniture_samples"]) < 40 and text not in res["furniture_samples"]:
                        res["furniture_samples"].append(text)
                    continue
                pdf_numbers.update(re.findall(r"\d+", text))
                if len(n) < MIN_SPAN:
                    continue
                res["spans_checked"] += 1
                if found:
                    res["spans_covered"] += 1
                else:
                    res["issues"].append({"type": "missing_text", "severity": "error", "page": pno,
                                          "bbox": [round(x, 1) for x in sp["bbox"]], "text": text[:160]})
    lost = pdf_numbers - block_numbers
    if lost:
        res["issues"].append({"type": "missing_numbers", "severity": "error", "page": None,
                              "text": f"numbers in the PDF text layer that are absent from the blocks: {dict(lost)}"})
    for b in blocks:
        if b["type"] in {"table", "figure"}:
            continue
        if any(inside_ratio(b["bbox"], t) > 0.5 for t in tables.get(b["page"], [])):
            res["issues"].append({"type": "table_duplicate", "severity": "error", "page": b["page"],
                                  "text": b.get("text", "")[:160]})
    long_texts = Counter(_norm(b.get("text", "")) for b in blocks if len(_norm(b.get("text", ""))) >= 40)
    for t, c in long_texts.items():
        if c > 1:
            res["issues"].append({"type": "repeated_block", "severity": "warn", "page": None,
                                  "text": f"{c} blocks share the same text: {t[:80]}"})
    return res
