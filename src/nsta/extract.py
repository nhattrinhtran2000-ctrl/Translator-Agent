"""PDF import + structure extraction.

Strategy (decided after inspecting the real sample, see docs/PHASE-4-FINDINGS.md):

* Docling supplies LAYOUT only: block labels, reading order, bounding boxes.
* Text comes from the PDF's own text layer (PyMuPDF), which is exact (no OCR errors).
* Some PDFs ("Microsoft: Print To PDF") draw italic / coloured runs as vector outlines, so
  they are missing from the text layer. Those runs are detected geometrically and
  recovered with OCR *on that run only*; every recovered run is recorded for review.
* Text inside figure regions is never extracted (figures are preserved as images).
"""
from __future__ import annotations

import re
import shutil
import stat
from pathlib import Path

import numpy as np
import pymupdf

from .ids import assign_ids
from .util import (read_jsonl, fix_ligatures, fix_ocr_abbreviations, log_progress, read_json, sha256_file, write_json,
                   write_jsonl)

TEXT_LABELS = {"text", "section_header", "list_item", "caption", "footnote", "title", "paragraph", "formula"}
MAX_GLYPH = 14.0     # pt; larger vector paths are artwork, not glyphs
LOW_CONFIDENCE = 0.9
MIN_CHARS_PER_GLYPH = 0.7   # calibrated on the sample; fewer characters than this suggests an omission
RUN_GAP = 6.0        # pt; gap that separates two outlined runs
ROW_TOL = 5.5        # pt


# ───────────────────────────── import ─────────────────────────────

def import_pdf(pdf: Path, book_dir: Path) -> dict:
    src_dir = book_dir / "source"
    src_dir.mkdir(parents=True, exist_ok=True)
    dest = src_dir / "book.pdf"
    if not dest.exists():
        shutil.copy2(pdf, dest)
        dest.chmod(stat.S_IREAD)  # read-only source
    doc = pymupdf.open(dest)
    chars = sum(len(p.get_text()) for p in doc)
    info = {
        "original_name": pdf.name, "sha256": sha256_file(dest), "pages": len(doc),
        "text_layer_chars": chars, "has_text_layer": chars > 200 * len(doc) * 0.2,
        "producer": doc.metadata.get("producer", ""), "title_meta": doc.metadata.get("title", ""),
    }
    # How much of the page text is drawn as vector outlines instead of text? (Print-to-PDF artefact)
    info["glyph_outline_paths"] = sum(len(_glyph_paths(p)) for p in doc)
    from .split import read_sidecar
    meta = read_sidecar(pdf)
    if meta and meta["child_sha256"] == info["sha256"]:   # made by `nsta split`: keep the declared chapter
        info["split"] = {k: meta[k] for k in ("chapter", "title", "source_pages", "source_name", "source_sha256")}
    write_json(book_dir / "state" / "import.json", info)
    log_progress(book_dir, f"IMPORT {pdf.name} pages={info['pages']} sha256={info['sha256'][:12]}")
    return info


# ───────────────────────────── geometry helpers ─────────────────────────────

def _glyph_paths(page: pymupdf.Page) -> list[pymupdf.Rect]:
    out = []
    for d in page.get_drawings():
        r = d["rect"]
        if d.get("fill") and 0.6 < r.width < MAX_GLYPH and 0.6 < r.height < MAX_GLYPH:
            out.append(pymupdf.Rect(r))
    return out


def _inter_area(a, b) -> float:
    r = pymupdf.Rect(a) & pymupdf.Rect(b)
    return 0.0 if r.is_empty else r.get_area()


def _text_lines(page: pymupdf.Page) -> list[dict]:
    lines = []
    for b in page.get_text("dict")["blocks"]:
        if b["type"] != 0:
            continue
        for l in b["lines"]:
            spans = [s for s in l["spans"] if s["text"].strip() != ""]
            if not spans:
                continue
            lines.append({"bbox": tuple(l["bbox"]), "spans": spans})
    return lines


def _outline_only_page(pdf_path: Path, page_index: int, lines: list[dict]) -> pymupdf.Page:
    """A copy of the page with the text layer removed, so OCR sees ONLY outlined glyphs."""
    doc = pymupdf.open(pdf_path)
    page = doc[page_index]
    for l in lines:
        for s in l["spans"]:
            page.add_redact_annot(pymupdf.Rect(s["bbox"]), fill=False)
    page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE, graphics=pymupdf.PDF_REDACT_LINE_ART_NONE)
    page._keepalive = doc  # keep the document open as long as the page is used
    return page


_ocr_engine = None
_CORRECTIONS: dict[str, str] = {}   # line id -> text verified by a human/Claude against the image


def _ocr(page: pymupdf.Page, rect: pymupdf.Rect, det: bool = False) -> tuple[str, float]:
    global _ocr_engine
    if _ocr_engine is None:
        from rapidocr import RapidOCR
        _ocr_engine = RapidOCR()
    dpi = 450 if rect.height < 10 else 300
    padx, pady = 1.5, 0.3     # vertical pad stays tiny: rows are only ~10pt apart
    clip = pymupdf.Rect(rect.x0 - padx, rect.y0 - pady, rect.x1 + padx, rect.y1 + pady) & page.rect
    pm = page.get_pixmap(dpi=dpi, clip=clip)
    img = np.frombuffer(pm.samples, dtype=np.uint8).reshape(pm.height, pm.width, pm.n)[:, :, :3]
    # flatten tinted backgrounds (shaded boxes) to white, then pad
    gray = img.mean(axis=2)
    bg = max(float(np.percentile(gray, 90)), 1.0)
    img = np.repeat(np.clip(gray / bg * 255.0, 0, 255).astype(np.uint8)[:, :, None], 3, axis=2)
    img = np.pad(img, ((20, 20), (20, 20), (0, 0)), constant_values=255)
    # A run is one text line by construction -> recognition only (the detector drops lone letters).
    res = _ocr_engine(img, use_det=det, use_cls=False, use_rec=True)
    if not res.txts:
        return "", 0.0
    if det:    # keep left-to-right order of the detected boxes
        order = sorted(range(len(res.txts)), key=lambda i: res.boxes[i][0][0])
        return " ".join(res.txts[i] for i in order), float(min(res.scores))
    return " ".join(res.txts), float(min(res.scores))


