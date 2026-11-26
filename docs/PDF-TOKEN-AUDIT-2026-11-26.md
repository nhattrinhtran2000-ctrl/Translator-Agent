# Kiểm tra xử lý PDF và mức tiêu thụ token — 2026-11-26

Không sửa code, không cài thư viện, không đổi kiến trúc. Thay đổi duy nhất trong dự án là file này.
Mọi thử nghiệm chạy trên **bản sao ở thư mục tạm**; script so mã băm trước và sau báo **0 file dự án bị đổi**.

Nguồn số liệu: **[Mã]** source · **[Đo]** chạy hôm nay · **[Transcript]** nhật ký phiên Claude Code trên máy, có token của từng lần gọi · **[Ước tính]** tính từ số đo, chưa kiểm chứng.

## 0. Kết luận chính

1. Xử lý file đã do Python làm. Khi chạy một chương, Claude cần cho **dịch**, phân xử OCR, đề xuất thuật ngữ và review.
2. Token bị tốn chủ yếu vì **một phiên rất dài**: mỗi lần gọi đọc lại toàn bộ lịch sử. Ở chương mẫu, phần dịch thuần chỉ chiếm khoảng **16%** chi phí quy đổi của giai đoạn prototype.
3. Tái hiện được 2 lỗi nghiêm trọng: **chạy tiếp ghép nhầm bản dịch** và **bảng bị nhân đôi nội dung**.
4. Bước đối chiếu OCR chỉ gắn cờ **2/5** lỗi đã biết.

---

## A. Python đang làm gì

### A1. Thư viện

| Việc | Thư viện | Bằng chứng |
|---|---|---|
| Lớp text, đường vector, dựng ảnh trang | **PyMuPDF** | `extract.py`: `_text_lines` (70), `_glyph_paths` (56-62), `_ocr` (99) |
| Bố cục, thứ tự đọc, nhãn khối, phát hiện bảng và hình | **Docling** (model cục bộ), `do_ocr=False`, `do_table_structure=True` | `extract.py`: `run_docling` (158; tùy chọn 166-169), `_layout_items` (176) |
| OCR phần chữ bị vẽ thành vector | **RapidOCR + onnxruntime** | `extract.py:_ocr` |
| Hình | PyMuPDF | `figures.py:extract_figures` (22-78) |
| DOCX | python-docx | `docx_build.py:build`, `pipeline.py:validate_docx` |
| Translation memory | SQLite + rapidfuzz | `tm.py:TM.lookup` |

### A2. Text, 2 cột, bảng, hình: ai làm?

**Khi chạy, hoàn toàn là Python và model cục bộ. Claude không tham gia.** Khi phát triển, Claude đã xem ảnh và chỉnh các quy tắc trong mã.

- **Text:** lấy từ lớp text bằng PyMuPDF, không lấy chữ từ Docling (trừ bảng).
- **2 cột:** thứ tự đọc do Docling. Riêng khối bị Docling bỏ sót được xếp bằng **ngưỡng tọa độ cố định** (`< 320`, `< 306`, `> 330` trong `extract_blocks`, khoảng dòng 457-480). Lề và chân trang cũng cố định (`_is_furniture`, 392-394). Các số này chỉnh theo đúng file mẫu.
- **Bảng:** Docling phát hiện; ô lấy từ `item.data.grid` (186-188, 525-527), **bỏ qua cơ chế text + OCR**. Chữ vector trong bảng sẽ bị thiếu (suy từ mã).
- **Hình:** Docling tìm vùng, PyMuPDF cắt. Chương mẫu: **9/9 là `render` 300 DPI, 0 `original`**. Nhánh sao chép nguyên byte ảnh gốc (48-53) **chưa từng chạy**. "Giữ nguyên byte" chỉ đúng giữa file PNG đã tạo và ảnh trong DOCX, không phải so với dữ liệu ảnh gốc trong PDF.

### A3. RapidOCR có chạy thật trên máy này không?

**Có [Đo].** Windows 11 (10.0.26200), Python 3.12.16, onnxruntime 1.32.0, đối tượng `rapidocr.main.RapidOCR`, chạy cục bộ.

| Lần gọi từ Python | Số lần | Thời gian |
|---|---|---|
| Trong `extract` | 74 | 48,1 giây (gồm nạp engine) |
| Trong `ocr-check` | 72 | 493,7 giây (khoảng 6,9 giây mỗi lần) |

