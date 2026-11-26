"""Chapter planning, batch protocol (batch -> submit), resume state, QA report, DOCX build."""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

from . import coverage, docx_build, qa, store
from . import glossary as gl
from .extract_check import check_extraction
from .tm import TM
from .util import log_progress, read_json, read_jsonl, write_atomic, write_json

BATCH_WORDS = 650           # target source words per batch (never splits a block)
CONTEXT_UNITS = 4           # previous translated units shown to the translator for continuity
GLOSSARY_FILE = "glossary/neurosurgery_en_vi.csv"
MARK_RE = re.compile(r"\[\[/?(?:SUP|SUB|B|I)\]\]")


# ───────────────────────────── helpers ─────────────────────────────

def _paths(book_dir: Path) -> dict[str, Path]:
    w = book_dir / "work"
    return {"blocks": w / "blocks.jsonl", "manifest": book_dir / "state" / "manifest.json",
            "batches": w / "batches", "translated": w / "translated", "figmap": w / "figure_map.json"}


def units_of(blocks: list[dict]) -> list[dict]:
    """Flatten translatable blocks into translation units (tables contribute one unit per cell)."""
    units = []
    for b in blocks:
        if not b.get("translate"):
            continue
        if b["type"] == "table":
            for i, row in enumerate(b["rows"]):
                for j, cell in enumerate(row):
                    if cell.strip():
                        units.append({"id": f"{b['id']}#r{i}c{j}", "type": "table_cell", "text": cell, "page": b["page"]})
        else:
            units.append({"id": b["id"], "type": b["type"], "text": b["text"], "page": b["page"],
                          **({"level": b["level"]} if b["type"] == "heading" else {})})
    return units


def chapter_id(blocks: list[dict]) -> str:
    for b in blocks:
        if b["type"] == "figure" and b.get("fig_label"):
            return "ch" + b["fig_label"].split(".")[0]
    return "ch01"


def book_chapter(book_dir: Path, blocks: list[dict]) -> str:
    """The book's chapter name, used in batch ids and the DOCX file name. An already planned book keeps its
    name. A new book made by `nsta split` takes the declared chapter number; otherwise the first figure label
    is the only hint (it is wrong for a chapter whose first figure belongs to another chapter)."""
    planned = (read_json(store.manifest_path(book_dir), None) or {}).get("chapter")
    if planned:
        return planned
    split_meta = (read_json(book_dir / "state" / "import.json", None) or {}).get("split")
    if split_meta:
        return f"ch{int(split_meta['chapter'])}"
    return chapter_id(blocks)


# ───────────────────────────── plan ─────────────────────────────

def _greedy(units: list[dict]) -> list[list[dict]]:
    batches, cur, words = [], [], 0
    for u in units:
        w = len(u["text"].split())
        major = u["type"] == "heading" and u.get("level", 9) <= 2
        if cur and (words + w > BATCH_WORDS or (major and words >= BATCH_WORDS * 0.45)):
            batches.append(cur)
            cur, words = [], 0
        cur.append(u)
        words += w
    if cur:
        batches.append(cur)
    return batches


