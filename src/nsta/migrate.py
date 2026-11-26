"""One-time migration of a book from positional block ids (manifest v1) to stable ids + commits (v2).

An old translation is carried over only with proof that it was made from today's source:
  a) the old manifest hash equals the hash recomputed from the current blocks;
  b) the request snapshot the translator was given has the same unit texts as today;
  c) the stored result holds exactly the batch's units.
Anything else becomes `pending`. Old files are copied to state/legacy_v1/ and translated/ is left untouched.
"""
from __future__ import annotations

import copy
import shutil
from datetime import datetime
from pathlib import Path

from . import store
from .ids import assign_ids
from .pipeline import chapter_id, units_of
from .util import log_progress, read_json, read_jsonl, sha256_text, write_json, write_jsonl


def _plain(s: str) -> str:
    return "".join(c for c in s if ord(c) >= 32 or c in "\n\t").strip()


def migrate_v1(book_dir: Path) -> dict:
    m = read_json(store.manifest_path(book_dir))
    if m is None:
        return {"migrated": False, "reason": "no manifest"}
    legacy = book_dir / "state" / "legacy_v1"
    if m.get("version") == store.MANIFEST_VERSION:
        if not m.get("migrating"):
            return {"migrated": False, "reason": "already in the new format"}
        m = read_json(legacy / "manifest.json")          # an earlier run stopped half-way: start again
    legacy.mkdir(parents=True, exist_ok=True)
    for src in (store.manifest_path(book_dir), book_dir / "work" / "blocks.jsonl", book_dir / "work" / "figure_map.json"):
        if src.exists() and not (legacy / src.name).exists():     # first copy wins: an interrupted run can retry
            shutil.copy2(src, legacy / src.name)

    old_blocks = read_jsonl(legacy / "blocks.jsonl")
    new_blocks = copy.deepcopy(old_blocks)
    assign_ids(new_blocks)
    idmap = {o["id"]: n["id"] for o, n in zip(old_blocks, new_blocks)}
    for b in new_blocks:
        if b.get("caption_id"):
            b["caption_id"] = idmap[b["caption_id"]]

    def new_uid(old: str) -> str:
        block, sep, cell = old.partition("#")
        return idmap[block] + sep + cell

    old_units = {u["id"]: u for u in units_of(old_blocks)}
    new_units = {u["id"]: u for u in units_of(new_blocks)}
    manifest = {"version": store.MANIFEST_VERSION, "book": m["book"], "chapter": m.get("chapter") or chapter_id(new_blocks),
                "planned": datetime.now().isoformat(timespec="seconds"), "batches": [], "retired": [], "migrating": True}
    report = []
    for b in m["batches"]:
        ids = b["unit_ids"]
        why = []
        if not all(i in old_units for i in ids):
            why.append("units missing from the current blocks")
        else:
            if sha256_text("\n".join(f"{i}\t{old_units[i]['text']}" for i in ids)) != b["src_hash"]:
                why.append("source differs from the old manifest hash")
            req = read_json(book_dir / "work" / "batches" / f"{b['id']}.request.json")
            if not req:
                why.append("no request snapshot")
            elif {u["id"]: _plain(u["text"]) for u in req["units"]} != {i: _plain(old_units[i]["text"]) for i in ids}:
                why.append("request snapshot differs from the current source")
        old_result = read_json(book_dir / "work" / "translated" / f"{b['id']}.json")
        if not old_result or set(old_result.get("translations", {})) != set(ids):
            why.append("stored translation missing or incomplete")
        if b["status"] not in {"translated", "reviewed"}:
            why.append(f"old status was {b['status']}")

        nids = [new_uid(i) for i in ids if i in old_units]
        hashes = {i: store.unit_hash(new_units[i]) for i in nids}
        entry = {"id": b["id"], "unit_ids": nids, "unit_hashes": hashes,
                 "words": sum(len(new_units[i]["text"].split()) for i in nids),
                 "src_hash": store.batch_hash(nids, hashes), "status": store.PENDING, "commit": None, "warnings": []}
        manifest["batches"].append(entry)
        report.append({"batch": b["id"], "carried_over": not why, "why_not": why, "ids": ids, "old": old_result})

    numbers = [int(x["id"].rsplit("-b", 1)[1]) for x in manifest["batches"]]
    manifest["next_batch_no"] = max(numbers, default=0) + 1

    write_jsonl(book_dir / "work" / "blocks.jsonl", new_blocks)
    fmap_path = book_dir / "work" / "figure_map.json"
    fmap = read_json(legacy / "figure_map.json")
    if fmap is not None:
        for f in fmap:
            for key in ("block_id", "caption_block"):
                if f.get(key):
                    f[key] = idmap[f[key]]
        write_json(fmap_path, fmap)
    store.save_manifest(book_dir, manifest)

    for entry, r in zip(manifest["batches"], report):
        if not r["carried_over"]:
            continue
        old = r["old"]
        tr = {new_uid(i): old["translations"][i] for i in r["ids"]}
        store.commit_batch(book_dir, manifest, entry, tr, {
            "new_terms": old.get("new_terms", []), "warnings": old.get("warnings", []),
            "migrated_from": f"work/translated/{entry['id']}.json", "originally_submitted": old.get("submitted")})

    del manifest["migrating"]
    store.save_manifest(book_dir, manifest)
    done = sum(r["carried_over"] for r in report)
    log_progress(book_dir, f"MIGRATE v1->v2 batches={len(report)} carried_over={done}")
    return {"migrated": True, "batches": len(report), "carried_over": done,
            "pending": [{"batch": r["batch"], "why": r["why_not"]} for r in report if not r["carried_over"]]}
