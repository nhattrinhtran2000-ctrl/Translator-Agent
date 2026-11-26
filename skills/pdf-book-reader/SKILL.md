---
name: pdf-book-reader
description: Import a text-based PDF textbook and extract its structure (headings, paragraphs, lists, tables, figures, captions, page metadata) into work/blocks.jsonl. Use first, before any translation, and whenever a new PDF is added.
---

# pdf-book-reader

1. Run `uv run nsta prepare "<file>.pdf" --book <id>`.
   It copies the PDF to `books/<id>/source/book.pdf` (read-only, sha256 recorded), runs Docling for layout
   (labels, reading order, boxes), takes the text from the PDF text layer (exact, no OCR), then runs figures + plan.
2. Read `books/<id>/state/import.json`: `glyph_outline_paths` > 0 means some text is drawn as vector outlines
   (a "Print to PDF" artefact). Then follow the OCR verification steps in AGENTS.md.
3. Inspect `work/extract_stats.json`: `orphan_lines_recovered` (text Docling missed, rebuilt from the text layer),
   `ocr_lines` / `ocr_low_conf`, `figure_text_lines` (text inside figures, deliberately ignored).
   `pictures_recovered` lists images the layout model missed that were taken from the PDF itself.
4. Read `warnings` in `work/extract_stats.json` and `work/coverage.json`; resolve every coverage error before translating.
   Coverage stays at 100% when a figure is lost or a page number is glued into a sentence, so also run:
   `uv run nsta check <id>` (also run by `prepare`, and again by every `nsta batch`, which refuses on errors).
   Result: `work/extract_check.json`. It compares, independently of the extractor:
   - every figure-sized image with the kept figure blocks (`image_lost`, `image_only_decorative`), and saved
     figure regions with the text beside them (`figure_covers_text`);
   - every "Fig. N" caption with one complete caption block linked to its own figure (`caption_truncated`,
     `caption_fragment`, `caption_without_figure`, ...);
   - body text and section headings with the text layer in column order (`body_text_differs`,
     `page_number_in_body`);
   - table blocks with the characters and numbers inside their box, and "Table N" captions (`table_lost`).
   `not_applicable` lists what could not be compared (OCR books: captions' text, body order, page numbers,
   tables): check those by eye. `limits` always applies: vector-only figures without a caption, undetected tables
   without a "Table N" caption, row/column structure, and which caption belongs to which figure are not verified.
5. Whatever the check says, look at every extracted figure image (all panels, no neighbouring text) and compare
   every table cell by cell with the page. Layouts this tool has not seen can fail in new ways.
6. Scanned or image-only PDFs are out of scope: stop and tell the user.

Output contract: `work/blocks.jsonl`, one block per line with
`id, type (heading|paragraph|list_item|caption|table|figure|byline|reference), level, text, page, bbox, translate, fig_id`.
Paragraphs split across columns or pages are merged; line-end hyphens are resolved from the book's own vocabulary.
