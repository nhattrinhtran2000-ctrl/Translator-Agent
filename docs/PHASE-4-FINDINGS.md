# Phase 4 — Prototype trên chương mẫu "Carotid-Cavernous Fistulas" (Youmans & Winn, ch. 457)

Ngày: 2026-11-25. Trạng thái: **prototype chạy end-to-end, chưa phải bản phát hành.** Đọc mục 5 (những gì CHƯA được kiểm chứng) trước khi dùng bản dịch.

## 1. Kết quả

| Hạng mục | Kết quả |
|---|---|
| File nguồn | 8 trang, 1,1 MB, producer **"Microsoft: Print To PDF"**, bố cục 2 cột |
| Cấu trúc trích được | 14 heading, 21 đoạn văn, 9 gạch đầu dòng, 6 chú thích hình, 27 tài liệu tham khảo, 1 dòng tác giả |
| Hình | **6/6 hình có caption được giữ nguyên** (render 300 DPI đúng vùng hình, sha256 ghi trong `figure_map.json`); 3 icon trang trí được ghi nhận nhưng không chèn |
| Dịch | 50/50 đơn vị, 9 batch tuần tự có ngữ cảnh; 4.146 từ Anh → 5.610 âm tiết Việt |
| QA tự động | 0 lỗi chặn, 2 cảnh báo (xem mục 4) |
| DOCX | 14 trang (Word), 84 đoạn, 6 hình nhúng **trùng hash + đúng thứ tự**, 61 chỉ số trích dẫn là chữ nhỏ trên dòng (superscript) thật |
| Unit test | 10/10 đạt; 9 phép thử âm tính (sửa số, bỏ marker, đổi số hình, bỏ đơn vị…) đều bị chặn |

File đầu ra: `books/carotid-cavernous-fistula/out/` (`*_vi.docx`, `*_vi.md`, `figure_map.json`, `qa_report.md`, `docx_validation.json`).

## 2. Phát hiện làm thay đổi thiết kế (quan trọng)

1. **Chữ "selectable" nhưng không đầy đủ.** File Print-to-PDF vẽ chữ nghiêng/màu (số trích dẫn, tên tạp chí, nhiều dòng liền) thành **đường vector**, không có trong text layer (2.786 glyph path trên 8 trang). Docling và PyMuPDF đều bỏ sót phần này. Giải pháp: phát hiện hình học các glyph-outline không được text layer phủ, đọc lại bằng OCR **ở mức dòng/đoạn nhỏ**, ghi mọi dòng phục hồi vào `work/ocr_lines.json`. Thiết kế "không OCR" ban đầu chỉ còn đúng với *hình ảnh*, không đúng với *chữ vector*.
2. **Docling chỉ nên dùng cho layout, không dùng cho chữ.** Chữ lấy từ text layer (chính xác) + OCR phần thiếu; Docling cho nhãn khối, thứ tự đọc, bbox. Docling bỏ sót cả đoạn văn (không có box) và dòng đầu của gạch đầu dòng → thêm kiểm tra "độ phủ text layer": mọi dòng chữ không thuộc hình/furniture đều phải thuộc một khối (8 khối được dựng lại).
3. **Thứ tự đọc 2 cột + đoạn văn bị cắt qua cột/trang** (ví dụ câu bắt đầu ở trang 2 kết thúc ở trang 4 sau 2 hình) → gộp mảnh theo dấu câu/chữ thường/viết tắt; sắp xếp lại khối dựng lại theo cột.
4. **Dấu gạch nối cuối dòng**: quyết định từ chính từ vựng của sách (giữ "carotid-cavernous", bỏ "includ-ing").
5. **Chữ nhỏ (superscript)**: phát hiện bằng cỡ chữ so với cỡ chữ thân trang, độ nâng baseline và (với OCR) chiều cao glyph; 61 nhóm chỉ số được đánh dấu `[[SUP]]` (khớp số lượng với DOCX, dãy số tăng dần hợp lý); chưa đếm lại tổng số nhóm trên trang gốc để xác nhận không sót.
6. Ký tự điều khiển rác (U+0007) cuối đoạn; ligature `ﬁ ﬂ`; "i.e." mất dấu chấm do OCR — đã xử lý bằng bước làm sạch.
7. Bug của chính mình, phát hiện nhờ validate: DOCX ban đầu **mất superscript** (python-docx xoá `vertAlign` khi gán `subscript=None`). Validator mới đếm số run superscript để không tái diễn.

## 3. Hiệu năng (máy này: CPU Intel UHD, 15,7 GB RAM)

Docling lần đầu 62 giây cho 8 trang (gồm tải model); sau đó kết quả Docling được cache, toàn bộ `extract` (OCR 72 dòng) ≈ 20–25 giây. Chưa đo trên sách hàng trăm trang.

## 4. Chất lượng OCR phần phục hồi

