"""Fast unit tests for the deterministic parts (no Docling / OCR needed)."""
from pathlib import Path

from nsta import glossary as gl
from nsta import qa
from nsta.docx_build import add_marked_text
from nsta.extract import HY, _compose, _join_lines, resolve_hyphens
from nsta.pipeline import MARK_RE, _marker_counts
from nsta.util import fix_ligatures, fix_ocr_abbreviations


def test_numbers_must_match():
    assert qa.check_numbers("b1", "up to 80% and 30%[[SUP]]9,11[[/SUP]]", "tới 80% và 30%[[SUP]]9,11[[/SUP]]") == []
    bad = qa.check_numbers("b1", "in 1974 up to 80%", "năm 1947 tới 80%")
    assert bad and bad[0]["severity"] == "error"


def test_figure_refs_are_normalised_across_languages():
    assert qa.check_figure_refs("b1", "(Fig. 457.2)", "(Hình 457.2)") == []
    assert qa.check_figure_refs("b1", "(Fig. 457.2)", "(Hình 457.3)")


def test_abbreviation_plural_and_allcaps_headings():
    assert qa.check_abbreviations("b1", "Direct CCFs are rare.", "CCF trực tiếp hiếm gặp.") == []
    assert qa.check_abbreviations("b1", "The ICA and ECA", "ICA") != []


def test_duplicate_sentence_is_source_aware():
    src = "Image is shown in the inset for orientation. X. Image is shown in the inset for orientation."
    tgt = "Hình được trình bày trong khung nhỏ để định hướng. X. Hình được trình bày trong khung nhỏ để định hướng."
    assert not [i for i in qa.check_sentences("b", src, tgt) if i["type"] == "duplicate_sentence"]
    src2 = "One sentence that is fairly long here. Another distinct sentence follows it."
    tgt2 = "Một câu khá dài ở đây nhé bạn. Một câu khá dài ở đây nhé bạn."
    assert [i for i in qa.check_sentences("b", src2, tgt2) if i["type"] == "duplicate_sentence"]


def test_glossary_plural_and_abbreviation_rules():
    terms = [gl.Term("dural arteriovenous fistula", "dò động-tĩnh mạch màng cứng", abbreviation="", status="locked"),
             gl.Term("carotid-cavernous fistula", "dò động mạch cảnh-xoang hang", abbreviation="CCF", status="approved")]
    src = "Dural arteriovenous fistulas are common; CCF is rare."
    issues = gl.check(src, "Các dò khác thường gặp; CCF hiếm.", terms)
    assert [i["en"] for i in issues] == ["dural arteriovenous fistula"]     # plural matched; 'CCF' alone not enforced
    assert not gl.check(src, "Các dò động-tĩnh mạch màng cứng gặp nhiều; CCF hiếm.", terms)


def test_hyphen_resolution_uses_book_vocabulary():
    blocks = [{"text": "a carotid-cavernous fistula and the cavernous sinus"},
              {"text": _join_lines(["includ-", "ing coils and carotid-", "cavernous sinus"])}]
    resolve_hyphens(blocks)
    assert "including" in blocks[1]["text"] and "carotid-cavernous" in blocks[1]["text"]


def test_join_rules():
    assert _join_lines(["and/", "or"]) == "and/or"
    assert _join_lines(["Zerbo S", ", et al."]) == "Zerbo S, et al."


def test_compose_merges_adjacent_superscripts_and_spaces():
    items = [{"x0": 0, "x1": 50, "text": "patients", "ocr": False, "sup": False},
             {"x0": 50, "x1": 53, "text": "9", "ocr": False, "sup": True},
             {"x0": 53, "x1": 54, "text": ",", "ocr": False, "sup": True},
             {"x0": 54, "x1": 60, "text": "11", "ocr": False, "sup": True}]
    assert _compose(items) == "patients[[SUP]]9,11[[/SUP]]"


def test_text_cleanup_helpers():
    assert fix_ligatures("ﬁstula ﬂow") == "fistula flow"
    assert fix_ocr_abbreviations("(ie., the) and (eg., x)") == "(i.e., the) and (e.g., x)"


def test_marker_counts_and_docx_superscript(tmp_path):
    from docx import Document
    assert _marker_counts("a[[SUP]]1[[/SUP]]") != _marker_counts("a1")
    d = Document()
    p = d.add_paragraph()
    add_marked_text(p, "nặng.[[SUP]]12[[/SUP]] Xuất huyết")
    runs = {r.text: r.font.superscript for r in p.runs}
    assert runs["12"] is True and not MARK_RE.search(p.text)   # superscript kept, markers consumed