def _cluster_runs(glyphs: list[pymupdf.Rect]) -> list[tuple[pymupdf.Rect, float]]:
    """Group outlined glyph paths into word-run rectangles: (rect, baseline).

    Rows are found from a histogram of glyph bottoms (baselines). Descender glyphs (g, p, y) sit lower
    but share their TOP with other x-height glyphs of the row, so they are claimed by that rule; superscripts
    sit higher on both edges and therefore form their own row.
    """
    from collections import Counter
    left = list(glyphs)
    runs: list[tuple[pymupdf.Rect, float]] = []
    while left:
        hist = Counter(round(g.y1 * 2) / 2 for g in left)
        base = max(hist.items(), key=lambda kv: (kv[1], -kv[0]))[0]
        row = [g for g in left if abs(g.y1 - base) <= 1.3]
        tops = [g.y0 for g in row]
        desc = [g for g in left if g not in row and 1.3 < g.y1 - base <= 3.4
                and any(abs(g.y0 - t) <= 0.8 for t in tops)]
        row += desc
        ids = {id(g) for g in row}
        left = [g for g in left if id(g) not in ids]
        row.sort(key=lambda r: r.x0)
        cur = pymupdf.Rect(row[0])
        for g in row[1:]:
            if g.x0 - cur.x1 <= RUN_GAP:
                cur |= g
            else:
                runs.append((cur, base))
                cur = pymupdf.Rect(g)
        runs.append((cur, base))
    return runs


# ───────────────────────────── docling ─────────────────────────────

def run_docling(pdf: Path, cache: Path):
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption
    from docling_core.types.doc import DoclingDocument

    if cache.exists():
        return DoclingDocument.load_from_json(cache)
    opts = PdfPipelineOptions()
    opts.do_ocr = False            # layout only; text comes from the PDF text layer
    opts.do_table_structure = True
    conv = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)})
    doc = conv.convert(str(pdf)).document
    cache.parent.mkdir(parents=True, exist_ok=True)
    doc.save_as_json(cache)
    return doc


def _table_rows(grid) -> list[list[str]]:
    """Cell texts by position. A spanning cell keeps its text only in its first position."""
    return [[(c.text or "").strip() if getattr(c, "start_row_offset_idx", i) == i
             and getattr(c, "start_col_offset_idx", j) == j else "" for j, c in enumerate(row)]
            for i, row in enumerate(grid)]


def _layout_items(doc) -> list[dict]:
    items = []
    for item, level in doc.iterate_items():
        if not item.prov:
            continue
        pv = item.prov[0]
        h = doc.pages[pv.page_no].size.height
        bb = pv.bbox.to_top_left_origin(page_height=h)
        label = item.label.value
        entry = {"label": label, "page": pv.page_no, "bbox": (bb.l, bb.t, bb.r, bb.b), "level": level}
        if label == "table":
            grid = item.data.grid
            entry["rows"] = _table_rows(grid)
        items.append(entry)
    return items


# ───────────────────────────── block building ─────────────────────────────

HY = ""   # marks a line-end hyphen whose join/keep decision is made once the whole book is known


def _join_lines(lines: list[str]) -> str:
    text = ""
    for ln in lines:
        ln = ln.strip()
        if not text:
            text = ln
        elif re.search(r"[A-Za-z]\s?-$", text) and re.match(r"^(\[\[[A-Z]+\]\])*[a-z]", ln):
            text = re.sub(r"\s?-$", HY, text) + ln       # undecided: break hyphen or real compound
        elif text.endswith("/") or text.endswith("—") or ln[:1] in ",.;:)":
            text += ln
        else:
            text += " " + ln
    return text


def resolve_hyphens(blocks: list[dict]) -> int:
    """Decide each line-end hyphen from the book's own vocabulary: keep it when "a-b" occurs elsewhere
    as a compound and "ab" never occurs as a word; otherwise drop it (typesetting break)."""
    vocab = set()
    for b in blocks:
        vocab |= {w.lower() for w in re.findall(r"[A-Za-z]+(?:-[A-Za-z]+)*", b["text"].replace(HY, " "))}
    n = 0

    def fix(m):
        nonlocal n
        left, right = m.group(1), m.group(2)
        joined, comp = (left + right).lower(), (left + "-" + right).lower()
        n += 1
        return left + "-" + right if comp in vocab and joined not in vocab else left + right

    for b in blocks:
        if HY in b["text"]:
            b["text"] = re.sub(r"([A-Za-z]+)" + HY + r"((?:\[\[[A-Z]+\]\])*[A-Za-z]+)", fix, b["text"])
            b["text"] = b["text"].replace(HY, "-")
    return n


_SUP_DIGITS = re.compile(r"(?<=[a-z.,;:)\]])(\d{1,3}(?:[,–\-]\d{1,3})*)(?=[\s.,;:)\]]|$)")
_MARK_RE = re.compile(r"\[\[/?[A-Z]+\]\]")


def _ocr_line(page: pymupdf.Page, bbox) -> tuple[str, float]:
    """OCR one whole line from the NORMAL render (text + outlines), recognition only."""
    x0, y0, x1, y1 = bbox
    return _ocr(page, pymupdf.Rect(x0, y0, x1, y1))


