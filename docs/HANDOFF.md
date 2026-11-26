# HANDOFF — Neurosurgery Translation Agent

Cập nhật: 2026-11-26. **File này mô tả mã hiện tại.** Nếu tài liệu khác mâu thuẫn với file này thì kiểm tra lại mã (xem mục 10).
Người dùng viết tiếng Việt: trả lời tiếng Việt, giữ nguyên tên lệnh và file.

## Kho GitHub (2026-11-26)

- Dự án nay là git repo (nhánh `main`), remote `origin`: https://github.com/nhattrinhtran2000-ctrl/Translator-Agent. Kho **công khai**.
- `.gitignore` dùng danh sách cho phép. **Không đưa lên** sách PDF, `books/`, `backups/`, `memory/`, chữ, hình hay bản dịch từ sách, `docs/COMPLETION-answer-key.json`, `docs/completion-evidence/`. Không dùng `git add -f`.
- Danh tính commit đặt riêng cho kho này, dùng email noreply của GitHub. Chỉ commit và push khi người dùng yêu cầu.

## Cập nhật: tách chương và bước kiểm trích xuất (2026-11-26, phiên sau Phase 3)

**Mục này thay thế mọi chỗ mâu thuẫn ở các mục bên dưới.** Kết quả theo từng tiêu chí: `COMPLETION-REPORT.md`
(tiêu chí chốt trước trong `COMPLETION-CRITERIA.md`, đáp án trong `COMPLETION-answer-key.json`).

- **Chưa được gọi là "hoàn chỉnh":** T1 chưa đạt (trong chương 1–21 của *Seven Aneurysms* không thấy bảng nào;
  cần một file khác có chương chứa bảng thật) và H3 chưa đạt (lần chạy đầu trên chương mới, bước kiểm sót lỗi ảnh
  Hình 13.1 dính chữ chú thích).
- Lệnh mới: `nsta split <spec.json>` (`src/nsta/split.py`; `nsta split-hints` in bookmark làm gợi ý),
  `nsta check <id>` (`src/nsta/extract_check.py`). `prepare` kết thúc bằng bước kiểm (mã thoát 2 nếu lỗi).
  `batch` chạy lại bước kiểm mỗi lần và **từ chối khi có lỗi; không có cờ bỏ qua**.
- Spec 21 chương: `splits/seven-aneurysms.split-spec.json` (khoảng trang PDF xác nhận bằng cách xem trang; do
  Claude lập, người dùng chưa soát). Phần II: ch10 44–46, ch11 47–51, ch12 52–54, ch13 55–57.
- Sách tách bằng lệnh có tên `ch<số khai báo>`; sách đã lập kế hoạch giữ nguyên tên (`ch2`, `ch457`).
- `extract.py`: gộp khung hình cùng một ảnh; gộp khung xếp chồng có chữ nhãn; thêm ảnh cỡ hình mà Docling bỏ sót;
  gom nhãn ô nằm cạnh ảnh; "Fig. N" cỡ nhỏ hơn thân bài là chú thích; ghép chú thích hai cột theo cỡ chữ; chú
  thích "(opposite)" nối với hình trang đối diện. `figures.py`: vùng ảnh không nới vào chú thích hay đầu trang.
- Chương 10–13 đã qua tách, trích xuất và kiểm trên bản sao; **chưa dịch** (chỉ chạy luồng kỹ thuật bằng bản dịch
  giả trong thư mục tạm). Chúng không còn là bằng chứng độc lập cho các luật vừa sửa theo chúng: chương mới tiếp
  theo có thể gặp lỗi bố cục khác. Ở lần chạy đầu, cả bốn chương đều trích xuất sai.
- Hai sách cũ: trích xuất lại trên bản sao cho `blocks.jsonl`, `figure_map.json`, manifest và ảnh đang dùng giống
  hệt; 0 batch bị retire. Trong `work/figures/` của dự án có ảnh cũ không còn được tham chiếu (7 và 3 file).
- Giới hạn của bước kiểm: không thấy hình chỉ gồm nét vector không có chú thích; bảng không có chú thích
  "Table N" mà bị bỏ sót chỉ lộ ra qua sai khác thân bài; không kiểm hàng/cột của bảng và việc ghép chú thích với
  hình khi một trang có nhiều hình; sách có OCR thì không so được chữ chú thích, thứ tự đọc, số trang, bảng.
  Số trang La Mã (phần đầu sách) còn lọt vào bản trích xuất; bước kiểm có báo.
