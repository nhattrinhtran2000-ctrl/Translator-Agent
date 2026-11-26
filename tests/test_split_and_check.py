"""`nsta split` and the extraction check, on small synthetic PDFs (they test the code, not any real book)."""
import io
import json

import pymupdf
import pytest
from PIL import Image

from nsta import pipeline, split as S
from nsta.extract import import_pdf
from nsta.extract_check import check_extraction
from nsta.ids import assign_ids
from nsta.util import sha256_file, write_json, write_jsonl


def png(color) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (120, 90), color).save(buf, "PNG")
    return buf.getvalue()


# ───────────────────────────── split ─────────────────────────────

@pytest.fixture
def book(tmp_path):
    doc = pymupdf.open()
    for n in range(1, 6):
        page = doc.new_page()
        page.insert_text((72, 100), f"Text of source page {n}.", fontsize=10)
        page.insert_image(pymupdf.Rect(72, 150, 272, 300), stream=png((n * 40, 0, 0)))
        page.draw_line((72, 320), (300, 320 + n))
    src = tmp_path / "book.pdf"
    doc.save(src)
    spec = tmp_path / "spec.json"
    write_json(spec, {"source": "book.pdf", "source_sha256": sha256_file(src),
                      "chapters": [{"chapter": 7, "title": "Seven: a/b?", "pages": [2, 3]},
                                   {"chapter": 8, "title": "Eight", "pages": [4, 5]}]})
    return tmp_path, src, spec


def test_split_declared_ranges_and_verifies_every_page(book):
    tmp, src, spec = book
    before = sha256_file(src)
    res = S.split(spec, tmp / "out")
    assert res["ok"] and sha256_file(src) == before
    assert [(c["chapter"], c["pages"], c["pages_matching"]) for c in res["chapters"]] == [(7, 2, 2), (8, 2, 2)]
    child = pymupdf.open(res["chapters"][0]["file"])
    assert [p.get_text().strip() for p in child] == ["Text of source page 2.", "Text of source page 3."]
    assert all("glyph_outline_paths" in c for c in res["chapters"])


def test_verification_detects_a_wrong_page(book):
    tmp, src, spec = book
    res = S.split(spec, tmp / "out", only=[7])
    bad = S.verify_child(src, res["chapters"][0]["file"], 3, 4)     # compared with the wrong source pages
    assert [b["source_page"] for b in bad] == [3, 4]
    assert {"text", "images", "render"} <= set(bad[0]["mismatch"])


def test_split_refuses_bad_specs_and_never_overwrites(book):
    tmp, src, spec = book
    S.split(spec, tmp / "out", only=[8])
    with pytest.raises(S.SplitError, match="overwrite"):
        S.split(spec, tmp / "out", only=[8])
    data = json.loads(spec.read_text(encoding="utf-8"))
    for pages in ([0, 2], [3, 2], [4, 6], [2]):
        write_json(spec, {**data, "chapters": [{"chapter": 1, "title": "x", "pages": pages}]})
        with pytest.raises(S.SplitError, match="pages"):
            S.split(spec, tmp / "out2")
    write_json(spec, {**data, "source_sha256": "0" * 64})
    with pytest.raises(S.SplitError, match="source_sha256"):
        S.split(spec, tmp / "out3")


def test_new_book_takes_declared_chapter_and_planned_book_keeps_its_name(book):
    tmp, _, spec = book
    child = S.split(spec, tmp / "out", only=[7])["chapters"][0]["file"]
    from pathlib import Path
    bd = tmp / "books" / "b"
    assert import_pdf(Path(child), bd)["split"]["chapter"] == 7
    blocks = [{"type": "figure", "fig_label": "2.1"}]
    assert pipeline.book_chapter(bd, blocks) == "ch7"
    write_json(bd / "state" / "manifest.json", {"chapter": "ch2"})
    assert pipeline.book_chapter(bd, blocks) == "ch2"


# ───────────────────────────── extraction check ─────────────────────────────

LEFT = ["The first paragraph starts in the left column and", "continues on a second line of the same column."]
RIGHT = ["The second paragraph sits in the right column with", "a dose of 15 mg given over 20 minutes to patients."]
CAPTION = ["Fig. 3.1 A schematic drawing of the approach used", "in this synthetic test page, shown from above."]