def _page_lines(pdf: Path, page: pymupdf.Page, pno: int, pics: list, stats: dict) -> list[dict]:
    """Complete text lines for a page: exact text layer, completed by line-level OCR where the page
    draws text as vector outlines. Each line: {"bbox", "text", "ocr": bool, "score": float|None}."""
    layer = _text_lines(page)
    # body font size = size carrying most characters on the page; anything clearly smaller is a superscript
    from collections import Counter
    wt: Counter = Counter()
    for ln in layer:
        for sp in ln["spans"]:
            wt[round(sp["size"], 1)] += len(sp["text"].strip())
    body = max(wt.items(), key=lambda kv: kv[1])[0] if wt else 10.0
    lines = []
    for ln in layer:
        sp = ln["spans"]
        base_ln = float(np.median([s["origin"][1] for s in sp]))
        items = [{"x0": s["bbox"][0], "x1": s["bbox"][2], "text": fix_ligatures(s["text"]),
                  "sup": bool(s["flags"] & 1) or s["size"] < 0.8 * body
                  or s["origin"][1] < base_ln - 0.22 * s["size"]} for s in sp]
        for it, s in zip(items, sp):   # small AND below the baseline = subscript, not superscript
            if it["sup"] and not s["flags"] & 1 and s["size"] < 0.8 * body \
                    and s["origin"][1] > base_ln + 0.1 * s["size"]:
                it["sup"], it["sub"] = False, True
        size = max(s["size"] for s in sp)
        base = base_ln
        if size < 0.8 * body:          # a line holding only superscripts: its text is outlined elsewhere
            size, base = body, base_ln + 0.29 * body
        lines.append({"bbox": list(ln["bbox"]), "items": items, "runs": [], "pseudo": False,
                      "size": size, "base": base})

    spans_bb = [s["bbox"] for ln in layer for s in ln["spans"]]
    glyphs = []
    for g in _glyph_paths(page):
        if any(_inter_area(g, sb) > 0.3 * g.get_area() for sb in spans_bb):
            continue
        c = pymupdf.Point((g.x0 + g.x1) / 2, (g.y0 + g.y1) / 2)
        if any(pymupdf.Rect(pb).contains(c) for pb in pics):
            continue
        glyphs.append(g)

    # Attach outlined runs to lines: a run belongs to a line when its centre lies inside that line's
    # ORIGINAL vertical extent ("core") and it is horizontally adjacent/overlapping. Biggest runs seed
    # new pseudo-lines (rows drawn entirely as outlines); smaller strays (descenders, punctuation,
    # superscripts) then join them.
    for ln in lines:
        ln["core"] = list(ln["bbox"])
    pending = sorted(({"rect": r, "base": b} for r, b in _cluster_runs(glyphs)), key=lambda r: -r["rect"].get_area())
    while pending:
        rest = []
        for r in pending:
            rc = r["rect"]
            yc = (rc.y0 + rc.y1) / 2
            tgt = next((ln for ln in lines if ln["core"][1] - 1 <= yc <= ln["core"][3] + 1
                        and ln["bbox"][0] - 8 <= rc.x1 and rc.x0 <= ln["bbox"][2] + 8), None)
            if tgt is None:
                rest.append(r)
                continue
            tgt["runs"].append(rc)
            tgt["bbox"] = [min(tgt["bbox"][0], rc.x0), min(tgt["bbox"][1], rc.y0),
                           max(tgt["bbox"][2], rc.x1), max(tgt["bbox"][3], rc.y1)]
        if not rest:
            break
        seed = rest[0]["rect"]     # largest unattached run starts a new pseudo-line; others retry against it
        lines.append({"bbox": [seed.x0, seed.y0, seed.x1, seed.y1], "core": [seed.x0, seed.y0, seed.x1, seed.y1],
                      "items": [], "runs": [seed], "pseudo": True, "size": 0.0, "base": rest[0]["base"]})
        pending = rest[1:]

    outline_page = None
    for ln in lines:
        ln["text"] = _compose(ln["items"])
        ln["ocr"], ln["score"] = False, None
        if not ln["runs"]:
            continue
        scores: list[float] = []
        failed = 0                       # outlined groups on this line that OCR could not read
        ln["id"] = f"p{pno}-y{round(ln['bbox'][1])}-x{round(ln['bbox'][0])}"
        glyph_count = sum(1 for g in glyphs for r in ln["runs"] if r.contains(g))
        read_chars = 0
        if ln["pseudo"]:
            # a row drawn entirely as outlines: read the whole row from the normal render
            box = [ln["bbox"][0], ln["bbox"][1] - 0.3, ln["bbox"][2], min(ln["bbox"][3], ln["base"] + 2.2)]
            txt, score = _ocr_line(page, box)
            txt = fix_ocr_abbreviations(fix_ligatures(txt)).strip()
            if not txt:
                failed += 1
                _warn(stats, "ocr_empty", pno, ln["bbox"],
                      f"OCR returned nothing for a line drawn as outlines ({glyph_count} glyph shapes)", ln["id"])
                score = 0.0
            read_chars = len(re.sub(r"\s", "", txt))
            small = [r for r in ln["runs"] if r.height < 0.62 * max(r2.height for r2 in ln["runs"])]
            if small:   # small glyph groups on the row = superscript evidence
                txt = _SUP_DIGITS.sub(lambda m: f"[[SUP]]{m.group(1)}[[/SUP]]", txt)
            ln["text"] = txt
            if txt:
                scores.append(score)
        else:
            # text-layer line with some outlined runs: read each run alone from the outline-only render
            # (no duplicate text) and slot it in by x position
            if outline_page is None:
                outline_page = _outline_only_page(pdf, pno - 1, layer)
            items = list(ln["items"])
            for rc in ln["runs"]:
                small = rc.width < 2.9 and rc.height < 3.8 or (rc.height < 1.2 and rc.width >= 1.6)
                if small and any(o is not rc and not (o.width < 2.9 and o.height < 3.8) and o.x0 - 1 <= rc.x0
                                 and rc.x1 <= o.x1 + 1 for o in ln["runs"]):
                    continue        # lies inside a bigger run on this row: that run's OCR already covers it
                yc_rc = (rc.y0 + rc.y1) / 2
                if rc.height < 1.2 and rc.width >= 1.6:         # hyphen / dash glyph: sits mid x-height
                    if not (ln["base"] - 0.5 * ln["size"] <= yc_rc <= ln["base"] - 0.1 * ln["size"]):
                        stats["ignored_specks"] += 1
                        _warn(stats, "ocr_ignored_mark", pno, rc, "a dash-sized outlined mark was ignored", ln["id"])
                        continue
                    txt, score = "-", 0.6
                elif rc.width < 2.9 and rc.height < 3.8:        # punctuation: too small for OCR to read
                    if not (ln["base"] - 0.25 * ln["size"] <= rc.y1 <= ln["base"] + 0.35 * ln["size"]):
                        stats["ignored_specks"] += 1            # stray mark from a neighbouring row
                        _warn(stats, "ocr_ignored_mark", pno, rc, "a punctuation-sized outlined mark was ignored", ln["id"])
                        continue
                    txt, score = ("." if rc.height <= 1.5 else ","), 0.6
                else:
                    txt, score = _ocr(outline_page, rc)
                txt = fix_ocr_abbreviations(fix_ligatures(txt)).strip()
                if not txt:
                    failed += 1
                    _warn(stats, "ocr_empty", pno, rc, "OCR returned nothing for an outlined group inside a text line", ln["id"])
                    continue
                read_chars += len(re.sub(r"\s", "", txt))
                numeric = re.fullmatch(r"[\d,–\-\s]*\d[\d,–\-\s]*", txt) is not None
                raised = rc.y1 < ln["base"] - 0.15 * ln["size"]     # bottom of the run sits above the baseline
                items.append({"x0": rc.x0, "x1": rc.x1, "text": txt, "ocr": True,
                              "sup": bool(numeric and (raised or rc.height < 0.55 * ln["size"]))})
                scores.append(score)
            ln["text"] = _compose(items)
        if not scores and not failed:
            continue                     # only stray marks, already counted
        ln["ocr"], ln["score"] = True, (0.0 if failed else min(scores))
        stats["ocr_lines"] += 1
        if ln["score"] < 0.9:
            stats["ocr_low_conf"] += 1
        if not failed and ln["score"] < LOW_CONFIDENCE:
            _warn(stats, "ocr_low_confidence", pno, ln["bbox"], f"score {ln['score']:.2f}: {ln['text'][:80]!r}", ln["id"])
        if not failed and glyph_count >= 8 and read_chars < MIN_CHARS_PER_GLYPH * glyph_count:
            _warn(stats, "ocr_suspect_short", pno, ln["bbox"],
                  f"only {read_chars} characters read for {glyph_count} glyph shapes: {ln['text'][:80]!r}", ln["id"])
        entry = {"id": ln["id"], "page": pno, "bbox": [round(x, 1) for x in ln["bbox"]],
                 "ocr_text": ln["text"], "score": round(ln["score"], 3),
                 "empty": bool(failed), "glyphs": glyph_count, "chars": read_chars}
        if ln["id"] in _CORRECTIONS:           # verified against the page image (see nsta ocr-sheets)
            ln["text"] = _CORRECTIONS[ln["id"]]
            entry["corrected"] = True
        entry["text"] = ln["text"]
        stats["ocr_line_log"].append(entry)
    return lines