OCR chỉ chạy khi trang có chữ vẽ thành vector. Dấu chấm, phẩy, gạch rất nhỏ **không được OCR** mà được đoán theo hình dạng (`_page_lines`, 338-347).

### A4. Ghép OCR, nối dòng, dấu câu, đoạn thiếu

Tất cả là Python: `_page_lines` (245), `_compose` (376), `_join_lines` (198), `resolve_hyphens` (213), `structure_blocks` (538). Phần của Claude ở chương mẫu: **5 dòng sửa tay**, lưu ở `ocr_corrections.json` và được áp lại tại `_page_lines` (368-370).

**[Đo]** Chạy mới từ PDF gốc, không có sửa tay: 87 khối, 50 đơn vị, 9 batch, giống bản đã dịch về số lượng; **chỉ 3 khối khác chữ** (`b0013`, `b0032`, `b0066`), đúng các chỗ đã sửa: `frst`, `lquid`, `- -for`, `Ducruet A , … FFC`. Chỉ biết đây là các lỗi *đã phát hiện*; có thể còn lỗi khác.

Phát hiện đoạn thiếu **mới làm một phần**:

| Có | Chưa có |
|---|---|
| Dựng lại dòng nằm ngoài khung Docling (`extract_blocks`, 434-497) | Kiểm tra cuối rằng mọi dòng trong PDF đã nằm trong một khối |
| `qa.check_structure`: khối nào chưa có bản dịch | Cảnh báo khi OCR trả về rỗng: dòng/đoạn bị **bỏ im lặng** (`_page_lines`, 319-320 và 351-352) |
| | Phát hiện nét chữ lớn hơn 14 pt (`MAX_GLYPH`) |
| | Soát dòng bị coi là chữ trong hình hoặc đầu/chân trang (chỉ đếm số) |

`util.clean_text` và `util.dehyphenate` là mã không dùng trong luồng chạy.

### A5. Hình có gửi cho Claude không?

Quy trình **không cần**: `figures.py` tự cắt và ghi `figure_map.json`, `docx_build.py` tự chèn. Trong phiên prototype, Claude có mở 2 ảnh hình để kiểm tra. `verify.make_sheets` tạo ảnh dòng OCR **để người hoặc Claude xem**.

### A6. Đã triển khai, đang lỗi, hay mới thiết kế

| Trạng thái | Chức năng |
|---|---|
| **Chạy được trên chương mẫu** | import, layout, text + OCR, cắt hình (nhánh render), chia batch, kiểm tra khi `submit`, chọn glossary, QA, DOCX, validate |
| **Có mã, chưa được dùng thật** | nhánh ảnh gốc; TM (39 dòng, **0 lần gợi ý** trong 9 batch); trạng thái `locked`; lệnh `nsta prepare` (chuỗi hàm tương đương chạy sạch hôm nay, bản thân lệnh CLI chưa chạy); `scripts/setup.ps1` |
| **Có mã nhưng lỗi (tái hiện hôm nay)** | chạy tiếp/ghép bản dịch; xử lý bảng |
| **Lỗi đã biết từ trước** | `plugin.json` không qua xác thực |
| **Chỉ có thiết kế hoặc hướng dẫn** | `needs_recheck` khi đổi thuật ngữ; engine Marker; tự tách chương; reviewer độc lập (`agents/reviewer.md` chỉ là lời hướng dẫn, chưa chạy); bảng lỗi thì chèn dạng ảnh; `doctor.ps1`; quét "cùng thuật ngữ nguồn, nhiều bản dịch" toàn sách; kiểm tra DOI/PMID bịa (mới so chuỗi số trích dẫn trên dòng) |

### A7. Hai lỗi đã tái hiện

**Chạy tiếp.** `pipeline.assemble` (207-216) ghép **mọi** file trong `work/translated/`, không xem manifest. ID khối đánh theo thứ tự.

| Thử trên bản sao | Kết quả |
|---|---|
| A: đặt cả 9 batch về `pending` | QA **0 lỗi**, **vẫn xuất DOCX** |
| B: chèn 1 khối gần đầu (ID phía sau dịch đi) | 9/9 batch `pending`, nhưng 42 khối vẫn nhận bản dịch cũ. QA báo lỗi ở 28 khối; 14 khối không bị lỗi chặn, trong đó chỉ 1 khối đứng trước chỗ chèn là đúng, **13 khối nhận nhầm** |

