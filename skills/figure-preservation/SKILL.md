---
name: figure-preservation
description: Extract original figures exactly as they appear and keep the page/figure/caption mapping. Use when figures are extracted or verified, or when a figure is missing or mis-numbered.
---

# figure-preservation

`uv run nsta figures <id>` writes `work/figures/<fig_id>.png|jpg` and `work/figure_map.json`.

- Region = Docling box united with every embedded raster touching it, so composite panels are never cropped.
- The region is not allowed to grow into the running head, nor into its own caption on the same page (rotated or
  tiled images report boxes larger than what they paint).
- Picture boxes are corrected from the PDF: several boxes on one image are joined; boxes stacked in one column with
  drawing lettering between them are joined; lone panel letters beside a picture are included; figure-sized images
  the layout model missed are added. A "(opposite)" caption is linked to the picture on the facing page.
- A region that is exactly one raster -> the original image bytes are copied unchanged; anything else -> the page
  region is rendered at 300 DPI (pixel-for-pixel what the reader sees).
- Each map entry: fig_id, label, pdf_page, bbox, method, sha256, size, caption block, caption_en, caption_vi.
- Decorative pictures (video icons, logos) have no caption: kept in the map as `decorative`, not inserted.
- Text inside a figure is part of the image: never OCR'd, never translated.
- Verification: open each figure and compare with the PDF page; `nsta validate` compares the sha256 of every image
  embedded in the DOCX with the map, and checks order and caption numbering.