def _compose(items: list[dict]) -> str:
    items = sorted(items, key=lambda i: i["x0"])
    out, prev_x1, prev_ocr = [], None, None
    for it in items:
        txt = it["text"]
        if it.get("sup"):
            txt = f"[[SUP]]{txt.strip()}[[/SUP]]"
        elif it.get("sub"):
            txt = f"[[SUB]]{txt.strip()}[[/SUB]]"
        # OCR run rectangles are tighter than text-layer boxes, so a larger gap is needed to call it a space
        gap_min = 2.3 if bool(it.get("ocr")) != bool(prev_ocr) else 1.2
        if out and prev_x1 is not None and it["x0"] - prev_x1 > gap_min and not out[-1].endswith(" ")                 and not txt.startswith(" ") and txt[:1] not in ",.;:)]":
            out.append(" ")
        out.append(txt)
        prev_x1, prev_ocr = it["x1"], it.get("ocr")
    return re.sub(r"\[\[/SUP\]\]\s*\[\[SUP\]\]", "", "".join(out))


def _table_owner(bb, tables: dict) -> int | None:
    """The table a line belongs to: its centre lies in the table box (2pt slack) or half of it overlaps."""
    cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
    area = pymupdf.Rect(bb).get_area() or 1.0
    for i, (x0, y0, x1, y1) in tables.items():
        if (x0 - 2 <= cx <= x1 + 2 and y0 - 2 <= cy <= y1 + 2) or _inter_area(bb, (x0, y0, x1, y1)) / area >= 0.5:
            return i
    return None


def _plain_key(s: str) -> str:
    return "".join(ch for ch in _MARK_RE.sub("", s).lower() if ch.isalnum())


def _warn_excluded(stats: dict, ln: dict, page: int, where: str) -> None:
    if ln.get("ocr"):     # text-layer exclusions are listed by the coverage check; OCR text has no other record
        _warn(stats, "ocr_line_excluded", page, ln["bbox"],
              f"OCR text left out because it lies in {where}: {ln['text'][:80]!r}", ln.get("id"))


def _warn(stats: dict, kind: str, page: int, bbox, detail: str, line: str | None = None) -> None:
    w = {"type": kind, "page": page, "bbox": [round(x, 1) for x in bbox], "detail": detail}
    if line:
        w["line"] = line
    stats.setdefault("warnings", []).append(w)


def _is_furniture(bb, page: pymupdf.Page, pno: int) -> bool:
    H = page.rect.height
    return bb[3] < 60 or bb[1] > H - 45 or bb[0] > 570 or (pno == 1 and bb[3] < 100)


def _is_folio(ln: dict, page: pymupdf.Page) -> bool:
    """A page number in the top/bottom margin, or a small running head in the top margin. These reach just
    past the plain header zone and would otherwise be glued into body paragraphs."""
    y0, y1 = ln["bbox"][1], ln["bbox"][3]
    top, bottom = y1 <= 61, y0 >= page.rect.height - 52
    if (top or bottom) and re.fullmatch(r"\d{1,4}", ln["text"].strip()):
        return True
    return top and 0 < ln.get("size", 0.0) <= 9.5


def _split_pictures(page: pymupdf.Page, blocks: list[dict]) -> list[dict]:
    """One layout "picture" box can cover two figures stacked on top of each other. Split it only when two or
    more "Fig." captions each sit beside a different embedded image inside the box."""
    caps = [b for b in blocks if b["label"] != "picture" and _FIG_CAP.match(b["text"])]
    infos = [pymupdf.Rect(i["bbox"]) for i in page.get_image_info()]
    out: list[dict] = []
    for b in blocks:
        if b["label"] != "picture":
            out.append(b)
            continue
        box = pymupdf.Rect(b["bbox"])
        imgs = sorted((r for r in infos if (r & box).get_area() > 0.8 * r.get_area()), key=lambda r: r.y0)
        stacked = len(imgs) > 1 and all(a.y1 <= c.y0 + 2 for a, c in zip(imgs, imgs[1:]))
        pairs = []
        if stacked:
            for r in imgs:
                hit = [c for c in caps if min(r.y1, c["bbox"][3]) - max(r.y0, c["bbox"][1]) > 5
                       and (c["bbox"][0] >= r.x1 - 2 or c["bbox"][2] <= r.x0 + 2)]
                if len(hit) == 1:
                    pairs.append((r, hit[0]))
        if stacked and len(pairs) == len(imgs) and len({id(c) for _, c in pairs}) == len(imgs):
            out += [dict(b, bbox=[round(v, 1) for v in r], cap_bbox=c["bbox"]) for r, c in pairs]
        else:
            out.append(b)
    return out


def _doc_body_size(doc: pymupdf.Document) -> float:
    """The font size carrying most characters of the text layer."""
    weight: dict[float, int] = {}
    for page in doc:
        for line in _text_lines(page):
            for s in line["spans"]:
                weight[round(s["size"], 1)] = weight.get(round(s["size"], 1), 0) + len(s["text"].strip())
    return max(weight, key=weight.get) if weight else 10.0


def _figure_rasters(page: pymupdf.Page) -> list[pymupdf.Rect]:
    """Figure-sized embedded images of a page, as placed."""
    out = []
    for i in page.get_image_info():
        r = pymupdf.Rect(i["bbox"]) & page.rect
        if _is_large_picture({"bbox": tuple(r)}):
            out.append(r)
    return out


def _lettering(page: pymupdf.Page, body: float) -> list[dict]:
    """Text-layer lines set much smaller than body text, away from the margins: lettering of a drawing."""
    out = []
    for line in _text_lines(page):
        r = pymupdf.Rect(line["bbox"])
        if max(s["size"] for s in line["spans"]) <= body - 2 and r.y1 > 61 and r.y0 < page.rect.height - 52:
            out.append(r)
    return out


