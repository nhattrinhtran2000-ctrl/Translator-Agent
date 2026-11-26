"""Extraction check, required before translating (`nsta check`; `nsta batch` runs it and refuses on errors).

`coverage` only asks "is every text-layer span somewhere in the blocks?", so it stays at 100% when a figure is
lost, a caption is cut in two or a page number is glued into a sentence. This check reads the PDF again with
its own line selection and ordering (it does not use the extractor's) and asks:

  images    every figure-sized embedded image lies in a figure block that is not marked decorative, and every
            kept figure has its image file
  images are also refused when the saved region cuts into body or caption text beside the picture
  captions  every "Fig. N" caption of the text layer is exactly one caption block with the same text, linked to
            its own figure; no caption block is an unlabelled fragment
  body      body text and section headings equal the text layer read column by column (left, then right), in
            order; running heads and page numbers are not in it
  tables    every "Table N" caption has a table block; the characters and numbers of each table block equal
            the text layer inside its box

Text typography is measured per book: body size = the size carrying most characters, caption size = the size of
the "Fig. N" lines that are smaller than body text.

Limits (always reported in `limits`): a figure drawn only as vectors and having no caption is not seen; a table
without a "Table N" caption that was not detected as a table is only visible as a body-text difference; the
split of a table into rows and columns, and which figure on a page a caption belongs to, must be checked by eye.
When text had to be recovered by OCR the text layer is incomplete, so the exact-text comparisons do not apply;
each skipped comparison is listed in `not_applicable`.
"""
from __future__ import annotations

import difflib
import re
from collections import Counter
from pathlib import Path

import pymupdf

from .util import fix_ligatures, read_json, read_jsonl, write_json

MARK = re.compile(r"\[\[/?[A-Z]+\]\]")
FIG_START = re.compile(r"^\s*(?:Fig\.|Figure)\s*([A-Z]?\.?\d+(?:\.\d+)*)")
TABLE_START = re.compile(r"^\s*Table\s+((?:[A-Z]\.)?\d+(?:\.\d+)*)(?=\s+[A-Z]|\s*$)")
FIGURE_MIN = (100, 60)          # placed size (pt) from which an embedded image counts as a figure
COVERED = 0.8                   # share of such an image that must lie in kept figure blocks
SIZE_TOL = 0.3
TITLE_SIZE = 20.0               # chapter titles and numerals are compared as presence, not order
TOP_MARGIN, BOTTOM_MARGIN = 0.08, 0.07
BODY_TYPES = {"paragraph", "list_item", "byline", "reference", "heading"}

LIMITS = [
    "a figure made only of vector drawings and without a caption cannot be detected",
    "a table without a 'Table N' caption that was not detected shows up only as a body-text difference",
    "table rows/columns and the pairing of captions with figures on the same page must be checked by eye",
]


def _norm(s: str) -> str:
    return "".join(c for c in MARK.sub("", fix_ligatures(s)).lower() if c.isalnum())


def _overlap(inner, outer) -> float:
    a = pymupdf.Rect(inner)
    r = a & pymupdf.Rect(outer)
    return 0.0 if r.is_empty or not a.get_area() else r.get_area() / a.get_area()


def _lines(page: pymupdf.Page) -> list[dict]:
    out = []
    for b in page.get_text("dict")["blocks"]:
        if b["type"] != 0:
            continue
        for line in b["lines"]:
            spans = [s for s in line["spans"] if s["text"].strip() and "Dingbat" not in s["font"]]
            if not spans:
                continue
            sizes: Counter = Counter()
            for s in spans:
                sizes[round(s["size"], 1)] += len(s["text"].strip())
            box = pymupdf.Rect(spans[0]["bbox"])
            for s in spans[1:]:
                box |= pymupdf.Rect(s["bbox"])
            out.append({"bbox": tuple(box), "size": sizes.most_common(1)[0][0],
                        "text": "".join(s["text"] for s in spans)})
    return out


def _is_margin(ln: dict, height: float) -> bool:
    return ln["bbox"][3] <= height * TOP_MARGIN or ln["bbox"][1] >= height * (1 - BOTTOM_MARGIN)


def _row_sort(lines: list[dict]) -> list[dict]:
    """Top to bottom, pieces of one visual row left to right."""
    rows: list[list[dict]] = []
    for ln in sorted(lines, key=lambda x: (x["bbox"][1] + x["bbox"][3]) / 2):
        mid = (ln["bbox"][1] + ln["bbox"][3]) / 2
        if rows and abs(mid - (rows[-1][0]["bbox"][1] + rows[-1][0]["bbox"][3]) / 2) < 4:
            rows[-1].append(ln)
        else:
            rows.append([ln])
    return [ln for row in rows for ln in sorted(row, key=lambda x: x["bbox"][0])]