def plan(book_dir: Path) -> dict:
    """(Re)plan batches. Idempotent, and the single place where stale work is detected.

    A batch whose units all still exist with the same source hash is kept as it is (completed stays
    completed). A batch with any changed or vanished unit is retired, so its units must be translated
    again. Only units not covered by a kept batch are put into new batches. Nothing is ever promoted
    to completed here.
    """
    P = _paths(book_dir)
    blocks = read_jsonl(P["blocks"])
    units = units_of(blocks)
    umap = {u["id"]: u for u in units}
    pos = {u["id"]: n for n, u in enumerate(units)}
    ch = book_chapter(book_dir, blocks)
    now = datetime.now().isoformat(timespec="seconds")
    old = store.load_manifest(book_dir)
    if old and old.get("migrating"):
        raise store.NeedsMigration(book_dir)          # half-migrated: finish `nsta migrate` first
    m = old or {"version": store.MANIFEST_VERSION, "book": book_dir.name, "chapter": ch, "planned": now,
                "batches": [], "retired": [], "next_batch_no": 1}
    before = json.dumps([m["batches"], m["retired"]], sort_keys=True) if old else None

    kept, retired_now = [], []
    for b in m["batches"]:
        reason = store.sources_match(b, umap)
        if reason:
            m["retired"].append({**b, "retired_at": now, "retired_reason": reason})
            retired_now.append(b["id"])
            continue
        if b["status"] == store.COMPLETED:
            _, why = store.read_commit(book_dir, b)
            if why:                                   # result lost or edited after commit
                b.update(status=store.PENDING, reason=why, invalid_commit=b.get("commit"), commit=None)
        else:
            b["status"] = store.PENDING
        kept.append(b)

    covered = {i for b in kept for i in b["unit_ids"]}
    runs: list[list[dict]] = []
    prev = None
    for n, u in enumerate(units):
        if u["id"] in covered:
            continue
        if prev is None or n != prev + 1:             # only neighbouring units share a batch
            runs.append([])
        runs[-1].append(u)
        prev = n
    new = []
    for run in runs:
        for group in _greedy(run):
            bid = f"{ch}-b{m['next_batch_no']:02d}"    # numbers are never reused
            m["next_batch_no"] += 1
            ids = [u["id"] for u in group]
            hashes = {u["id"]: store.unit_hash(u) for u in group}
            entry = {"id": bid, "unit_ids": ids, "unit_hashes": hashes,
                     "words": sum(len(u["text"].split()) for u in group),
                     "src_hash": store.batch_hash(ids, hashes), "status": store.PENDING, "commit": None, "warnings": []}
            if old:
                entry["reason"] = "new or changed source" + (f" (replaces {', '.join(retired_now)})" if retired_now else "")
            new.append(entry)

    m["batches"] = sorted(kept + new, key=lambda b: min(pos[i] for i in b["unit_ids"]))
    m["chapter"] = ch
    if before != json.dumps([m["batches"], m["retired"]], sort_keys=True):
        m["planned"] = now
        store.save_manifest(book_dir, m)
        log_progress(book_dir, f"PLAN chapter={ch} batches={len(m['batches'])} units={len(units)} "
                               f"new={[b['id'] for b in new] if old else len(new)} retired={retired_now}")
    return {"chapter": ch, "batches": len(m["batches"]), "units": len(units),
            "words": sum(b["words"] for b in m["batches"]),
            "completed": sum(b["status"] == store.COMPLETED for b in m["batches"]),
            "new": [b["id"] for b in new], "retired": retired_now}


def sync(book_dir: Path) -> dict | None:
    """Bring the manifest in line with the current source before anything reads it."""
    if store.load_manifest(book_dir) is None:
        return None
    plan(book_dir)
    return store.load_manifest(book_dir)


def status(book_dir: Path) -> dict:
    m = sync(book_dir)
    if not m:
        return {"error": "not planned yet: run `nsta plan`"}
    return {"chapter": m["chapter"], "batches_total": len(m["batches"]),
            "batches_completed": sum(b["status"] == store.COMPLETED for b in m["batches"]),
            "next": next((b["id"] for b in m["batches"] if b["status"] == store.PENDING), None),
            "pending": [{"id": b["id"], "reason": b.get("reason", "not translated yet")}
                        for b in m["batches"] if b["status"] == store.PENDING],
            "retired_batches": len(m["retired"])}


# ───────────────────────────── batch protocol ─────────────────────────────

RULES = [
    "Translate English -> Vietnamese, formal medical register. Do not summarize, simplify, omit or add anything.",
    "Keep every [[SUP]]..[[/SUP]] / [[SUB]] / [[B]] / [[I]] marker pair around the same content, in the same count.",
    "Copy all numbers, units, percentages, dosages, years and reference numbers EXACTLY (keep '.' decimals).",
    "Figure references 'Fig. 457.2' become 'Hình 457.2'; keep the figure number untouched.",
    "Keep abbreviations (ICA, ECA, CCF, MRI, ...). At first mention write the Vietnamese term followed by the English "
    "abbreviation in parentheses if the source defines it, e.g. 'dò động mạch cảnh-xoang hang (CCF)'.",
    "Use glossary targets exactly. If a medical term is missing from the glossary and you are unsure, list it in "
    "'new_terms' instead of guessing silently.",
    "Never invent references, data or clinical statements. Output only JSON: {\"translations\": {id: text}, "
    "\"new_terms\": [{en, vi, note}]}.",
]


class ExtractionCheckFailed(RuntimeError):
    pass


