"""Stable block identifiers, derived from CONTENT only.

A block's id does not depend on its index, page or coordinates, so inserting, removing or reordering
other blocks never changes it. Two consequences, both on the safe side:
  * if a block's source text changes, its id changes, so an old translation can no longer attach to it;
  * only byte-identical blocks (e.g. two "Treatment" headings) are told apart by an occurrence suffix
    (-2, -3). Swapping those can only swap translations of the *same* source text.
Figures carry no text: a captioned figure is identified by its label, any other picture by its region.
"""
from __future__ import annotations

import hashlib
import json


def _content(b: dict) -> str:
    if b["type"] == "table":
        return json.dumps(b.get("rows", []), ensure_ascii=False)
    if b["type"] == "figure":
        if b.get("fig_label"):
            return "label:" + b["fig_label"]
        return "region:%s:%s" % (b.get("page"), [round(x) for x in b.get("bbox", [])])
    return " ".join(b.get("text", "").split())


def block_id(b: dict) -> str:
    key = b["type"] + "\x1f" + _content(b)
    return "b" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:12]


def assign_ids(blocks: list[dict]) -> None:
    """Set b["id"] on every block, in place."""
    seen: dict[str, int] = {}
    for b in blocks:
        base = block_id(b)
        seen[base] = seen.get(base, 0) + 1
        b["id"] = base if seen[base] == 1 else f"{base}-{seen[base]}"
