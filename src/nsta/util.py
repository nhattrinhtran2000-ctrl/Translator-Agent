"""Shared helpers: atomic JSON/JSONL IO, hashing, progress log, text normalisation."""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

# ---------- IO ----------

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def write_atomic(path: Path, data: str) -> None:
    """Write text atomically so an interrupted run never leaves a half-written file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(data)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def write_json(path: Path, obj: Any) -> None:
    write_atomic(path, json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write_jsonl(path: Path, rows: Iterable[dict]) -> None:
    write_atomic(path, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def log_progress(book_dir: Path, message: str) -> None:
    p = book_dir / "state" / "progress.log"
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8") as f:
        f.write(f"{datetime.now().isoformat(timespec='seconds')}  {message}\n")


# ---------- Text normalisation ----------

# Typographic ligatures that PDFs encode as single code points ("ﬁstula" -> "fistula").
LIGATURES = {
    "ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl",
    "ﬅ": "st", "ﬆ": "st",
}
_LIG_RE = re.compile("|".join(map(re.escape, LIGATURES)))


def fix_ligatures(text: str) -> str:
    return _LIG_RE.sub(lambda m: LIGATURES[m.group(0)], text)


_HYPHEN_BREAK = re.compile(r"([A-Za-z]{2,})-\s*\n\s*([a-z]{2,})")


def dehyphenate(text: str) -> str:
    """Join words hyphenated at a line break ("differentia-\\ntion").

    Deliberately conservative: only lowercase continuation. Genuine compounds that are
    broken at a hyphen (e.g. "carotid-\\ncavernous") are rare and are flagged by the QA
    stage rather than guessed here.
    """
    return _HYPHEN_BREAK.sub(r"\1\2", text)


def clean_text(text: str) -> str:
    text = fix_ligatures(text)
    text = dehyphenate(text)
    text = text.replace("­", "")  # soft hyphen
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\s*\n\s*", " ", text)
    return text.strip()


_ABBR_FIXES = [
    (re.compile(r"\bie\.(?=[,\s)])"), "i.e."),    # OCR drops the inner period of "i.e."
    (re.compile(r"\beg\.(?=[,\s)])"), "e.g."),
]


def fix_ocr_abbreviations(text: str) -> str:
    for rx, rep in _ABBR_FIXES:
        text = rx.sub(rep, text)
    return text