def require_extraction_check(book_dir: Path) -> None:
    """No text is handed out for translation while the extraction check reports errors. The check is run
    again every time, so a result from before a change of blocks or figures is never reused."""
    if not (book_dir / "source" / "book.pdf").is_file():
        if (book_dir / "state" / "import.json").is_file():
            raise ExtractionCheckFailed("source/book.pdf of this imported book is missing: it cannot be checked")
        return                      # not an imported PDF book (hand-built blocks)
    res = check_extraction(book_dir)
    if not res["ok"]:
        shown = "\n".join(f"  {e['code']} (page {e['page']}): {e['detail']}" for e in res["errors"][:8])
        raise ExtractionCheckFailed(
            f"extraction check failed with {len(res['errors'])} error(s); nothing was handed out for translation. "
            f"Fix the extraction, then run `nsta check {book_dir.name}` (full list: work/extract_check.json).\n{shown}")


def next_batch(book_dir: Path, root: Path, batch_id: str | None = None) -> dict | None:
    P = _paths(book_dir)
    require_extraction_check(book_dir)
    m = sync(book_dir)
    if m is None:
        raise RuntimeError("not planned yet: run `nsta plan`")
    blocks = read_jsonl(P["blocks"])
    all_units = units_of(blocks)
    umap = {u["id"]: u for u in all_units}
    bm = next((b for b in m["batches"] if (b["id"] == batch_id if batch_id else b["status"] == store.PENDING)), None)
    if bm is None:
        return None
    units = [umap[i] for i in bm["unit_ids"]]
    src = "\n".join(u["text"] for u in units)
    terms = gl.load(root / GLOSSARY_FILE)
    sub = gl.subset_for(src, terms)
    tm = TM(root / "memory" / "translation_memory.sqlite")
    tm_hits = []
    for u in units:
        if len(u["text"]) > 40:
            hit = tm.lookup(u["text"], threshold=92, limit=1)
            if hit:
                tm_hits.append({"unit": u["id"], **hit[0]})
    # continuity: the last COMMITTED units that precede this batch in book order
    done, _ = store.committed_translations(book_dir, m, umap)
    order = [u["id"] for u in all_units]
    first = order.index(bm["unit_ids"][0])
    ctx = [{"id": i, "en": umap[i]["text"], "vi": done[i]} for i in order[max(0, first - 30):first] if i in done][-CONTEXT_UNITS:]
    req = {
        "batch_id": bm["id"], "book": book_dir.name, "src_hash": bm["src_hash"], "rules": RULES,
        "glossary": [{"en": t.en, "vi": t.target(), "status": t.status, "abbr": t.abbreviation} for t in sub],
        "translation_memory": tm_hits, "previous_context": ctx,
        "units": [{k: u[k] for k in ("id", "type", "text")} for u in units],
    }
    write_json(P["batches"] / f"{bm['id']}.request.json", req)
    return req


MARKERS = ("SUP", "SUB", "B", "I")


def _marker_counts(t: str) -> dict:
    return {m: (t.count(f"[[{m}]]"), t.count(f"[[/{m}]]")) for m in MARKERS}


def _rejected(kind: str, msg: str, warnings: list | None = None) -> dict:
    return {"ok": False, "committed": False, "errors": [{"unit": "-", "type": kind, "msg": msg}],
            "warnings": warnings or []}