- `roll`, `pitch`, `yaw` trong glossary vẫn gây cảnh báo nhầm; chưa sửa dòng đã duyệt.

## Cập nhật cuối ngày 2026-11-26: Phase 3 đóng với phạm vi thu gọn

**Mục này thay thế mọi chỗ mâu thuẫn trong phần còn lại của file** (trạng thái ở mục 0, số thuật ngữ, số test, danh sách việc chưa chạy). Các mục đó chưa được viết lại.

- "Phase 3" theo `PHASE-3-PROPOSAL.md`: đóng với phạm vi thu gọn, người dùng đồng ý. **Không phải hoàn thành toàn bộ đề xuất.**
- Hoãn: cờ lỗi OCR bằng từ vựng; công cụ kiểm biến thể thuật ngữ và quy tắc văn phong (làm khi việc sửa thuật ngữ trở nên tốn công); lệnh tách chương (viết khi sắp dịch phần tiếp theo, chốt số chương dùng để kiểm trước khi viết mã).
- Đã dịch phần I "The Tenets" của *Seven Aneurysms* (PDF chữ thật), book id `seven-aneurysms-s1`: 126/126 đơn vị, 22/22 batch, QA 0 lỗi và 22 cảnh báo (chưa rà từng cái), validate đạt. **Người dùng đã duyệt bản dịch này** và cho biết khá hài lòng với thời gian và chất lượng dịch. Không có lượt soát độc lập bằng agent.
- Chương CCF: QA 0 lỗi, 10 cảnh báo, validate đạt; 2 cảnh báo mới do `aneurysm` = "túi phình". Chưa sửa bản dịch. T1–T9 chưa được trả lời từng câu.
- Glossary: 194 mục, tất cả `approved` (duyệt gộp theo chỉ dẫn người dùng), không mục nào `locked`. `roll`, `pitch`, `yaw` dễ gây cảnh báo nhầm.
- Tách chương hiện làm bằng đoạn mã dùng một lần (`pymupdf insert_pdf` theo khoảng trang, PDF con ở `splits/`), rồi so từng trang với sách gốc: chữ, ảnh nhúng, số nét vector, ảnh render. **Chưa có lệnh `nsta`.**
- Mã đã sửa: `extract.py` (số trang, chú thích hai cột, hình gộp/nhiều ảnh, liên kết hình, thứ tự đọc, chỉ số dưới), `coverage.py` (số trang), `figures.py` (ảnh Word không đọc được, như JPEG CMYK, được render 300 DPI), `pipeline.py` (validate hình nhiều ảnh); test mới `tests/test_extract_layout.py`. `pytest` 44/44. Trên bản sao, `blocks.jsonl` của CCF không đổi sau khi sửa trích xuất; ảnh hình CCF không đổi sau khi sửa `figures.py`.
- `nsta prepare` nay đã chạy được trên PDF phần I.
- File DOCX phần I tên `..._ch2_vi.docx` vì `chapter_id` lấy số của hình đầu tiên.
- Sao lưu: `backups/2026-11-26_pre-extract-fix`, `..._pre-glossary-seven`, `..._pre-glossary-approval`; dữ liệu trích xuất lần đầu ở `backups/2026-11-26_seven-s1-first-extract`.
- Giới hạn: mới thử hai tài liệu; bảng thật chưa thử; bố cục khác có thể phát sinh lỗi trích xuất. Với chương mới, đối chiếu hình, chú thích và thứ tự đoạn **trước khi dịch** (kiểm tra độ phủ không phát hiện mất hình hay lẫn số trang).

## 0. Trạng thái

- Phase 1–4 (phân tích, kiến trúc, prototype) đã xong. Người dùng hài lòng với bản dịch chương mẫu.
- **Giai đoạn 1 (tính đúng đắn và độ tin cậy): đã làm xong, người dùng ĐÃ DUYỆT.** (Đây là đợt sửa lỗi sau kiểm toán, khác với "Phase 1" phân tích repo.)
- **Giai đoạn 2 trở đi: CHƯA làm và chưa được duyệt.** Không tự bắt đầu.
- Đây là prototype mới thử trên **một chương 8 trang** (Youmans & Winn, ch. 457, PDF "Microsoft: Print To PDF"), chưa phải agent hoàn chỉnh.

