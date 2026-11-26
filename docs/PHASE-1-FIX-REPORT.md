# Giai đoạn 1 — Sửa tính đúng đắn và độ tin cậy

Trạng thái: **đã xong, chờ bạn duyệt**. Chưa làm gì của giai đoạn 2: không tối ưu token, không đổi model hay kiến trúc, không tách chương. `plugin.json` giữ nguyên. Không cài thêm thư viện.

## 1. Backup

- `backups/2026-11-26_pre-phase1/`: 85 file (toàn bộ dự án, trừ `.venv` và cache), đã đối chiếu mã băm khi tạo và sau khi làm xong.
- `backups/2026-11-26_pre-phase1.sha256.json`: mã băm từng file.
- Khôi phục: chép nội dung thư mục backup đè lên dự án, rồi xóa 5 file mã mới ở mục 2. Hãy nhờ em làm nếu cần.

## 2. File đã thay đổi

| File | Loại | Nội dung |
|---|---|---|
| `src/nsta/ids.py` | mới | ID khối tính từ nội dung (`assign_ids`) |
| `src/nsta/store.py` | mới | Giao thức commit; `committed_translations` là đường đọc bản dịch duy nhất |
| `src/nsta/coverage.py` | mới | Kiểm tra độ phủ PDF so với block |
| `src/nsta/migrate.py` | mới | Chuyển sách định dạng cũ (`nsta migrate`) |
| `src/nsta/pipeline.py` | sửa | `plan`, `sync`, `status`, `next_batch`, `submit`, `assemble`, `run_qa`, `build`, `validate_docx` |
| `src/nsta/extract.py` | sửa | Dòng trong bảng, ô gộp, cảnh báo OCR, ID mới, `run_extract` tự chạy lại hình, độ phủ và plan |
| `src/nsta/verify.py` | sửa | `make_sheets` mặc định hiện mọi dòng |
| `src/nsta/qa.py` | sửa | Xét "thiếu bản dịch" theo đơn vị dịch (gồm từng ô bảng) |
| `src/nsta/docx_build.py` | sửa | Ô bảng có chỉ số trên dòng thật, không còn chữ `[[SUP]]` |
| `src/nsta/cli.py` | sửa | `migrate`; `ocr-sheets --only-flagged / --only-unverified`; chặn `validate` khi chưa có DOCX |
| `tests/test_phase1.py` | mới | 30 test |
| `AGENTS.md`, 3 file `SKILL.md` | sửa | Hướng dẫn khớp hành vi mới |

Tổng cộng 15 file mã, test và hướng dẫn. Ngoài ra có file báo cáo này và một mục thêm vào `docs/HANDOFF.md`.

**Dữ liệu chương mẫu (`books/carotid-cavernous-fistula/`)**
- Sửa: `state/manifest.json`, `state/progress.log`, `work/blocks.jsonl` (ID mới), `work/figure_map.json`, `work/ocr_lines.json`, `work/extract_stats.json`, `out/qa_report.*`, `out/docx_validation.json`.
- Thêm: 9 file `work/commits/`, `state/legacy_v1/` (bản cũ), `work/coverage.json`.
- `work/ocr_lines.json` được tạo lại nên không còn các trường của lần `ocr-check` cũ. Bản cũ có trong backup.
- **Không đổi:** PDF nguồn, 9 file trong `work/translated/`, 9 file hình, `ocr_corrections.json`, `ocr_verified.json`, glossary và **DOCX bạn đã duyệt**. Không file gốc nào bị xóa.

## 3. Bảy yêu cầu

| # | Cách làm |
|---|---|
| 1. Chỉ ghép bản đã commit và khớp hash | `assemble` chỉ đọc qua `committed_translations`, kiểm tra lại mỗi lần: trạng thái, mã băm từng đơn vị và cả batch, file kết quả còn tồn tại, sha256 chưa bị sửa, đủ mọi đơn vị. File lạ trong `translated/` bị bỏ qua |
| 2. ID ổn định | ID = băm của loại khối + nội dung; không dùng số thứ tự, trang hay tọa độ. Chỉ các khối **giống hệt nhau** được phân biệt bằng hậu tố `-2`, `-3`. Hình có caption dùng số hình; icon không caption dùng trang và vùng |
| 3. Nguồn đổi thì dịch lại | `plan` giữ nguyên batch không đổi. Batch có đơn vị đổi hoặc mất bị đưa vào `retired` (file vẫn còn trên đĩa) và chỉ phần đó được chia lại. Chạy tự động trong `status`, `batch`, `submit`, `qa`, `build`, `validate`, `extract` |
| 4. Bảng | `extract_blocks`: dòng có tâm nằm trong khung bảng thuộc về bảng, không thành dòng mồ côi. Ô gộp chỉ giữ chữ ở vị trí đầu |
| 5. Cảnh báo OCR | `ocr_empty`, `ocr_suspect_short`, `ocr_low_confidence`, `ocr_ignored_mark`, `ocr_line_excluded`, `table_text_not_in_cells`. Ghi vào `extract_stats.json` và báo cáo QA. Dòng OCR rỗng vẫn hiện trong `ocr-sheets` và nhận được bản sửa tay |
| 6. Độ phủ | Đọc lại lớp text của PDF, không dựa vào mã ghép dòng. **Lỗi chặn:** `missing_text`, `missing_numbers`, `table_duplicate`. Cảnh báo: `repeated_block` |
| 7. `ocr-sheets` | Mặc định hiện **mọi** dòng, kèm nhãn trạng thái; lọc là tùy chọn |

