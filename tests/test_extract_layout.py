"""Layout cases found on a real-text book: folios, two-column captions, stacked and multi-part figures."""
import pymupdf

from nsta import extract as E
from nsta.extract import _compose, _is_folio, _link_figures, _merge_split_captions


def _page():
    return pymupdf.open().new_page(width=612, height=792)


def test_folios_and_running_heads_are_furniture_but_body_numbers_are_not():
    page = _page()
    assert _is_folio({"bbox": [32, 46, 40, 60], "text": "4", "size": 12.0}, page)
    assert _is_folio({"bbox": [551, 742, 560, 756], "text": "21", "size": 12.0}, page)
    assert _is_folio({"bbox": [54, 49, 107, 59], "text": "I The Tenets", "size": 9.0}, page)
    assert not _is_folio({"bbox": [54, 74, 80, 86], "text": "12", "size": 9.0}, page)
    assert not _is_folio({"bbox": [54, 61, 80, 116], "text": "1", "size": 46.0}, page)


def test_subscript_is_marked_as_subscript():
    items = [{"x0": 0, "x1": 10, "text": "W", "sup": False}, {"x0": 10, "x1": 13, "text": "c", "sup": False, "sub": True}]
    assert _compose(items) == "W[[SUB]]c[[/SUB]]"


def _box(label, bbox, text):
    return {"label": label, "page": 1, "bbox": bbox, "text": text, "ocr": []}


def test_two_column_caption_is_joined_and_body_text_is_left_alone():
    boxes = [_box("caption", [54, 216, 300, 256], "Fig. 6.5 Tubes with clips trans-"),
             _box("text", [312, 216, 558, 256], "mitting an artery."),
             _box("text", [312, 400, 558, 500], "Unrelated body text.")]
    out = _merge_split_captions(boxes)
    assert [b["label"] for b in out] == ["caption", "text"]
    assert out[0]["text"].endswith("mitting an artery.")


def _fig(page, bbox):
    return {"type": "figure", "page": page, "bbox": bbox, "text": ""}


def _cap(page, label):
    return {"type": "caption", "page": page, "bbox": [0, 0, 1, 1], "text": f"Fig. {label} Something."}


def _para(page):
    return {"type": "paragraph", "page": page, "bbox": [0, 0, 1, 1], "text": "Body."}


def test_distant_caption_and_second_picture_of_one_figure():
    far, ornament = _fig(1, [54, 72, 343, 447]), _fig(1, [54, 72, 79, 106])
    a, b, c = _fig(2, [93, 550, 261, 649]), _fig(2, [349, 462, 520, 660]), _fig(3, [54, 70, 560, 366])
    c1, c2, c3 = _cap(1, "2.5"), _cap(2, "6.1"), _cap(3, "6.2")
    blocks = [far, ornament, _para(1), _para(1), c1, a, c2, _para(2), b, c, c3]
    links, parts = _link_figures(blocks)
    assert {(id(f), cap["text"][:8]) for f, cap in links} == {(id(far), "Fig. 2.5"), (id(a), "Fig. 6.1"), (id(c), "Fig. 6.2")}
    assert [(f is b, cap is c2) for f, cap in parts] == [(True, True)]       # not linked across pages to 6.2
    assert ornament["decorative"] and not b.get("decorative")
    pos = lambda x: next(i for i, y in enumerate(blocks) if y is x)
    assert pos(far) == pos(c1) - 1 and sorted([pos(a), pos(b)]) == [pos(c2) - 2, pos(c2) - 1]


# ───── rules added for the chapters of section II ─────

def _page_with(tmp_path, images, lettering=()):
    import io
    from PIL import Image
    doc = pymupdf.open()
    page = doc.new_page(width=612, height=792)
    for n, box in enumerate(images):
        buf = io.BytesIO()
        Image.new("RGB", (60, 60), (n * 50, 10, 10)).save(buf, "PNG")
        page.insert_image(pymupdf.Rect(*box), stream=buf.getvalue(), keep_proportion=False)
    for x, y, text, size in lettering:
        page.insert_text((x, y), text, fontsize=size)
    return doc, page