## 1. Kiến trúc hiện tại

- **Python (`nsta`)** xử lý file, kiểm tra, lưu trạng thái, dựng DOCX. Python **không gọi API mô hình ngôn ngữ nào** và không tự dịch.
- **Claude trong phiên Claude Code** là người dịch: đọc file yêu cầu, viết file JSON bản dịch, nộp bằng `nsta submit`. Đóng Claude Code thì không dịch được nội dung mới.
- Docling, RapidOCR chạy cục bộ trên CPU. Docling tải model từ mạng ở lần đầu.

```
PDF -> import -> extract (Docling: bố cục | PyMuPDF: text | RapidOCR: chữ vector) -> figures -> plan
    -> [batch -> Claude dịch -> submit/commit] lặp tuần tự -> qa -> build -> validate
```

| Module (`src/nsta/`) | Vai trò |
|---|---|
| `cli.py` | Toàn bộ lệnh `nsta` |
| `extract.py` | `import_pdf`; Docling chỉ cho bố cục, thứ tự đọc, bảng; text lấy từ lớp text; phát hiện chữ vector rồi OCR; gộp đoạn qua cột/trang; dòng trong bảng; cảnh báo OCR; `run_extract` |
| `ids.py` | `assign_ids`: ID khối tính từ loại và nội dung |
| `store.py` | Giao thức commit; `committed_translations` là đường đọc bản dịch duy nhất |
| `pipeline.py` | `plan`/`sync`, `status`, `next_batch`, `submit`, `assemble`, `run_qa`, `build`, `validate_docx`; luật dịch `RULES` |
| `coverage.py` | `check_coverage`: so lớp text của PDF với các khối |
| `migrate.py` | `migrate_v1`: chuyển sách định dạng cũ |
| `figures.py` | `extract_figures`: tách hình, ghi `figure_map.json` |
| `verify.py` | `cross_check`, `make_sheets`, `apply_corrections` cho dòng OCR |
| `qa.py` | Số liệu, số hình, viết tắt, số câu/câu trùng, thuật ngữ, thiếu đơn vị |
| `glossary.py` | Đọc/ghi CSV, chọn thuật ngữ cho batch, kiểm tra, `mine_candidates` (còn nhiễu) |
| `tm.py` | Translation memory bằng SQLite + rapidfuzz |
| `docx_build.py` | DOCX bằng `python-docx` |
| `util.py` | Ghi file nguyên tử, JSON/JSONL, mã băm, làm sạch chữ, log |

Ngoài mã: `AGENTS.md` (quy tắc, được nạp qua `CLAUDE.md`), `skills/` (8 file hướng dẫn), `agents/` (2 file prompt, **chưa từng chạy** như agent riêng), `tests/`, `scripts/setup.ps1` (**chưa chạy thử**).

### Dữ liệu một sách (`books/<book>/`)

| Đường dẫn | Nội dung |
|---|---|
| `source/book.pdf` | PDF gốc, chỉ đọc. Không sửa |
| `state/manifest.json` | Phiên bản 2: batch, mã băm, trạng thái, commit; `retired`. **Nguồn chân lý về trạng thái** |
| `state/progress.log`, `state/import.json` | Nhật ký, thông tin PDF |
| `state/legacy_v1/` | Bản định dạng cũ trước khi chuyển đổi |
| `work/blocks.jsonl`, `work/docling.json` | Các khối đã trích; cache bố cục |
| `work/batches/*.request.json` | Yêu cầu dịch, có `src_hash` |
| `work/commits/*.json` | **Bản dịch đã commit. Không sửa tay** |
| `work/translated/` | Bản dịch định dạng cũ, giữ để lưu; **không còn được đọc** khi ghép |
| `work/extract_stats.json`, `work/coverage.json` | Cảnh báo trích xuất, kết quả độ phủ |
| `work/ocr_lines.json`, `ocr_corrections.json`, `ocr_verified.json`, `ocr_sheets/` | Kiểm chứng OCR |
| `work/figures/`, `work/figure_map.json` | Hình và bảng ánh xạ |
| `out/` | DOCX, Markdown, `qa_report.*`, `docx_validation.json`, `figure_map.json` |