Ở thử B, `build` sẽ bị chặn nhờ 28 lỗi. Nếu số khối lệch ít và không chứa số, lỗi có thể lọt. Báo cáo trước ghi "chưa tái hiện"; nay đã tái hiện.

**Bảng** (PDF giả lập 1 trang, 4×3 ô). Docling đọc bảng đúng, nhưng chữ trong ô **xuất hiện thêm lần nữa** thành 7 đoạn rời, lẫn cả trước và sau bảng. Nguyên nhân: `extract_blocks` (416-432) không gán dòng nằm trong khung bảng, nên coi là dòng mồ côi rồi dựng thành đoạn. Hậu quả: dịch hai lần, DOCX thừa nội dung, sai thứ tự đọc.

### A8. Đối chiếu OCR không đủ tin cậy

**[Đo]** `ocr-check` gắn cờ 11/72 dòng, trong đó chỉ **2** là lỗi đã biết. Nó **bỏ sót 3/5**: `lquid` và 2 dòng gạch dài. `make_sheets` mặc định **chỉ hiện dòng bị gắn cờ**.

**Đính chính:** trước đây em khuyên "chỉ xem ảnh những dòng hai lần OCR không trùng nhau". Lời khuyên đó **sai**.

Một phép so từ vựng thuần Python tìm ra gợi ý đúng cho `frst`→`first` và `lquid`→`liquid` (thử trên đúng 2 từ đã biết, **chưa đo tỷ lệ báo nhầm**).

---

## B. Claude đang được dùng thế nào

### B1. Bước thực sự cần Claude

| Bước | Cần Claude? |
|---|---|
| Dịch | Có |
| Đoạn khó, đề xuất thuật ngữ | Có (người duyệt) |
| Review ngữ nghĩa | Có, nhưng chưa từng chạy |
| Phân xử dòng OCR đáng ngờ | Claude hoặc người |
| Nhập, layout, text, OCR, hình, chia batch, glossary, TM, QA, DOCX | Không |

### B2. Có gửi toàn bộ PDF, ảnh, kết quả dài vào context không?

- **PDF:** không có lần `Read` nào trên file PDF **[Transcript]**. Lúc khảo sát có in một đoạn text đầu trang 1.
- **Ảnh:** **21 ảnh**: 3 trang xem trước, 7 ảnh cắt gỡ lỗi, 7 lượt bảng OCR, 2 hình, 2 trang DOCX. Transcript không tách token của ảnh.
- **Kết quả dài trong giai đoạn prototype:** 67 kết quả in extraction/OCR (76.799 ký tự), 16 kết quả yêu cầu dịch (56.641), 17 kết quả gỡ lỗi (25.943). Con số 16 cao hơn 9 batch vì có batch bị tạo và in lại.
- **Không có lần nén ngữ cảnh nào.** Context lên 509 nghìn token cuối prototype; lúc đo cuối hôm nay là **khoảng 697 nghìn**.

### B3. Việc Claude làm mà Python làm được

| Việc | Bằng chứng |
|---|---|
| In lại yêu cầu dịch bằng script tạm sau `nsta batch` | mỗi batch dùng `batch > file` rồi script in |
| Gọi rời từng lệnh `submit`, `batch`, `extract`, `figures`, `plan`, `qa`, `build`, `validate` | `cli.py` chưa có lệnh gộp cho vòng dịch |
| Gộp thuật ngữ chờ duyệt bằng mã viết một lần | không có lệnh `glossary-merge` |
| Tìm từ OCR hỏng bằng mắt | làm được một phần bằng so từ vựng, quy tắc dấu gạch |
| Đọc lại `new_terms` vừa tự viết | `submit` trả lại toàn bộ (`pipeline.py:202`), 5.065 ký tự |
| Đọc log của thư viện | RapidOCR và Docling in log INFO; phiên này thường phải lọc |

### B4. Có gửi lại nội dung đã xử lý không? Có.

**[Đo]** 9 file yêu cầu, tổng 117.171 ký tự:

| Thành phần | Tỷ lệ | Lặp |
|---|---|---|
| `previous_context` (`next_batch`, 135-141) | **45,4%** | 32 lượt gửi lại đơn vị đã dịch, cả Anh lẫn Việt |
| `units` (cần dịch; riêng chữ nguồn 24,8%) | 27,7% | |
| `glossary` | 15,8% | 166 mục, chỉ 51 mục khác nhau: **115 lượt lặp** |
| `rules` | 7,2% | lặp 9 lần |
| `translation_memory` | gần 0% | luôn rỗng |