def _reading_order(lines: list[dict], width: float) -> list[dict]:
    """Left column then right column; a line crossing the middle of the page separates horizontal bands."""
    mid = width / 2
    wide = sorted((ln for ln in lines if ln["bbox"][0] < mid - 30 and ln["bbox"][2] > mid + 30),
                  key=lambda x: x["bbox"][1])
    rest = [ln for ln in lines if ln not in wide]
    out: list[dict] = []
    top = float("-inf")
    for sep in wide + [None]:
        limit = sep["bbox"][1] if sep else float("inf")
        band = [ln for ln in rest if top <= ln["bbox"][1] < limit]
        out += _row_sort([ln for ln in band if (ln["bbox"][0] + ln["bbox"][2]) / 2 < mid])
        out += _row_sort([ln for ln in band if (ln["bbox"][0] + ln["bbox"][2]) / 2 >= mid])
        if sep:
            out.append(sep)
        top = limit
    return out


def _caption_refs(lines: list[dict], width: float) -> tuple[list[dict], list[dict]]:
    """Captions of one page, rebuilt from caption-sized lines. Returns (captions, text belonging to none).

    Lines are grouped into column segments. A segment starting with "Fig. N" opens a caption. A segment that
    does not, and stands to the right of a caption segment at the same height, is that caption's second column.
    """
    segments: list[list[dict]] = []
    for ln in sorted(lines, key=lambda x: (x["bbox"][0] >= width / 2, x["bbox"][1], x["bbox"][0])):
        seg = next((s for s in reversed(segments)
                    if (s[0]["bbox"][0] >= width / 2) == (ln["bbox"][0] >= width / 2)
                    and ln["bbox"][1] - max(x["bbox"][3] for x in s) < 4
                    and ln["bbox"][1] >= s[0]["bbox"][1] - 4), None)
        if seg is None or FIG_START.match(ln["text"]):
            same_row = seg and abs(ln["bbox"][1] - seg[-1]["bbox"][1]) < 4
            if same_row and not FIG_START.match(ln["text"]):
                seg.append(ln)
            else:
                segments.append([ln])
        else:
            seg.append(ln)

    captions, loose = [], []
    for seg in segments:
        ordered = _row_sort(seg)
        m = FIG_START.match(ordered[0]["text"])
        if m:
            captions.append({"label": m.group(1), "segments": [ordered],
                             "box": [min(x["bbox"][0] for x in seg), min(x["bbox"][1] for x in seg),
                                     max(x["bbox"][2] for x in seg), max(x["bbox"][3] for x in seg)]})
        else:
            loose.append(ordered)
    unassigned = []
    for seg in loose:
        x0, y0 = min(x["bbox"][0] for x in seg), min(x["bbox"][1] for x in seg)
        y1 = max(x["bbox"][3] for x in seg)
        owners = [c for c in captions if c["box"][0] < x0 - 100
                  and min(y1, c["box"][3]) - max(y0, c["box"][1]) > 0.5 * min(y1 - y0, c["box"][3] - c["box"][1])]
        if owners:
            max(owners, key=lambda c: c["box"][0])["segments"].append(seg)
        else:
            unassigned += seg
    for c in captions:
        c["text"] = " ".join(x["text"] for s in c["segments"] for x in s)
    return captions, unassigned


class _Report:
    def __init__(self):
        self.errors: list[dict] = []
        self.warnings: list[dict] = []

    def error(self, code, page, detail, **extra):
        self.errors.append({"code": code, "page": page, "detail": detail, **extra})

    def warn(self, code, page, detail, **extra):
        self.warnings.append({"code": code, "page": page, "detail": detail, **extra})


def _caption_label(block: dict) -> str | None:
    m = FIG_START.match(MARK.sub("", block.get("text", "")))
    return m.group(1) if m else None