def submit(book_dir: Path, root: Path, batch_id: str, payload: dict) -> dict:
    """Validate a batch translation and commit it (protocol in store.py)."""
    P = _paths(book_dir)
    m = sync(book_dir)
    if m is None:
        return _rejected("not_planned", "run `nsta plan` first")
    bm = next((b for b in m["batches"] if b["id"] == batch_id), None)
    if bm is None:
        old = next((b for b in m["retired"] if b["id"] == batch_id), None)
        if old:
            return _rejected("source_changed", f"batch {batch_id} was retired ({old['retired_reason']}); "
                                               "run `nsta batch` and translate the new batch")
        return _rejected("unknown_batch", f"unknown batch {batch_id}")
    req = read_json(P["batches"] / f"{batch_id}.request.json")
    if not req or req.get("src_hash") != bm["src_hash"]:
        return _rejected("stale_request", f"no request for the current source of {batch_id}; "
                                          f"run `nsta batch {book_dir.name} --id {batch_id}` and translate that request")
    if payload.get("src_hash") not in (None, bm["src_hash"]):
        return _rejected("source_hash_mismatch", "the submitted file was made for a different source")

    umap = {u["id"]: u for u in units_of(read_jsonl(P["blocks"]))}
    tr = payload.get("translations", payload)
    errors, warns = [], []
    want, got = set(bm["unit_ids"]), set(tr)
    for i in sorted(want - got):
        errors.append({"unit": i, "type": "missing", "msg": "no translation submitted"})
    for i in sorted(got - want):
        errors.append({"unit": i, "type": "unknown", "msg": "id not in this batch"})
    terms = gl.load(root / GLOSSARY_FILE)
    for i in sorted(want & got):
        src, tgt = umap[i]["text"], tr[i]
        if _marker_counts(src) != _marker_counts(tgt):
            errors.append({"unit": i, "type": "markers", "msg": f"inline markers differ: source={_marker_counts(src)} target={_marker_counts(tgt)}"})
        for iss in qa.check_block({"id": i, "text": src}, tgt, terms):
            (errors if iss["severity"] == "error" else warns).append({"unit": i, "type": iss["type"], "msg": iss["msg"]})
    if errors:
        return {"ok": False, "committed": False, "errors": errors, "warnings": warns}

    # last look at the source immediately before committing
    reason = store.sources_match(bm, {u["id"]: u for u in units_of(read_jsonl(P["blocks"]))})
    if reason:
        return _rejected("source_changed", reason, warns)
    try:
        commit = store.commit_batch(book_dir, m, bm, tr, {"new_terms": payload.get("new_terms", []), "warnings": warns})
    except (store.CommitError, OSError) as exc:
        log_progress(book_dir, f"SUBMIT {batch_id} COMMIT FAILED: {exc}")
        return _rejected("commit_failed", str(exc), warns)
    log_progress(book_dir, f"SUBMIT {batch_id} committed units={len(bm['unit_ids'])} warnings={len(warns)}")

    # side effects happen only after the commit; a failure here is reported but cannot un-commit
    try:
        tm = TM(root / "memory" / "translation_memory.sqlite")
        for i in bm["unit_ids"]:
            if len(umap[i]["text"]) > 25:
                tm.add(umap[i]["text"], tr[i], book_dir.name, i)
        tm.commit()
        if payload.get("new_terms"):      # queue for clinician approval; never auto-added to the glossary
            q = root / "glossary" / "pending_new_terms.jsonl"
            q.parent.mkdir(parents=True, exist_ok=True)
            with open(q, "a", encoding="utf-8") as f:
                for nt in payload["new_terms"]:
                    f.write(json.dumps({"batch": batch_id, **nt}, ensure_ascii=False) + "\n")
    except Exception as exc:  # noqa: BLE001 - the translation itself is safely committed
        warns.append({"unit": "-", "type": "post_commit", "msg": f"translation memory / term queue not updated: {exc}"})
    return {"ok": True, "committed": True, "commit": commit, "warnings": warns, "new_terms": payload.get("new_terms", [])}


# ───────────────────────────── assemble / QA / build ─────────────────────────────

def assemble_checked(book_dir: Path) -> tuple[list[dict], dict[str, str], list[dict]]:
    P = _paths(book_dir)
    blocks = read_jsonl(P["blocks"])
    umap = {u["id"]: u for u in units_of(blocks)}
    vi, problems = store.committed_translations(book_dir, store.load_manifest(book_dir), umap)
    for b in blocks:                       # verbatim blocks (author line, references) keep their source text
        if not b.get("translate") and b["type"] not in {"figure"}:
            vi[b["id"]] = b.get("text", "")
    return blocks, vi, problems


def assemble(book_dir: Path) -> tuple[list[dict], dict[str, str]]:
    """Blocks + translations. Only committed results whose source hashes still match are used."""
    blocks, vi, _ = assemble_checked(book_dir)
    return blocks, vi


def _extraction_issues(book_dir: Path) -> list[dict]:
    stats = read_json(book_dir / "work" / "extract_stats.json", {})
    if "warnings" not in stats:
        return [{"severity": "warn", "type": "ocr_warnings_unavailable", "block": "-",
                 "msg": "this extraction predates OCR omission warnings; re-run `nsta extract`"}]
    return [{"severity": "warn", "type": w["type"], "block": w.get("line", "-"),
             "msg": f"page {w['page']} bbox {w['bbox']}: {w['detail']}"} for w in stats["warnings"]]


