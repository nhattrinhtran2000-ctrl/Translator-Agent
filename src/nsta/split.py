"""Split chapters out of a book by page ranges the user DECLARES; verify every child page against its source page.

Boundaries are never guessed: bookmarks are only printed as hints (`suggest`), because a bookmark gives a start
page and nothing about where the chapter ends (section dividers, shared pages).

Spec file (JSON):
  {"source": "Book.pdf", "source_sha256": "<optional>",
   "chapters": [{"chapter": 10, "title": "Pterional Approach", "pages": [44, 46]}]}
Pages are 1-based PDF page indexes (not the printed page numbers), both ends included. `source` is relative to
the spec file.

Next to every child PDF a `<name>.split.json` records the chapter number, pages and check results;
`nsta import` reads it so the book is named after the declared chapter.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pymupdf

from .extract import _glyph_paths
from .util import read_json, sha256_file, write_json

RENDER_DPI = 100


class SplitError(RuntimeError):
    pass


def suggest(pdf: Path) -> list[dict]:
    """Bookmark entries as hints only: start pages, no end pages."""
    with pymupdf.open(pdf) as doc:
        return [{"level": lvl, "title": title, "bookmark_page": page} for lvl, title, page in doc.get_toc()]


def sidecar(child: Path) -> Path:
    return child.with_name(child.stem + ".split.json")


def load_spec(spec_path: Path) -> tuple[Path, list[dict], dict]:
    spec = read_json(spec_path)
    if not isinstance(spec, dict) or not spec.get("source") or not spec.get("chapters"):
        raise SplitError("spec needs 'source' and a non-empty 'chapters' list")
    source = (spec_path.parent / spec["source"]).resolve()
    if not source.is_file():
        raise SplitError(f"source PDF not found: {source}")
    with pymupdf.open(source) as doc:
        n_pages = len(doc)
    seen = set()
    for c in spec["chapters"]:
        num, title, pages = c.get("chapter"), c.get("title"), c.get("pages")
        if type(num) is not int or num < 1 or num in seen:
            raise SplitError(f"'chapter' must be a unique positive integer: {num!r}")
        seen.add(num)
        if not str(title or "").strip():
            raise SplitError(f"chapter {num}: 'title' is required")
        if (not isinstance(pages, list) or len(pages) != 2 or any(type(p) is not int for p in pages)
                or not 1 <= pages[0] <= pages[1] <= n_pages):
            raise SplitError(f"chapter {num}: 'pages' must be [first, last] within 1..{n_pages}, got {pages!r}")
    return source, spec["chapters"], spec


def _page_facts(doc: pymupdf.Document, i: int) -> dict:
    page = doc[i]
    images = sorted(hashlib.sha256(doc.extract_image(x[0])["image"]).hexdigest()
                    for x in page.get_images(full=True) if x[0] > 0)
    placed = sorted(tuple(round(v, 1) for v in im["bbox"]) for im in page.get_image_info())
    pm = page.get_pixmap(dpi=RENDER_DPI)
    return {"text": page.get_text(), "images": images, "placements": placed,
            "vector_drawings": len(page.get_drawings()),
            "render": (pm.width, pm.height, hashlib.sha256(pm.samples).hexdigest())}


def verify_child(source: Path, child: Path, first: int, last: int) -> list[dict]:
    """Per page: text layer, embedded image data, image placements, vector drawing count and rendering."""
    with pymupdf.open(source) as src, pymupdf.open(child) as dst:
        if len(dst) != last - first + 1:
            return [{"child_page": None, "source_page": None, "mismatch": ["page_count"]}]
        bad = []
        for k in range(len(dst)):
            a, b = _page_facts(src, first - 1 + k), _page_facts(dst, k)
            diff = [key for key in a if a[key] != b[key]]
            if diff:
                bad.append({"child_page": k + 1, "source_page": first + k, "mismatch": diff})
    return bad


def _file_name(stem: str, num: int, title: str) -> str:
    safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", title)
    safe = re.sub(r"\s+", " ", safe).strip(" .")[:80]
    return f"{stem} - ch{num:02d} {safe}.pdf"


def split(spec_path: Path, out_dir: Path, only: list[int] | None = None) -> dict:
    source, chapters, spec = load_spec(spec_path)
    before = sha256_file(source)
    if spec.get("source_sha256") and spec["source_sha256"] != before:
        raise SplitError("source_sha256 in the spec does not match the source PDF: the page ranges may be for another file")
    if only:
        unknown = set(only) - {c["chapter"] for c in chapters}
        if unknown:
            raise SplitError(f"chapters not in the spec: {sorted(unknown)}")
        chapters = [c for c in chapters if c["chapter"] in only]
    out_dir.mkdir(parents=True, exist_ok=True)
    targets = {c["chapter"]: out_dir / _file_name(source.stem, c["chapter"], c["title"]) for c in chapters}
    existing = [str(p) for p in targets.values() if p.exists()]
    if existing:
        raise SplitError(f"refusing to overwrite existing files: {existing}")

    results = []
    for c in chapters:
        child, (first, last) = targets[c["chapter"]], c["pages"]
        tmp = child.with_name(child.name + ".tmp")
        with pymupdf.open(source) as src, pymupdf.open() as dst:
            dst.insert_pdf(src, from_page=first - 1, to_page=last - 1)
            dst.save(tmp, garbage=3, deflate=True)
        bad = verify_child(source, tmp, first, last)
        with pymupdf.open(tmp) as doc:
            outlines = [len(_glyph_paths(p)) for p in doc]
        res = {"chapter": c["chapter"], "title": c["title"], "source_pages": [first, last],
               "pages": last - first + 1, "pages_matching": (last - first + 1) - len(bad), "mismatches": bad,
               "glyph_outline_paths": sum(outlines),
               "glyph_outline_pages": {first + k: n for k, n in enumerate(outlines) if n},
               "ok": not bad}
        if bad:
            tmp.unlink()                      # a child that differs from its source is never kept
        else:
            tmp.replace(child)
            res["file"] = str(child)
            write_json(sidecar(child), {**{k: res[k] for k in ("chapter", "title", "source_pages", "pages",
                                                               "glyph_outline_paths", "glyph_outline_pages")},
                                        "source_name": source.name, "source_sha256": before,
                                        "child_sha256": sha256_file(child),
                                        "checks": "text, image data, image placements, vector drawing count, "
                                                  f"render at {RENDER_DPI} dpi: all pages identical"})
        results.append(res)
    if sha256_file(source) != before:
        raise SplitError("the source PDF changed while splitting")
    return {"ok": all(r["ok"] for r in results), "source": str(source), "source_sha256": before,
            "source_unchanged": True, "chapters": results}


def read_sidecar(pdf: Path) -> dict | None:
    """Split metadata of a child PDF, only if it still describes exactly this file."""
    p = sidecar(pdf)
    if not p.is_file():
        return None
    try:
        meta = read_json(p)
    except json.JSONDecodeError as e:
        raise SplitError(f"unreadable split metadata {p}: {e}") from e
    if meta.get("child_sha256") != sha256_file(pdf):
        raise SplitError(f"{p.name} does not describe this PDF (hash differs); split it again or remove the file")
    return meta