Dùng chung: `glossary/neurosurgery_en_vi.csv`, `memory/translation_memory.sqlite`.

## 2. Thay đổi trong Giai đoạn 1

| # | Thay đổi |
|---|---|
| 1 | Chỉ ghép bản dịch đã commit, kiểm tra lại mỗi lần đọc: trạng thái, mã băm, sha256 file kết quả, đủ đơn vị |
| 2 | ID khối tính từ nội dung, không theo thứ tự, trang hay tọa độ. Khối giống hệt nhau có hậu tố `-2`, `-3` (hình dùng số hình, hoặc trang và vùng) |
| 3 | Nguồn đổi thì batch bị đưa vào `retired` (file vẫn giữ) và phần đó thành batch mới `pending`; batch không đổi giữ `completed`. Số batch không dùng lại |
| 4 | Dòng trong khung bảng thuộc về bảng, không thành đoạn trùng; ô gộp không lặp chữ. Sửa thêm: QA xét thiếu theo từng ô; ô DOCX có chỉ số trên dòng thật; Markdown có bảng |
| 5 | Cảnh báo `ocr_empty`, `ocr_suspect_short`, `ocr_low_confidence`, `ocr_ignored_mark`, `ocr_line_excluded`, `table_text_not_in_cells` |
| 6 | Độ phủ: lỗi chặn `missing_text`, `missing_numbers`, `table_duplicate`; cảnh báo `repeated_block` |
| 7 | `ocr-sheets` mặc định hiện **mọi** dòng OCR |
| + | Lệnh `migrate`; `build` có lỗi thì không ghi gì; `--force` tạo `_DRAFT`; chuyển đổi bị ngắt có thể chạy lại |

**Commit:** batch chỉ thành `completed` khi (1) có yêu cầu `nsta batch` đúng mã băm nguồn hiện tại; (2) đủ mọi đơn vị và qua kiểm tra số, marker; (3) nguồn vẫn khớp ngay trước khi ghi; (4) file mới trong `work/commits/` được ghi và đọc lại đúng; (5) manifest ghi trạng thái và sha256 rồi được đọc lại. Translation memory và hàng đợi thuật ngữ chỉ cập nhật sau commit.

**Tự đồng bộ:** `status`, `batch`, `submit`, `qa`, `build`, `validate` lập lại kế hoạch theo nguồn hiện tại trước khi làm; `extract` làm vậy sau khi trích xuất (nếu sách đã có manifest). Không bước nào tự nâng một batch thành `completed`.

## 3. Cách chạy (PowerShell)

### 3.1 Chuẩn bị mỗi cửa sổ terminal

```powershell
cd "<thư-mục-dự-án>"
```
```powershell
$env:PYTHONIOENCODING = "utf-8"
```
```powershell
$env:HF_HUB_DISABLE_SYMLINKS_WARNING = "1"
```

Gọi lệnh bằng `uv run nsta ...` hoặc `.venv\Scripts\nsta.exe ...`. Nếu không thấy `uv`: `%LOCALAPPDATA%\Microsoft\WinGet\Packages\astral-sh.uv_Microsoft.Winget.Source_8wekyb3d8bbwe`. Lệnh phải chạy từ thư mục dự án (hoặc dùng `nsta --root <thư mục> ...`).

### 3.2 Sách mới — đúng thứ tự

Thay `<book>` bằng mã sách.

**Bước 1. Nhập, trích xuất, tách hình, lập kế hoạch**
```powershell
uv run nsta import "<file>.pdf" --book <book>
```
```powershell
uv run nsta extract <book>
```
```powershell
uv run nsta figures <book>
```
```powershell
uv run nsta plan <book>
```
Có lệnh gộp `nsta prepare "<file>.pdf" --book <book>` nhưng **lệnh này chưa từng chạy thử**. Đường chạy bốn lệnh trên cho một sách hoàn toàn mới cũng **chưa chạy trọn bằng mã Giai đoạn 1**: nghiệm thu chạy lại `extract` trên chương đã có.

**Bước 2. Xử lý cảnh báo trích xuất.** Đọc `work/extract_stats.json` (mục `warnings`) và `work/coverage.json`. Giải quyết mọi lỗi độ phủ.

