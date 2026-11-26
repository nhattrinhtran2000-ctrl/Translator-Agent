# Neurosurgery Book Translation Agent — Phase 1–3

Analysis of the six reference repositories, proposed architecture, and plugin design.
Status: **proposal for approval — no product code has been written yet.**
Date: 2026-11-25. Repo facts below were read from shallow clones and the GitHub API on this date.

---

## 0. Findings about this machine

| Item | Found | Consequence |
|---|---|---|
| OS | Windows 11 Home | PowerShell setup script; avoid Linux-only tooling |
| Python | **Not installed** (only the Store shortcut) | Install `uv`, which then provisions Python 3.12 itself |
| uv / pip / conda | none | `winget install astral-sh.uv` (winget v1.29 is present) |
| GPU | Intel UHD only (no NVIDIA) | **CPU-only pipeline.** Rules out GPU-hungry modes (marker `balanced`/`vllm`, VLM pipelines) |
| RAM / disk | 15.7 GB / 328 GB free | Fine for CPU layout models; process one chapter at a time |
| Node / git | v26 / 2.56 | Available but not needed on the critical path |
| gh, pandoc, LibreOffice | not found / not checked | Not required; LibreOffice is an *optional* visual-check tool |

---

## 1. Phase 1 — Repository analysis

### 1.1 Summary table

| Repo | License | Size / activity | What it really is | Verdict |
|---|---|---|---|---|
| **docling-project/docling** | MIT | 71k★, active daily, v2.152, Win/Linux/macOS, Py ≥3.10 | PDF/DOCX/… → unified `DoclingDocument` (layout, reading order, tables, pictures + captions, page + bbox provenance) | **Use as primary extraction engine** |
| **datalab-to/marker** (was VikParuchuri/marker) | Code Apache-2.0; **model weights OpenRAIL-M variant** | 41k★, active, v2.2.1, Py ≥3.10 | PDF → Markdown/JSON/HTML with extracted images; modes `fast`(CPU) / `balanced` / `vllm`(GPU) | **Fallback / cross-check engine**, optional |
| **appautomaton/document-SKILLs** | MIT | 192★, 156 files | Claude Code skills for pdf/docx/xlsx/pptx adapted from Anthropic's: OOXML unpack/pack/**validate**, render, PDF page→image, coordinate helpers | **Reuse validators and techniques**, not the whole skill |
| **colevr1/pdf-layout-translator** | MIT | 1★, 14 files, Py ≥3.11 | Claude Code plugin + MCP server; translates *in place* inside the PDF geometry | **Reuse the design pattern only** |
| **ac1982/translate-book** | MIT | 1★, 8 files — effectively one SKILL.md | Skill: unzip EPUB/DOCX, split into ~6 batches, parallel agents translate, then a consistency pass | **Reuse ideas only; its core strategy violates your rules** |
| **PDFMathTranslate/PDFMathTranslate** | **AGPL-3.0** | 38k★, active, Py **>=3.11,<3.13**, ~30 heavy deps | LaTeX-aware scientific-paper PDF→PDF translator (uses `babeldoc`, gradio, many cloud MT SDKs) | **Do not use as a dependency** |

### 1.2 Per-repo detail

**docling** — MIT, Windows officially supported, modular install (`docling-slim` base ≈ 9 small packages; extras add models). Output is a typed document tree: headings with level, paragraphs, lists, tables (cell-level structure via TableFormer), `PictureItem`s linked to captions, footnotes, page headers/footers flagged separately, and every item carries `prov` = page number + bounding box. That provenance is exactly what the page ↔ figure ↔ translated-content mapping requires. It has a native-text PDF backend (`docling_parse`), so with selectable-text PDFs OCR can stay off. Exports Markdown/HTML/JSON, **not DOCX** — DOCX must be built by us. Limitation: model weights download from Hugging Face on first run; CPU speed on a textbook is *unmeasured* and must be benchmarked in Phase 5.

**marker** — fast and good Markdown/JSON with image extraction; `fast` mode is CPU-only with ~18 MB ONNX layout weights. Concerns for us: (a) the better modes need an NVIDIA GPU/vLLM, which this machine lacks; (b) code is Apache-2.0 but **weights are under a modified OpenRAIL-M** (free for research/personal use/startups under $5M funding or revenue; paid beyond) — acceptable for personal/academic use, a real constraint if the tool is ever sold; (c) pulls in torch via `surya-ocr`. Kept as a switchable second engine so we can compare extraction on the same chapter.

