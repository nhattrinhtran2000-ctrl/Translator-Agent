---
name: medical-translator
description: Translate one batch of a neurosurgery textbook from English to formal Vietnamese with full context, glossary and inline-marker discipline. Use for every translation batch, strictly sequentially.
---

# medical-translator

Loop (never parallel): `nsta batch <id>` -> translate every unit -> write JSON -> `nsta submit <id> <batch_id> <file>`.
JSON shape: `{"translations": {"b0017": "..."}, "new_terms": [{"en": "", "vi": "", "note": ""}]}`.

Rules (full text in AGENTS.md):
- translate ALL units and keep their ids; headings stay headings (all-caps stays all-caps);
- keep `[[SUP]]..[[/SUP]]` and the other markers around the same content (citation numbers); keep every number exactly;
- figure references become `Hình N.N`; abbreviations (ICA, ECA, CCF) are kept; first mention = Vietnamese term + (abbreviation);
- use glossary targets exactly; unsure terms go to `new_terms`;
- read `previous_context` so term choices, pronouns and register stay consistent across batches;
- if `submit` rejects, fix only the listed units and resubmit; warnings are reviewed, not ignored.