**Bước 3. Kiểm chứng OCR (nếu có dòng OCR). Làm XONG TRƯỚC KHI DỊCH**, vì sửa chữ nguồn sau khi dịch sẽ làm batch liên quan phải dịch lại.
```powershell
uv run nsta ocr-sheets <book>
```
Xem **tất cả** các tờ trong `work/ocr_sheets/` (mỗi lần chạy lệnh này, các tờ cũ bị xóa và tạo lại). Tạo file JSON `{"<line_id>": "chữ đã sửa", "<line_id>": ""}`; chuỗi rỗng nghĩa là đã xem và đúng.
```powershell
uv run nsta ocr-apply <book> corrections.json
```
```powershell
uv run nsta extract <book>
```
Phải chạy lại `extract` thì sửa chữa và dấu đã kiểm chứng mới có hiệu lực (hình, kế hoạch và độ phủ tự cập nhật). Chuỗi rỗng **không** xóa một sửa chữa đã lưu trước đó.
Tùy chọn: `nsta ocr-check <book>` (đọc OCR lần hai; lần đo gần nhất mất khoảng 8 phút cho 72 dòng) và `ocr-sheets --only-flagged` / `--only-unverified`. **Không dùng `--only-flagged` thay cho việc xem hết:** `ocr-check` đã bỏ sót 3/5 lỗi đã biết.

**Bước 4. Dịch tuần tự, lặp đến khi hết batch**
```powershell
uv run nsta batch <book>
```
Yêu cầu được in ra và lưu tại `work/batches/<batch_id>.request.json` (không cần chuyển hướng `>`). Claude dịch và viết file `{"translations": {"<unit_id>": "..."}, "new_terms": [{"en": "", "vi": "", "note": ""}]}`.
```powershell
uv run nsta submit <book> <batch_id> translation.json
```
- File JSON phải là **UTF-8 không BOM** (mã đọc bằng `utf-8`; có BOM thì lỗi). Áp dụng cả cho file `ocr-apply`.
- `committed: true` là xong. Bị từ chối thì sửa đúng đơn vị được nêu và nộp lại.
- Lỗi `stale_request`: chạy `nsta batch <book> --id <batch_id>` rồi dịch theo yêu cầu mới.
- Lỗi `source_changed`: batch đã bị loại; chạy `nsta batch` để lấy batch mới.
- Quan sát trong phiên cũ: đọc file dài bằng công cụ Read có thể bị thay bằng bản tóm tắt. Với văn bản cần dịch, dùng đầu ra đầy đủ của lệnh.

**Bước 5. Kiểm tra và xuất**
```powershell
uv run nsta qa <book>
```
```powershell
uv run nsta build <book>
```
```powershell
uv run nsta validate <book>
```
- `build` tự chạy QA. Có lỗi chặn thì **không ghi gì**; DOCX cũ trong `out/` vẫn còn và được báo là đã cũ.
- `build --force` tạo `_DRAFT.docx`, chỗ thiếu ghi `[CHƯA DỊCH: id]`. `validate` chỉ kiểm tra file không phải nháp.
- Chương chỉ coi là xong khi `qa` 0 lỗi **và** `validate` đạt, rồi người có chuyên môn đọc lại.

### 3.3 Làm tiếp, sửa bản dịch, sách cũ

```powershell
uv run nsta status <book>
```
Sau đó tiếp tục `batch` → `submit`. Chỉ batch `pending` được phát ra.

- **Sửa một bản dịch đã commit:** `nsta batch <book> --id <batch_id>`, sửa, rồi `submit` lại (file kết quả cũ không bị ghi đè). Không sửa tay `work/commits/` hay manifest: làm vậy batch trở về `pending`.
- **Sách định dạng cũ:** chạy `nsta migrate <book>` một lần. Batch thiếu bằng chứng khớp nguồn sẽ ở `pending`.

### 3.4 Glossary

```powershell
uv run nsta glossary-mine <book>
```
```powershell
uv run nsta glossary-add "<en>" "<vi>" --category anatomy
```
- Claude chỉ được thêm `proposed`; `approved`/`locked` là quyết định của người dùng. Mã **không** ngăn việc này, đây là quy tắc.
- **Cẩn thận:** `glossary-add` cho một thuật ngữ đã có sẽ **thay cả dòng**, mặc định về `proposed`.
- `new_terms` khi `submit` được nối vào `glossary/pending_new_terms.jsonl`. **Chưa có lệnh gộp** file này vào CSV.
- Mã chỉ **chặn** khi dùng sai thuật ngữ `locked`; `approved` và `proposed` chỉ cảnh báo.