def _repair_pictures(page: pymupdf.Page, pno: int, layout: list[dict], idxs: list[int], body: float,
                     stats: dict) -> list[int]:
    """Correct the layout model's picture boxes with what the PDF itself shows:
      1. several boxes over one embedded image are one picture;
      2. boxes stacked in one column with drawing lettering between them are one drawing;
      3. a figure-sized embedded image that no box covers is a picture the model missed.
    Returns the new list of layout indexes for the page."""
    rasters = _figure_rasters(page)
    letters = _lettering(page, body)
    pics = [i for i in idxs if layout[i]["label"] == "picture"]
    drop: set[int] = set()

    def join(keep: int, other: int, extra=None) -> None:
        r = pymupdf.Rect(layout[keep]["bbox"]) | pymupdf.Rect(layout[other]["bbox"])
        if extra is not None:
            r |= extra
        layout[keep] = dict(layout[keep], bbox=tuple(r))
        drop.add(other)

    for img in rasters:
        on = [i for i in pics if i not in drop and _is_large_picture(layout[i])
              and _inter_area(layout[i]["bbox"], img) > 0.8 * pymupdf.Rect(layout[i]["bbox"]).get_area()]
        for other in on[1:]:
            join(on[0], other, img)

    stacked: set[int] = set()
    changed = True
    while changed:
        changed = False
        live = sorted((i for i in pics if i not in drop and _is_large_picture(layout[i])),
                      key=lambda i: layout[i]["bbox"][1])
        for a, b in ((a, b) for k, a in enumerate(live) for b in live[k + 1:]):
            A, B = pymupdf.Rect(layout[a]["bbox"]), pymupdf.Rect(layout[b]["bbox"])
            overlap = min(A.x1, B.x1) - max(A.x0, B.x0)
            gap = B.y0 - A.y1
            if overlap < 0.7 * min(A.width, B.width) or not -2 <= gap <= 20:
                continue
            between = [r for r in letters if A.y1 - 12 <= (r.y0 + r.y1) / 2 <= B.y0 + 2
                       and min(r.x1, max(A.x1, B.x1)) > max(r.x0, min(A.x0, B.x0))]
            if between:
                for r in between:
                    A |= r
                join(a, b, A)
                stacked.add(a)
                changed = True
                break
    for i in stacked - drop:                 # labels just above or below the joined drawing belong to it
        box = pymupdf.Rect(layout[i]["bbox"])
        for r in letters:
            if r.x0 >= box.x0 - 5 and r.x1 <= box.x1 + 5 and (0 <= r.y0 - box.y1 <= 12 or 0 <= box.y0 - r.y1 <= 12):
                box |= r
        layout[i] = dict(layout[i], bbox=tuple(box))
        for t in idxs:                       # a text box holding only that lettering is not a text block
            if layout[t]["label"] not in TEXT_LABELS:
                continue
            tb = pymupdf.Rect(layout[t]["bbox"])
            if _inter_area(tb, box) <= 0.8 * tb.get_area():
                continue
            held = [pymupdf.Rect(l["bbox"]) for l in _text_lines(page)
                    if _inter_area(l["bbox"], tb) > 0.5 * pymupdf.Rect(l["bbox"]).get_area()]
            if held and all(h in letters for h in held):
                drop.add(t)

    panels = [pymupdf.Rect(l["bbox"]) for l in _text_lines(page)       # a lone panel letter set beside a picture
              if re.fullmatch(r"[A-H]", "".join(s["text"] for s in l["spans"]).strip())
              and max(s["size"] for s in l["spans"]) <= body - 0.5
              and l["bbox"][3] > 61 and l["bbox"][1] < page.rect.height - 52]
    live = [i for i in pics if i not in drop and _is_large_picture(layout[i])]
    for r in panels:
        if any(_inter_area(r, layout[i]["bbox"]) > 0.5 * r.get_area() for i in live):
            continue
        for i in live:
            box = pymupdf.Rect(layout[i]["bbox"])
            if (box + (-12, -12, 12, 12)).intersects(r):
                layout[i] = dict(layout[i], bbox=tuple(box | r))
                drop.update(t for t in idxs if layout[t]["label"] in TEXT_LABELS
                            and _inter_area(layout[t]["bbox"], r) > 0.8 * pymupdf.Rect(layout[t]["bbox"]).get_area())
                break

    out = [i for i in idxs if i not in drop]
    groups: list[pymupdf.Rect] = []
    for img in sorted(rasters, key=lambda r: (r.y0, r.x0)):
        covered = sum(_inter_area(img, layout[i]["bbox"]) for i in out if layout[i]["label"] == "picture")
        if covered >= 0.5 * img.get_area():
            continue
        grown = img + (-2, -2, 2, 2)
        for k, g in enumerate(groups):       # tiles of one picture touch each other
            if grown.intersects(g):
                groups[k] = g | img
                break
        else:
            groups.append(pymupdf.Rect(img))
    for g in groups:
        layout.append({"label": "picture", "page": pno, "bbox": tuple(g), "level": 1, "recovered": True})
        out.append(len(layout) - 1)
        stats["pictures_recovered"].append({"page": pno, "bbox": [round(x, 1) for x in g]})
    return out


def _merge_split_captions(blocks: list[dict], body: float = 0.0) -> list[dict]:
    """A caption set in two columns arrives as two boxes: an unfinished "Fig." caption on the left and a box
    to its right sharing the same top (or, for caption boxes, bottom) edge."""
    drop: set[int] = set()
    for a in blocks:
        if a["label"] == "picture" or not _FIG_CAP.match(a["text"]):
            continue
        ended = bool(_END_SENT.search(a["text"]))
        for b in blocks:
            if b is a or id(b) in drop or b["label"] not in ("caption", "text") or _FIG_CAP.match(b["text"]):
                continue
            ab, bb = a["bbox"], b["bbox"]
            # a left column may end on a full stop: then only caption-sized text ending level with it counts
            small = bool(body) and all(0 < x.get("size", 0) <= body - 0.5 for x in (a, b))
            beside = bb[0] >= ab[2] - 2
            if ended:
                joined = beside and small and abs(ab[3] - bb[3]) <= 3
            else:
                joined = beside and (abs(ab[1] - bb[1]) <= 3
                                     or (abs(ab[3] - bb[3]) <= 3 and (b["label"] == "caption" or small)))
            if joined:
                a["text"] = _join_lines([a["text"], b["text"]])
                a["label"] = "caption"
                a["ocr"] = a["ocr"] + b["ocr"]
                drop.add(id(b))
                break
    return [b for b in blocks if id(b) not in drop]