### Cơ chế commit

Batch chỉ thành `completed` khi qua đủ các bước theo thứ tự:
1. Có yêu cầu dịch (`nsta batch`) đúng mã băm nguồn hiện tại.
2. Đủ mọi đơn vị, qua kiểm tra số liệu và marker.
3. Xem lại nguồn ngay trước khi ghi.
4. Ghi file mới trong `work/commits/` (tên theo nội dung, không ghi đè bản trước) và đọc lại đúng.
5. Manifest ghi trạng thái và sha256, rồi được đọc lại. **Đây là điểm commit.**

Translation memory và hàng đợi thuật ngữ chỉ được cập nhật sau commit. Lỗi ở bước ghi thì batch vẫn là `pending`, và lần chạy tiếp chỉ làm lại batch đó. Bản lưu là file JSON và manifest, không thêm cơ sở dữ liệu.

## 4. Test và kết quả thực tế

Trình tự: phát triển trên **bản sao** → test trên bản sao → áp vào dự án (chỉ sau khi xác nhận không file nào bị đổi từ lúc backup) → chạy lại bằng mã trong dự án.

### 4.1 Unit test: `pytest` — 40/40 đạt (10 cũ + 30 mới)

Test mới dùng bản dịch giả `"VI " + câu nguồn`, nên ghép lệch một khối là bị phát hiện. Phủ: ID ổn định; commit đủ và không đủ; ghi file kết quả lỗi; ghi manifest lỗi; yêu cầu cũ; file commit bị sửa hoặc xóa; không ghi đè; A; B (3 kiểu chèn); nguồn đổi; chuyển đổi (gồm bị ngắt giữa chừng và nguồn đã đổi); bảng; ô gộp; 6 loại tình huống OCR và độ phủ; `ocr-sheets`. Các test này không chạy Docling hay model OCR thật.

### 4.2 Nghiệm thu: 30/30 đạt (chạy trên bản sao dữ liệu thật, bằng mã trong dự án)

| Thử nghiệm | Trước (bản kiểm toán) | Sau |
|---|---|---|
| **A**: 9 batch về `pending` | QA 0 lỗi, vẫn xuất DOCX | QA 52 lỗi, 0/50 đơn vị được ghép, **không ghi DOCX**, không batch nào tự lên lại `completed` |
| **B1**: chèn khối ở đầu chương | — | 9 batch cũ giữ `completed`, 50 bản dịch gắn đúng, **0 sai**; chỉ batch mới `b10` (1 đơn vị) chờ dịch; build bị chặn |
| **B2**: đúng điểm chèn của bản kiểm toán | 13 khối nhận nhầm mà không bị lỗi chặn | **0 sai**, kết quả như B1 |
| **B3**: chèn heading trùng chữ với heading có sẵn | — | **0 sai**, chỉ 1 đơn vị chờ dịch |
| **Bảng 4×3**, Docling thật | 7 đoạn trùng, sai thứ tự | Đúng thứ tự heading → đoạn → bảng → đoạn; đủ ô; không trùng; độ phủ 9/9; DOCX hợp lệ, đúng thứ tự (nội dung ô dùng bản dịch giả) |
| **Chương 8 trang**, xóa cache Docling | — | 87 khối; **50/50 đơn vị, 9/9 batch**, không batch nào bị loại; QA 0 lỗi; độ phủ lớp text 621/621 |
| Hình và caption | — | 6/6: số hình, hash ảnh, trang, caption tiếng Anh không đổi |
| So với DOCX bạn đã duyệt | — | **84/84 đoạn giống** (kiểu, chữ Việt, chỉ số trên dòng); **6/6 ảnh trùng hash** |
| **Nguồn đổi thật**: bỏ các sửa OCR rồi trích xuất lại | — | Chỉ `b01` và `b04` bị loại, 7/9 giữ nguyên, 17 đơn vị chờ dịch, 0 ghép sai, build bị chặn |
| `ocr-sheets` | mặc định hiện 0/72 ở chương này | 72/72 |

