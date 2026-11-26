"""Phase 1 correctness tests: commit protocol, stable ids, resume, tables, OCR warnings, coverage.

Fake translations are "VI " + source text, so any translation attached to the wrong block is detectable.
No Docling or OCR models are needed.
"""
import json

import pymupdf
import pytest

from nsta import coverage, pipeline, store, verify
from nsta import extract as E
from nsta.ids import assign_ids
from nsta.migrate import migrate_v1
from nsta.util import read_json, read_jsonl, sha256_text, write_json, write_jsonl


# ───────────────────────────── fixtures ─────────────────────────────

def block(kind, text, page=1, **extra):
    return {"type": kind, "text": text, "page": page, "bbox": [0, 0, 10, 10], "ocr": [], "translate": True, **extra}


def sample_blocks():
    out = [block("heading", "Introduction", level=2)]
    for n in range(1, 7):
        out.append(block("paragraph", f"Paragraph number {n} reports {n}0% of patients. " + "alpha " * 280 + f"end {n}."))
    out += [block("heading", "Treatment", level=3), block("paragraph", "Coils were used in 12 cases."),
            block("heading", "Treatment", level=3), block("paragraph", "Surgery was used in 3 cases.")]
    return out


@pytest.fixture
def env(tmp_path):
    bd = tmp_path / "books" / "t"
    blocks = sample_blocks()
    assign_ids(blocks)
    write_jsonl(bd / "work" / "blocks.jsonl", blocks)
    pipeline.plan(bd)
    return tmp_path, bd


def umap(bd):
    return {u["id"]: u for u in pipeline.units_of(read_jsonl(bd / "work" / "blocks.jsonl"))}


def fake(req):
    return {"translations": {u["id"]: "VI " + u["text"] for u in req["units"]}}


def translate_all(root, bd):
    done = []
    while (req := pipeline.next_batch(bd, root)) is not None:
        res = pipeline.submit(bd, root, req["batch_id"], fake(req))
        assert res["ok"] and res["committed"], res
        done.append(req["batch_id"])
    return done


def assert_no_misattachment(bd):
    _, vi = pipeline.assemble(bd)
    for uid, u in umap(bd).items():
        if uid in vi:
            assert vi[uid] == "VI " + u["text"], f"wrong translation attached to {uid}"
    return vi


def edit_blocks(bd, fn):
    blocks = read_jsonl(bd / "work" / "blocks.jsonl")
    fn(blocks)
    assign_ids(blocks)
    write_jsonl(bd / "work" / "blocks.jsonl", blocks)


def manifest(bd):
    return read_json(store.manifest_path(bd))


# ───────────────────────────── stable ids ─────────────────────────────

def test_ids_do_not_depend_on_position_or_order():
    a = sample_blocks()
    assign_ids(a)
    b = [block("heading", "Brand new heading", level=2)] + list(reversed(sample_blocks()[1:7])) + sample_blocks()[:1]
    for x in b:
        x.update(page=9, bbox=[5, 5, 50, 50])
    assign_ids(b)
    ids_a = {x["text"]: x["id"] for x in a if x["type"] == "paragraph"}
    for x in b:
        if x["type"] == "paragraph" and x["text"] in ids_a:
            assert x["id"] == ids_a[x["text"]]


def test_ids_change_with_text_and_separate_identical_blocks():
    blocks = sample_blocks()
    assign_ids(blocks)
    before = blocks[1]["id"]
    blocks[1]["text"] += " changed"
    assign_ids(blocks)
    assert blocks[1]["id"] != before
    twins = [b["id"] for b in blocks if b["text"] == "Treatment"]
    assert len(set(twins)) == 2 and twins[1] == twins[0] + "-2"


# ───────────────────────────── commit protocol ─────────────────────────────