**document-SKILLs** — the `docx/ooxml/scripts` folder (`unpack.py`, `pack.py`, `validate.py` + schema validators, `render.py`/`soffice.py` for rendering via LibreOffice) and `pdf/scripts` (`convert_pdf_to_images.py`, `pdf_coords.py`) are directly relevant to the DOCX validation step and to visual page-vs-output checks. Its DOCX *generation* path is docx-js (Node); our pipeline is Python, so we will generate with `python-docx` and borrow only the validation approach. Needs verification during Phase 4: whether `validate.py` runs on Windows without LibreOffice.

**pdf-layout-translator** — well-engineered, and its **MCP workflow is the pattern to copy**: `prepare → get_batch → submit (validated by ID and style markers) → render`, with Claude itself as the translator (no API key) and `uv --locked` for reproducible dependencies. It cannot be the engine because: output is a PDF with text swapped inside original rectangles; Vietnamese expands text and uses a *substitute font* (diacritic rendering risk; "aggressive scaling" warnings); and the goal here is an editable DOCX. Its `[[B]]…[[/B]]` / `[[I]]…[[/I]]` inline-marker idea is worth adopting so bold/italic/superscript survive translation.

**translate-book** — a single instruction file. Good ideas: interactive setup questions, uv-managed venv, a whole-book editorial consistency pass. Rejected: it deliberately runs ~6 **parallel agents on disconnected batches** and repairs terminology *afterwards* — exactly what your spec forbids. PDF handling is declared "lossy" (text-only to Markdown), with no figure map, glossary, resume state, or QA.

**PDFMathTranslate** — excellent at its job (formulas, bilingual PDFs) but wrong job: PDF→PDF, MT-service oriented, Python capped at 3.12, gradio/onnx/opencv/many cloud SDKs, and **AGPL-3.0**, whose copyleft would apply to anything that embeds it. Neurosurgery textbooks are not formula-dense. Not used.

### 1.3 What none of them provide (we must build)

Figure map with stable IDs; neurosurgery glossary enforcement; translation memory; chapter/batch state with resume; contextual sequential translation; the QA suite (numbers, missing/duplicate sentences, figure numbering); structured DOCX assembly. That is the real product — the repos only supply the extraction and validation foundations.

---

## 2. Phase 2 — Proposed architecture

### 2.1 Core decisions and reasons

| # | Decision | Why |
|---|---|---|
| 1 | **Docling = primary extractor**, marker = optional second opinion | MIT license, structured tree with page+bbox provenance, Windows-supported, CPU-capable. Provenance gives the page/figure mapping for free |
| 2 | **PyMuPDF for figure pixels**, guided by Docling's figure bounding boxes | Docling finds *where* figures are; PyMuPDF gets the pixels. If a region is a single embedded raster, export the **original image bytes untouched**; if it is vector art or a composite, render that exact region at 300 DPI. Never OCR, redraw or edit. Records sha256 of each output |
| 3 | **Claude (the Claude Code session) is the translator**; Python never translates | No API key, best medical quality, matches pdf-layout-translator's proven pattern |
| 4 | **Sequential, context-carrying translation** — one batch at a time within a chapter | Honors "no parallel disconnected fragments". Each batch prompt includes: frozen glossary subset, chapter summary-of-terms, last N translated paragraphs, TM hits |
| 5 | **Parallelism only for read-only work** (independent review of *already translated* batches against the same frozen glossary) | Reviewers never author text, so they cannot create terminology drift |
| 6 | **Deterministic Python CLI (`nsta`) does everything non-linguistic**; skills tell Claude when to call it | Hashing, state, validation, DOCX building must be reproducible and testable, not "done by the model" |
| 7 | **Placeholders protect non-text content**: `⟦FIG:ch03-f012⟧`, `⟦TBL:ch03-t004⟧`, `⟦REF:12⟧`, and `[[B]]/[[I]]/[[SUP]]/[[SUB]]` | Submission is rejected if a placeholder is missing, duplicated or altered |
| 8 | **Numbers, units, abbreviations are locked tokens** | A validator extracts every numeric token from source and translation and compares them as multisets |
| 9 | **DOCX built with `python-docx`**, validated with an OOXML check | Python-native, editable output, real Word styles (Heading 1–4, Caption, Table Grid) so the user can restyle in Word |
| 10 | **Workspace is file-based JSONL/CSV + SQLite (TM only)**, atomic writes, content hashes | Human-inspectable, git-friendly, resumable |
| 11 | **Source PDFs are `chmod`-style read-only** and copied/hashed on import | "Preserve original PDFs as read-only sources" |
| 12 | **`uv` + pinned lockfile**, Python 3.12 | Fixes the "no Python installed" gap with one command; reproducible |