### 4.3 Trên dữ liệu thật

- `nsta migrate`: **9/9 batch được mang sang**, mỗi batch có đủ bằng chứng (mã băm cũ khớp nguồn, file yêu cầu khớp, bản dịch đủ). Riêng `b01`, file yêu cầu chỉ lệch một ký tự điều khiển `\x07`.
- Sau đó `extract`, `status`, `qa`: 9/9 `completed`, 50/50, **0 lỗi, 8 cảnh báo**.
- `nsta validate` trên **chính file DOCX đã duyệt** (không build lại): đạt.
- 50/50 bản dịch đã commit giống hệt bản trước khi sửa, theo đúng câu nguồn.

8 cảnh báo gồm: 5 cảnh báo đã có từ trước (4 thuật ngữ, 1 thứ tự trích dẫn) và **3 `ocr_low_confidence` mới** ở trang 7-8, thuộc phần tài liệu tham khảo, nơi dấu phẩy được đoán theo hình dạng.

## 5. Lỗi phát hiện thêm trong lúc sửa

- Chương có bảng **luôn bị QA chặn**, vì kiểm tra thiếu bản dịch theo khối trong khi bảng dịch theo ô. Đã sửa.
- Ô bảng ghi nguyên chữ `[[SUP]]` vào DOCX; bản Markdown bỏ mất bảng. Đã sửa.
- `build --force` khi thiếu bản dịch sẽ bị sập (suy từ mã). Giờ tạo file `_DRAFT` có đánh dấu chỗ chưa dịch.
- Mã độ phủ em mới viết ban đầu nối liền các ô (`48` và `91%` thành `4891`). Test phát hiện, đã sửa.
- Khi tự soát: chuyển đổi bị ngắt giữa chừng bị coi là đã xong; dòng OCR bị loại vào đầu/chân trang hay vùng hình không có cảnh báo. Đã sửa và thêm test.

## 6. Thay đổi hành vi bạn cần biết

- Trạng thái batch là `pending` hoặc `completed`.
- Phải chạy `nsta batch` trước `nsta submit`. Muốn sửa một bản dịch: `nsta batch <id> --id <batch>` rồi `submit` lại. Sửa tay file trong `work/commits/` làm batch đó trở về `pending`.
- Sách định dạng cũ phải `nsta migrate` một lần; trước đó các lệnh đọc trạng thái và `extract` từ chối chạy.
- `build` có lỗi thì không ghi gì. DOCX cũ trong `out/` vẫn nằm đó và lệnh báo là đã cũ.

## 7. Giới hạn còn lại

1. **Dòng OCR chưa kiểm chứng vẫn chỉ là cảnh báo.** Đề xuất kiểm toán của em có mục biến nó thành lỗi chặn, nhưng mục này không nằm trong 7 yêu cầu bạn duyệt nên em chưa làm.
2. **Cảnh báo OCR không bắt được lỗi nhỏ.** Kiểu mất 1-2 ký tự như `lquid` vẫn lọt; vẫn phải xem **mọi** dòng. Ngưỡng "quá ngắn" (0,7 ký tự mỗi nét) chỉ hiệu chỉnh trên một chương, tỷ lệ thấp nhất quan sát được là 0,93.
3. **Độ phủ chỉ thấy lớp text.** Chữ vector không được phát hiện (ví dụ nét lớn hơn 14 pt) thì không có cơ chế nào báo. Đoạn text dưới 3 ký tự chỉ được đếm theo chữ số, tính trên cả tài liệu. Chữ trong vùng hình và đầu/chân trang được loại trừ (có số đếm; mẫu đầu/chân trang nằm trong `coverage.json`).
4. **Bảng** mới thử bằng bảng giả lập đơn giản. Ô gộp chỉ có unit test; DOCX không gộp ô. Bảng sách thật, bảng vắt qua trang chưa thử.
5. **Chưa có khóa chống hai tiến trình chạy cùng lúc.** Hai phiên Claude Code dùng chung thư mục không nên cùng dịch một sách. Trong lúc làm giai đoạn này, phiên gốc ở trạng thái nghỉ và không file nào bị đổi.
6. Các khối **giống hệt nhau** có thể đổi hậu tố cho nhau; chúng chỉ nhận được bản dịch của cùng một câu nguồn. Khối bị phân loại khác đi (ví dụ đoạn văn thành gạch đầu dòng) sẽ phải dịch lại.
7. Đổi glossary, luật dịch hay model **không** đánh dấu dịch lại (chỉ nguồn đổi mới làm vậy).
8. Translation memory có thể còn gợi ý từ nguồn cũ. Đó chỉ là gợi ý.
9. Lệnh gộp `nsta prepare` và `scripts/setup.ps1` vẫn chưa chạy thử. Chuỗi bước của chương mẫu đã chạy qua `extract`.
