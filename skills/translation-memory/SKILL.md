---
name: translation-memory
description: Reuse previously validated translations (exact and fuzzy matches) across chapters and books. Use when a batch request shows translation_memory hits.
---

# translation-memory

SQLite database at `memory/translation_memory.sqlite`. Segments are added automatically on a successful `nsta submit`,
so only text that passed validation ever enters memory. `nsta batch` shows hits of at least 92% similarity per unit.

A TM hit is a suggestion, never an instruction: if the source differs in a number, unit, negation or figure/citation
number, translate afresh.