72 dòng được phục hồi bằng OCR. Quy trình kiểm chứng: (a) đọc lại độc lập bằng detector+recognizer → 62/72 trùng, 10 lệch; (b) toàn bộ 72 dòng đã được đối chiếu bằng mắt với ảnh cắt (`work/ocr_sheets`); (c) 5 sửa tay (`first-line`, `liquid`, dấu gạch dài, 1 dòng tham khảo). Lưu ý **sau các bản vá cuối chỉ có các dòng "lệch" được xem lại**; các dòng khác dựa vào đối chiếu máy. OCR vẫn có thể sai ở chữ số/dấu câu → các số trong phần phục hồi là rủi ro lớn nhất.

QA 2 cảnh báo còn lại: (1) glossary b0021 "tĩnh mạch mắt dưới" — dương tính giả do cấu trúc "tĩnh mạch mắt trên và dưới" (lược từ); (2) số trích dẫn đi lùi (6→3, 16→9, 33→19, 45→22, 37→32) — khả năng cao là trích dẫn lại ref cũ, **chưa đối chiếu với bản gốc từng chỗ**.

## 5. Những gì CHƯA được kiểm chứng / giới hạn đã biết

- **Chưa chạy "translation-reviewer" độc lập bằng LLM** (bước 6 của quy trình). QA hiện chỉ gồm kiểm tra xác định (số, marker, số hình, viết tắt, câu trùng, glossary, thứ tự heading, hash hình). Cần một neurosurgeon đọc bản dịch.
- **Toàn bộ 57 thuật ngữ glossary ở trạng thái `proposed`** (do Claude đề xuất); chưa có thuật ngữ nào được bác sĩ duyệt. 42 thuật ngữ mới đang chờ duyệt trong `glossary/pending_new_terms.jsonl`. Các điểm tôi chưa chắc: *iatrogenic*, *capsular artery of McConnell*, *meningohypophyseal trunk*, *foramen ovale* (lỗ bầu dục/lỗ oval), *radiosurgery* (xạ phẫu), *angioarchitecture*, *endoleak*, *first-/second-line* (đầu tay/hàng đầu/hàng thứ hai — đã dùng lẫn lộn giữa phần Key Concepts và Hình 457.6).
- Phần **tài liệu tham khảo** (27 mục) giữ nguyên văn từ text layer + OCR; chỉ kiểm tra từng dòng OCR, chưa đối chiếu cả chuỗi với trang gốc. Mục "Holland LJ, Mitchell Ranzcr K" nhìn đáng ngờ, cần so với sách.
- **In nghiêng/in đậm trong thân bài bị mất** (chữ nghiêng nằm trong outline nên không có thông tin kiểu chữ).
- **Bảng chưa được thử** (chương mẫu không có bảng). Mã xử lý bảng (ô → đơn vị dịch → DOCX) tồn tại nhưng chưa có test thực tế.
- Mới thử **1 chương, 8 trang, 1 bố cục**. Heuristic cấp heading (chữ hoa = cấp 2, còn lại = cấp 3) cần thử trên sách khác. Đầu trang/chân trang bị loại (không đưa vào DOCX).
- Chưa render DOCX ra ảnh toàn bộ; mới xem 2/14 trang (trang 1, 4) qua Word và kiểm tra cấu trúc bằng validator.
- Dịch ở phiên này do cùng một model thực hiện và tự soát số liệu; chưa có người đọc độc lập.

## 4b. Backlog Phase 6 (ưu tiên)

1. Chạy reviewer độc lập (agent chỉ đọc, ngữ cảnh mới) + người duyệt; ghi kết quả vào `out/review.md`.
2. Giao diện duyệt glossary (CSV có cột trạng thái) + chế độ "khoá" bắt buộc.
3. Kiểm tra trích dẫn: so chuỗi số trích dẫn với danh mục tham khảo (số lượng, thứ tự, trích lại).
4. Thử Marker (`fast`) trên cùng chương để so sánh với Docling; thử sách có bảng và PDF "sạch" (không Print-to-PDF).
5. Gộp nhiều chương: `chapter-manager` phát hiện chương theo heading cấp 1 và chia `books/<id>/work/chapters/`.
6. Khôi phục in nghiêng/đậm khi PDF có thông tin kiểu chữ; bảo toàn công thức/đơn vị đặc biệt.
7. Khuyến nghị người dùng: nếu có thể, lấy PDF gốc có text thật (xuất từ nguồn không qua "Print to PDF") — loại bỏ gần hết rủi ro OCR.

## 6. Cách chạy lại / tiếp tục

```powershell
uv run nsta prepare "Carotid-Carvenous Fistula.pdf" --book carotid-cavernous-fistula   # import -> extract -> figures -> plan
uv run nsta status carotid-cavernous-fistula                                              # tiến độ, batch kế tiếp
uv run nsta qa carotid-cavernous-fistula ; uv run nsta build carotid-cavernous-fistula ; uv run nsta validate carotid-cavernous-fistula
```
Thiết lập một lần: `scripts/setup.ps1`.