Trong cùng một phiên, `previous_context` đã có sẵn trong lịch sử nên gửi lại là thừa. Nếu mỗi batch là một phiên hay lệnh API mới thì nó **cần thiết**.

### B5. Model nào dịch?

**[Transcript]** Mọi lần gọi chính đã ghi (204 lần lúc phân tích) là `claude-sonnet-5-5`, chạy trong phiên Claude Code. **Python không gọi API.** Bạn cho biết đang dùng Pro; transcript em đọc không cho thấy cách tính vào gói. Ứng dụng còn dùng một model phụ `claude-haiku-5-5` (bản ghi một phần: 34.438 token vào, 6.446 ra); trong phiên, một số lần đọc file dài bị thay bằng tóm tắt của model phụ. Vì thế **không nên đưa văn bản nguồn cần dịch vào bằng cách đọc file dài**.

---

## D. Số liệu thực tế

### D1. Tỷ lệ Python / Claude

**Không có một tỷ lệ phần trăm chung có ý nghĩa**, vì hai bên không cùng đơn vị đo.

| Thước đo | Python | Claude |
|---|---|---|
| 15 bước khi chạy một chương mới (nhập, layout, text, OCR, hình, chia batch, đối chiếu OCR, glossary/TM, kiểm tra batch, QA, DOCX; phân xử OCR, dịch, thuật ngữ mới, review) | 11 | 4 (thuật ngữ cần thêm bạn duyệt) |
| Token Claude | 0 | toàn bộ |
| Thời gian | khoảng 12,8 phút tính toán khi chạy mới, chưa tính QA/build | 69,6 phút hoạt động ở prototype (gồm cả chờ công cụ; **không cộng** với cột Python) |
| Ký tự Claude tự viết vào công cụ ở prototype (5 công cụ nhiều nhất: 326.769) | | bản dịch 32.776 = **khoảng 10%**; phần còn lại chủ yếu là mã, bản vá, gỡ lỗi, tài liệu |

### D2. Thời gian theo module Python [Đo, 1 lần chạy mới]

| Giai đoạn | Thời gian | Tỷ lệ |
|---|---|---|
| `verify.cross_check` | 494 giây | khoảng 64% |
| `extract.run_docling` (không cache) | khoảng 182 giây (lần đầu ở prototype là 62 giây; chưa rõ vì sao chênh) | khoảng 24% |
| Text + OCR + cấu trúc + hình + chia batch | khoảng 90 giây (OCR 48 giây) | khoảng 12% |
| Nạp module và nhập PDF | khoảng 3 giây | dưới 1% |

Mốc thời gian lấy từ giờ ghi file vì bộ lọc đầu ra làm mất dòng đo trực tiếp. Có vài lệnh phân tích ngắn chạy song song. `qa`, `build`, `validate` chưa đo riêng.

### D3. Token [Transcript]

"Quy đổi USD" là giá niêm yết API của Sonnet 5.5 ($2 vào, $10 ra, $4 ghi cache 1 giờ, $0,10 đọc cache), **chỉ để so tỷ trọng**. Đó **không** phải số tiền bạn trả và **không** suy ra được % hạn mức Pro.

| Giai đoạn prototype | Lần gọi | Input mới | Đọc cache | Output (suy nghĩ) | Context trung bình | Quy đổi | Tỷ trọng |
|---|---|---|---|---|---|---|---|
| Cài đặt, mã trích xuất/OCR, gỡ lỗi | 98 | 235.621 | 21,5 triệu | 168.250 (73.296) | 222 nghìn | $4,78 | 52% |
| Vòng dịch | 42 | 119.431 | 16,5 triệu | 86.416 (43.090) | 395 nghìn | $2,99 | 32% |
| – *trong đó dịch thuần* | *17* | *63.487* | *6,8 triệu* | *57.219 (27.130)* | *402 nghìn* | *$1,50* | *16%* |
| – *trong đó sửa lỗi mã xen giữa* | *25* | *55.944* | *9,7 triệu* | *29.197 (15.960)* | *390 nghìn* | *$1,49* | *16%* |
| QA, DOCX, skill, test, báo cáo | 19 | 46.020 | 9,2 triệu | 36.359 (7.257) | 486 nghìn | $1,47 | 16% |
| **Cả prototype** | **159** | **401.072** | **47,2 triệu** | **291.025 (123.643)** | 299 nghìn | **$9,23** | 100% |