## 4. Chương mẫu hiện tại (`books/carotid-cavernous-fistula/`)

- Manifest v2: **9/9 batch `completed`** (`ch457-b01..b09`), 0 `retired`; số batch kế tiếp là 10. **50/50 đơn vị**.
- QA gần nhất: **0 lỗi, 8 cảnh báo**; độ phủ lớp text **621/621**.
  - 4 thuật ngữ: *inferior ophthalmic vein* (do câu gốc viết gộp), *true CCF*, *dense packing*, *particle embolization*.
  - 1 thứ tự số trích dẫn đi lùi (6→3, 16→9, 33→19, 45→22, 37→32): chưa đối chiếu với bản gốc.
  - 3 `ocr_low_confidence` (score 0,60) ở tài liệu tham khảo trang 7–8, nơi dấu phẩy được đoán theo hình dạng.
- 72 dòng OCR đang mang dấu đã kiểm chứng từ phiên prototype (do Claude đối chiếu, không phải bác sĩ); trong đó có 5 sửa tay.
- **DOCX người dùng đã duyệt:** `out/carotid-cavernous-fistula_ch457_vi.docx`. Giai đoạn 1 không ghi lại file này; `validate` trên chính nó đạt. **Chạy `nsta build` sẽ ghi đè file** (nghiệm thu cho thấy bản dựng lại giống về đoạn văn và ảnh); bản gốc có trong backup.
- Glossary: **101 thuật ngữ, tất cả `approved`** theo quyết định của người dùng, không có `locked`. "first-line therapy" = "liệu pháp đầu tay".
- Việc dịch còn mở: chú thích Hình 457.6 còn "cách tiếp cận **hàng đầu**" (nguồn là *first-line approach*; người dùng chưa quyết định sửa); 27 tài liệu tham khảo chưa so cả chuỗi với trang gốc ("Holland LJ, Mitchell Ranzcr K" đáng ngờ); **chưa có review độc lập**; chưa có bác sĩ soát từng câu được ghi nhận; in nghiêng/in đậm trong thân bài bị mất.
- Hình: 6 hình có caption, cộng 3 icon trang trí không chèn. Cả 9 vùng được **dựng ở 300 DPI**.
  `work/figures/` có **12 file**: 9 file cũ không đổi nội dung, và 3 file `decor-<mã>.png` do bước trích xuất lại của Giai đoạn 1 tạo theo ID mới
  (giống hệt từng byte 3 file `decor-01..03.png`; `figure_map.json` trỏ tới tên mới). `PHASE-1-FIX-REPORT.md` **ghi thiếu** 3 file mới này.

## 5. Kiểm thử và nghiệm thu Giai đoạn 1 (2026-11-26)

- `pytest`: **40/40 đạt** (10 cũ + 30 mới), chạy lại khi viết file này. Unit test không dùng Docling hay model OCR thật.
```powershell
uv run python -m pytest -q
```
- Nghiệm thu trên bản sao dữ liệu thật, bằng mã trong dự án: **30/30 đạt**.

| Thử nghiệm | Kết quả |
|---|---|
| A: mọi batch về `pending` | Không ghi DOCX, không ghép bản dịch cũ, không batch nào tự lên `completed` (QA 52 lỗi, 0/50) |
| B1, B2, B3: chèn khối (đầu chương, điểm chèn của kiểm toán, heading trùng chữ) | 0 ghép sai; 9 batch cũ giữ nguyên; chỉ đơn vị mới chờ dịch; build bị chặn |
| Bảng 4×3 giả lập, Docling thật | Đúng thứ tự, đủ ô, không trùng; DOCX hợp lệ (nội dung dịch giả) |
| Chương 8 trang, xóa cache Docling | 87 khối, 50/50, 9/9, 0 lỗi; 6 hình và caption không đổi; 84/84 đoạn và 6/6 ảnh giống DOCX đã duyệt |
| Bỏ sửa OCR rồi trích lại (nguồn đổi thật) | Chỉ `b01`, `b04` bị loại; 17 đơn vị chờ dịch; 0 ghép sai |

Script nghiệm thu `scenarios.py` nằm trong thư mục tạm của phiên, **không thuộc dự án** và có thể đã bị dọn.

