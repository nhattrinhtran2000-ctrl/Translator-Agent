"""Assemble translated blocks + original figures into an editable DOCX (python-docx).

Uses real Word styles (Heading 1-4, Normal, Caption, Table Grid) so the user can restyle in Word.
Figures are inserted from the preserved image files byte-for-byte (never re-encoded).
"""
from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

FONT = "Times New Roman"
# [[SUP]]..[[/SUP]] style markers (used for citation numbers and exponents)
_MARK = re.compile(r"\[\[(SUP|SUB|B|I)\]\](.*?)\[\[/\1\]\]", re.DOTALL)


def _set_font(style, size: float | None = None) -> None:
    style.font.name = FONT
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = rpr.makeelement(qn("w:rFonts"), {})
        rpr.append(rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), FONT)
    if size:
        style.font.size = Pt(size)


def add_marked_text(par, text: str) -> None:
    pos = 0
    for m in _MARK.finditer(text):
        if m.start() > pos:
            par.add_run(text[pos:m.start()])
        run = par.add_run(m.group(2))
        tag = m.group(1)
        if tag == "B":
            run.bold = True
        elif tag == "I":
            run.italic = True
        elif tag == "SUP":
            run.font.superscript = True     # superscript and subscript share one XML element: set only one
        elif tag == "SUB":
            run.font.subscript = True
        pos = m.end()
    if pos < len(text):
        par.add_run(text[pos:])


def build(blocks: list[dict], vi: dict[str, str], figures_dir: Path, out: Path, title: str,
          fig_prefix: str = "Hình") -> dict:
    doc = Document()
    sec = doc.sections[0]
    sec.left_margin = sec.right_margin = Inches(1)
    sec.top_margin = sec.bottom_margin = Inches(1)
    _set_font(doc.styles["Normal"], 12)
    for n in range(1, 5):
        _set_font(doc.styles[f"Heading {n}"], {1: 16, 2: 14, 3: 13, 4: 12}[n])
    _set_font(doc.styles["Caption"], 10.5)

    stats = {"headings": 0, "paragraphs": 0, "figures": 0, "tables": 0, "captions": 0, "list_items": 0}
    doc.core_properties.title = title
    doc.core_properties.language = "vi-VN"

    for b in blocks:
        t = b["type"]
        if t == "furniture":
            continue
        if t == "heading":
            doc.add_heading(vi[b["id"]], level=min(max(b.get("level", 1), 1), 4))
            stats["headings"] += 1
        elif t == "paragraph":
            add_marked_text(doc.add_paragraph(), vi[b["id"]])
            stats["paragraphs"] += 1
        elif t == "list_item":
            add_marked_text(doc.add_paragraph(style="List Bullet"), vi[b["id"]])
            stats["list_items"] += 1
        elif t == "figure":
            if b.get("decorative"):
                continue
            img = figures_dir / b["image_file"]
            doc.add_picture(str(img), width=Inches(min(6.5, b.get("width_in", 6.5))))
            doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            stats["figures"] += 1
        elif t == "caption":
            p = doc.add_paragraph(style="Caption")
            add_marked_text(p, vi[b["id"]])
            stats["captions"] += 1
        elif t == "table":
            rows = b["rows"]
            tbl = doc.add_table(rows=len(rows), cols=max(len(r) for r in rows), style="Table Grid")
            for i, r in enumerate(rows):
                for j, _ in enumerate(r):
                    add_marked_text(tbl.cell(i, j).paragraphs[0], vi.get(f"{b['id']}#r{i}c{j}", ""))
            stats["tables"] += 1
        elif t == "byline":
            p = doc.add_paragraph()
            p.add_run(vi[b["id"]]).italic = True
        elif t == "reference":
            p = doc.add_paragraph()
            add_marked_text(p, vi[b["id"]])
            for run in p.runs:
                run.font.size = Pt(9.5)
            stats["references"] = stats.get("references", 0) + 1
        elif t == "footnote":
            p = doc.add_paragraph()
            add_marked_text(p, vi[b["id"]])
            for run in p.runs:
                run.font.size = Pt(9.5)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out)
    return stats