def run_qa(book_dir: Path, root: Path) -> dict:
    P = _paths(book_dir)
    m = sync(book_dir)
    blocks, vi, problems = assemble_checked(book_dir)
    terms = gl.load(root / GLOSSARY_FILE)
    umap = {u["id"]: u for u in units_of(blocks)}
    issues = [{"severity": "error", "type": "commit", "block": p["batch"], "msg": p["reason"]} for p in problems]
    issues += qa.check_structure(blocks, vi, list(umap))
    for uid, u in umap.items():
        if uid in vi:
            issues += qa.check_block({"id": uid, "text": u["text"]}, vi[uid], terms)
    # reference numbers (superscript citations) must run non-decreasing and be identical to the source
    src_refs = [x for b in blocks if b["type"] in {"paragraph", "list_item", "caption"}
                for x in re.findall(r"\[\[SUP\]\](.*?)\[\[/SUP\]\]", b["text"])]
    tgt_refs = [x for b in blocks if b["id"] in vi and b["type"] in {"paragraph", "list_item", "caption"}
                for x in re.findall(r"\[\[SUP\]\](.*?)\[\[/SUP\]\]", vi[b["id"]])]
    if src_refs != tgt_refs:
        issues.append({"severity": "error", "type": "citations", "block": "-",
                       "msg": f"citation sequence differs (source {len(src_refs)} vs target {len(tgt_refs)})"})
    nums = [int(n) for r in src_refs for n in re.findall(r"\d+", r.split(",")[0].split("–")[0])[:1]]
    mono = [(a, b) for a, b in zip(nums, nums[1:]) if b < a - 1]
    if mono:
        issues.append({"severity": "warn", "type": "citation_order", "block": "-",
                       "msg": f"source citation numbers go backwards at {mono[:5]} (OCR digit error or re-cited ref)"})
    # heading order
    sh = [b for b in blocks if b["type"] == "heading"]
    if any(vi.get(b["id"]) is None for b in sh):
        issues.append({"severity": "error", "type": "headings", "block": "-", "msg": "heading list incomplete in translation"})
    # figures: map vs files, and every figure block must be linked to its image
    fmap = read_json(P["figmap"], [])
    for f in fmap:
        if not (book_dir / "work" / f["file"]).exists():
            issues.append({"severity": "error", "type": "figure_file", "block": f["fig_id"], "msg": "figure file missing"})
    for b in blocks:
        if b["type"] == "figure" and not b.get("decorative") and not b.get("image_file"):
            issues.append({"severity": "error", "type": "figure_file", "block": b["id"],
                           "msg": "figure block has no image: run `nsta figures`"})
    # PDF text layer vs extracted blocks
    pdf = book_dir / "source" / "book.pdf"
    cov_summary = None
    if pdf.exists():
        cov = coverage.check_coverage(pdf, blocks)
        write_json(book_dir / "work" / "coverage.json", cov)
        issues += [{"severity": i["severity"], "type": i["type"], "block": f"p{i['page']}" if i["page"] else "-",
                    "msg": i["text"]} for i in cov["issues"]]
        cov_summary = {k: cov[k] for k in ("spans_checked", "spans_covered", "excluded_figure", "excluded_furniture")}
    else:
        issues.append({"severity": "warn", "type": "coverage_not_run", "block": "-", "msg": "source/book.pdf not found"})
    issues += _extraction_issues(book_dir)
    ocr = read_json(book_dir / "work" / "ocr_lines.json", [])
    unverified = [o["id"] for o in ocr if not o.get("corrected") and not o.get("verified")]
    if unverified:
        issues.append({"severity": "warn", "type": "ocr_unverified", "block": "-",
                       "msg": f"{len(unverified)} OCR-recovered lines not visually verified"})
    errs = [i for i in issues if i["severity"] == "error"]
    batches = (m or {}).get("batches", [])
    rep = {"generated": datetime.now().isoformat(timespec="seconds"), "errors": len(errs),
           "warnings": len(issues) - len(errs), "issues": issues,
           "coverage": {"units": len(umap), "translated": sum(u in vi for u in umap)},
           "batches": {"total": len(batches), "completed": sum(b["status"] == store.COMPLETED for b in batches)},
           "pdf_coverage": cov_summary}
    write_json(book_dir / "out" / "qa_report.json", rep)
    lines = [f"# QA report - {book_dir.name}", "", f"- errors: **{rep['errors']}**, warnings: {rep['warnings']}",
             f"- coverage: {rep['coverage']['translated']}/{rep['coverage']['units']} translation units",
             f"- batches completed: {rep['batches']['completed']}/{rep['batches']['total']}",
             f"- PDF text-layer coverage: {cov_summary}", ""]
    for i in issues:
        lines.append(f"- [{i['severity'].upper()}] {i['type']} @ {i['block']}: {i['msg']}")
    write_atomic(book_dir / "out" / "qa_report.md", "\n".join(lines) + "\n")
    log_progress(book_dir, f"QA errors={rep['errors']} warnings={rep['warnings']}")
    return rep


