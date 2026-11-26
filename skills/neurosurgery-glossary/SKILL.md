---
name: neurosurgery-glossary
description: Build and enforce the reusable EN->VI neurosurgery terminology glossary (CSV). Use to propose terms, check consistency, or review pending terms for clinician approval.
---

# neurosurgery-glossary

File: `glossary/neurosurgery_en_vi.csv` (UTF-8 with BOM, opens in Excel).
Columns: en, vi, category, abbreviation, keep_english, status, source, notes.
Status: `proposed` (a suggestion by Claude, advisory) -> `approved` -> `locked` (immutable; QA error if violated).

- `uv run nsta glossary-mine <id>` lists candidate terms found in the book (proposals only).
- `uv run nsta glossary-add "<en>" "<vi>" --category ... [--abbr X] [--keep-english]` adds a PROPOSED term.
  Claude must never set `approved` or `locked`; only the clinician does (by editing the CSV).
- Terms Claude was unsure about go to `new_terms` on submit and are queued in `glossary/pending_new_terms.jsonl`.
- Enforcement: a term fires when its FULL English form (plural-aware) occurs in the source; an abbreviation alone never
  forces the long form. Coordination ellipsis ("superior and inferior ophthalmic veins") can raise a false warning.