def extract_blocks(pdf: Path, doc, work: Path) -> tuple[list[dict], dict]:
    layout = _layout_items(doc)
    pdoc = pymupdf.open(pdf)
    by_page: dict[int, list[int]] = {}
    for i, it in enumerate(layout):
        by_page.setdefault(it["page"], []).append(i)

    blocks_raw: list[dict] = []
    body = _doc_body_size(pdoc)
    stats = {"pictures_recovered": [], "orphan_lines_recovered": [], "ignored_specks": 0, "ocr_line_log": [], "ocr_lines": 0, "ocr_low_conf": 0, "figure_text_lines": 0, "table_lines": 0, "warnings": [],
             "furniture_lines": 0}

    with_images = {n for n, p in enumerate(pdoc, 1) if _figure_rasters(p)}
    for pno in sorted(set(by_page) | with_images):
        page = pdoc[pno - 1]
        idxs = _repair_pictures(page, pno, layout, list(by_page.get(pno, [])), body, stats)
        pics = [layout[i]["bbox"] for i in idxs if layout[i]["label"] == "picture"]
        lines = _page_lines(pdf, page, pno, pics, stats)
        text_idx = [i for i in idxs if layout[i]["label"] in TEXT_LABELS]
        assign: dict[int, list[dict]] = {i: [] for i in text_idx}

        table_idx = [i for i in idxs if layout[i]["label"] == "table"]
        table_lines: dict[int, list[dict]] = {i: [] for i in table_idx}

        orphans = []
        for ln in lines:
            bb = ln["bbox"]
            if _is_folio(ln, page):
                stats["furniture_lines"] += 1
                _warn_excluded(stats, ln, pno, "the header/footer zone")
                continue
            ar = pymupdf.Rect(bb).get_area() or 1.0
            best, score = None, 0.0
            for i in text_idx:
                s = _inter_area(bb, layout[i]["bbox"]) / ar
                if s > score:
                    best, score = i, s
            if best is not None and score >= 0.5:
                assign[best].append(ln)
                continue
            owner = _table_owner(bb, {i: layout[i]["bbox"] for i in table_idx})
            if owner is not None:
                table_lines[owner].append(ln)
                stats["table_lines"] += 1
            elif any(_inter_area(bb, pb) / ar > 0.5 for pb in pics):
                stats["figure_text_lines"] += 1
                _warn_excluded(stats, ln, pno, "a figure region")
            elif _is_furniture(bb, page, pno):
                stats["furniture_lines"] += 1
                _warn_excluded(stats, ln, pno, "the header/footer zone")
            else:
                orphans.append(ln)

        # A line just outside a Docling box (e.g. the first line of a bullet) belongs to the nearest block
        # directly above/below it in the same column.
        still = []
        for ln in orphans:
            bb = ln["bbox"]
            best, gap_best = None, 7.0
            for i in text_idx:
                L, T, R, B = layout[i]["bbox"]
                ox = min(bb[2], R) - max(bb[0], L)
                if ox < 0.5 * (bb[2] - bb[0]):
                    continue
                gap = max(T - bb[3], bb[1] - B, 0.0)
                if gap <= gap_best and (gap < gap_best or best is None):
                    best, gap_best = i, gap
            if best is None:
                still.append(ln)
            else:
                assign[best].append(ln)
        orphans = still

        # Docling sometimes leaves a paragraph without a layout box. Never drop text: build blocks from
        # orphan lines (same column, tight vertical spacing) and splice them into reading order.
        if orphans:
            orphans.sort(key=lambda l: (0 if l["bbox"][2] < 320 else 1, l["bbox"][1]))
            groups: list[list[dict]] = []
            for ln in orphans:
                col = 0 if ln["bbox"][2] < 320 else 1
                if groups and (0 if groups[-1][-1]["bbox"][2] < 320 else 1) == col \
                        and ln["bbox"][1] - groups[-1][-1]["bbox"][3] < 6:
                    groups[-1].append(ln)
                else:
                    groups.append([ln])
            for g in groups:
                bb = (min(l["bbox"][0] for l in g), min(l["bbox"][1] for l in g),
                      max(l["bbox"][2] for l in g), max(l["bbox"][3] for l in g))
                layout.append({"label": "text", "page": pno, "bbox": bb, "level": 1, "recovered": True})
                new_i = len(layout) - 1
                assign[new_i] = g
                text_idx.append(new_i)
                # Reading-order slot. Two-column pages read left column first, then right column, so:
                #  * same column, nearest block above it -> right after that block;
                #  * right column with nothing above it  -> after the LAST left-column block of the page;
                #  * left column with nothing above it   -> after the last full-width block above it.
                def col_of(i):
                    L, T, R, B = layout[i]["bbox"]
                    return -1 if (R - L) > 330 else (0 if (L + R) / 2 < 306 else 1)
                mycol = 0 if bb[2] < 320 else 1
                cap_tops = [layout[i]["bbox"][1] for i in idxs if layout[i]["label"] == "caption"]

                def is_body(i):
                    return layout[i]["label"] not in ("caption", "picture") \
                        and not any(abs(layout[i]["bbox"][1] - t) <= 3 for t in cap_tops)

                same = [i for i in idxs if is_body(i) and col_of(i) == mycol and layout[i]["bbox"][3] <= bb[1] + 3]
                if same:
                    after = max(same, key=lambda i: layout[i]["bbox"][3])
                elif mycol == 1:
                    left = [i for i in idxs if is_body(i) and col_of(i) == 0]
                    after = left[-1] if left else None
                else:
                    wide = [i for i in idxs if col_of(i) == -1 and layout[i]["bbox"][3] <= bb[1] + 3]
                    after = max(wide, key=lambda i: layout[i]["bbox"][3]) if wide else None
                if after is None:
                    idxs.insert(0, new_i)
                else:
                    idxs.insert(idxs.index(after) + 1, new_i)
                stats["orphan_lines_recovered"].append(
                    {"page": pno, "bbox": [round(x, 1) for x in bb],
                     "text": " ".join(l["text"] for l in g)[:100]})

        for i in table_idx:       # outlined text recovered by OCR is not in Docling's cell texts
            cells = _plain_key("".join("".join(r) for r in layout[i]["rows"]))
            for ln in table_lines[i]:
                if ln["ocr"] and _plain_key(ln["text"]) and _plain_key(ln["text"]) not in cells:
                    _warn(stats, "table_text_not_in_cells", pno, ln["bbox"],
                          f"OCR read {ln['text'][:80]!r} inside a table but no cell contains it", ln.get("id"))

        page_start = len(blocks_raw)
        for i in idxs:
            it = layout[i]
            if it["label"] in TEXT_LABELS:
                lns = assign.get(i) or []
                if not lns:
                    continue
                lns = sorted(lns, key=lambda l: (round(((l["bbox"][1] + l["bbox"][3]) / 2) / 3), l["bbox"][0]))
                texts: list[str] = []
                prev = None
                for l in lns:
                    same_row = prev is not None and abs((l["bbox"][1] + l["bbox"][3]) / 2
                                                         - (prev["bbox"][1] + prev["bbox"][3]) / 2) < 3.5
                    if same_row and -3 < l["bbox"][0] - prev["bbox"][2] < 2.3:
                        texts[-1] += l["text"]      # two pieces of the same word / touching punctuation
                    else:
                        texts.append(l["text"])
                    prev = l
                texts = [t for t in texts if t.strip()]      # empty OCR lines are reported, not joined
                ocr_meta = [{"line": l["text"][:80], "score": round(l["score"], 3)} for l in lns if l["ocr"]]
                sizes = [l.get("size", 0.0) for l in lns]
                blocks_raw.append({
                    "label": it["label"], "page": pno, "bbox": [round(x, 1) for x in it["bbox"]],
                    "text": _join_lines(texts), "size": round(max(sizes), 1) if sizes else 0.0,
                    "ocr": ocr_meta, "recovered": bool(it.get("recovered")),
                })
            elif it["label"] == "picture":
                blocks_raw.append({"label": "picture", "page": pno, "bbox": [round(x, 1) for x in it["bbox"]],
                                   "text": "", "size": 0, "ocr": []})
            elif it["label"] == "table":
                blocks_raw.append({"label": "table", "page": pno, "bbox": [round(x, 1) for x in it["bbox"]],
                                   "text": "", "size": 0, "ocr": [], "rows": it["rows"]})
        blocks_raw[page_start:] = _merge_split_captions(_split_pictures(page, blocks_raw[page_start:]), body)
    return blocks_raw, stats


