---
name: chapter-manager
description: Plan chapters and translation batches, track progress, and resume interrupted work without repeating completed batches. Use to see status, re-plan after re-extraction, or continue a chapter.
---

# chapter-manager

## Splitting chapters out of a whole book
1. `uv run nsta split-hints "<book>.pdf"` lists bookmarks (start pages only). They are hints.
2. Look at the pages. For every chapter write down the first AND the last PDF page index (not the printed folio).
   Section dividers and blank pages belong to no chapter. If two chapters share a page or a boundary is unclear,
   stop and ask the user; do not guess.
3. Write a spec next to the PDF or in `splits/` (`source` is relative to the spec file; `source_sha256` is
   optional but recommended):
   `{"source": "../Book.pdf", "chapters": [{"chapter": 10, "title": "Pterional Approach", "pages": [44, 46]}]}`
4. `uv run nsta split <spec.json> [--chapter 10] [--out splits]`. Every child page is compared with its source page
   (text layer, embedded image data, image placements, vector drawing count, rendering at 100 dpi); a child that
   differs is not kept. Existing files are never overwritten and the source is not modified.
5. `glyph_outline_paths` > 0 does not prove that text is missing (drawings count too): look at those pages.
6. `nsta prepare` on the child PDF reads `<child>.split.json`, so the book is named after the declared chapter
   (`ch10`). A book that is already planned always keeps its chapter name.

## Batches and resume

- A batch is `completed` only after every unit is present, its source hashes still match, the result file is written to
  `work/commits/` and read back, and the manifest records its sha256. Everything reads translations through that check.
- Block ids come from content, not position: inserting or removing blocks does not move translations. A batch with any
  changed source is retired (kept on disk) and only that work is planned again.
- A book created before this format must be converted once: `uv run nsta migrate <id>` (old files are kept).
- `uv run nsta plan <id>` splits translatable units into batches of about 650 words, never splitting a block and
  preferring major-heading boundaries. Re-planning keeps `completed` status for batches whose source hashes are unchanged.
- `uv run nsta status <id>` shows done/pending counts and the next batch id.
- Resume = run `nsta status`, then continue with `nsta batch <id>`. Only uncommitted or changed work is served.
- This happens automatically in `status`, `batch`, `submit`, `qa`, `build`, `validate` and `extract`.
- Progress log (append-only): `books/<id>/state/progress.log`.