def test_commit_records_hashes_and_resume_only_serves_uncommitted(env):
    root, bd = env
    total = len(manifest(bd)["batches"])
    assert total >= 3
    req = pipeline.next_batch(bd, root)
    assert pipeline.submit(bd, root, req["batch_id"], fake(req))["committed"]
    entry = manifest(bd)["batches"][0]
    assert entry["status"] == "completed" and entry["commit"]["src_hash"] == entry["src_hash"] == req["src_hash"]
    assert (bd / entry["commit"]["file"]).is_file()
    assert pipeline.next_batch(bd, root)["batch_id"] != req["batch_id"]
    assert len(translate_all(root, bd)) == total - 1
    assert pipeline.next_batch(bd, root) is None


@pytest.mark.parametrize("mutate", [lambda t: t.popitem(), lambda t: t.update({next(iter(t)): "  "})])
def test_incomplete_submission_is_not_committed(env, mutate):
    root, bd = env
    req = pipeline.next_batch(bd, root)
    payload = fake(req)
    mutate(payload["translations"])
    res = pipeline.submit(bd, root, req["batch_id"], payload)
    assert not res["ok"] and manifest(bd)["batches"][0]["status"] == "pending"
    assert pipeline.assemble(bd)[1].keys().isdisjoint(umap(bd))