### 2.2 Pipeline mapped to your 9 workflow steps

```
 1 Import ──► copy PDF to books/<id>/source (read-only), sha256, page count, text-layer check
 2 Extract ─► Docling → blocks.jsonl (heading/para/list/table/figure/caption/footnote/header/footer,
              each with page + bbox) ; figures cropped → figures/ ; figure_map.json
 3 Split ───► chapter_manager: detect chapters from heading tree → chapters/chNN/ ;
              batches of ≈ 800–1500 source words, never splitting a paragraph, table or figure+caption
 4 Translate► per batch: [glossary subset + TM hits + previous context] → Claude → submit (validated)
 5 Terms ───► glossary check: every approved term present in source must appear in its approved form
 6 Review ──► independent translation-reviewer (fresh context, sees source+target+glossary only)
 7 Assemble ► merge batches in block order, re-insert figures/tables at their anchors
 8 DOCX ────► docx-builder → out/<book>_chNN_vi.docx (+ intermediate .md)
 9 Validate ► QA suite → qa_report.md / qa_report.json ; chapter marked DONE only if no blocking errors
```

### 2.3 QA checks (all deterministic unless noted)

| Check | Method | Severity |
|---|---|---|
| Missing/extra paragraphs | block-ID coverage: every source block ID has exactly one target | blocking |
| Missing / misplaced figures | figure_map vs images embedded in DOCX (by hash) and anchor order | blocking |
| Figure numbering / captions | regex on `Fig./Figure N.N` source vs target; caption label must be preserved | blocking |
| Missing tables, altered cells | row/col count + per-cell numeric multiset | blocking |
| Altered numbers/units/doses | numeric-token multiset diff per block | blocking |
| Missing or duplicated sentences | sentence-count ratio per block outside tolerance; exact-duplicate target sentences | warning → review |
| Terminology inconsistency | glossary hits + same-source-term/different-target scan across chapter and book | warning/blocking if term is `locked` |
| Heading order/hierarchy | heading tree of target equals source tree | blocking |
| Hallucinated references | reference/citation tokens (author-year, [n], PMIDs, DOIs) in target ⊆ source | blocking |
| Semantic accuracy | `translation-reviewer` (LLM, independent context) — scores and annotates, cannot silently edit | advisory, with human spot-check |

### 2.4 Resume / progress log

`state/manifest.json` holds per-batch status `pending → translated → glossary_ok → reviewed → assembled`, plus the sha256 of each batch's source and result. Re-running any stage skips batches whose inputs' hash is unchanged and whose status is past that stage. A change to a locked glossary term automatically marks only affected batches `needs_recheck`. `state/progress.log` is append-only, human-readable.

### 2.5 Glossary strategy

You cannot get a trustworthy neurosurgery EN→VI glossary from a script, and I will not invent one. Process: (1) `term-miner` extracts candidates from the book itself (frequent noun phrases, anatomical/eponym/abbreviation patterns); (2) Claude proposes Vietnamese forms with status `proposed`; (3) **you approve** → `approved`/`locked`; (4) first mention can be rendered `Vietnamese (English)` per your preference. Stored as CSV (editable in Excel): `en, vi, category, abbreviation, keep_english, status, source, notes`. Eponyms, drug names and abbreviations default to `keep_english` unless you say otherwise.

---

## 3. Phase 3 — Plugin structure

Project root doubles as the Claude Code plugin root.

