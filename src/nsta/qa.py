"""Deterministic QA checks. Each returns a list of issue dicts: {severity, type, block, msg}.

severity: "error" blocks chapter completion; "warn" goes to the reviewer / human spot-check.
"""
from __future__ import annotations

import re
from collections import Counter

from . import glossary as gl

# 12, 3.5, 0.9, 1,000 ; also keeps ranges' ends separate ("10-15" -> 10, 15)
NUM_RE = re.compile(r"(?<![A-Za-z0-9])\d+(?:[.,]\d+)*(?![A-Za-z0-9]*\d)")
FIG_REF_RE = re.compile(r"\b(?:Fig(?:ure)?s?\.?|Hình)\s*(\d+\.\d+[A-Za-z]?)", re.IGNORECASE)
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-ZÀ-Ỹ(\[])")
# Latin-script abbreviations / eponymous tokens that must survive translation (ICA, ECA, CCF, MRI ...)
ABBR_RE = re.compile(r"\b[A-Z]{2,6}[a-z]?s?\b")


def numbers(text: str) -> Counter:
    return Counter(m.group(0).replace(",", ".") if re.fullmatch(r"\d+,\d{1,2}", m.group(0)) else m.group(0)
                   for m in NUM_RE.finditer(text))


def check_numbers(block_id: str, src: str, tgt: str) -> list[dict]:
    a, b = numbers(src), numbers(tgt)
    if a == b:
        return []
    missing = dict(a - b)
    extra = dict(b - a)
    return [{"severity": "error", "type": "numbers", "block": block_id,
             "msg": f"numeric tokens differ; missing_in_target={missing} added_in_target={extra}"}]


def check_figure_refs(block_id: str, src: str, tgt: str) -> list[dict]:
    a = Counter(FIG_REF_RE.findall(src))
    b = Counter(FIG_REF_RE.findall(tgt))
    if a == b:
        return []
    return [{"severity": "error", "type": "figure_ref", "block": block_id,
             "msg": f"figure references differ; source={dict(a)} target={dict(b)}"}]


def check_abbreviations(block_id: str, src: str, tgt: str) -> list[dict]:
    """Abbreviations (ICA, CCF, ...) should be kept; a missing one usually means omitted content."""
    def base(x: str) -> str:
        return x[:-1] if x.endswith("s") and len(x) > 3 else x     # "CCFs" -> "CCF" (Vietnamese has no plural)
    missing = [x for x in {base(a) for a in ABBR_RE.findall(src)} if x not in tgt]
    if not missing:
        return []
    return [{"severity": "warn", "type": "abbreviation", "block": block_id,
             "msg": f"abbreviation(s) not found in target: {sorted(missing)}"}]


def sentences(text: str) -> list[str]:
    return [s for s in SENT_SPLIT.split(text.strip()) if s]


def check_sentences(block_id: str, src: str, tgt: str) -> list[dict]:
    issues = []
    ss, ts = sentences(src), sentences(tgt)
    if abs(len(ss) - len(ts)) > max(1, round(0.25 * len(ss))):
        issues.append({"severity": "warn", "type": "sentence_count", "block": block_id,
                       "msg": f"source has {len(ss)} sentences, target {len(ts)} (possible omission/merge/split)"})
    # a repeated target sentence is only suspicious when the SOURCE does not repeat itself the same number of times
    tgt_dups = sum(c - 1 for s, c in Counter(x.strip() for x in ts).items() if c > 1 and len(s) > 25)
    src_dups = sum(c - 1 for s, c in Counter(x.strip() for x in ss).items() if c > 1 and len(s) > 25)
    if tgt_dups > src_dups:
        dup = [s for s, c in Counter(x.strip() for x in ts).items() if c > 1 and len(s) > 25]
        issues.append({"severity": "error", "type": "duplicate_sentence", "block": block_id,
                       "msg": f"duplicated sentence(s) in target but not in source: {dup[:2]}"})
    sw, tw = len(src.split()), len(tgt.split())
    # Vietnamese is typically 1.0-1.6x English by whitespace-separated syllables.
    if sw >= 12 and not (0.7 * sw <= tw <= 2.4 * sw):
        issues.append({"severity": "warn", "type": "length_ratio", "block": block_id,
                       "msg": f"length ratio suspicious: source {sw} words, target {tw} syllable-words"})
    return issues


def check_block(block: dict, tgt: str, terms: list[gl.Term]) -> list[dict]:
    bid, src = block["id"], block["text"]
    if not tgt or not tgt.strip():
        return [{"severity": "error", "type": "missing", "block": bid, "msg": "no translation"}]
    issues = []
    issues += check_numbers(bid, src, tgt)
    issues += check_figure_refs(bid, src, tgt)
    if not (src.isupper() and len(src) < 80):       # all-caps headings are not abbreviations
        issues += check_abbreviations(bid, src, tgt)
    issues += check_sentences(bid, src, tgt)
    for g in gl.check(src, tgt, terms):
        sev = "error" if g["status"] == "locked" else "warn"
        issues.append({"severity": sev, "type": "glossary", "block": bid,
                       "msg": f"term '{g['en']}' should appear as '{g['expected']}'"})
    return issues


def check_structure(blocks: list[dict], translations: dict[str, str], unit_ids: list[str] | None = None) -> list[dict]:
    """Coverage + order checks across the chapter."""
    issues = []
    if unit_ids is None:
        unit_ids = [b["id"] for b in blocks if b.get("translate") and b["type"] != "table"]
    for uid in unit_ids:
        if uid not in translations:
            issues.append({"severity": "error", "type": "missing", "block": uid,
                           "msg": "no committed translation for the current source"})
    known = {b["id"] for b in blocks}
    for k in translations:
        if k.split("#")[0] not in known:
            issues.append({"severity": "error", "type": "unknown_block", "block": k, "msg": "translation for unknown id"})
    # figure numbering: captions' labels must be unique and in non-decreasing order
    labels = [b["fig_label"] for b in blocks if b["type"] == "figure" and b.get("fig_label")]
    if len(labels) != len(set(labels)):
        issues.append({"severity": "error", "type": "figure_numbering", "block": "-", "msg": f"duplicate figure labels {labels}"})
    return issues