def docx_path(book_dir: Path, blocks: list[dict], draft: bool = False) -> Path:
    return book_dir / "out" / f"{book_dir.name}_{book_chapter(book_dir, blocks)}_vi{'_DRAFT' if draft else ''}.docx"


def build(book_dir: Path, root: Path, title: str | None = None, force: bool = False) -> dict:
    P = _paths(book_dir)
    rep = run_qa(book_dir, root)
    blocks, vi = assemble(book_dir)
    if rep["errors"] and not force:      # a chapter is only assembled when the blocking checks pass
        existing = docx_path(book_dir, blocks)
        return {"built": False, "reason": f"{rep['errors']} blocking QA error(s); see out/qa_report.md",
                "first_errors": [i for i in rep["issues"] if i["severity"] == "error"][:5],
                "outdated_docx": str(existing) if existing.exists() else None,
                "note": "nothing was written; an existing DOCX is from an earlier state of the book" if existing.exists() else None}
    draft = bool(rep["errors"])
    for u in units_of(blocks):           # only reachable with --force: gaps are made unmistakable
        if u["id"] not in vi:
            vi[u["id"]] = f"[CHƯA DỊCH: {u['id']}]"
    ch = book_chapter(book_dir, blocks)
    out = docx_path(book_dir, blocks, draft)
    h1 = next((vi.get(b["id"]) for b in blocks if b["type"] == "heading" and b.get("level") == 1), book_dir.name)
    stats = docx_build.build(blocks, vi, book_dir / "work", out, title or h1)
    # markdown twin (intermediate format)
    md = []
    for b in blocks:
        t = b["type"]
        txt = re.sub(r"\[\[/?SUP\]\]", "^", vi.get(b["id"], "")) if t != "figure" else ""
        txt = re.sub(r"\[\[/?[A-Z]+\]\]", "", txt)
        if t == "heading":
            md.append("#" * min(b.get("level", 1), 4) + " " + txt)
        elif t == "figure" and not b.get("decorative"):
            md.append(f"![{b['fig_id']}](../work/{b['image_file']})")
        elif t == "list_item":
            md.append("- " + txt)
        elif t == "table":
            rows = [[re.sub(r"\[\[/?[A-Z]+\]\]", "", vi.get(f"{b['id']}#r{i}c{j}", "")).replace("|", "\\|")
                     for j in range(len(r))] for i, r in enumerate(b["rows"])]
            if rows:
                md.append("\n".join(["| " + " | ".join(rows[0]) + " |", "|" + "---|" * len(rows[0])]
                                    + ["| " + " | ".join(r) + " |" for r in rows[1:]]))
        elif t in {"paragraph", "caption", "byline", "reference", "footnote"}:
            md.append(("*" + txt + "*") if t == "caption" else txt)
    write_atomic(out.with_suffix(".md"), "\n\n".join(md) + "\n")
    # figure caption translations -> figure map (page/figure/translation mapping)
    fmap = read_json(P["figmap"], [])
    for f in fmap:
        f["caption_vi"] = vi.get(f["caption_block"]) if f.get("caption_block") else None
    if not draft:
        write_json(book_dir / "out" / "figure_map.json", fmap)
    stats.update(built=True, draft=draft, docx=str(
        out.relative_to(book_dir.parent.parent) if out.is_relative_to(book_dir.parent.parent) else out))
    log_progress(book_dir, f"BUILD {out.name} {stats}")
    return stats


# ───────────────────────────── DOCX validation ─────────────────────────────