@pytest.fixture
def checked(tmp_path):
    bd = tmp_path / "books" / "c"
    doc = pymupdf.open()
    page = doc.new_page()                                             # 595 x 842
    page.insert_text((40, 40), "7", fontsize=12)                      # page number in the margin
    for k, line in enumerate(LEFT):
        page.insert_text((50, 100 + 12 * k), line, fontsize=9)
    for k, line in enumerate(RIGHT):
        page.insert_text((310, 100 + 12 * k), line, fontsize=9)
    page.insert_image(pymupdf.Rect(50, 200, 290, 380), stream=png((0, 90, 200)))
    for k, line in enumerate(CAPTION):
        page.insert_text((50, 400 + 11 * k), line, fontsize=8)
    (bd / "source").mkdir(parents=True)
    doc.save(bd / "source" / "book.pdf")
    (bd / "work" / "figures").mkdir(parents=True)
    (bd / "work" / "figures" / "fig-3.1.png").write_bytes(png((0, 90, 200)))

    def mk(kind, text, **extra):
        return {"type": kind, "text": text, "page": 1, "bbox": [0, 0, 1, 1], "ocr": [], "translate": True, **extra}

    blocks = [mk("paragraph", " ".join(LEFT)), mk("paragraph", " ".join(RIGHT)),
              mk("figure", "", bbox=[50, 200, 290, 380], translate=False, fig_id="fig-3.1", fig_label="3.1",
                 image_file="figures/fig-3.1.png"),
              mk("caption", " ".join(CAPTION), bbox=[50, 392, 290, 414])]
    assign_ids(blocks)
    blocks[2]["caption_id"] = blocks[3]["id"]
    write_json(bd / "work" / "figure_map.json", [{"block_id": blocks[2]["id"], "bbox": blocks[2]["bbox"]}])
    return tmp_path, bd, blocks


def codes(bd, blocks):
    return {e["code"] for e in check_extraction(bd, blocks)["errors"]}


def test_correct_extraction_passes(checked):
    _, bd, blocks = checked
    assert codes(bd, blocks) == set()


def test_lost_and_decorative_figure(checked):
    _, bd, blocks = checked
    assert {"image_lost", "caption_without_figure"} <= codes(bd, [b for b in blocks if b["type"] != "figure"])
    decor = [dict(b, decorative=True) if b["type"] == "figure" else b for b in blocks]
    assert "image_only_decorative" in codes(bd, decor)


def test_unlinked_and_truncated_caption(checked):
    _, bd, blocks = checked
    unlinked = [{k: v for k, v in b.items() if k != "caption_id"} for b in blocks]
    assert "caption_without_figure" in codes(bd, unlinked)
    cut = [dict(b, text=b["text"][:60]) if b["type"] == "caption" else b for b in blocks]
    assert "caption_truncated" in codes(bd, cut)


def test_page_number_and_swapped_paragraphs(checked):
    _, bd, blocks = checked
    numbered = [dict(blocks[0], text=blocks[0]["text"].replace("left column", "left 7 column"))] + blocks[1:]
    assert "page_number_in_body" in codes(bd, numbered)
    assert "body_text_differs" in codes(bd, [blocks[1], blocks[0]] + blocks[2:])


def test_ocr_book_lists_what_cannot_be_checked(checked):
    _, bd, blocks = checked
    write_json(bd / "work" / "ocr_lines.json", [{"id": "p1-y1-x1"}])
    res = check_extraction(bd, blocks)
    assert res["ok"] and "body text and reading order" in {n["check"] for n in res["not_applicable"]}
    assert all(n["reason"] for n in res["not_applicable"])


def test_table_cells_and_lost_table(checked):
    _, bd, blocks = checked
    doc = pymupdf.open(bd / "source" / "book.pdf")
    page = doc.new_page()
    page.insert_text((50, 100), "Table 3.1 Results", fontsize=8)
    for r, row in enumerate((("Group", "Cases"), ("A", "12"))):
        for c, cell in enumerate(row):
            page.insert_text((50 + 120 * c, 130 + 14 * r), cell, fontsize=8)
    doc.save(bd / "source" / "two.pdf")
    doc.close()
    (bd / "source" / "two.pdf").replace(bd / "source" / "book.pdf")
    cap = {"type": "caption", "text": "Table 3.1 Results", "page": 2, "bbox": [50, 90, 200, 104], "ocr": [],
           "translate": True, "id": "t-cap"}
    table = {"type": "table", "rows": [["Group", "Cases"], ["A", "12"]], "page": 2, "bbox": [45, 118, 260, 150],
             "ocr": [], "translate": True, "id": "t-1"}
    assert codes(bd, blocks + [cap, table]) == set()
    assert {"table_text_differs", "table_numbers_differ"} <= codes(
        bd, blocks + [cap, dict(table, rows=[["Group", "Cases"], ["A", "21 3"]])])
    assert "table_lost" in codes(bd, blocks + [cap])


def test_batch_is_refused_while_the_check_fails_and_the_result_is_never_stale(checked):
    root, bd, blocks = checked
    write_jsonl(bd / "work" / "blocks.jsonl", blocks)
    pipeline.plan(bd)
    assert pipeline.next_batch(bd, root) is not None
    (bd / "work" / "figures" / "fig-3.1.png").unlink()                # changed after a passing check
    with pytest.raises(pipeline.ExtractionCheckFailed, match="figure_file_missing"):
        pipeline.next_batch(bd, root)