# ───────────────────────────── post-processing ─────────────────────────────

_FIG_CAP = re.compile(r"^(?:\[\[[A-Z]+\]\])*Fig(?:ure)?\.?\s*(\d+(?:\.\d+)?)[.:]?", re.IGNORECASE)
_OPPOSITE = re.compile(r"^(?:\[\[/?[A-Z]+\]\]|\s)*Fig(?:ure)?\.?\s*\d+(?:\.\d+)?[.:]?(?:\[\[/?[A-Z]+\]\]|\s)*"
                       r"\(\s*(?:opposite|facing)", re.IGNORECASE)
_REF_HEAD = re.compile(r"^(SUGGESTED READINGS?|REFERENCES?|BIBLIOGRAPHY|FURTHER READING)$", re.IGNORECASE)
_END_SENT = re.compile(r"[.!?:;)\]”\"']\s*(\[\[/?[A-Z]+\]\])*$")


def structure_blocks(raw: list[dict], book: str) -> list[dict]:
    """Assign types, heading levels, figure labels; merge paragraphs split across columns/pages."""
    blocks: list[dict] = []
    in_refs = False
    title_seen = False
    weight: dict[float, int] = {}
    for r in raw:
        if r.get("size"):
            weight[r["size"]] = weight.get(r["size"], 0) + len(r["text"])
    body_size = max(weight, key=weight.get) if weight else 0.0
    for r in raw:
        lab = r["label"]
        b = {"page": r["page"], "bbox": r["bbox"], "text": r["text"].strip(), "ocr": r["ocr"], "translate": True}
        if lab == "picture":
            b.update(type="figure", translate=False)
            if r.get("cap_bbox"):
                b["cap_bbox"] = r["cap_bbox"]
        elif lab == "table":
            b.update(type="table", rows=r["rows"], translate=True)
        elif lab == "section_header" or lab == "title":
            txt = re.sub(r"\[\[/?[A-Z]+\]\]", "", b["text"])
            opener = re.fullmatch(r"(\D+?) (\d{1,2})", txt) if r["size"] >= 30 else None
            if opener:                  # large chapter numeral set beside its title: "Title 3" -> "3 Title"
                b["text"] = txt = f"{opener.group(2)} {opener.group(1)}"
            if opener and title_seen:
                b.update(type="heading", level=2)
            elif not title_seen and r["size"] >= 17:
                b.update(type="heading", level=1)
                title_seen = True
            else:
                letters = [c for c in txt if c.isalpha()]
                caps = bool(letters) and all(c.isupper() for c in letters)
                b.update(type="heading", level=2 if caps else 3)
            in_refs = bool(_REF_HEAD.match(txt.strip()))
        elif lab == "caption" or (lab == "text" and _FIG_CAP.match(b["text"])
                                  and 0 < r.get("size", 0) <= body_size - 0.5):
            b.update(type="caption")          # "Fig. N" set smaller than body text is a caption
        elif lab == "list_item" and in_refs and not re.search(r"\b(19|20)\d\d\b", b["text"]):
            b.update(type="paragraph")
        elif lab == "list_item":
            b["text"] = re.sub(r"^[•·●▪◦\-–*]\s*", "", b["text"])
            b.update(type="reference" if in_refs else "list_item", translate=not in_refs)
        elif lab == "footnote":
            b.update(type="footnote")
        else:  # plain text
            if in_refs and re.search(r"\b(19|20)\d\d\b", b["text"]):
                b.update(type="reference", translate=False)
            elif title_seen and len(blocks) and blocks[-1].get("level") == 1 and len(b["text"]) < 80 \
                    and not b["text"].endswith("."):
                b.update(type="byline", translate=False)  # author line under the chapter title
            else:
                b.update(type="paragraph")
        if b["type"] != "figure" and b["type"] != "table" and not b["text"]:
            continue
        blocks.append(b)

    # a bare page range ("595–602.") is the tail of the previous reference that Docling boxed separately
    fixed: list[dict] = []
    for b in blocks:
        if fixed and fixed[-1]["type"] == "reference" and re.fullmatch(r"\d+[–\-]\d+\.?", b["text"].strip()):
            fixed[-1]["text"] = fixed[-1]["text"].rstrip() + " " + b["text"].strip()
            continue
        fixed.append(b)
    blocks = fixed

    # bullets: a Docling box can hold several bullets; "• " also marks the first (outlined) line of one
    split: list[dict] = []
    for b in blocks:
        if b["type"] in {"paragraph", "list_item"} and "•" in b["text"]:
            parts = [x.strip() for x in re.split(r"\s*•\s*", b["text"]) if x.strip()]
            lead = b["text"].lstrip().startswith("•")
            for k, part in enumerate(parts):
                nb = dict(b, text=part, type="list_item" if (lead or k > 0) else b["type"])
                split.append(nb)
        else:
            split.append(b)
    blocks = split

    # merge fragments split by column / page / box boundaries
    merged: list[dict] = []
    last_par: dict | None = None
    for b in blocks:
        if b["type"] in {"paragraph", "list_item"} and last_par is not None:
            prev = last_par["text"]
            first = re.sub(r"^(\[\[[A-Z]+\]\])*", "", b["text"])
            starts_abbr = re.match(r"^[A-Z]{2,6}s?\b", first) is not None   # "CCFs.[SUP]25-27[/SUP] These ..."
            cont = (not _END_SENT.search(prev)) and (first[:1].islower() or starts_abbr
                                                      or re.match(r"^\d+\s+[a-z]", first) is not None
                                                      or prev.endswith("-"))
            if cont:
                last_par["text"] = _join_lines([prev, b["text"]])
                last_par["bbox_end"] = b["bbox"]
                last_par["page_end"] = b["page"]
                last_par["ocr"] = last_par["ocr"] + b["ocr"]
                last_par.setdefault("merged_pages", [last_par["page"]]).append(b["page"])
                continue
        merged.append(b)
        if b["type"] in {"paragraph", "list_item"}:
            last_par = b
        elif b["type"] == "heading":
            last_par = None

    resolve_hyphens(merged)
    ctrl = re.compile("[" + "".join(chr(c) for c in (*range(0, 9), 11, 12, *range(14, 32))) + "]")
    for b in merged:   # stray control glyphs (e.g. a section-end mark encoded as U+0007)
        b["text"] = ctrl.sub("", b["text"]).strip()
        # a citation number glued to the next sentence ("...[SUP]9[/SUP]Diplopia") lost its space
        b["text"] = re.sub(r"(\[\[/SUP\]\])(?=[A-Z])", r"\1 ", b["text"])

    # figure labels, then stable content-based ids (never positional)
    links, parts = _link_figures(merged)
    assign_ids(merged)
    for b in merged:
        if b["type"] == "figure":
            b["fig_id"] = f"fig-{b['fig_label']}" if b["fig_label"] else f"decor-{b['id'][1:9]}"
    for fig, cap in links:
        fig["caption_id"] = cap["id"]
        cap["fig_id"] = fig["fig_id"]
    count: dict[str, int] = {}
    for fig, cap in parts:          # a further picture belonging to an already-captioned figure
        n = count[cap["fig_id"]] = count.get(cap["fig_id"], 1) + 1
        fig["fig_id"] = f"{cap['fig_id']}-part{n}"
    for b in merged:
        b.pop("cap_bbox", None)
    return merged


