---
name: docx-builder
description: Assemble translated text and original figures into an editable DOCX (plus a Markdown twin) and validate it. Use after QA passes.
---

# docx-builder

`uv run nsta build <id>` writes `out/<id>_<chapter>_vi.docx`, `out/<id>_<chapter>_vi.md` and `out/figure_map.json`.
It uses real Word styles (Heading 1-4, Normal, List Bullet, Caption), Times New Roman (Vietnamese diacritics),
superscript citation numbers, unmodified figures, and keeps references verbatim (not translated).

`build` refuses while QA has errors and writes nothing; a DOCX already in `out/` is then outdated (the command says so).
`--force` produces a separate `_DRAFT.docx` in which every missing unit reads `[CHƯA DỊCH: id]`.

`uv run nsta validate <id>` checks figure hashes and order, the heading list, caption numbering, and text
completeness/order against the source blocks.
Optional visual check: open the DOCX in Word (or export to PDF) and compare page by page with the source.