def validate_docx(book_dir: Path, path: Path) -> dict:
    """Open the produced DOCX and check it against the source blocks, committed translations and figure map."""
    import hashlib

    from docx import Document

    P = _paths(book_dir)
    sync(book_dir)
    blocks, vi, problems = assemble_checked(book_dir)
    units = units_of(blocks)
    fmap = read_json(P["figmap"], [])
    d = Document(path)
    issues: list[dict] = []
    absent = [u["id"] for u in units if u["id"] not in vi]
    if absent or problems:
        issues.append({"severity": "error", "type": "translation_incomplete", "msg":
                       f"{len(absent)} unit(s) have no committed translation for the current source; "
                       "this DOCX cannot be validated as current"})
    strip = lambda s: re.sub(r"\[\[/?[A-Z]+\]\]", "", s)  # noqa: E731

    # 1) figures: every non-decorative source figure is embedded, byte-identical, in source order
    body_shas = []
    for p in d.paragraphs:
        for rid in p._p.xpath(".//a:blip/@r:embed"):
            body_shas.append(hashlib.sha256(d.part.related_parts[rid].blob).hexdigest())
    expected = [f for f in fmap if not f["decorative"]]
    if body_shas != [f["sha256"] for f in expected]:
        issues.append({"severity": "error", "type": "figures", "msg":
                       f"embedded images {len(body_shas)} differ from expected {len(expected)} (hash/order)"})

    # 2) headings: same texts, same order
    got_h = [p.text for p in d.paragraphs if p.style.name.startswith("Heading")]
    exp_h = [vi.get(b["id"]) for b in blocks if b["type"] == "heading"]
    if got_h != exp_h:
        issues.append({"severity": "error", "type": "headings", "msg": "heading texts/order differ from source tree"})

    # 3) figure captions appear in order and right after their figure
    caps = [p.text for p in d.paragraphs if p.style.name == "Caption"]
    labels = [re.match(r"Hình\s*(\d+\.\d+)", c).group(1) if re.match(r"Hình\s*(\d+\.\d+)", c) else None for c in caps]
    exp_labels = [f["label"] for f in expected if f["label"]]   # extra pictures of one figure have no caption
    if labels != exp_labels:
        issues.append({"severity": "error", "type": "figure_numbering", "msg": f"caption labels {labels} != {exp_labels}"})

    # 4) text completeness: each translated block's text is present in the document, in order
    doc_text = "\n".join(p.text for p in d.paragraphs)
    pos, missing = 0, []
    for b in blocks:
        if b["type"] in {"figure", "table"}:
            continue
        t = strip(vi.get(b["id"], ""))
        if not t:
            continue
        j = doc_text.find(t, pos)
        if j < 0:
            missing.append(b["id"])
        else:
            pos = j + len(t)
    if missing:
        issues.append({"severity": "error", "type": "text_order", "msg": f"blocks missing or out of order in DOCX: {missing[:8]}"})

    # 5) tables: same count, same order, same cells
    exp_tables = [[[strip(vi.get(f"{b['id']}#r{i}c{j}", "")) for j in range(max(len(r) for r in b["rows"]))]
                   for i in range(len(b["rows"]))] for b in blocks if b["type"] == "table"]
    got_tables = [[[c.text for c in row.cells] for row in t.rows] for t in d.tables]
    if exp_tables != got_tables:
        issues.append({"severity": "error", "type": "tables", "msg":
                       f"DOCX tables ({len(got_tables)}) differ from the source tables ({len(exp_tables)})"})

    # 6) superscript citation numbers survive as real superscript runs
    keys = [b["id"] for b in blocks if b["type"] != "table"] + [u["id"] for u in units if "#" in u["id"]]
    exp_sup = sum(vi.get(k, "").count("[[SUP]]") for k in keys)
    paragraphs = list(d.paragraphs) + [p for t in d.tables for row in t.rows for c in row.cells for p in c.paragraphs]
    got_sup = sum(1 for p in paragraphs for r in p.runs if r.font.superscript)
    if exp_sup != got_sup:
        issues.append({"severity": "error", "type": "superscript", "msg": f"superscript runs {got_sup} != expected {exp_sup}"})

    stats = {"paragraphs": len(d.paragraphs), "images": len(body_shas), "headings": len(got_h),
             "captions": len(caps), "tables": len(got_tables)}
    res = {"ok": not any(i["severity"] == "error" for i in issues), "issues": issues, "stats": stats}
    write_json(book_dir / "out" / "docx_validation.json", res)
    log_progress(book_dir, f"VALIDATE-DOCX ok={res['ok']} {stats}")
    return res
