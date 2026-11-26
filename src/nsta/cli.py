"""nsta command line. Every non-linguistic step of the workflow lives here so it is testable and resumable."""
from __future__ import annotations

import json
import re
from pathlib import Path

import click

ROOT = Path.cwd()
BOOKS = "books"


def book_dir(book: str) -> Path:
    return ROOT / BOOKS / book


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


@click.group()
@click.option("--root", type=click.Path(file_okay=False), default=None, help="Project root (default: cwd)")
def main(root):
    """Neurosurgery Book Translation Agent tooling."""
    global ROOT
    if root:
        ROOT = Path(root).resolve()


@main.command("import")
@click.argument("pdf", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--book", default=None, help="Book id (default: slug of the file name)")
def import_cmd(pdf: Path, book):
    """Copy the PDF into books/<id>/source (read-only) and record its fingerprint."""
    from .extract import import_pdf
    book = book or slug(pdf.stem)
    info = import_pdf(pdf, book_dir(book))
    click.echo(json.dumps({"book": book, **info}, indent=2))


def _check_summary(res: dict) -> dict:
    return {"ok": res["ok"], "errors": res["errors"], "warnings": res["warnings"],
            "not_applicable": res["not_applicable"], "checked": res["checked"], "limits": res["limits"]}


@main.command("check")
@click.argument("book")
def check_cmd(book):
    """Extraction check (required before translating): figures, captions, reading order, page numbers, tables."""
    from .extract_check import check_extraction
    res = check_extraction(book_dir(book))
    click.echo(json.dumps(_check_summary(res), ensure_ascii=False, indent=2))
    raise SystemExit(0 if res["ok"] else 2)


@main.command("split")
@click.argument("spec", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--out", "out_dir", type=click.Path(file_okay=False, path_type=Path), default=None,
              help="Folder for the child PDFs (default: splits/).")
@click.option("--chapter", "only", type=int, multiple=True, help="Only these chapter numbers (repeatable).")
def split_cmd(spec, out_dir, only):
    """Split chapters by the page ranges declared in SPEC (JSON) and verify every page against the source."""
    from .split import SplitError, split
    try:
        res = split(spec, out_dir or ROOT / "splits", list(only) or None)
    except SplitError as e:
        raise click.ClickException(str(e)) from e
    click.echo(json.dumps(res, ensure_ascii=False, indent=2))
    raise SystemExit(0 if res["ok"] else 2)


@main.command("split-hints")
@click.argument("pdf", type=click.Path(exists=True, dir_okay=False, path_type=Path))
def split_hints_cmd(pdf):
    """Print the PDF bookmarks as HINTS for writing a split spec. Chapter ends are not guessed."""
    from .split import suggest
    click.echo(json.dumps(suggest(pdf), ensure_ascii=False, indent=2))


@main.command("extract")
@click.argument("book")
def extract_cmd(book):
    """Docling layout + text-layer text (+ OCR of outlined runs) -> work/blocks.jsonl."""
    from .extract import run_extract
    click.echo(json.dumps(run_extract(book_dir(book)), indent=2))


@main.command("prepare")
@click.argument("pdf", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--book", default=None)
def prepare_cmd(pdf, book):
    """import -> extract -> figures -> plan, in one go (resume-safe)."""
    from .extract import import_pdf, run_extract
    from .figures import extract_figures
    from .pipeline import plan
    book = book or slug(pdf.stem)
    bd = book_dir(book)
    out = {"import": import_pdf(pdf, bd)}
    out["extract"] = run_extract(bd)
    out["figures"] = extract_figures(bd)
    out["plan"] = plan(bd)
    from .extract_check import check_extraction
    res = check_extraction(bd)
    out["extraction_check"] = {"ok": res["ok"], "errors": len(res["errors"]), "warnings": len(res["warnings"]),
                               "not_applicable": [n["check"] for n in res["not_applicable"]],
                               "report": str(bd / "work" / "extract_check.json")}
    click.echo(json.dumps({"book": book, **out}, indent=2))
    raise SystemExit(0 if res["ok"] else 2)


@main.command("migrate")
@click.argument("book")
def migrate_cmd(book):
    """Move an old-format book to stable block ids and the commit protocol (old files are kept)."""
    from .migrate import migrate_v1
    click.echo(json.dumps(migrate_v1(book_dir(book)), ensure_ascii=False, indent=2))


@main.command("figures")
@click.argument("book")
def figures_cmd(book):
    """Extract every figure exactly as it appears + figure_map.json."""
    from .figures import extract_figures
    click.echo(json.dumps(extract_figures(book_dir(book)), indent=2))


@main.command("plan")
@click.argument("book")
def plan_cmd(book):
    """Split the chapter into translation batches (resume-safe: unchanged batches keep their status)."""
    from .pipeline import plan
    click.echo(json.dumps(plan(book_dir(book)), indent=2))


@main.command("status")
@click.argument("book")
def status_cmd(book):
    from .pipeline import status
    click.echo(json.dumps(status(book_dir(book)), indent=2))


@main.command("batch")
@click.argument("book")
@click.option("--id", "batch_id", default=None, help="Specific batch (default: next pending)")
def batch_cmd(book, batch_id):
    """Print the next translation request (glossary subset, TM hits, previous context, rules)."""
    from .pipeline import ExtractionCheckFailed, next_batch
    try:
        req = next_batch(book_dir(book), ROOT, batch_id)
    except ExtractionCheckFailed as e:
        raise click.ClickException(str(e)) from e
    click.echo(json.dumps(req, ensure_ascii=False, indent=2) if req else "NO_PENDING_BATCHES")


@main.command("submit")
@click.argument("book")
@click.argument("batch_id")
@click.argument("file", type=click.Path(exists=True, dir_okay=False, path_type=Path))
def submit_cmd(book, batch_id, file):
    """Validate and store a batch translation (JSON: {"translations": {id: text}, "new_terms": [...]})."""
    from .pipeline import submit
    res = submit(book_dir(book), ROOT, batch_id, json.loads(file.read_text(encoding="utf-8")))
    click.echo(json.dumps(res, ensure_ascii=False, indent=2))
    raise SystemExit(0 if res["ok"] else 2)


@main.command("qa")
@click.argument("book")
def qa_cmd(book):
    """Run all deterministic QA checks -> out/qa_report.md."""
    from .pipeline import run_qa
    rep = run_qa(book_dir(book), ROOT)
    click.echo(json.dumps({k: rep[k] for k in ("errors", "warnings", "coverage")}, indent=2))


@main.command("build")
@click.argument("book")
@click.option("--force", is_flag=True, help="Build even if QA has blocking errors (draft only)")
def build_cmd(book, force):
    """Assemble translated text + original figures into DOCX (+ Markdown). Refuses when QA has errors."""
    from .pipeline import build
    res = build(book_dir(book), ROOT, force=force)
    click.echo(json.dumps(res, ensure_ascii=False, indent=2))
    raise SystemExit(0 if res.get("built", True) else 2)


@main.command("validate")
@click.argument("book")
def validate_cmd(book):
    """Validate the built DOCX: figures (hash + order), headings, captions, text coverage."""
    from .pipeline import assemble, docx_path, validate_docx
    bd = book_dir(book)
    blocks, _ = assemble(bd)
    docx = docx_path(bd, blocks)
    if not docx.exists():
        raise click.ClickException(f"no DOCX to validate: {docx}")
    res = validate_docx(bd, docx)
    click.echo(json.dumps(res, ensure_ascii=False, indent=2))
    raise SystemExit(0 if res["ok"] else 2)


@main.command("glossary-mine")
@click.argument("book")
@click.option("--min-count", default=2)
def glossary_mine(book, min_count):
    """List candidate terms found in the book (proposals only; nothing is added)."""
    from .glossary import mine_candidates
    from .util import read_jsonl
    blocks = read_jsonl(book_dir(book) / "work" / "blocks.jsonl")
    for term, c in mine_candidates(blocks, min_count):
        click.echo(f"{c}\t{term}")


@main.command("glossary-add")
@click.argument("en")
@click.argument("vi")
@click.option("--status", default="proposed", type=click.Choice(["proposed", "approved", "locked"]))
@click.option("--abbr", default="")
@click.option("--keep-english", is_flag=True)
@click.option("--category", default="")
def glossary_add(en, vi, status, abbr, keep_english, category):
    """Add/update a glossary entry. Claude may add 'proposed' only; approving is the user's decision."""
    from . import glossary as gl
    path = ROOT / "glossary" / "neurosurgery_en_vi.csv"
    terms = [t for t in gl.load(path) if t.en.lower() != en.lower()]
    terms.append(gl.Term(en=en, vi=vi, status=status, abbreviation=abbr, keep_english=keep_english, category=category))
    gl.save(path, terms)
    click.echo(f"{status}: {en} -> {vi}")


@main.command("ocr-check")
@click.argument("book")
def ocr_check(book):
    """Second, independent OCR reading of every recovered line; reports agreement."""
    from .verify import cross_check
    click.echo(json.dumps(cross_check(book_dir(book)), indent=2))


@main.command("ocr-sheets")
@click.argument("book")
@click.option("--per-sheet", default=12)
@click.option("--only-flagged", is_flag=True, help="Only lines the cross-check disputes (it misses real errors)")
@click.option("--only-unverified", is_flag=True, help="Skip lines already verified or corrected")
def ocr_sheets(book, per_sheet, only_flagged, only_unverified):
    """Render OCR-recovered lines next to their transcription for visual verification."""
    from .verify import make_sheets
    click.echo(json.dumps(make_sheets(book_dir(book), per_sheet, only_flagged, only_unverified), indent=2))


@main.command("ocr-apply")
@click.argument("book")
@click.argument("file", type=click.Path(exists=True, dir_okay=False, path_type=Path))
def ocr_apply(book, file):
    """Store verified line corrections ({line_id: text}); re-run `nsta extract` to apply."""
    from .verify import apply_corrections
    click.echo(json.dumps(apply_corrections(book_dir(book), json.loads(file.read_text(encoding="utf-8"))), indent=2))


if __name__ == "__main__":
    main()
