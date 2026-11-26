"""Visual verification of OCR-recovered lines.

OCR fills gaps where the PDF draws text as vector outlines, but OCR can still drop a ligature or a
period. Every recovered line is rendered next to its transcription so a person (or Claude, which can
read images) can confirm or correct it. Corrections are stored by stable line id and re-applied on
every extraction, so a re-run never loses them.
"""
from __future__ import annotations

from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw

from .util import log_progress, read_json, write_json


def _norm(s: str) -> str:
    import re
    s = re.sub(r"\[\[/?[A-Z]+\]\]", "", s)
    s = s.replace("’", "'").replace("–", "-").replace("—", "-").replace("−", "-")
    return re.sub(r"[\s\-•]+", "", s).lower()


def cross_check(book_dir: Path) -> dict:
    """Independent second reading of every OCR-recovered line (detector + recogniser on the normal render).

    Lines where both readings agree are marked 'cross_ok'. Only disagreements need a human look.
    """
    from difflib import SequenceMatcher
    from .extract import _ocr
    work = book_dir / "work"
    lines = read_json(work / "ocr_lines.json", [])
    pdf = pymupdf.open(book_dir / "source" / "book.pdf")
    n_ok = 0
    for l in lines:
        x0, y0, x1, y1 = l["bbox"]
        # tight band: drop the superscript overhang so the neighbouring row cannot intrude
        band = pymupdf.Rect(x0, y0 + 0.2, x1, min(y1, y0 + 11.5))
        alt, _ = _ocr(pdf[l["page"] - 1], band, det=True)
        a, b = _norm(l["text"]), _norm(alt)
        ratio = SequenceMatcher(a=a, b=b, autojunk=False).ratio() if a and b else 0.0
        l["cross_text"], l["cross_ratio"] = alt, round(ratio, 3)
        l["cross_ok"] = ratio >= 0.985
        n_ok += l["cross_ok"]
    write_json(work / "ocr_lines.json", lines)
    log_progress(book_dir, f"OCR-CROSSCHECK agree={n_ok}/{len(lines)}")
    return {"lines": len(lines), "agree": n_ok, "disagree": len(lines) - n_ok}


def make_sheets(book_dir: Path, per_sheet: int = 12, only_flagged: bool = False,
                only_unverified: bool = False) -> dict:
    """Default: EVERY OCR-recovered line. The cross-check misses real errors, so filtering is opt-in."""
    work = book_dir / "work"
    lines = read_json(work / "ocr_lines.json", [])
    pdf = pymupdf.open(book_dir / "source" / "book.pdf")
    out = work / "ocr_sheets"
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("sheet_*"):
        old.unlink()
    todo = [l for l in lines
            if not (only_unverified and (l.get("verified") or l.get("corrected")))
            and not (only_flagged and l.get("cross_ok") and not l.get("empty"))]
    sheets = []
    for s0 in range(0, len(todo), per_sheet):
        chunk = todo[s0:s0 + per_sheet]
        crops = []
        for k, l in enumerate(chunk, 1):
            x0, y0, x1, y1 = l["bbox"]
            rect = pymupdf.Rect(x0 - 2, y0 + 0.5, x1 + 2, y1 + 0.5) & pdf[l["page"] - 1].rect
            pm = pdf[l["page"] - 1].get_pixmap(dpi=220, clip=rect)
            img = Image.frombytes("RGB", (pm.width, pm.height), pm.samples)
            crops.append((k, l["id"], img))
        width = max(i.width for _, _, i in crops) + 20
        height = sum(i.height + 22 for _, _, i in crops) + 10
        sheet = Image.new("RGB", (width, height), "white")
        d = ImageDraw.Draw(sheet)
        y = 5
        for k, lid, img in crops:
            d.text((5, y), f"#{k}", fill=(200, 0, 0))
            sheet.paste(img, (10, y + 14))
            y += img.height + 22
        name = f"sheet_{len(sheets) + 1:02d}"
        sheet.save(out / f"{name}.png")
        rows = []
        for k, lid, _ in crops:
            l = next(x for x in chunk if x["id"] == lid)
            tags = ["corrected" if l.get("corrected") else "verified" if l.get("verified") else "UNVERIFIED"]
            if "cross_ok" in l:
                tags.append("cross-agree" if l["cross_ok"] else "CROSS-DIFFERS")
            if l.get("empty"):
                tags.append("OCR-EMPTY")
            alt = f"\t|alt: {l['cross_text']}" if l.get("cross_text") else ""
            rows.append(f"#{k}\t{lid}\t[{', '.join(tags)}]\t{l['text']}{alt}")
        (out / f"{name}.txt").write_text("\n".join(rows), encoding="utf-8")
        sheets.append(str(out / f"{name}.png"))
    log_progress(book_dir, f"OCR-SHEETS lines={len(todo)} sheets={len(sheets)}")
    return {"ocr_lines_total": len(lines), "lines_shown": len(todo), "sheets": sheets, "dir": str(out)}


def apply_corrections(book_dir: Path, corrections: dict) -> dict:
    """corrections: {line_id: corrected text}. An empty string marks the line as verified-as-is."""
    work = book_dir / "work"
    stored = read_json(work / "ocr_corrections.json", {})
    verified = read_json(work / "ocr_verified.json", [])
    lines = {l["id"]: l for l in read_json(work / "ocr_lines.json", [])}
    changed = 0
    for lid, text in corrections.items():
        if lid not in lines:
            continue
        if text and text != lines[lid]["ocr_text"]:
            stored[lid] = text
            changed += 1
        if lid not in verified:
            verified.append(lid)
    write_json(work / "ocr_corrections.json", stored)
    write_json(work / "ocr_verified.json", verified)
    log_progress(book_dir, f"OCR-APPLY corrected={changed} verified_total={len(verified)}")
    return {"corrected": changed, "verified_total": len(verified), "remaining": len(lines) - len(verified)}