**Lệnh đã chạy qua CLI với mã Giai đoạn 1:** `migrate`, `extract`, `status`, `qa`, `build` (trên bản sao), `validate`.
**Mới chạy qua hàm Python trong test/nghiệm thu:** `import`, `figures`, `plan`, `batch`, `submit`, `ocr-sheets`.
**Chưa chạy lại với mã Giai đoạn 1:** `prepare` (chưa từng chạy), `ocr-check`, `ocr-apply` (lệnh), `glossary-mine`, `glossary-add`. Áp sửa chữa OCR qua `extract` có được kiểm chứng.

## 6. Hạn chế còn tồn tại

### OCR chưa xác minh
- Dòng OCR chưa kiểm chứng **chỉ là cảnh báo**, `build` vẫn chạy. Biến thành lỗi chặn **chưa được làm và chưa được duyệt**. Vì vậy sách mới phải tự thực hiện bước 3.
- Dấu `verified` chỉ ghi rằng ai đó đã đánh dấu; mã không biết người đó có xem thật hay không.
- Cảnh báo không bắt được lỗi nhỏ (mất 1–2 ký tự như `lquid`). Ngưỡng "quá ngắn" (0,7 ký tự mỗi nét) chỉ hiệu chỉnh trên một chương.
- Dấu chấm, phẩy, gạch rất nhỏ được **đoán theo hình dạng**, không OCR.
- Độ phủ **chỉ thấy lớp text**. Chữ vector không được phát hiện (ví dụ nét lớn hơn 14 pt) thì không có cảnh báo. Đoạn dưới 3 ký tự chỉ được đếm theo chữ số trên cả tài liệu. Chữ trong vùng hình và đầu/chân trang bị loại trừ.

### Bảng phức tạp
- Mới thử bảng giả lập đơn giản 4×3. **Chưa thử bảng sách thật**, bảng vắt qua trang, bảng lồng, bảng không kẻ khung.
- Chữ trong ô lấy từ **Docling**, không qua cơ chế lớp text + OCR; chữ vector trong ô chỉ được cảnh báo `table_text_not_in_cells`, không tự thêm vào ô.
- Ô gộp: chỉ có unit test; DOCX **không gộp ô** (chữ ở ô đầu, các ô còn lại trống).
- Docling có thể phát hiện sai khung bảng.

### Chạy song song
- **Không có khóa.** Hai tiến trình hay hai phiên Claude Code cùng làm một sách có thể ghi đè manifest của nhau. Mỗi sách chỉ một phiên, một lệnh tại một thời điểm. Glossary, TM và hàng đợi thuật ngữ dùng chung giữa các sách.
- Dịch luôn tuần tự theo quy tắc dự án.

### Khác
- Đổi glossary, luật dịch hay model **không** đánh dấu dịch lại; chỉ nguồn đổi mới làm vậy.
- Khối giống hệt nhau có thể đổi hậu tố cho nhau (chỉ nhận bản dịch của cùng câu nguồn). Khối đổi loại (đoạn văn thành gạch đầu dòng) phải dịch lại.
- Translation memory có thể gợi ý từ nguồn cũ; trong 9 batch của prototype nó không đưa ra gợi ý nào.
- Ngưỡng bố cục 2 cột, lề và đầu/chân trang trong `extract.py` đang **cố định theo file mẫu**.
- Nhánh sao chép nguyên byte ảnh gốc trong `figures.py` chưa từng chạy trên dữ liệu thật.
- `plugin.json` **không qua** `claude plugin validate` (mục `agents` phải trỏ tới file `.md`; còn thiếu LICENSE nếu đăng lên danh mục). Plugin chưa từng cài thử.
- `scripts/setup.ps1` chưa chạy. Dự án **không phải git repo**. `util.clean_text`, `util.dehyphenate` không được dùng trong luồng chạy.

## 7. Chưa làm — Giai đoạn 2 trở đi (đều cần người dùng duyệt)

Theo phương án trong `PDF-TOKEN-AUDIT-2026-11-26.md` (ở đó "đợt 2, 3, 4"):