```
Neurosurgery Translation Agent AI/
├─ .claude-plugin/plugin.json            plugin manifest
├─ AGENTS.md                             global project rules (single source of truth)
├─ CLAUDE.md                             one line: @AGENTS.md  (Claude Code reads CLAUDE.md, not AGENTS.md)
├─ pyproject.toml / uv.lock              package `nsta`, Python 3.12, pinned
├─ scripts/
│   ├─ setup.ps1                         installs uv, syncs env, pre-downloads Docling models, self-test
│   └─ doctor.ps1                        verifies environment
├─ skills/
│   ├─ pdf-book-reader/SKILL.md
│   ├─ chapter-manager/SKILL.md
│   ├─ figure-preservation/SKILL.md
│   ├─ neurosurgery-glossary/SKILL.md
│   ├─ translation-memory/SKILL.md
│   ├─ medical-translator/SKILL.md
│   ├─ translation-reviewer/SKILL.md
│   └─ docx-builder/SKILL.md
├─ agents/
│   ├─ translator.md                     sequential translator (reads glossary/TM/context)
│   └─ reviewer.md                       independent reviewer (read-only tools, no Write to translations)
├─ src/nsta/
│   ├─ cli.py                            `nsta import|extract|split|batch|submit|check|review|build|status`
│   ├─ extract/  docling_engine.py  marker_engine.py  blocks.py
│   ├─ figures/  crop.py  figure_map.py
│   ├─ chapters/ detect.py  batching.py
│   ├─ glossary/ store.py  miner.py  enforce.py
│   ├─ tm/       store.py (SQLite)  fuzzy.py (rapidfuzz)
│   ├─ qa/       numbers.py  structure.py  figures.py  terms.py  duplicates.py
│   ├─ docx/     builder.py  styles.py  validate.py
│   └─ state/    manifest.py  log.py
├─ glossary/neurosurgery_en_vi.csv       starts empty/seed-minimal; grows per book
├─ tests/                                unit tests + golden sample chapter
├─ docs/
└─ books/<book-id>/                      one workspace per book
    ├─ source/book.pdf                   READ-ONLY original
    ├─ work/  blocks.jsonl  figures/  figure_map.json  chapters/chNN/{batches/,translated/}
    ├─ state/ manifest.json  progress.log
    └─ out/   chNN_vi.docx  chNN_vi.md  qa_report.md
```

### Skill responsibilities

| Skill | Owns | Calls |
|---|---|---|
| **pdf-book-reader** | import, text-layer check, Docling extraction, `blocks.jsonl`, page metadata | `nsta import/extract` |
| **chapter-manager** | chapter detection, batch planning, state/resume, progress log | `nsta split/batch/status` |
| **figure-preservation** | figure crop/extract, IDs, caption linking, figure_map, hash verification | `nsta figures` |
| **neurosurgery-glossary** | mine, propose, approve, lock terms; per-batch glossary subset | `nsta glossary *` |
| **translation-memory** | store approved segments, exact/fuzzy lookup, reuse suggestions | `nsta tm *` |
| **medical-translator** | rules for faithful EN→VI medical translation; the sequential batch loop | `nsta batch/submit` |
| **translation-reviewer** | independent review protocol, error taxonomy, QA triage | `nsta check/review` |
| **docx-builder** | assembly, styles, figure/table insertion, DOCX validation | `nsta build` |

`AGENTS.md` will encode the non-negotiables: never edit `source/`; never translate text inside images; never summarize/omit/add; never invent references; one translator context per chapter in sequence; glossary `locked` terms are immutable; stop and ask when uncertain rather than guess a medical term.

### Setup (automated vs manual)

Automated by `scripts/setup.ps1`: install `uv` via winget → `uv sync` (Python 3.12 + locked deps) → pre-download Docling models → run self-test on a tiny bundled PDF.
Manual: (1) place your PDF in `books/<id>/source/`; (2) approve Claude Code's plugin/permission prompts the first time; (3) approve glossary terms; (4) *optional* install LibreOffice (winget) if you want rendered page-by-page visual comparison of DOCX vs PDF.

---

## 4. Risks and open points (honest list)

1. **Extraction quality on your actual books is unproven.** Docling vs marker (`fast`) will be compared on the sample chapter before committing.
2. **CPU-only speed** of Docling's layout/table models is unmeasured; will be benchmarked and reported.
3. **Token/usage cost:** translating a full textbook inside Claude Code is a large amount of model usage. The resume design lets you do it chapter by chapter over days.
4. **Vector figures with overlaid text** (labels drawn as PDF text on top of artwork) can be mistaken for body text. The figure-preservation skill will treat text inside a detected figure bbox as part of the image and exclude it from translation — to be tested on real pages.
5. **Complex tables** (merged cells, tables split across pages) are the most likely extraction failure; fallback is to embed the table region as an image *plus* flag it for manual review rather than silently mangle it.
6. **LLM review is advisory.** For clinical content a human neurosurgeon spot-check of each chapter's QA report remains necessary.
7. **Copyright:** translating a copyrighted textbook for personal study is one thing; distributing the Vietnamese edition needs the publisher's permission.

## 5. Phase 4 prototype scope (after your approval)

One sample chapter, end-to-end: import → Docling extract → figure crops + map → batches → sequential translation with a small approved glossary → QA checks → DOCX → validation report. Phase 5 tests on that output; Phase 6 fixes what breaks.