def _check_images(rep, book_dir, pages, figures, region_of) -> int:
    total = 0
    for pno, info in pages.items():
        kept = [region_of(b) for b in figures if b["page"] == pno and not b.get("decorative")]
        decor = [region_of(b) for b in figures if b["page"] == pno and b.get("decorative")]
        for box in info["images"]:
            total += 1
            share = sum(_overlap(box, r) for r in kept)
            if share >= COVERED:
                continue
            where = [round(v) for v in box]
            if sum(_overlap(box, r) for r in decor) >= 0.5:
                rep.error("image_only_decorative", pno,
                          f"a figure-sized image at {where} is only in a block marked decorative (it would be dropped)")
            else:
                rep.error("image_lost", pno, f"a figure-sized image at {where} is {share:.0%} covered by figure blocks")
    for b in figures:
        if b.get("decorative"):
            continue
        if not b.get("image_file") or not (book_dir / "work" / b["image_file"]).is_file():
            rep.error("figure_file_missing", b["page"], f"{b.get('fig_id')} has no image file: run `nsta figures`")
    return total


def _check_cut_text(rep, pages, figures, region_of):
    """A saved figure image must not slice through body or caption text lying outside the picture."""
    for b in figures:
        if b.get("decorative"):
            continue
        info = pages.get(b["page"])
        if not info:
            continue
        region = pymupdf.Rect(region_of(b))
        for ln in info["caption_lines"] + info["body_lines"]:
            r = pymupdf.Rect(ln["bbox"])
            cut = r & region
            if cut.is_empty or cut.width <= 1.5 or cut.height <= 0.5 * r.height or _overlap(r, region) > 0.5:
                continue
            rep.error("figure_covers_text", b["page"],
                      f"the saved image of {b.get('fig_id')} cuts into text beside it: {ln['text'][:70]!r}")
            break


def _check_caption_links(rep, blocks, figures):
    kept = [b for b in figures if not b.get("decorative")]
    for c in (b for b in blocks if b["type"] == "caption"):
        label = _caption_label(c)
        if label is None:
            if not TABLE_START.match(MARK.sub("", c["text"])):
                rep.error("caption_fragment", c["page"],
                          f"caption block without a figure label (a cut caption?): {c['text'][:80]!r}")
            continue
        owners = [f for f in kept if f.get("caption_id") == c["id"]]
        if len(owners) != 1:
            rep.error("caption_without_figure", c["page"],
                      f"caption of Fig. {label} is linked to {len(owners)} figures (lost or merged figure?)", label=label)
            continue
        f = owners[0]
        if f.get("fig_label") != label:
            rep.error("figure_label_mismatch", c["page"],
                      f"figure labelled {f.get('fig_label')!r} carries the caption of Fig. {label}", label=label)
        if abs(f["page"] - c["page"]) > 1:
            rep.error("caption_far_from_figure", c["page"],
                      f"Fig. {label}: caption on page {c['page']}, figure on page {f['page']}", label=label)
    for f in kept:
        if not f.get("caption_id") and "-part" not in str(f.get("fig_id")):
            rep.warn("figure_without_caption", f["page"], f"{f.get('fig_id')} has no caption")


def _check_caption_text(rep, blocks, pages) -> int:
    refs: dict[tuple, str] = {}
    for pno, info in pages.items():
        captions, unassigned = _caption_refs(info["caption_lines"], info["width"])
        for c in captions:
            key = (pno, c["label"])
            refs[key] = (refs[key] + " " + c["text"]) if key in refs else c["text"]
        in_blocks = _norm(" ".join(b["text"] for b in blocks if b["type"] == "caption" and b["page"] == pno))
        for ln in unassigned:
            if _norm(ln["text"]) and _norm(ln["text"]) not in in_blocks:
                rep.error("caption_text_outside_caption", pno,
                          f"caption-sized text that is in no caption block: {ln['text'][:80]!r}")
    for (pno, label), text in refs.items():
        found = [b for b in blocks if b["type"] == "caption" and b["page"] == pno and _caption_label(b) == label]
        if not found:
            rep.error("caption_missing", pno, f"no caption block for Fig. {label}", label=label)
            continue
        want, got = _norm(text), _norm(" ".join(b["text"] for b in found))
        if want == got:
            continue
        if want.startswith(got):
            rep.error("caption_truncated", pno,
                      f"Fig. {label}: the caption block stops before the end; missing: ...{text[-80:]!r}", label=label)
        else:
            at = next((i for i, (a, b) in enumerate(zip(want, got)) if a != b), min(len(want), len(got)))
            rep.error("caption_mismatch", pno,
                      f"Fig. {label}: caption differs from the text layer at character {at}: layer "
                      f"'{want[max(0, at - 20):at + 40]}' / block '{got[max(0, at - 20):at + 40]}'", label=label)
    return len(refs)