def _is_large_picture(b: dict) -> bool:
    x0, y0, x1, y1 = b["bbox"]
    return x1 - x0 >= 100 and y1 - y0 >= 60          # icons and chapter ornaments are far smaller


def _link_figures(blocks: list[dict]) -> tuple[list, list]:
    """Link pictures to "Fig." captions: (1) the caption beside a split picture, (2) a caption among the next
    two blocks, (3) for a large picture still unlinked, a free caption on its page, else it is another part of
    that page's only figure. Moves blocks so every picture of a figure sits directly before its caption."""
    links: list = []
    parts: list = []
    used: set[int] = set()

    def free(c):
        return c["type"] == "caption" and id(c) not in used and _FIG_CAP.match(c["text"])

    def take(fig, cap):
        fig["fig_label"] = _FIG_CAP.match(cap["text"]).group(1)
        links.append((fig, cap))
        used.add(id(cap))

    figs = [(i, b) for i, b in enumerate(blocks) if b["type"] == "figure"]
    for _, b in figs:
        b["fig_label"] = None
    for i, b in figs:
        if b.get("cap_bbox"):
            cap = next((c for c in blocks if free(c) and c["page"] == b["page"] and c["bbox"] == b["cap_bbox"]), None)
        else:
            cap = next((c for c in blocks[i + 1:i + 3] if free(c) and c["page"] == b["page"]), None)
        if cap:
            take(b, cap)
    extra: set[int] = set()
    for _, b in figs:
        if b["fig_label"] or not _is_large_picture(b):
            continue
        here = [c for c in blocks if free(c) and c["page"] == b["page"] and not _OPPOSITE.match(c["text"])]
        under = [c for c in here if 0 <= c["bbox"][1] - b["bbox"][3] <= 30
                 and min(b["bbox"][2], c["bbox"][2]) - max(b["bbox"][0], c["bbox"][0])
                 > 0.5 * (c["bbox"][2] - c["bbox"][0])]       # the caption right under the picture comes first
        cap = under[0] if under else (here[0] if here else None)
        if cap:
            take(b, cap)
            continue
        same = [c for _, c in links if c["page"] == b["page"]]
        if len(same) == 1:
            parts.append((b, same[0]))
            extra.add(id(b))
    for cap in [c for c in blocks if free(c) and _OPPOSITE.match(c["text"])]:
        for page in (cap["page"] + 1, cap["page"] - 1):     # "(opposite)": the figure is on the facing page
            if any(free(c) and c["page"] == page and not _OPPOSITE.match(c["text"]) for c in blocks):
                continue
            fig = next((b for _, b in figs if b["page"] == page and not b["fig_label"] and id(b) not in extra
                        and _is_large_picture(b)), None)
            if fig:
                take(fig, cap)
                break
    for _, b in figs:
        if not b["fig_label"] and id(b) not in extra:
            b["decorative"] = True
    for fig, cap in links + parts:
        k = next(i for i, x in enumerate(blocks) if x is fig)
        blocks.pop(k)
        c = next(i for i, x in enumerate(blocks) if x is cap)
        blocks.insert(c, fig)
    return links, parts


def run_extract(book_dir: Path) -> dict:
    from . import store
    store.load_manifest(book_dir)       # refuses an old-format book BEFORE its blocks.jsonl is overwritten
    pdf = book_dir / "source" / "book.pdf"
    work = book_dir / "work"
    work.mkdir(parents=True, exist_ok=True)
    doc = run_docling(pdf, work / "docling.json")
    _CORRECTIONS.clear()
    _CORRECTIONS.update(read_json(work / "ocr_corrections.json", {}))
    raw, stats = extract_blocks(pdf, doc, work)
    ver = set(read_json(work / "ocr_verified.json", []))
    for e in stats["ocr_line_log"]:
        e["verified"] = e["id"] in ver
    write_json(work / "ocr_lines.json", stats["ocr_line_log"])
    blocks = structure_blocks(raw, book_dir.name)
    write_jsonl(work / "blocks.jsonl", blocks)
    write_json(work / "extract_stats.json", stats)
    log_progress(book_dir, f"EXTRACT blocks={len(blocks)} ocr_lines={stats['ocr_lines']} "
                           f"low_conf={stats['ocr_low_conf']} recovered_blocks={len(stats['orphan_lines_recovered'])} "
                           f"warnings={len(stats['warnings'])}")
    out = {"blocks": len(blocks), **{k: (len(v) if isinstance(v, list) else v) for k, v in stats.items()}}
    if (work / "figure_map.json").exists():       # re-extraction drops image links: restore them
        from .figures import extract_figures
        extract_figures(book_dir)
        blocks = read_jsonl(work / "blocks.jsonl")
    from .coverage import check_coverage
    cov = check_coverage(pdf, blocks)
    write_json(work / "coverage.json", cov)
    out["coverage_errors"] = sum(i["severity"] == "error" for i in cov["issues"])
    if (work / "figure_map.json").exists():       # before `figures` has run there is nothing to check yet
        from .extract_check import check_extraction
        out["extraction_check_errors"] = len(check_extraction(book_dir)["errors"])
    if store.load_manifest(book_dir) is not None:  # changed sources must stop counting as translated
        from .pipeline import plan
        out["plan"] = plan(book_dir)
    return out