@pytest.mark.parametrize("target", ["result", "manifest"])
def test_failed_write_leaves_batch_uncommitted(env, monkeypatch, target):
    root, bd = env
    req = pipeline.next_batch(bd, root)

    def boom(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(store, "write_atomic" if target == "result" else "save_manifest", boom)
    res = pipeline.submit(bd, root, req["batch_id"], fake(req))
    monkeypatch.undo()
    assert not res["ok"] and res["errors"][0]["type"] == "commit_failed"
    assert manifest(bd)["batches"][0]["status"] == "pending"
    assert pipeline.assemble(bd)[1].keys().isdisjoint(umap(bd))        # an orphan result file is ignored
    assert pipeline.next_batch(bd, root)["batch_id"] == req["batch_id"]  # resume redoes exactly this batch


def test_submit_requires_request_for_current_source(env):
    root, bd = env
    first = manifest(bd)["batches"][0]
    payload = {"translations": {i: "VI " + umap(bd)[i]["text"] for i in first["unit_ids"]}}
    res = pipeline.submit(bd, root, first["id"], payload)          # `nsta batch` never ran
    assert res["errors"][0]["type"] == "stale_request"
    req = pipeline.next_batch(bd, root)
    res = pipeline.submit(bd, root, req["batch_id"], {**fake(req), "src_hash": "0" * 64})
    assert res["errors"][0]["type"] == "source_hash_mismatch"


def test_edited_or_deleted_result_file_is_not_used(env):
    root, bd = env
    translate_all(root, bd)
    entry = manifest(bd)["batches"][0]
    path = bd / entry["commit"]["file"]
    path.write_text(path.read_text(encoding="utf-8").replace("VI ", "XX ", 1), encoding="utf-8")
    assert not set(entry["unit_ids"]) & set(pipeline.assemble(bd)[1])
    assert pipeline.status(bd)["next"] == entry["id"]                # automatically back to pending
    (bd / manifest(bd)["batches"][1]["commit"]["file"]).unlink()
    assert len(pipeline.status(bd)["pending"]) == 2


def test_resubmission_never_overwrites_an_earlier_result(env):
    root, bd = env
    req = pipeline.next_batch(bd, root)
    pipeline.submit(bd, root, req["batch_id"], fake(req))
    old = bd / manifest(bd)["batches"][0]["commit"]["file"]
    pipeline.submit(bd, root, req["batch_id"], {**fake(req), "new_terms": [{"en": "a", "vi": "b"}]})
    assert old.is_file() and bd / manifest(bd)["batches"][0]["commit"]["file"] != old


def test_stray_files_in_translated_folder_are_ignored(env):
    root, bd = env
    uid = next(iter(umap(bd)))
    write_json(bd / "work" / "translated" / "ch01-b01.json", {"translations": {uid: "OLD TRANSLATION"}})
    assert uid not in pipeline.assemble(bd)[1]


# ───────────────────────────── required scenarios A and B ─────────────────────────────

def test_A_all_pending_never_builds_old_translations(env):
    root, bd = env
    translate_all(root, bd)
    assert pipeline.build(bd, root)["built"]
    docx = bd / "out" / "t_ch01_vi.docx"
    stamp = docx.stat().st_mtime_ns
    m = manifest(bd)
    for b in m["batches"]:
        b["status"] = "pending"
    store.save_manifest(bd, m)
    assert not set(pipeline.assemble(bd)[1]) & set(umap(bd))
    res = pipeline.build(bd, root)
    assert res["built"] is False and res["outdated_docx"] and docx.stat().st_mtime_ns == stamp
    assert not pipeline.validate_docx(bd, docx)["ok"]               # the old DOCX no longer validates
    draft = pipeline.build(bd, root, force=True)
    assert draft["draft"] and draft["docx"].endswith("_DRAFT.docx")
    from docx import Document
    text = "\n".join(p.text for p in Document(bd / "out" / "t_ch01_vi_DRAFT.docx").paragraphs)
    assert "CHƯA DỊCH" in text and "VI " not in text
    assert all(b["status"] == "pending" for b in manifest(bd)["batches"])   # nothing was auto-promoted


@pytest.mark.parametrize("extra", [("heading", "Inserted Heading"), ("paragraph", "Treatment"), ("heading", "Treatment")])
def test_B_insert_at_chapter_start_never_misattaches(env, extra):
    root, bd = env
    translate_all(root, bd)
    old_ids = [b["id"] for b in manifest(bd)["batches"]]
    edit_blocks(bd, lambda bl: bl.insert(0, block(extra[0], extra[1], level=3)))
    st = pipeline.status(bd)
    assert st["batches_completed"] == len(old_ids) and st["retired_batches"] == 0
    assert len(st["pending"]) == 1 and st["next"] not in old_ids
    assert len(set(umap(bd)) - set(assert_no_misattachment(bd))) == 1
    assert pipeline.build(bd, root)["built"] is False               # blocked until the new unit is translated
    assert translate_all(root, bd) == [st["next"]]                  # only the new work is redone
    assert_no_misattachment(bd)
    assert pipeline.build(bd, root)["built"]


def test_changed_source_is_retired_automatically(env):
    root, bd = env
    translate_all(root, bd)
    victim = manifest(bd)["batches"][1]
    changed = umap(bd)[victim["unit_ids"][0]]["text"]
    edit_blocks(bd, lambda bl: [b.update(text=b["text"] + " revised") for b in bl if b["text"] == changed])
    res = pipeline.build(bd, root)                                  # no explicit `plan` call
    assert res["built"] is False
    m = manifest(bd)
    assert [r["id"] for r in m["retired"]] == [victim["id"]]
    assert victim["id"] not in [b["id"] for b in m["batches"]]
    assert (bd / victim["commit"]["file"]).is_file()                # old work is kept on disk
    assert_no_misattachment(bd)
    stale = pipeline.submit(bd, root, victim["id"], {"translations": {}})
    assert stale["errors"][0]["type"] == "source_changed"
    redone = translate_all(root, bd)
    assert redone and victim["id"] not in redone
    assert pipeline.build(bd, root)["built"]


# ───────────────────────────── migration ─────────────────────────────

def legacy_book(tmp_path):
    bd = tmp_path / "books" / "old"
    blocks = [block("heading", "Intro", level=2), block("paragraph", "First 1 paragraph."), block("paragraph", "Second 2 paragraph.")]
    for n, b in enumerate(blocks, 1):
        b["id"] = f"b{n:04d}"
    write_jsonl(bd / "work" / "blocks.jsonl", blocks)
    batches = []
    for no, group in enumerate([blocks[:2], blocks[2:]], 1):
        bid = f"ch01-b{no:02d}"
        batches.append({"id": bid, "unit_ids": [b["id"] for b in group], "words": 3, "status": "translated", "warnings": [],
                        "src_hash": sha256_text("\n".join(f"{b['id']}\t{b['text']}" for b in group))})
        write_json(bd / "work" / "translated" / f"{bid}.json", {"translations": {b["id"]: "VI " + b["text"] for b in group}})
        write_json(bd / "work" / "batches" / f"{bid}.request.json", {"units": [{"id": b["id"], "text": b["text"]} for b in group]})
    write_json(store.manifest_path(bd), {"book": "old", "chapter": "ch01", "batches": batches})
    return bd


def test_migration_carries_proven_translations_and_keeps_old_files(tmp_path):
    bd = legacy_book(tmp_path)
    with pytest.raises(store.NeedsMigration):
        pipeline.plan(bd)
    with pytest.raises(store.NeedsMigration):
        E.run_extract(bd)                       # must refuse before touching blocks.jsonl
    res = migrate_v1(bd)
    assert res["carried_over"] == 2
    assert_no_misattachment(bd)
    assert (bd / "state" / "legacy_v1" / "manifest.json").is_file()
    assert (bd / "work" / "translated" / "ch01-b01.json").is_file()
    assert pipeline.status(bd)["batches_completed"] == 2
    assert migrate_v1(bd)["migrated"] is False


def test_migration_refuses_translation_of_changed_source(tmp_path):
    bd = legacy_book(tmp_path)
    blocks = read_jsonl(bd / "work" / "blocks.jsonl")
    blocks[2]["text"] = "Second 2 paragraph, edited afterwards."
    write_jsonl(bd / "work" / "blocks.jsonl", blocks)
    res = migrate_v1(bd)
    assert res["carried_over"] == 1 and res["pending"][0]["batch"] == "ch01-b02"
    assert_no_misattachment(bd)


def test_interrupted_migration_can_be_rerun(tmp_path, monkeypatch):
    bd = legacy_book(tmp_path)
    real, calls = store.commit_batch, []

    def die_on_second(*a, **k):
        calls.append(1)
        if len(calls) == 2:
            raise KeyboardInterrupt
        return real(*a, **k)
    monkeypatch.setattr(store, "commit_batch", die_on_second)
    with pytest.raises(KeyboardInterrupt):
        migrate_v1(bd)
    monkeypatch.undo()
    with pytest.raises(store.NeedsMigration):
        pipeline.status(bd)                      # a half-migrated book is not usable
    assert migrate_v1(bd)["carried_over"] == 2
    assert pipeline.status(bd)["batches_completed"] == 2
    assert_no_misattachment(bd)


# ───────────────────────────── tables ─────────────────────────────

ROWS = [["Technique", "Patients", "Obliteration"], ["Detachable coils", "48", "91%"],
        ["Liquid embolic", "27", "85%"], ["Covered stent", "13", "77%"]]


def table_pdf(path):
    doc = pymupdf.open()
    pg = doc.new_page(width=612, height=792)
    pg.insert_text((72, 140), "Table 1 summarizes outcomes of treatment in the series.", fontsize=11)
    xs, ys = [72, 252, 372, 492], [170 + 24 * i for i in range(5)]
    for y in ys:
        pg.draw_line((xs[0], y), (xs[-1], y))
    for x in xs:
        pg.draw_line((x, ys[0]), (x, ys[-1]))
    for i, r in enumerate(ROWS):
        for j, cell in enumerate(r):
            pg.insert_text((xs[j] + 6, ys[i] + 16), cell, fontsize=10)
    pg.insert_text((72, 300), "These values are synthetic and exist only for testing.", fontsize=11)
    doc.save(path)


LAYOUT = [{"label": "text", "page": 1, "bbox": (70, 128, 520, 145), "level": 1},
          {"label": "table", "page": 1, "bbox": (72, 170, 492, 266), "level": 1, "rows": ROWS},
          {"label": "text", "page": 1, "bbox": (70, 288, 520, 305), "level": 1}]


def extract_table(tmp_path, monkeypatch):
    pdf = tmp_path / "table.pdf"
    table_pdf(pdf)
    monkeypatch.setattr(E, "_layout_items", lambda doc: [dict(x) for x in LAYOUT])
    raw, stats = E.extract_blocks(pdf, None, tmp_path)
    return pdf, E.structure_blocks(raw, "t"), stats


def test_table_text_is_not_duplicated_and_order_is_kept(tmp_path, monkeypatch):
    pdf, blocks, stats = extract_table(tmp_path, monkeypatch)
    assert [b["type"] for b in blocks] == ["paragraph", "table", "paragraph"]
    assert stats["table_lines"] >= 12 and not stats["orphan_lines_recovered"]
    assert not any("Detachable coils" in b["text"] for b in blocks if b["type"] != "table")
    assert coverage.check_coverage(pdf, blocks)["issues"] == []


def test_table_goes_through_qa_and_docx_in_order(tmp_path, monkeypatch):
    pdf, blocks, _ = extract_table(tmp_path, monkeypatch)
    bd = tmp_path / "books" / "tb"
    write_jsonl(bd / "work" / "blocks.jsonl", blocks)
    (bd / "source").mkdir(parents=True)
    (bd / "source" / "book.pdf").write_bytes(pdf.read_bytes())
    pipeline.plan(bd)
    translate_all(tmp_path, bd)
    rep = pipeline.run_qa(bd, tmp_path)
    assert rep["errors"] == 0, rep["issues"]
    assert pipeline.build(bd, tmp_path)["built"]
    path = bd / "out" / "tb_ch01_vi.docx"
    assert pipeline.validate_docx(bd, path)["ok"]
    from docx import Document
    d = Document(path)
    body = [el.tag.split("}")[1] for el in d.element.body if el.tag.split("}")[1] in {"p", "tbl"}]
    assert body == ["p", "tbl", "p"]
    assert d.tables[0].cell(1, 0).text == "VI Detachable coils"
    assert "| VI Detachable coils |" in path.with_suffix(".md").read_text(encoding="utf-8")


def test_spanning_cells_are_not_repeated():
    class Cell:
        def __init__(self, text, r, c):
            self.text, self.start_row_offset_idx, self.start_col_offset_idx = text, r, c
    wide = Cell("Outcomes", 0, 0)
    assert E._table_rows([[wide, wide], [Cell("a", 1, 0), Cell("b", 1, 1)]]) == [["Outcomes", ""], ["a", "b"]]


# ───────────────────────────── OCR omission warnings ─────────────────────────────

def outline_pdf(path, glyphs=20):
    """One text line plus a row of small filled shapes, i.e. text drawn as vector outlines."""
    doc = pymupdf.open()
    pg = doc.new_page(width=612, height=792)
    pg.insert_text((72, 200), "A normal text layer line above.", fontsize=10)
    for k in range(glyphs):
        pg.draw_rect(pymupdf.Rect(72 + k * 6, 220, 76 + k * 6, 227), color=None, fill=(0, 0, 0))
    doc.save(path)


def run_lines(tmp_path, monkeypatch, result):
    pdf = tmp_path / "o.pdf"
    outline_pdf(pdf)
    monkeypatch.setattr(E, "_ocr", lambda page, rect, det=False: result)
    stats = {"ocr_lines": 0, "ocr_low_conf": 0, "ignored_specks": 0, "ocr_line_log": [], "warnings": []}
    doc = pymupdf.open(pdf)
    return E._page_lines(pdf, doc[0], 1, [], stats), stats


def test_empty_ocr_is_reported_and_stays_reviewable(tmp_path, monkeypatch):
    _, stats = run_lines(tmp_path, monkeypatch, ("", 0.0))
    assert [w["type"] for w in stats["warnings"]] == ["ocr_empty"]
    assert stats["ocr_line_log"][0]["empty"] is True and stats["ocr_line_log"][0]["ocr_text"] == ""


def test_correction_can_supply_text_for_an_empty_line(tmp_path, monkeypatch):
    _, stats = run_lines(tmp_path, monkeypatch, ("", 0.0))
    monkeypatch.setitem(E._CORRECTIONS, stats["ocr_line_log"][0]["id"], "recovered by a human")
    lines, _ = run_lines(tmp_path, monkeypatch, ("", 0.0))
    assert any(l["text"] == "recovered by a human" for l in lines)


def test_short_and_low_confidence_ocr_are_flagged(tmp_path, monkeypatch):
    _, stats = run_lines(tmp_path, monkeypatch, ("ab", 0.99))
    assert [w["type"] for w in stats["warnings"]] == ["ocr_suspect_short"]
    _, stats = run_lines(tmp_path, monkeypatch, ("abcdefghijklmnopqrst", 0.5))
    assert [w["type"] for w in stats["warnings"]] == ["ocr_low_confidence"]


def test_ocr_text_excluded_from_blocks_is_reported(tmp_path, monkeypatch):
    pdf = tmp_path / "o.pdf"
    outline_pdf(pdf)
    monkeypatch.setattr(E, "_ocr", lambda page, rect, det=False: ("abcdefghijklmnopqrst", 0.99))
    monkeypatch.setattr(E, "_layout_items",
                        lambda doc: [{"label": "picture", "page": 1, "bbox": (500, 600, 560, 660), "level": 1},
                                     {"label": "text", "page": 1, "bbox": (70, 188, 400, 204), "level": 1}])
    monkeypatch.setattr(E, "_is_furniture", lambda bb, page, pno: bb[1] > 210)
    _, stats = E.extract_blocks(pdf, None, tmp_path)
    assert "ocr_line_excluded" in [w["type"] for w in stats["warnings"]]


def test_extraction_warnings_reach_the_qa_report(env):
    root, bd = env
    write_json(bd / "work" / "extract_stats.json",
               {"warnings": [{"type": "ocr_empty", "page": 2, "bbox": [1, 2, 3, 4], "detail": "OCR returned nothing"}]})
    assert any(i["type"] == "ocr_empty" for i in pipeline.run_qa(bd, root)["issues"])


# ───────────────────────────── PDF coverage ─────────────────────────────

def test_coverage_detects_lost_text_numbers_and_table_duplicates(tmp_path, monkeypatch):
    pdf, blocks, _ = extract_table(tmp_path, monkeypatch)
    lost = coverage.check_coverage(pdf, [blocks[0], blocks[1]])
    assert any(i["type"] == "missing_text" and "synthetic" in i["text"] for i in lost["issues"])
    no_number = json.loads(json.dumps(blocks))
    no_number[1]["rows"][1][1] = ""
    assert any(i["type"] == "missing_numbers" and "48" in i["text"] for i in coverage.check_coverage(pdf, no_number)["issues"])
    dup = blocks + [block("paragraph", "Detachable coils 48", bbox=[78, 196, 300, 208])]
    dup[-1]["bbox"] = [78, 196, 300, 208]
    assert any(i["type"] == "table_duplicate" for i in coverage.check_coverage(pdf, dup)["issues"])


def test_missing_pdf_text_blocks_the_build(env, tmp_path, monkeypatch):
    root, bd = env
    translate_all(root, bd)
    (bd / "source").mkdir()
    outline_pdf(bd / "source" / "book.pdf", glyphs=0)     # its sentence is in no block
    res = pipeline.build(bd, root)
    assert res["built"] is False and any(e["type"] == "missing_text" for e in res["first_errors"])


# ───────────────────────────── ocr-sheets ─────────────────────────────

def test_ocr_sheets_show_every_line_by_default(tmp_path):
    bd = tmp_path / "books" / "s"
    (bd / "source").mkdir(parents=True)
    outline_pdf(bd / "source" / "book.pdf")
    line = {"page": 1, "bbox": [72, 220, 200, 228], "text": "x", "ocr_text": "x", "score": 1.0}
    write_json(bd / "work" / "ocr_lines.json", [
        {**line, "id": "a", "verified": True, "cross_ok": True}, {**line, "id": "b", "cross_ok": False},
        {**line, "id": "c", "corrected": True, "cross_ok": True}, {**line, "id": "d", "text": "", "empty": True, "cross_ok": True}])
    assert verify.make_sheets(bd)["lines_shown"] == 4
    assert verify.make_sheets(bd, only_flagged=True)["lines_shown"] == 2
    assert verify.make_sheets(bd, only_unverified=True)["lines_shown"] == 2
