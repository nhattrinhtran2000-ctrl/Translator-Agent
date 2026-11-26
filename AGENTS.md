# Neurosurgery Book Translation Agent — global project instructions

Goal: translate English neurosurgery textbooks (PDF with selectable text) into Vietnamese as an editable
DOCX, with original figures preserved byte-for-byte and medical accuracy as the first priority.
All deterministic work is done by the `nsta` CLI (`uv run nsta ...`); Claude does the linguistic work.

## Non-negotiable rules
1. **Never modify anything in `books/<id>/source/`.** The imported PDF is read-only.
2. **Figures are images.** Never translate, OCR, redraw, crop-edit or re-encode figure content. Figure numbers
   and captions are preserved; captions ARE translated, labels keep their numbers (`Fig. 457.2` -> `Hình 457.2`).
3. **Never summarize, simplify, omit or add.** Never invent references, data, doses or clinical statements.
4. **Numbers are sacred.** Every number, unit, percentage, dose, year and citation number must be copied exactly.
   Inline markers `[[SUP]]..[[/SUP]]`, `[[SUB]]`, `[[B]]`, `[[I]]` must come back in the same count.
5. **One translator context per chapter, batches strictly in order.** Never translate disconnected fragments in
   parallel. Parallel agents are allowed only for read-only work (review, checks) on text already translated.
6. **The glossary is the authority.** `approved`/`locked` terms are binding; `proposed` terms are only suggestions
   made by Claude. Claude may add `proposed` terms but must never mark a term `approved` or `locked` — that is the
   clinician's decision. When unsure about a medical term, put it in `new_terms`; do not guess silently.
7. **Stop and ask** when a source passage is unreadable or ambiguous. Do not fabricate text for OCR gaps.
8. A chapter is `done` only when `nsta qa` reports 0 errors AND `nsta validate` passes.
9. **Only committed translations exist.** Never edit `work/commits/`, `state/manifest.json` or block ids by hand;
   to change a translation, run `nsta batch <id> --id <batch>` and `nsta submit` again. A changed source retires its
   batch automatically and it must be translated again.

## Workflow (resume-safe — every step can be re-run)
```
uv run nsta split-hints "<book>.pdf"           # whole book only: bookmarks as HINTS (start pages, never ends)
uv run nsta split <spec.json>                  # child PDFs by DECLARED page ranges, every page verified
uv run nsta prepare "<book>.pdf" --book <id>   # import -> extract -> figures -> plan -> extraction check
uv run nsta check <id>                         # extraction check; must report 0 errors before translating
uv run nsta ocr-check <id> ; nsta ocr-sheets <id>   # only if the PDF draws text as outlines (see below)
uv run nsta batch <id>                         # next pending batch (glossary subset, TM hits, context)
uv run nsta submit <id> <batch_id> <file>      # validate + store; fix and resubmit on errors
uv run nsta qa <id> ; nsta build <id> ; nsta validate <id>
uv run nsta status <id>                        # progress; interrupted work resumes from here
```
Progress log: `books/<id>/state/progress.log`. State: `books/<id>/state/manifest.json`.

## Splitting a book and checking extraction
- Chapter boundaries are declared by page range after **looking at the pages** (first page and last page of each
  chapter). Never derive a chapter's end from the next bookmark: section dividers and shared pages break it. The
  spec is JSON: `{"source": "../Book.pdf", "chapters": [{"chapter": 10, "title": "...", "pages": [44, 46]}]}`
  (PDF page indexes, both ends included). Bookmarks are hints only.
- `nsta batch` re-runs the extraction check every time and refuses to hand out text while it has errors. There is
  no override. Fix the extraction; if you believe the check is wrong, stop and tell the user.
- A passing check is not proof of a correct extraction. Still open every figure image and compare it with the
  page, check which caption belongs to which figure when a page has several, and compare tables cell by cell.
  Read `not_applicable` (books with OCR) and `limits` in `work/extract_check.json`.

## Known source-PDF hazard (found on the first sample)
PDFs made with "Microsoft: Print To PDF" draw italic/coloured runs as **vector outlines**, so they are missing from
the text layer (citation numbers, journal names, whole lines). `nsta extract` detects them geometrically, recovers them
with line-level OCR, records every recovered line in `work/ocr_lines.json` and reports empty, low-confidence,
suspiciously short, ignored or excluded OCR results as warnings. `nsta ocr-sheets` shows EVERY recovered line: verify
all of them (then `nsta ocr-apply`). `nsta ocr-check` is only a hint; on the sample it missed 3 of 5 known errors.
The PDF coverage check in `nsta qa` sees the text layer only, never outlined text. If a better source
PDF (real text, not Print-to-PDF) exists, prefer it.

## Language and style
Formal Vietnamese medical register. First mention of an abbreviation: Vietnamese term + English abbreviation in
parentheses when the source defines it. Keep eponyms, drug names, device names and abbreviations in English unless the
glossary says otherwise.

## Skills
pdf-book-reader · chapter-manager · figure-preservation · neurosurgery-glossary · translation-memory ·
medical-translator · translation-reviewer · docx-builder (see `skills/*/SKILL.md`).
