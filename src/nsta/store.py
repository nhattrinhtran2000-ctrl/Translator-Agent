"""Commit protocol for batch translations.

The manifest is the only authority. A batch is `completed` when, in this order:
  1. every unit of the batch has a translation;
  2. the current source of every unit still hashes to what the batch was planned from;
  3. the result is written to a new, never-overwritten file and read back intact;
  4. the manifest records status + that file's sha256 (atomic write = the commit point).
Translations are only ever read through `committed_translations`, which re-checks all of it live.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from .util import read_json, sha256_file, sha256_text, write_atomic, write_json

MANIFEST_VERSION = 2
COMPLETED = "completed"
PENDING = "pending"


class CommitError(RuntimeError):
    pass


class NeedsMigration(RuntimeError):
    def __init__(self, book_dir: Path):
        super().__init__(f"{book_dir.name}: manifest uses the old format. Run `nsta migrate {book_dir.name}` first.")


def unit_hash(unit: dict) -> str:
    return sha256_text(f"{unit['type']}\x1f{unit['text']}")


def batch_hash(unit_ids: list[str], hashes: dict[str, str]) -> str:
    return sha256_text("\n".join(f"{i}\t{hashes[i]}" for i in unit_ids))


def manifest_path(book_dir: Path) -> Path:
    return book_dir / "state" / "manifest.json"


def load_manifest(book_dir: Path) -> dict | None:
    m = read_json(manifest_path(book_dir))
    if m is not None and m.get("version") != MANIFEST_VERSION:
        raise NeedsMigration(book_dir)
    return m


def save_manifest(book_dir: Path, m: dict) -> None:
    write_json(manifest_path(book_dir), m)


def sources_match(batch: dict, umap: dict[str, dict]) -> str | None:
    """None when every unit of the batch still has the source it was planned from, else the reason."""
    for i in batch["unit_ids"]:
        if i not in umap:
            return f"unit {i} no longer exists in the source"
        if unit_hash(umap[i]) != batch["unit_hashes"].get(i):
            return f"source of unit {i} changed"
    if batch_hash(batch["unit_ids"], batch["unit_hashes"]) != batch["src_hash"]:
        return "batch source hash does not match its units"
    return None


def read_commit(book_dir: Path, batch: dict) -> tuple[dict | None, str | None]:
    """(record, None) when the batch's committed result is intact, else (None, reason)."""
    c = batch.get("commit")
    if not c:
        return None, "no commit recorded in the manifest"
    if c.get("src_hash") != batch["src_hash"]:
        return None, "commit was made for a different source hash"
    path = book_dir / c["file"]
    if not path.is_file():
        return None, f"commit file missing: {c['file']}"
    if sha256_file(path) != c["sha256"]:
        return None, f"commit file was modified after commit: {c['file']}"
    try:
        rec = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return None, f"commit file is not valid JSON: {c['file']}"
    if rec.get("batch_id") != batch["id"] or rec.get("src_hash") != batch["src_hash"]:
        return None, "commit file belongs to another batch or source"
    tr = rec.get("translations", {})
    if set(tr) != set(batch["unit_ids"]) or any(not str(v).strip() for v in tr.values()):
        return None, "commit file does not hold a translation for every unit"
    if rec.get("unit_hashes") != batch["unit_hashes"]:
        return None, "commit file unit hashes differ from the manifest"
    return rec, None


def committed_translations(book_dir: Path, manifest: dict | None, umap: dict[str, dict]) -> tuple[dict, list[dict]]:
    """The ONLY way to read translations. Returns (unit_id -> text, problems)."""
    out: dict[str, str] = {}
    problems: list[dict] = []
    for b in (manifest or {}).get("batches", []):
        if b["status"] != COMPLETED:
            continue
        reason = sources_match(b, umap)
        rec = None
        if reason is None:
            rec, reason = read_commit(book_dir, b)
        if reason:
            problems.append({"batch": b["id"], "reason": reason})
            continue
        out.update(rec["translations"])
    return out, problems


def commit_batch(book_dir: Path, manifest: dict, batch: dict, translations: dict, extra: dict) -> dict:
    """Steps 3 and 4 of the protocol. Raises CommitError and leaves the batch uncommitted on any failure."""
    missing = [i for i in batch["unit_ids"] if not str(translations.get(i, "")).strip()]
    if missing:
        raise CommitError(f"translation missing for {missing}")
    record = {"format": MANIFEST_VERSION, "batch_id": batch["id"], "src_hash": batch["src_hash"],
              "unit_hashes": batch["unit_hashes"], "submitted": datetime.now().isoformat(timespec="seconds"),
              "translations": {i: translations[i] for i in batch["unit_ids"]}, **extra}
    data = json.dumps(record, ensure_ascii=False, indent=2) + "\n"
    digest = sha256_text(data)
    rel = f"work/commits/{batch['id']}.{digest[:12]}.json"   # content-named: earlier results are never overwritten
    write_atomic(book_dir / rel, data)
    if sha256_file(book_dir / rel) != digest:
        raise CommitError("result file did not read back intact")

    previous = {k: batch.get(k) for k in ("status", "commit", "warnings", "reason")}
    batch.update(status=COMPLETED, warnings=extra.get("warnings", []),
                 commit={"file": rel, "sha256": digest, "src_hash": batch["src_hash"],
                         "committed_at": record["submitted"]})
    batch.pop("reason", None)
    try:
        save_manifest(book_dir, manifest)
        saved = next(b for b in load_manifest(book_dir)["batches"] if b["id"] == batch["id"])
        if saved["status"] != COMPLETED or saved["commit"]["sha256"] != digest:
            raise CommitError("manifest did not record the commit")
    except Exception as exc:
        batch.update(previous)
        raise CommitError(f"could not record the commit in the manifest: {exc}") from exc
    return batch["commit"]