def _made_of(text: str, parts: list[str]) -> bool:
    """Whether `text` consists entirely of whole title lines (a title block may join the numeral and the name
    in either order). A section heading that only shares words with the title does not qualify."""
    for part in sorted(parts, key=len, reverse=True):
        if part:
            text = text.replace(part, "", 1)
    return not text


def _check_body(rep, blocks, pages) -> dict:
    ref, page_at = [], []
    for pno, info in pages.items():
        for ln in _reading_order(info["body_lines"], info["width"]):
            n = _norm(ln["text"])
            ref.append(n)
            page_at += [pno] * len(n)
    ref_s = "".join(ref)

    got, got_pages = [], []
    for b in blocks:
        if b["type"] not in BODY_TYPES:
            continue
        n = _norm(b["text"])
        titles = [_norm(ln["text"]) for ln in pages[b["page"]]["title_lines"]] if b["page"] in pages else []
        if b["type"] == "heading" and titles and _made_of(n, titles):
            continue                      # chapter title / numeral, compared separately
        got.append(n)
        got_pages += [b["page"]] * len(n)
    got_s = "".join(got)

    heading_text = _norm(" ".join(b["text"] for b in blocks if b["type"] == "heading"))
    for pno, info in pages.items():
        for ln in info["title_lines"]:
            if _norm(ln["text"]) not in heading_text:
                rep.error("title_missing", pno, f"large title text is in no heading: {ln['text'][:60]!r}")

    stats = {"layer_characters": len(ref_s), "block_characters": len(got_s), "equal": ref_s == got_s}
    if ref_s == got_s:
        return stats
    folios = {f for info in pages.values() for f in info["folios"]}
    ops = difflib.SequenceMatcher(None, ref_s, got_s, autojunk=False).get_opcodes()
    for tag, i1, i2, j1, j2 in ops:
        if tag == "equal":
            continue
        page = got_pages[j1] if j1 < len(got_pages) else (page_at[i1] if i1 < len(page_at) else None)
        added, removed = got_s[j1:j2], ref_s[i1:i2]
        around = got_s[max(0, j1 - 30):j1] + " >>> " + got_s[j1:j1 + 40]
        if tag == "insert" and added in folios:
            rep.error("page_number_in_body", page, f"page number {added} is inside the body text: ...{around}")
        else:
            rep.error("body_text_differs", page,
                      f"{tag}: text layer has '{removed[:60]}', blocks have '{added[:60]}' (near ...{around})")
    return stats


def _check_tables(rep, pdf, blocks, pages) -> list[dict]:
    tables = [b for b in blocks if b["type"] == "table"]
    for pno, info in pages.items():
        wanted = {m.group(1) for ln in info["all_lines"] if (m := TABLE_START.match(ln["text"]))}
        have = sum(b["page"] == pno for b in tables)
        if len(wanted) > have:
            rep.error("table_lost", pno, f"captions of Table {sorted(wanted)} but {have} table block(s) on this page")
    shapes = []
    for b in tables:
        widths = {len(r) for r in b.get("rows", [])}
        shapes.append({"page": b["page"], "rows": len(b.get("rows", [])), "columns": sorted(widths)})
        if len(widths) != 1:
            rep.error("table_shape", b["page"], f"table rows have different numbers of cells: {sorted(widths)}")
        box = pymupdf.Rect(b["bbox"])
        words = [w[4] for w in pdf[b["page"] - 1].get_text("words")
                 if pymupdf.Point((w[0] + w[2]) / 2, (w[1] + w[3]) / 2) in box]
        layer = " ".join(words)
        cells = MARK.sub(" ", " ".join(c for r in b.get("rows", []) for c in r))
        lost, extra = Counter(_norm(layer)) - Counter(_norm(cells)), Counter(_norm(cells)) - Counter(_norm(layer))
        if lost or extra:
            rep.error("table_text_differs", b["page"],
                      f"characters in the table box but not in cells: {dict(lost)}; in cells but not in the box: {dict(extra)}")
        a, c = (Counter(re.findall(r"\d+(?:[.,]\d+)*", t)) for t in (layer, cells))
        if a != c:
            rep.error("table_numbers_differ", b["page"], f"numbers only in the page: {dict(a - c)}; only in cells: {dict(c - a)}")
    return shapes


