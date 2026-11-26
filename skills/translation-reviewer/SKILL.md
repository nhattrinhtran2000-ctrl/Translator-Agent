---
name: translation-reviewer
description: Independent quality review of translated batches (accuracy, omissions, additions, terminology, numbers) plus the deterministic QA suite. Use after all batches of a chapter are translated and before building the DOCX.
---

# translation-reviewer

1. `uv run nsta qa <id>` -> `out/qa_report.md`: coverage, numbers, figure references, abbreviations, sentence counts,
   duplicate sentences, glossary, citation sequence, heading order, figure files, unverified OCR lines.
2. Independent LLM review: a FRESH context (not the translator's) receives only source units, translations and the
   glossary, and reports problems per unit with this taxonomy: omission, addition, mistranslation, numeric/unit change,
   term inconsistency, register, fluency. The reviewer READS ONLY and never edits translations. Review batches may run in
   parallel because they are read-only and share the same frozen glossary.
3. The translator fixes flagged units and resubmits; QA is re-run until 0 errors.
4. A neurosurgeon spot-checks the QA report and review notes before the chapter is released.