def _pic(box):
    return {"label": "picture", "page": 1, "bbox": box, "level": 1}


def test_picture_missed_by_the_layout_model_is_recovered(tmp_path):
    doc, page = _page_with(tmp_path, [(57, 75, 297, 495), (315, 225, 555, 515)])
    layout, stats = [], {"pictures_recovered": []}
    idxs = E._repair_pictures(page, 1, layout, [], 9.0, stats)
    assert sorted(round(layout[i]["bbox"][0]) for i in idxs) == [57, 315] and len(stats["pictures_recovered"]) == 2


def test_two_boxes_on_one_image_become_one_picture(tmp_path):
    doc, page = _page_with(tmp_path, [(54, 115, 558, 677)])
    layout = [_pic((55, 116, 281, 676)), _pic((300, 114, 555, 677))]
    idxs = E._repair_pictures(page, 1, layout, [0, 1], 9.0, {"pictures_recovered": []})
    assert len(idxs) == 1 and layout[idxs[0]]["bbox"][0] < 56 and layout[idxs[0]]["bbox"][2] > 555


def test_stacked_boxes_join_only_when_lettering_connects_them(tmp_path):
    for lettering, expected in (([(60, 296, "A. Positioning", 6)], 1), ([], 2)):
        doc, page = _page_with(tmp_path, [(55, 100, 300, 283), (55, 301, 297, 458)], lettering)
        layout = [_pic((55, 100, 300, 283)), _pic((55, 301, 297, 458))]
        assert len(E._repair_pictures(page, 1, layout, [0, 1], 9.0, {"pictures_recovered": []})) == expected


def test_panel_letter_beside_a_picture_stays_in_the_picture(tmp_path):
    doc, page = _page_with(tmp_path, [(64, 100, 548, 400)], [(54, 336, "A", 8)])
    layout = [_pic((64, 100, 548, 400))]
    idxs = E._repair_pictures(page, 1, layout, [0], 9.0, {"pictures_recovered": []})
    assert layout[idxs[0]]["bbox"][0] <= 54.5


def test_opposite_caption_links_to_the_picture_on_the_next_page():
    pic = {"type": "figure", "page": 2, "bbox": [60, 70, 550, 710], "text": ""}
    cap = {"type": "caption", "page": 1, "bbox": [54, 600, 300, 719], "text": "Fig. 11.1 (opposite) (A) Text."}
    links, _ = E._link_figures([cap, pic])
    assert [(f["fig_label"], f.get("decorative")) for f, _ in links] == [("11.1", None)]


def test_two_column_caption_whose_left_half_ends_a_sentence_is_joined():
    left = {"label": "caption", "bbox": [54, 607, 300, 719], "text": "Fig. 11.2 First half (osteotomy 4).",
            "size": 8.2, "ocr": []}
    right = {"label": "text", "bbox": [312, 607, 560, 719], "text": "The fifth cut continues.", "size": 8.2, "ocr": []}
    assert len(E._merge_split_captions([dict(left), dict(right)], 9.0)) == 1
    assert len(E._merge_split_captions([dict(left), dict(right, size=9.0)], 9.0)) == 2


def test_small_fig_paragraph_is_typed_as_caption_but_body_text_is_not():
    raw = [{"label": "text", "page": 1, "bbox": [0, 0, 1, 1], "ocr": [], "size": s, "text": t} for t, s in
           (("Ordinary body text. " * 30, 9.0), ("Fig. 10.1 (A) Head position.", 8.2),
            ("Fig. 10.1 shows the head position in this body sentence.", 9.0))]
    assert [b["type"] for b in E.structure_blocks(raw, "b")] == ["paragraph", "caption", "paragraph"]