Cả phiên tại thời điểm phân tích: 204 lần gọi, 1,09 triệu input mới, **67,7 triệu đọc cache**, 371.055 output.

**Chi phí của việc hỏi trong phiên dài:**
- Mỗi câu hỏi một lượt đọc lại khoảng 510 nghìn token.
- Câu hỏi đầu tiên **sau khi nghỉ qua đêm** phải ghi lại cache **475.567 token**, quy đổi $1,92: **nhiều hơn toàn bộ phần dịch thuần ($1,50)**.
- Bây giờ mỗi lần gọi mang khoảng 697 nghìn token.

Phiên mới bắt đầu ở **khoảng 73 nghìn token** (lần gọi đầu của phiên này), trước khi làm gì.

### D4. Cùng một nội dung bị đọc lại bao nhiêu lần

Lấy mẫu 25 đoạn nguồn dài, so bằng 55 ký tự đầu:

| Kiểu lặp | Số lần |
|---|---|
| Đoạn được đưa **mới** vào context qua kết quả công cụ | trung vị **4** (2–8, trung bình 4,0) |
| Số lần gọi về sau **mang lại** lịch sử có đoạn đó | trung vị **179** (tính đến lúc đo, gồm các lượt hỏi sau dịch) |
| File mở lại nhiều lần bằng `Read` | `blocks_view.txt` 7; `pipeline.py` 7; `extract.py` 5; `sheet_01.png` 2 (gồm cả các lượt rà soát) |

Dòng thứ hai là đọc từ cache: rẻ hơn nhiều trên giá API nhưng khối lượng rất lớn. Cách Pro tính phần này em không biết.

### D5. Thay đổi giảm token

| # | Thay đổi | Cần sửa mã? | Ảnh hưởng chất lượng |
|---|---|---|---|
| 1 | **Phiên riêng chỉ để dịch**; không gỡ lỗi mã, không hỏi chuyện khác trong đó | Không | Cần so A/B: bản đã hài lòng được dịch khi Claude có rất nhiều ngữ cảnh chương |
| 2 | Sau khi nghỉ dài hoặc sang chương mới: **mở phiên mới**, đọc file bàn giao | Không | Không, nếu trạng thái và glossary nằm trong file |
| 3 | Đầu phiên gửi **một lần** dàn ý hoặc toàn văn chương (chữ nguồn chương mẫu khoảng 29 nghìn ký tự) | Có (nhỏ) | Giữ ngữ cảnh toàn chương; tốn thêm một ít |
| 4 | `batch` trong cùng phiên: luật gửi một lần, glossary chỉ gửi mục mới, bỏ `previous_context` | Có | Dự kiến không, **chỉ** khi cùng phiên và chưa bị nén. Phiên mới hoặc sau nén phải gửi đủ |
| 5 | Một lệnh "nộp và lấy batch kế"; kết quả chỉ gồm tóm tắt và lỗi | Có | Không |
| 6 | Một lệnh chuẩn bị và một lệnh kết thúc chương, tắt log INFO | Có | Không |
| 7 | Python gắn cờ OCR bằng từ vựng và quy tắc dấu gạch | Có | **Phải đo tỷ lệ bỏ sót trước**; chưa đạt thì vẫn xem hết |
| 8 | Giảm số công cụ, plugin, connector không dùng trong phiên dịch | Không | Không rõ mức tiết kiệm, chưa đo |

Không khuyên đổi sang model nhỏ hơn, giảm mức suy nghĩ hay cắt glossary khi chưa so A/B.

**[Ước tính] Riêng vòng dịch của một chương cỡ chương mẫu.** Công thức: đọc cache ≈ số lần gọi × (73 nghìn + nửa lượng nội dung thêm vào).

| Kịch bản | Lần gọi | Đọc cache | Quy đổi | So với đã đo |
|---|---|---|---|---|
| Đã đo (phiên dài, sửa lỗi xen giữa) | 42 | 16,5 triệu | $2,99 | |
| Mục 1+2, giữ nguyên request | 17 | khoảng 2,3 triệu | khoảng $1,35 | giảm khoảng 55% |
| Thêm mục 4+5 (giả định còn 11 lần gọi, input dịch còn khoảng 36 nghìn token) | 11 | khoảng 1,3 triệu | khoảng $1,15 | giảm khoảng 62% |

