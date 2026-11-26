"""Glossary store (CSV, editable in Excel) and per-batch subset selection + enforcement.

Statuses: proposed (Claude's suggestion, NOT binding) -> approved -> locked (immutable).
Only approved/locked entries are enforced. keep_english=1 means the term must appear
unchanged in the Vietnamese text (eponyms, drug names, abbreviations).
"""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path

FIELDS = ["en", "vi", "category", "abbreviation", "keep_english", "status", "source", "notes"]
BINDING = {"approved", "locked"}


@dataclass
class Term:
    en: str
    vi: str
    category: str = ""
    abbreviation: str = ""
    keep_english: bool = False
    status: str = "proposed"
    source: str = ""
    notes: str = ""

    @property
    def binding(self) -> bool:
        return self.status in BINDING

    def target(self) -> str:
        return self.en if self.keep_english else self.vi


def load(path: Path) -> list[Term]:
    if not path.exists():
        return []
    out = []
    with open(path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if not (row.get("en") or "").strip():
                continue
            out.append(Term(
                en=row["en"].strip(), vi=(row.get("vi") or "").strip(),
                category=row.get("category", ""), abbreviation=row.get("abbreviation", ""),
                keep_english=str(row.get("keep_english", "")).strip().lower() in {"1", "true", "yes"},
                status=(row.get("status") or "proposed").strip().lower(),
                source=row.get("source", ""), notes=row.get("notes", ""),
            ))
    return out


def save(path: Path, terms: list[Term]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:  # BOM so Excel reads Vietnamese
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for t in sorted(terms, key=lambda t: t.en.lower()):
            w.writerow({**t.__dict__, "keep_english": int(t.keep_english)})


def _pattern(term: str, plural: bool = False) -> re.Pattern:
    tail = r"(?:s|es)?" if plural else ""
    return re.compile(r"(?<![A-Za-z0-9])" + re.escape(term) + tail + r"(?![A-Za-z0-9])", re.IGNORECASE)


def subset_for(text: str, terms: list[Term]) -> list[Term]:
    """Binding terms (and proposed ones, flagged) whose English form or abbreviation occurs in text."""
    hits = []
    for t in terms:
        keys = [t.en] + ([t.abbreviation] if t.abbreviation else [])
        if any(_pattern(k, plural=True).search(text) for k in keys):
            hits.append(t)
    return hits


def enforced_in(source: str, terms: list[Term]) -> list[Term]:
    """Terms whose FULL English form occurs in the source (an abbreviation alone never forces the long form)."""
    return [t for t in terms if _pattern(t.en, plural=True).search(source)]


def check(source: str, target: str, terms: list[Term]) -> list[dict]:
    """Every binding term present in source must appear in its approved form in target."""
    issues = []
    for t in enforced_in(source, terms):
        if not t.target():
            continue
        if not _pattern(t.target()).search(target):
            issues.append({"type": "glossary", "en": t.en, "expected": t.target(), "status": t.status})
    return issues


def mine_candidates(blocks: list[dict], min_count: int = 2, max_words: int = 4) -> list[tuple[str, int]]:
    """Cheap candidate miner: repeated capitalised/medical-looking n-grams and abbreviations.

    This only *proposes* strings for human/Claude review; it never decides translations.
    """
    from collections import Counter
    cnt: Counter[str] = Counter()
    word = r"[A-Za-z][A-Za-z\-']+"
    for b in blocks:
        if b["type"] not in {"paragraph", "heading", "list_item", "caption"}:
            continue
        text = b["text"]
        for m in re.finditer(r"\b[A-Z]{2,6}s?\b", text):
            cnt[m.group(0)] += 1
        for n in range(2, max_words + 1):
            for m in re.finditer(rf"(?:{word}\s+){{{n-1}}}{word}", text):
                s = m.group(0)
                low = s.lower()
                if re.search(r"(sinus|artery|vein|fistula|nerve|aneurysm|ophthalmic|carotid|cavernous|embolization|"
                             r"shunt|occlusion|stent|catheter|dural|venous|arterial)", low):
                    cnt[low] += 1
    return [(s, c) for s, c in cnt.most_common() if c >= min_count]