| Đợt | Nội dung chưa làm |
|---|---|
| 2 — giảm token | Gửi luật một lần; glossary chỉ gửi mục mới; bỏ `previous_context` khi cùng phiên; gửi dàn ý/toàn văn chương một lần; lệnh "nộp và lấy batch kế"; lệnh gộp chuẩn bị và kết thúc chương; tắt log thư viện; `glossary-merge`; `usage-report` |
| 3 — OCR | Cờ bằng từ vựng và quy tắc dấu gạch; đánh giá lại `cross_check` (chậm và bỏ sót) |
| 4 — kiểm chứng | Chương thứ hai; so A/B chất lượng khi giảm ngữ cảnh; chạy review độc lập; đo token thật |

Chưa làm và không nằm trong đợt nào được duyệt: **tự tách chương từ cả cuốn** (không có mã); chặn OCR chưa xác minh; khóa chống chạy song song; kiểm thử bảng thật; engine Marker; review ngữ nghĩa tự động; chạy độc lập bằng Claude API (chỉ có đề xuất trong `ARCHITECTURE-REVIEW-2026-11-26.md`); sửa `plugin.json`.

Ghi chú token (đo trước Giai đoạn 1, xem báo cáo kiểm toán): phiên dài là nguồn tốn chính; phiên mới bắt đầu khoảng 73 nghìn token. Việc áp dụng ngay không cần mã: dùng phiên riêng để dịch, không gỡ lỗi trong phiên dịch, mở phiên mới sau khi nghỉ dài. Thời gian và mức tiêu hao Pro cho sách 500 trang **chưa được đo**.

## 8. Backup

`backups/2026-11-26_pre-phase1/` (85 file, dự án trước Giai đoạn 1, trừ `.venv` và cache) và `backups/2026-11-26_pre-phase1.sha256.json`. Không xóa. Glossary trước lần gộp: `glossary/neurosurgery_en_vi.before-merge.csv`; danh sách chờ cũ: `glossary/pending_new_terms.merged-2026-11-26.jsonl`.

## 9. Việc đầu tiên của phiên mới

1. Đọc file này và `docs/PHASE-1-FIX-REPORT.md`.
2. Chạy `uv run nsta status carotid-cavernous-fistula` (kỳ vọng 9/9 `completed`).
3. Hỏi người dùng muốn làm gì tiếp. Không tự bắt đầu Giai đoạn 2.

## 10. Tài liệu khác và chỗ đã lỗi thời

| File | Dùng để | Lưu ý |
|---|---|---|
| `docs/PHASE-1-FIX-REPORT.md` | Chi tiết Giai đoạn 1 | Hiện hành. Báo cáo ghi "chờ duyệt"; nay **đã duyệt** |
| `docs/PDF-TOKEN-AUDIT-2026-11-26.md` | Số liệu token, phương án các đợt sau | Mô tả mã **trước** Giai đoạn 1: lỗi chạy tiếp và bảng đã sửa; số dòng mã đã đổi |
| `docs/ARCHITECTURE-REVIEW-2026-11-26.md` | Cơ chế dịch, phương án API, giá tại ngày tra | Mục lỗi chạy tiếp đã sửa |
| `docs/PHASE-4-FINDINGS.md` | Kết quả prototype | Lịch sử: số test, trạng thái batch, glossary đã khác |
| `docs/PHASE-1-3_ANALYSIS_AND_ARCHITECTURE.md` | Phân tích repo, thiết kế ban đầu | **Có chức năng chỉ là thiết kế** (`needs_recheck`, Marker, tách chương, một số kiểm tra QA) |
| `AGENTS.md` | Quy tắc bắt buộc | Chỗ chưa khớp mã: khối "Workflow" dùng `prepare` (chưa chạy thử) và thiếu `migrate`, `ocr-apply` + `extract`; quy tắc 6 coi `approved` là bắt buộc nhưng mã chỉ cảnh báo; câu "figures preserved byte-for-byte" chỉ đúng giữa file hình đã tạo và DOCX |
| `skills/figure-preservation` | Hướng dẫn hình | Nhánh ảnh gốc chưa được kiểm chứng |
| `skills/translation-reviewer`, `agents/` | Hướng dẫn review và dịch | Review độc lập chưa từng chạy |
| `README.md` | Giới thiệu | Chưa dẫn tới file này; nhắc `setup.ps1` chưa chạy thử |

Các chỗ ở bảng này được **ghi nhận, chưa sửa** (người dùng yêu cầu chỉ cập nhật HANDOFF).