- Chưa gồm mục 3, chuẩn bị, OCR, QA và review.
- Giả định không phải sửa mã. Chương mới có bố cục khác thì giả định này có thể sai.
- Giảm lượng token đi qua model khoảng 7–12 lần, nhưng **không** có nghĩa % hạn mức Pro giảm đúng như vậy.
- Ở kịch bản cuối, phần nền 73 nghìn token mỗi lần gọi chiếm hơn một nửa lượng đọc cache; output (gồm suy nghĩ) chiếm khoảng một nửa chi phí quy đổi.

---

## C. Phương án đề xuất để bạn duyệt

Mô hình bạn nêu **đúng với kiến trúc hiện tại**: Python xử lý file và giữ trạng thái; Claude trong phiên Claude Code dịch và đánh giá. Không cần API, không đổi kiến trúc.

```
[Python, 0 token]  prepare -> layout, text, OCR, hình, batch -> báo cáo ngắn
[Claude, phiên ngắn A]  chỉ xem các dòng OCR cần phân xử
[Claude, phiên B - dịch]  1 lần: luật + dàn ý chương + glossary
        lặp: nhận batch gọn -> dịch -> "nộp và lấy batch kế" -> Python kiểm tra, lưu checkpoint
[Claude, phiên C - review]  ngữ cảnh mới, chỉ đọc, nhận nguồn + bản dịch + glossary
[Python, 0 token]  qa -> build -> validate
```

| Đợt | Nội dung | File | Đạt khi |
|---|---|---|---|
| **0** (ngay, không code) | Mục 1, 2, 8. Mở phiên mới thay vì tiếp tục phiên này | không | Phiên mới đọc báo cáo này và `HANDOFF.md` rồi làm tiếp được (`HANDOFF.md` chưa có kết quả rà soát hôm nay) |
| **1** (đúng đắn, **làm trước**) | `assemble` chỉ ghép bản dịch đã commit và khớp mã băm; ID ổn định; sửa nhân đôi bảng; ghi nhận OCR rỗng; kiểm tra độ phủ PDF↔khối; OCR chưa kiểm chứng thành lỗi chặn; `ocr-sheets` mặc định hiện **tất cả** | `pipeline.py`, `extract.py`, `verify.py`, `tests/` | Ba thử nghiệm A, B, bảng chuyển thành test tự động và đạt; chương mẫu dựng lại vẫn 50/50 và qua `validate` |
| **2** (giảm token) | Mục 3–6; lệnh `glossary-merge`; lệnh `usage-report` đọc transcript | `cli.py`, `pipeline.py` | Request mỗi chương giảm ít nhất 50% ký tự; mỗi batch khoảng một lần gọi; log công cụ ngắn |
| **3** (OCR) | Cờ từ vựng + dấu gạch; đánh giá lại `cross_check` (chậm nhất và bỏ sót 3/5), có thể đặt thành tùy chọn | `verify.py` | Đo trên bộ lỗi lớn hơn 5; chỉ chuyển sang "xem dòng bị cờ" nếu không bỏ sót trên bộ đó |
| **4** (kiểm chứng) | Chương 2 theo quy trình mới. A/B: dịch lại 2–3 batch chương mẫu trong phiên gọn, so với bản bạn đã hài lòng. Chạy reviewer | không | Bạn chấm chất lượng không kém; có số token thật để thay các ước tính |

**Cần bạn quyết định**
1. Duyệt đợt 1 trước đợt 2? (Em khuyên có: lỗi chạy tiếp càng nguy hiểm khi tách nhiều phiên.)
2. Chấp nhận A/B ở đợt 4 là điều kiện để giữ các thay đổi giảm ngữ cảnh?
3. Phiên dịch dùng Sonnet 5.5 như bản đã hài lòng?

---

## Giới hạn của lần kiểm tra
- Mẫu chỉ một chương 8 trang. Thử bảng dùng PDF giả lập đơn giản.
- Thời gian đo một lần. Phân loại lần gọi vào "dịch thuần" hay "sửa lỗi" dựa trên lệnh được gọi, là gần đúng.
- Token ảnh và token theo từng module không tách được từ transcript.
- Bảng mã bỏ sót ở A4 và rủi ro chữ vector trong bảng là suy ra từ mã, chưa tái hiện.
- Script đo nằm trong thư mục tạm của phiên (`audit_bench.py`, `tx_analyze.py`, `req_breakdown.py`, `after_bench.py`, `baseline.py`) và có thể bị dọn.
