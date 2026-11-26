"""Translation memory: SQLite store with exact and fuzzy (rapidfuzz) lookup.

Only segments whose batch passed QA are added, so memory never learns known-bad output.
"""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path

from rapidfuzz import fuzz, process


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().lower())


class TM:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS tm (key TEXT PRIMARY KEY, en TEXT, vi TEXT, book TEXT, block TEXT)"
        )
        self.db.commit()

    def add(self, en: str, vi: str, book: str, block: str) -> None:
        self.db.execute("INSERT OR REPLACE INTO tm VALUES (?,?,?,?,?)", (norm(en), en, vi, book, block))

    def commit(self) -> None:
        self.db.commit()

    def count(self) -> int:
        return self.db.execute("SELECT COUNT(*) FROM tm").fetchone()[0]

    def lookup(self, en: str, threshold: int = 90, limit: int = 3) -> list[dict]:
        k = norm(en)
        row = self.db.execute("SELECT en, vi FROM tm WHERE key=?", (k,)).fetchone()
        if row:
            return [{"score": 100, "en": row[0], "vi": row[1]}]
        keys = [r[0] for r in self.db.execute("SELECT key FROM tm")]
        if not keys:
            return []
        out = []
        for key, score, _ in process.extract(k, keys, scorer=fuzz.ratio, limit=limit, score_cutoff=threshold):
            en_, vi_ = self.db.execute("SELECT en, vi FROM tm WHERE key=?", (key,)).fetchone()
            out.append({"score": round(score), "en": en_, "vi": vi_})
        return out
