"""Figure preservation: extract each figure exactly as it appears, never OCR/redraw/edit it.

Method per figure region (region = Docling box united with every embedded image touching it):
  * original   - the region is exactly one embedded raster and nothing else is drawn on it -> the
                 embedded image bytes are written unchanged;
  * render     - otherwise (composites, vector art, labels drawn over images) the page region is rendered
                 at 300 DPI, i.e. pixel-for-pixel what the reader sees.
Every figure gets a stable ID, source page, bbox, sha256 and caption link in figure_map.json.
"""
from __future__ import annotations

import io
from pathlib import Path

import pymupdf
from docx.image.exceptions import UnrecognizedImageError
from docx.image.image import Image as DocxImage

from .util import log_progress, read_jsonl, sha256_file, write_json, write_jsonl

DPI = 300


def _embeddable(data: bytes) -> bool:
    """Whether the original bytes can go into the DOCX unchanged. CMYK JPEGs from print PDFs cannot (Word's
    library does not recognise them), so those figures are rendered as the reader sees them instead."""
    try:
        DocxImage.from_blob(data)
    except UnrecognizedImageError:
        return False
    return True


def _trim(region: pymupdf.Rect, box: pymupdf.Rect, caption: pymupdf.Rect) -> pymupdf.Rect:
    """Rotated or tiled images report boxes far larger than what they paint, so growing the region to them
    can reach the caption beside the picture. Pull that edge back to the caption, never inside the layout box."""
    if not region.intersects(caption) or box.intersects(caption + (1, 1, -1, -1)):
        return region
    r = pymupdf.Rect(region)
    if caption.x0 >= box.x1:
        r.x1 = min(r.x1, caption.x0 - 1)
    elif caption.x1 <= box.x0:
        r.x0 = max(r.x0, caption.x1 + 1)
    elif caption.y0 >= box.y1:
        r.y1 = min(r.y1, caption.y0 - 1)
    elif caption.y1 <= box.y0:
        r.y0 = max(r.y0, caption.y1 + 1)
    return r | box


def extract_figures(book_dir: Path) -> dict:
    work = book_dir / "work"
    pdf = pymupdf.open(book_dir / "source" / "book.pdf")
    blocks = read_jsonl(work / "blocks.jsonl")
    out_dir = work / "figures"
    out_dir.mkdir(parents=True, exist_ok=True)
    by_id = {b["id"]: b for b in blocks}
    fmap = []

    for b in blocks:
        if b["type"] != "figure":
            continue
        page = pdf[b["page"] - 1]
        region = pymupdf.Rect(b["bbox"]) & page.rect
        infos = page.get_image_info(xrefs=True)
        touching = [i for i in infos if pymupdf.Rect(i["bbox"]).intersects(region)
                    and (pymupdf.Rect(i["bbox"]) & region).get_area() > 0.2 * pymupdf.Rect(i["bbox"]).get_area()]
        for i in touching:
            region |= pymupdf.Rect(i["bbox"])
        region &= page.rect
        header = page.rect.height * 0.08          # nor may it grow up into the running head and its rule
        if region.y0 < header <= b["bbox"][1]:
            region.y0 = header
        cap = by_id.get(b.get("caption_id", ""))
        if cap and cap["page"] == b["page"]:
            region = _trim(region, pymupdf.Rect(b["bbox"]), pymupdf.Rect(cap["bbox"]))

        # is this region exactly one raster with nothing else drawn on it?
        other_paint = [d for d in page.get_drawings() if pymupdf.Rect(d["rect"]).intersects(region)
                       and (pymupdf.Rect(d["rect"]) & region).get_area() > 0.5 * max(pymupdf.Rect(d["rect"]).get_area(), 1e-3)]
        text_in = page.get_text("text", clip=region).strip()
        single = (len(touching) == 1 and touching[0]["xref"] > 0
                  and (pymupdf.Rect(touching[0]["bbox"]) & region).get_area() >= 0.95 * region.get_area()
                  and not other_paint and not text_in)
        img = pdf.extract_image(touching[0]["xref"]) if single else None
        if img and _embeddable(img["image"]):
            ext = img["ext"]
            path = out_dir / f"{b['fig_id']}.{ext}"
            path.write_bytes(img["image"])
            method, w, h = "original", img["width"], img["height"]
        else:
            pm = page.get_pixmap(dpi=DPI, clip=region)
            path = out_dir / f"{b['fig_id']}.png"
            pm.save(path)
            method, w, h = "render", pm.width, pm.height

        entry = {
            "fig_id": b["fig_id"], "label": b.get("fig_label"), "decorative": bool(b.get("decorative")),
            "pdf_page": b["page"], "bbox": [round(x, 1) for x in region], "method": method,
            "file": f"figures/{path.name}", "sha256": sha256_file(path), "width_px": w, "height_px": h,
            "embedded_images_in_region": len(touching),
            "block_id": b["id"], "caption_block": cap["id"] if cap else None,
            "caption_en": cap["text"] if cap else None, "caption_vi": None,
        }
        b["image_file"] = f"figures/{path.name}"
        b["width_in"] = round(min(6.5, max(region.width / 72.0, 1.5)), 2)
        fmap.append(entry)

    write_jsonl(work / "blocks.jsonl", blocks)
    write_json(work / "figure_map.json", fmap)
    log_progress(book_dir, f"FIGURES extracted={len(fmap)} (decorative={sum(f['decorative'] for f in fmap)})")
    return {"figures": len(fmap), "methods": {m: sum(f["method"] == m for f in fmap) for m in ("original", "render")}}