def check_extraction(book_dir: Path, blocks: list[dict] | None = None) -> dict:
    """Run every applicable check. Nothing is changed except work/extract_check.json when blocks come from disk."""
    work = book_dir / "work"
    save = blocks is None
    blocks = read_jsonl(work / "blocks.jsonl") if blocks is None else blocks
    figmap = {e["block_id"]: e for e in read_json(work / "figure_map.json", [])}
    ocr_lines = len(read_json(work / "ocr_lines.json", []))
    figures = [b for b in blocks if b["type"] == "figure"]
    rep = _Report()
    if figures and not figmap:
        rep.error("figures_not_extracted", None, "figure blocks exist but work/figure_map.json is missing: run `nsta figures`")

    def region_of(b):                      # the region actually saved as the image
        return figmap.get(b.get("id"), {}).get("bbox", b["bbox"])

    table_boxes: dict[int, list] = {}
    for b in blocks:
        if b["type"] == "table":
            table_boxes.setdefault(b["page"], []).append(b["bbox"])

    with pymupdf.open(book_dir / "source" / "book.pdf") as pdf:
        raw = {pno: (_lines(page), page.rect, page.get_image_info()) for pno, page in enumerate(pdf, 1)}
        sizes: Counter = Counter()
        for lines, _, _ in raw.values():
            for ln in lines:
                sizes[ln["size"]] += len(ln["text"])
        body = sizes.most_common(1)[0][0] if sizes else 0.0
        cap_sizes = Counter(ln["size"] for lines, _, _ in raw.values() for ln in lines
                            if FIG_START.match(ln["text"]) and ln["size"] < body - SIZE_TOL)
        caption_size = cap_sizes.most_common(1)[0][0] if cap_sizes else None

        pages = {}
        for pno, (lines, rect, infos) in raw.items():
            images = []
            for i in infos:
                r = pymupdf.Rect(i["bbox"]) & rect
                if r.width >= FIGURE_MIN[0] and r.height >= FIGURE_MIN[1]:
                    images.append(tuple(r))
            regions = [region_of(b) for b in figures if b["page"] == pno and not b.get("decorative")]
            info = {"width": rect.width, "images": images, "all_lines": lines, "folios": set(),
                    "caption_lines": [], "body_lines": [], "title_lines": []}
            for ln in lines:
                if _is_margin(ln, rect.height):
                    if ln["text"].strip().isdigit():
                        info["folios"].add(ln["text"].strip())
                    continue
                if any(_overlap(ln["bbox"], i) > 0.5 for i in images):
                    continue                              # lettering inside a picture
                if any(_overlap(ln["bbox"], t) > 0.5 for t in table_boxes.get(pno, [])):
                    continue                              # compared cell-wise by the table check
                is_body = abs(ln["size"] - body) <= SIZE_TOL
                is_caption = caption_size is not None and abs(ln["size"] - caption_size) <= 0.15
                if is_caption:
                    info["caption_lines"].append(ln)
                    continue
                if not is_body and any(_overlap(ln["bbox"], r) > 0.5 for r in regions):
                    continue                              # lettering of a vector drawing
                if ln["size"] > TITLE_SIZE:
                    info["title_lines"].append(ln)
                elif ln["size"] >= body - SIZE_TOL:
                    info["body_lines"].append(ln)
            pages[pno] = info

        stray = [b for b in blocks if b["page"] not in pages]
        if stray:
            rep.error("block_page_out_of_range", None, f"{len(stray)} blocks point to pages the PDF does not have")

        checked = {"body_size": body, "caption_size": caption_size, "ocr_lines": ocr_lines,
                   "figure_sized_images": _check_images(rep, book_dir, pages, figures, region_of)}
        _check_cut_text(rep, pages, figures, region_of)
        _check_caption_links(rep, blocks, figures)
        not_applicable = []
        if ocr_lines:
            why = (f"{ocr_lines} lines were recovered by OCR: the text layer is incomplete, so it cannot be the "
                   "reference. Verify them with `nsta ocr-sheets` and compare the text with the page images")
            not_applicable = [{"check": c, "reason": why} for c in
                              ("caption text equality", "body text and reading order", "page numbers in body",
                               "table text and numbers", "lost tables")]
        else:
            if caption_size is None:
                not_applicable.append({"check": "caption text equality",
                                       "reason": "no 'Fig. N' line set smaller than body text, so captions cannot be "
                                                 "told apart from body text; compare captions by eye"})
            else:
                checked["captions_compared"] = _check_caption_text(rep, blocks, pages)
            checked["body"] = _check_body(rep, blocks, pages)
            checked["tables"] = _check_tables(rep, pdf, blocks, pages)

    result = {"ok": not rep.errors, "errors": rep.errors, "warnings": rep.warnings,
              "not_applicable": not_applicable, "checked": checked, "limits": LIMITS}
    if save:
        write_json(work / "extract_check.json", result)
    return result
