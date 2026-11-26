# Đề xuất Phase 3: tăng độ chính xác

Ngày: 2026-11-26. Trạng thái: **ĐÓNG với phạm vi thu gọn (người dùng đồng ý), không phải hoàn thành toàn bộ đề xuất.**

| Hạng mục | Kết quả khi đóng |
|---|---|
| Cờ lỗi OCR | Hoãn, chưa làm |
| Thuật ngữ | Glossary 194 mục `approved` (duyệt gộp). Chưa có công cụ kiểm biến thể và quy tắc văn phong; T1–T9 chưa trả lời từng câu |
| Tách chương | Đã tách phần I bằng mã dùng một lần, 26/26 trang khớp. Lệnh dùng lại được để làm sau; tiêu chí 10 chương chưa chạy, số chương kiểm sẽ chốt lại trước khi viết mã |
| Ngoài đề xuất | Sửa trích xuất, ảnh CMYK, validate DOCX; dịch phần I *Seven Aneurysms*, người dùng đã duyệt; `pytest` 44/44 |

Phần dưới là đề xuất gốc kèm cập nhật 0.1, giữ làm hồ sơ; các câu "chờ duyệt" và câu hỏi ở mục 6 phản ánh thời điểm viết. Khi khảo sát, file duy nhất được tạo trong dự án là đề xuất này. Mọi phép thử có ghi ra file đều chạy trên bản sao ở thư mục tạm ngoài dự án.

"Phase 3" ở đây theo cách đánh số mới. Mục "Phase 3" trong `PHASE-1-3_ANALYSIS_AND_ARCHITECTURE.md` là việc khác. Giảm token không nằm trong đề xuất.

## 0. Kết luận ngắn

**Cập nhật sau phản hồi của người dùng:** nếu chương được tách thẳng từ cuốn sách thì PDF là **chữ thật**. Chưa có file sách để kiểm. Bảng dưới đã đổi theo thông tin này; mục 0.1 thay cho đánh giá ở mục 3 và thứ tự ở mục 4.

| Việc | Đề xuất |
|---|---|
| Thuật ngữ, văn phong | **Nên làm.** Việc đầu tiên là bác sĩ quyết định bảng ở mục 2.2, chưa cần mã. |
| Tách chương từ sách | **Nên làm bản tối thiểu** (mục 0.1), vì đây là cách có được đầu vào chữ thật. |
| Cờ lỗi OCR (mục 1) | **Hoãn.** Chỉ xem lại nếu phép kiểm ở mục 0.1 cho thấy chương tách ra vẫn có chữ vẽ bằng nét vector phải OCR. |

Thứ tự này khác thứ tự đã đồng ý trước đó, nên cần bạn duyệt lại.

### 0.1 Tách chương tối thiểu và phép kiểm đi kèm

- **Cách làm:** lệnh mới tách theo **khoảng trang khai báo rõ** cho từng chương, tạo PDF con, không đổi file sách gốc. Bookmark (nếu có) chỉ dùng để gợi ý khoảng trang; người dùng xác nhận trước khi tách. Không tự đoán ranh giới.
- **File dự kiến:** `src/nsta/split.py` (mới), `src/nsta/cli.py`, test mới, `skills/chapter-manager/SKILL.md`. `chapter_id` hiện lấy từ nhãn hình đầu tiên (`pipeline.py:45`), nên cần kiểm tên chương khi trang đầu hoặc cuối dính chương kề.
- **Phép kiểm trên mỗi PDF con, so với đúng các trang đó trong sách:** chữ trong lớp chữ giống hệt từng trang; số ảnh và băm dữ liệu ảnh khớp; số nét vector khớp; ảnh render từng trang khớp. Đồng thời báo số nét có dạng chữ (`glyph_outline_paths`) và số dòng phải OCR. Số này khác 0 chưa chắc là chữ bị thiếu, nên người kiểm phải xem ảnh.
- **Tiêu chí đạt, chốt trước khi viết mã:** đúng 100% ranh giới trên ít nhất 10 chương liệt kê tay trước (nếu sách ít hơn thì toàn bộ); mọi trang qua các phép kiểm trên; băm file sách gốc không đổi.
- **Rủi ro:** số trang in khác chỉ số trang PDF; hai chương chung một trang; hình hoặc tài liệu tham khảo vượt ranh giới. Sách nhiều trang cũng chưa được đo thời gian.
- **Chưa kiểm:** chưa thấy file sách. PDF mẫu ch457 là Print to PDF nên không dùng để kết luận được. Đường trích xuất cho PDF chữ thật, kể cả bảng, chưa chạy thử trên sách này. Cần chạy thử một chương trên bản sao trước.

Toàn bộ số liệu đến từ **một** chương mẫu (ch457, 8 trang, 72 dòng OCR). Chưa đủ để suy ra cho chương khác.

---

## 1. Gắn cờ lỗi OCR

### 1.1 Hiện có gì

- `extract` đã cảnh báo `ocr_empty`, `ocr_suspect_short`, `ocr_low_confidence` (điểm < 0,9), `ocr_ignored_mark`, `ocr_line_excluded`, `table_text_not_in_cells`.
- Trên ch457 hiện có 3 `ocr_low_confidence` (điểm 0,60, đều là dòng tên tác giả ở tr. 7–8).
- Không có kiểm tra từ vựng hay chính tả. Logic dùng từ vựng của sách chỉ để quyết định dấu nối cuối dòng (`resolve_hyphens`). Môi trường `.venv` không thấy thư viện từ điển tiếng Anh.
- `ocr-check` đọc lại lần hai và đánh dấu dòng có độ giống < 0,985 (`verify.py:44`). `ocr-sheets` mặc định hiện đủ mọi dòng.

### 1.2 Năm lỗi đã biết

Nguồn: `work/ocr_corrections.json` (5 mục). Điểm tin cậy và kết quả đọc lần hai lấy từ `ocr_lines.json` trong bản sao lưu `backups/2026-11-26_pre-phase1`. Tôi tính lại tỷ lệ giống giữa **chữ OCR thô** và lần đọc thứ hai.

| # | Dòng | OCR thô → đúng | Điểm OCR | Tỷ lệ giống | `ocr-check` trên chữ thô |
|---|---|---|---|---|---|
| E1 | p1-y483-x79 | `frst-line` → `first-line` | 0,982 | 0,977 | bắt |
| E2 | p2-y420-x306 | `lquid` → `liquid` | 0,987 | 0,991 | **sót** (lần đọc hai đọc đúng `liquid`, nhưng vượt ngưỡng) |
| E3 | p2-y340-x306 | `necessary-` → `necessary—` | 0,999 | 0,987 | **sót** (`_norm` coi mọi loại gạch như nhau) |
| E4 | p2-y340-x480 | `-for instance` → `for instance` | 0,989 | 1,000 | **sót** (hai lần đọc sai giống nhau) |
| E5 | p7-y681-x61 | `Ducruet A , … FF` → `Ducruet AF, … F` | 0,991 | 0,933 | bắt |

Kết quả tái lập đúng con số "bỏ sót 3/5". Cả 5 dòng đều không có cảnh báo điểm thấp.

Ba phát hiện khác:

1. **Ngưỡng theo tỷ lệ che lỗi một ký tự ở dòng dài** (E2). Nếu cờ mọi dòng có hai lần đọc khác nhau sau `_norm`, E2 được bắt thêm (tổng 3/5), nhưng số dòng bị cờ tăng từ 11/72 lên 19/72.
2. `cross_check` so `l["text"]` (`verify.py:41`). Sau `ocr-apply`, đó là chữ **đã sửa**, không còn là chữ OCR thô.
3. Kết quả `cross_*` **mất khi chạy lại `extract`**: bản sao lưu pre-phase1 có đủ 72 dòng mang `cross_ok`; `ocr_lines.json` hiện tại và bản pre-phase2 có 0.

### 1.3 Phép thử khả thi

Tôi chạy lại `extract` trên bản sao đã xóa `ocr_corrections.json` và `ocr_verified.json`, để có `blocks.jsonl` thô.

**Phải kiểm tra từ vựng sau khi ghép khối.** Nhiều "dòng OCR" chỉ là mảnh của từ hoặc của mục tham khảo, phần còn lại nằm trong lớp chữ (`is com` + `mon`, `Nichols D` + `A`). Xét riêng từng dòng sẽ ra nhiều cờ giả.

| Quy tắc (chỉ xét từ xuất hiện trong dòng OCR, sau khi ghép khối) | Kết quả trên chữ thô |
|---|---|
| U1: từ không có trong lớp chữ của sách và không có trong glossary | bắt E1, E2; **77 dạng từ** bị cờ. Quá ồn |
| U2: U1, dài ≥ 4, xuất hiện 1 lần, cách một từ trong lớp chữ (thấy ≥ 2 lần) đúng 1 phép sửa | 5 cờ: `frst`, `lquid` đúng; `procedures`, `angiograms`, `women` giả |
| U2 kèm bỏ qua khác biệt số ít/số nhiều | tính tay: 3 cờ, 1 giả (`women`) |
| P1: hai dấu gạch liền nhau tại chỗ ghép (`necessary- -for`) | 1 cờ, đúng (E3 và E4) |
| P2: khoảng trắng trước dấu câu | 1 cờ, đúng (E5) |

Trên `blocks.jsonl` đã sửa, P1 và P2 cho 0 cờ.

**Không được coi đây là bằng chứng hiệu quả.** Các quy tắc được nghĩ ra *sau khi* biết 5 lỗi, nên "5/5" chỉ là kiểm thử hồi quy.

**Trần của cách chỉ dùng từ vựng trong sách:** trong các dòng OCR của ch457 (bỏ từ đầu và cuối dòng, từ dài ≥ 4), chỉ **64%** số từ đúng xuất hiện ≥ 2 lần trong lớp chữ (74% xuất hiện ≥ 1 lần). U2 chỉ gợi lại được từ đúng khi từ đó nằm trong 64% này. Muốn bắt được nhiều hơn cần danh sách từ tiếng Anh bên ngoài.

### 1.4 Thiết kế tối thiểu

Module mới `src/nsta/ocr_flags.py`, chạy sau khi ghép khối, dùng chữ OCR thô:

1. **Từ vựng, phương án B (khuyến nghị):** cờ từ trong dòng OCR không thuộc (danh sách từ tiếng Anh ∪ lớp chữ ∪ glossary). Không áp cho khối `reference` vì tên riêng sẽ gây ồn. Cần thêm một file dữ liệu có giấy phép cho phép dùng lại (ví dụ SCOWL). Việc tải về cần bạn đồng ý. **Tỷ lệ bắt và cờ giả của phương án này chưa đo.**
   **Phương án A (không thêm gì):** U2 kèm bỏ qua số nhiều.
2. **Hình thức:** P1, P2, áp cho mọi khối, kể cả tham khảo.
3. **So hai lần đọc (chỉ khi đã chạy `ocr-check`):** so theo từ trên `ocr_text`, thêm cờ "hai lần đọc khác nhau". Giữ nhãn cũ.
4. **Đầu ra:** `work/ocr_flags.json` (id dòng, từ, lý do, gợi ý nếu có); cảnh báo `ocr_vocab_suspect` trong `extract_stats.json` và báo cáo QA; `ocr-sheets` in lý do cạnh dòng. Giữ kết quả `cross_*` trong file riêng, gắn theo id và băm của `ocr_text`, để không mất khi chạy lại `extract`.

**Bất biến:** không đổi một ký tự nào trong `text` hay `blocks.jsonl`; không đặt `verified`; không chặn `build`; không lọc bớt dòng trong `ocr-sheets`. Gợi ý sửa chỉ để người đọc.

### 1.5 Giới hạn bắt buộc phải nói rõ

- **Số đọc sai gần như không phát hiện được bằng từ vựng.** `1974` đọc thành `1947`, `80%` thành `30%`, hay sai số trích dẫn vẫn là chuỗi hợp lệ. Ch457 có 12/72 dòng OCR chứa chữ số. `nsta qa` chỉ so số nguồn với số bản dịch, nên số đã sai ở nguồn vẫn qua. `ocr-check` đôi khi lệch ở số nhưng không đáng tin cho việc này.
- Không bắt được: lỗi ra một từ có thật (`ilium`/`ileum`), mất dấu phẩy hoặc dấu chấm, mất cả từ hay cả dòng, tên riêng sai (đặc biệt trong tham khảo).
- Chữ trong lớp chữ và chữ không được đưa vào OCR nằm ngoài phạm vi. Ví dụ "Mitchell Ranzcr K" (bị nghi từ Phase 4) không nằm trong dòng OCR nào.
- **`ocr-sheets` vẫn phải xem đủ mọi dòng, nhất là mọi con số.** Không có cờ không có nghĩa là đúng.

### 1.6 Bộ lỗi mẫu

| Bộ | Nội dung | Dùng để |
|---|---|---|
| D (phát triển) | E1–E5 ở mục 1.2 và 3 cờ giả đã thấy | viết mã, chỉnh quy tắc |
| H1 (giữ riêng, nhân tạo) | cấy vào chữ OCR **đúng**: 100 lỗi ra từ không tồn tại (rớt, nhân đôi, đổi chỗ, nhầm `fi/fl/rn/m/l/i`); 30 lỗi ra từ có thật; 30 lỗi chữ số; 30 lỗi dấu câu | chấm một lần |
| H2 (giữ riêng, thật) | chương Print to PDF **tiếp theo**, ít nhất 100 dòng OCR. Người kiểm đối chiếu đủ `ocr-sheets` và khóa danh sách lỗi **trước khi** xem cờ | chấm một lần |

- H1 do một phiên khác tạo, hoặc do script có hạt giống cố định. Ghi SHA-256 **trước khi viết `ocr_flags.py`**. Phiên viết mã không được mở. H1 lấy chữ từ cùng ch457 nên chỉ độc lập về lỗi, không độc lập về văn bản.
- H2 có thể có rất ít lỗi (ch457: 5 lỗi/72 dòng), nên báo số đếm, không kết luận bằng phần trăm.

### 1.7 Tiêu chí đạt, chốt trước khi viết mã

| # | Tiêu chí | Ngưỡng |
|---|---|---|
| C1 | Bộ D (chỉ là hồi quy) | từ vựng + hình thức bắt 5/5 trên chữ thô |
| C2 | H1, lỗi ra từ không tồn tại, ngoài khối tham khảo | phương án B: **≥ 85%**; phương án A: **≥ 55%** |
| C3 | H1, từ có thật / chữ số / dấu câu | không đặt ngưỡng; **bắt buộc báo riêng từng loại** |
| C4 | Cờ giả trên ch457 đã sửa (72 dòng, tạm coi là sạch) | ≤ 8 dòng bị cờ mới (≤ 11%), không tính cờ cũ và cờ hai lần đọc |
| C5 | Cờ giả trên H2 | ≤ 10 dòng cờ giả trên 100 dòng OCR (cờ mới, ngoài tham khảo) |
| C6 | H2, lỗi từ không tồn tại có thật | liệt kê bắt được / tổng; mỗi lỗi sót được ghi lý do |
| C7 | Không đổi dữ liệu | băm của `blocks.jsonl` và của mọi `text` giống hệt khi bật/tắt cờ; không id nào được thêm vào `ocr_verified.json`; `ocr-sheets` hiện 100% dòng |
| C8 | Kỹ thuật | 40/40 test cũ và test mới đạt; thời gian thêm ≤ 10 giây cho chương 8 trang (không tính `ocr-check`) |

Không đạt C2, C4, C5 hoặc C7: **dừng và báo cáo.** Không chỉnh quy tắc theo H1/H2 rồi chấm lại trên chính bộ đó.

Cờ hai lần đọc được báo riêng: trên dữ liệu cũ nó cờ 19/72 dòng, và `ocr-check` mất khoảng 8 phút cho 72 dòng theo HANDOFF (tôi không đo lại).

### 1.8 File dự kiến sửa

| File | Thay đổi |
|---|---|
| `src/nsta/ocr_flags.py` (mới) | quy tắc và ánh xạ từ trong khối về id dòng |
| `src/nsta/extract.py` | gọi bước gắn cờ sau khi ghép khối |
| `src/nsta/verify.py` | so `ocr_text` theo từ, lưu kết quả bền, in lý do trên tờ kiểm |
| `src/nsta/cli.py`, `src/nsta/pipeline.py` | chỉ nếu cần để đưa cảnh báo vào tóm tắt và báo cáo QA |
| `tests/test_ocr_flags.py`, `tests/data/ocr_dev.jsonl` (mới) | bộ D và kiểm tra bất biến |
| file danh sách từ (mới, chỉ phương án B) | kèm giấy phép và SHA-256 |
| `skills/pdf-book-reader/SKILL.md`, `docs/HANDOFF.md` | cách đọc cờ và giới hạn |

### 1.9 Rủi ro

| Rủi ro | Giảm thiểu |
|---|---|
| Người kiểm chỉ xem dòng bị cờ | `ocr-sheets` không lọc; ghi câu giới hạn ở đầu tờ kiểm |
| Quá khớp với một chương | H1 và H2; không coi C1 là bằng chứng |
| Cờ quá ồn nên bị bỏ qua | C4, C5; không áp từ vựng cho tham khảo, nên lỗi tên riêng ở đó vẫn có thể sót |
| Danh sách từ thiếu thuật ngữ thần kinh | bổ sung từ lớp chữ và glossary; đo ở C5 |
| Gán nhầm từ bị cờ cho dòng OCR sau khi ghép khối | test cho từ bị chia giữa lớp chữ và OCR; không gán được thì cờ ở cấp khối, không bỏ |

---

## 2. Thống nhất thuật ngữ và văn phong

### 2.1 Hiện trạng

- Glossary có 101 thuật ngữ, tất cả `approved`, không có `locked`. Cột ghi chú của nhiều dòng cho thấy được duyệt theo chỉ dẫn chung ngày 26/11 (Q6).
- `qa` chỉ kiểm khi **dạng tiếng Anh đầy đủ** xuất hiện. Nguồn viết `liquid agents` nên mục `liquid embolic agent` không kích hoạt. Từ chưa có mục (aneurysm, embolic agent) không được kiểm.
- Không có kiểm tra biến thể bị cấm.
- Phase 2 bị loại vì văn phong giảm 0,5/5; điểm nhất quán thuật ngữ bằng nhau (4 và 4). Đó là đánh giá một lần chạy mỗi nhánh, không cho biết lỗi văn phong cụ thể nào cần sửa (Q3).

### 2.2 Thuật ngữ cần bác sĩ quyết định

Số đếm "bản dịch" là đếm chuỗi, không phân biệt hoa thường (trừ CCF), trên 50 đơn vị đã commit của ch457. Cột gợi ý là **đề xuất của Claude (`proposed`)**, chưa phải quyết định.

| # | Thuật ngữ | Bằng chứng | Câu hỏi | Gợi ý (`proposed`) |
|---|---|---|---|---|
| T1 | aneurysm (chưa có mục) | nguồn 7 lần; bản dịch dùng "túi phình" (4 chuỗi), "phình mạch" (2) và "phình động mạch" (chú thích tr. 4) | Một từ chung, hay "phình mạch/phình động mạch" cho bệnh lý và "túi phình" cho cấu trúc trên hình? | Phương án phân biệt, kèm quy tắc rõ |
| T2 | embolic agent (chỉ có mục `liquid embolic agent` = "chất gây thuyên tắc dạng lỏng") | "chất gây thuyên tắc" 6, "tác nhân gây thuyên tắc" 7; `liquid agents` (tr. 1) thành "tác nhân dạng lỏng" | "chất" hay "tác nhân"? Nếu "tác nhân" thì cần bạn đổi cả mục đã duyệt | "chất gây thuyên tắc", theo mục đã duyệt |
| T3 | CCF / CCFs | nguồn có 47 lần "CCFs" (đếm chuỗi); bản dịch 0 "CCFs", 15 "các CCF", còn lại "CCF". Báo cáo A/B ghi lệch số lần "CCF" ở đơn vị 14, 21, 47 | Bỏ "s" và chỉ thêm "các" khi cần nghĩa số nhiều? Được lược viết tắt khi câu lặp không? | Không dùng "CCFs"; "các" khi cần; không lược viết tắt có trong nguồn |
| T4 | fistula: **dò** hay **rò** | mục đã duyệt "dò"; bản dịch "dò " 40 chuỗi, "rò " 1 (`endoleak` = "rò nội mạch", cũng đã duyệt) | Giữ "dò" cho fistula và "rò" cho leak, hay đổi sang "rò"? | Chính tả y khoa nào đúng chuẩn nơi bạn dùng là việc bạn quyết; nếu giữ như hiện tại thì ghi rõ hai nghĩa |
| T5 | occlude / obliterate (chưa có mục) | "bít" 12 chuỗi, gồm "bít", "bít tắc", "bít kín", "bít tắc hoàn toàn" | Tách hai từ hay dùng chung "bít tắc"? | Chung "bít tắc"; "hoàn toàn" chỉ khi nguồn có |
| T6 | first-line approach | "đầu tay" 2; "hàng đầu" 1 (chú thích Hình 457.6). HANDOFF ghi còn mở. `second-line therapy` = "liệu pháp hàng thứ hai" | Đổi chú thích thành "đầu tay"? Cặp "đầu tay / hàng thứ hai" có ổn không? | "đầu tay" |
| T7 | exophthalmos và proptosis | hai mục đã duyệt cùng là "lồi mắt"; nguồn dùng cả hai trong một đoạn (tr. 2) | Giữ chung, hay chú tiếng Anh khi cần phân biệt? | Giữ chung |
| T8 | particle embolization; dense packing | "bằng các hạt" và "bằng hạt"; "nhồi coil thật dày" và "nhồi coil dày đặc" | Chốt một dạng cho mỗi từ | "thuyên tắc mạch bằng hạt"; "nhồi coil dày đặc" |
| T9 | true CCF | mục đã duyệt "CCF thực sự"; HANDOFF ghi là điểm mở | Giữ không? | Giữ, trừ khi bạn thấy sai nghĩa |

Hai điểm về **nghĩa**, không đưa vào glossary:

- **Đơn vị 6, tr. 1**, `its immediate branches`: bản hiện tại "các nhánh trực tiếp của nó"; một bản thử khác ghi "các nhánh tận gần của nó". Báo cáo A/B ghi vẫn chờ bác sĩ.
- **`properties of solidification nonadhesiveness`** (tr. 4): tôi đã render đoạn này từ PDF nguồn. **Bản in cũng không có dấu phẩy**, nên không phải lỗi trích xuất. Bản dịch: "đặc tính đông đặc không dính". Hỏi: đây là một đặc tính hay hai ("đông đặc" và "không dính")? Không sửa nguồn.

### 2.3 Thiết kế tối thiểu

1. **Bước 0, không cần mã:** bạn trả lời T1–T9. Claude chỉ thêm mục **mới** ở trạng thái `proposed`. Mục đã `approved` do bạn tự sửa trong CSV. Không dùng `glossary-add` cho mục đã có, vì lệnh này ghi đè cả dòng và đưa trạng thái về `proposed`.
2. Ghi quy tắc không phải thuật ngữ (T3, cách viết số nhiều, T5) vào `skills/medical-translator/SKILL.md`, ngắn, mỗi quy tắc một ví dụ. Skill có đến được người dịch qua gói `nsta batch` hay không cần kiểm khi làm: luật trong gói nằm ở `RULES` (`pipeline.py:165`).
3. **Kiểm tra biến thể:** `glossary/style_variants.csv` (en, preferred, avoid, status, notes). Chỉ cảnh báo khi nguồn có từ tiếng Anh **và** bản dịch chứa dạng `avoid`. Dòng `proposed` chỉ cảnh báo; Claude không đặt `approved`/`locked`; bước này không tạo lỗi chặn.
4. Sửa ch457 là việc riêng, chỉ khi bạn yêu cầu, qua `nsta batch --id` và `nsta submit`. Đổi glossary không tự đánh dấu cần dịch lại; bộ nhớ dịch có thể gợi ý cách viết cũ; `build` sẽ ghi đè DOCX đã duyệt (thử trên bản sao).

**File dự kiến:** `src/nsta/qa.py`, `src/nsta/glossary.py`, test mới, `glossary/style_variants.csv`, `skills/medical-translator/SKILL.md`, `skills/neurosurgery-glossary/SKILL.md`. CSV glossary chính chỉ đổi theo quyết định của bạn.

**Rủi ro:** khớp chuỗi tiếng Việt gây cờ giả ("túi phình" có thể đúng ở chú thích hình); quy tắc cứng làm câu văn gượng; một chương chưa đủ để chốt chuẩn cho cả sách.

### 2.4 Tiêu chí đạt

Chốt danh sách `avoid` sau khi bạn trả lời, **trước khi viết mã**.

| # | Tiêu chí | Ngưỡng |
|---|---|---|
| S1 | Bộ phát triển: các biến thể thuộc `avoid` trong commit ch457, được liệt kê tay trước | bắt 100% |
| S2 | Bộ giữ riêng: 40 cặp câu (20 chứa biến thể, 20 đúng dễ nhầm), do bạn hoặc phiên khác viết và băm trước khi viết mã | bắt ≥ 18/20; cờ giả ≤ 2/20 |
| S3 | Chương tiếp theo | ≤ 1 cảnh báo biến thể giả trên 10 đơn vị |
| S4 | An toàn | không thuật ngữ nào được Claude đặt `approved`/`locked`; commit và DOCX đã duyệt giữ nguyên băm |
| S5 | Văn phong, chỉ nếu đổi `RULES` hoặc skill | bác sĩ chấm mù cũ/mới trên đoạn chưa dùng để viết quy tắc: văn phong không giảm; không thêm lỗi y khoa nặng. Mẫu nhỏ nên chỉ là bằng chứng yếu |

---

## 3. Tự tách chương: có đáng làm không

**Đánh giá: chưa đáng làm.**

- Hiện toàn bộ một PDF được coi là một chương. `chapter_id` lấy số từ nhãn hình đầu tiên (`pipeline.py:45`), không có hình thì là `ch01`. PDF gộp nhiều chương sẽ mang tên chương đầu.
- Tín hiệu duy nhất đang có là heading cỡ ≥ 17 được xếp cấp 1. Ch457 chỉ có một, chưa kiểm được với ranh giới chương nào.
- PDF mẫu có **0 bookmark**. Chưa biết PDF cả cuốn của bạn có mục lục nhúng không.
- Tách sai ranh giới có thể làm mất hoặc lẫn đoạn, hình, tài liệu tham khảo.
- Tách tay mỗi chương một PDF là cách đang dùng, người dùng kiểm soát được. Công sức tách tay **chưa đo**.
- Thời gian xử lý cả sách 500 trang chưa đo.

**Điều kiện xem lại:** bạn dịch cả cuốn (từ khoảng 5 chương mỗi đợt) và việc tách tay là điểm tốn công. Khi đó bản tối thiểu là lệnh tách **theo khoảng trang bạn khai báo** (bookmark nếu có chỉ để gợi ý), tạo PDF con và không đổi file gốc; không tự đoán ranh giới. Cần kiểm riêng rằng PDF con giữ nguyên lớp chữ và nét vector. Tiêu chí: đúng 100% ranh giới trên ít nhất 10 chương được liệt kê tay trước.

Nếu bạn dùng tách tay, nên xác nhận mỗi PDF chỉ chứa một chương, kể cả khi trang đầu hoặc cuối dính chương kề.

---

## 4. Cách làm trên bản sao

1. Sao chép dự án sang thư mục mới, ví dụ `Desktop\NTA-phase3-work`. Không dùng, không mở `NTA-ab`, `NTA-ab-analysis`; không lấy gì từ `NTA-phase2-work`.
2. Lập băm SHA-256 của dự án thật. Bản sao cần môi trường chạy trỏ vào mã **của bản sao**; kiểm đường dẫn module trước khi chạy, vì `.venv` hiện tại cài dự án ở chế độ editable.
3. Khóa H1 và bộ S2 (băm) trước khi viết mã. Chốt ngưỡng ở mục 1.7 và 2.4.
4. Viết mã và chỉnh quy tắc chỉ bằng bộ D và S1. Sau đó chấm H1 và S2 một lần. H2 và S3 chấm khi có chương mới.
5. Báo cáo từng tiêu chí. **Chờ bạn duyệt** mới đưa vào dự án thật.
6. Khi được duyệt: sao lưu vào `backups/`, chỉ chép nếu file đích chưa đổi so với băm ở bước 2, rồi chạy lại test, `qa`, `validate` (không chạy `build` đè DOCX đã duyệt).

Thứ tự gợi ý: T1–T9 (không cần mã) → cờ OCR → kiểm tra biến thể.

---

## 5. Những gì chưa kiểm được

- Chỉ một chương, một bố cục, một loại PDF. Chưa có bảng thật.
- Phương án B (danh sách từ bên ngoài) chưa đo gì; ngưỡng 85% là mục tiêu, không phải dự báo.
- Ngưỡng 55% của phương án A đặt thấp hơn trần 64% ở mục 1.3; chưa chạy trên lỗi cấy.
- Không chạy lại `ocr-check`; dùng `cross_text` lưu trong bản sao lưu.
- Tôi đã tự xem ảnh cắt của cả 72 dòng (ảnh bị thu nhỏ khi hiển thị) và không phát hiện thêm lỗi. Đây không phải một lần kiểm độc lập hay của bác sĩ. 72 cờ `verified` hiện có do Claude đặt. Vì vậy "72 dòng sạch" ở C4 chỉ là giả định.
- Chữ số và 27 tài liệu tham khảo chưa được đối chiếu trọn chuỗi với bản gốc; số trích dẫn đi lùi chưa kiểm.
- Số đếm thuật ngữ là đếm chuỗi, chưa gióng từng lần xuất hiện nguồn–đích.
- Không chạy bộ test; không sửa mã nên kết quả 40/40 là theo báo cáo Phase 1.

---

## 6. Câu hỏi cho bạn

**Quyết định phạm vi**

- **Q1.** *Đã trả lời:* tách thẳng từ sách thì là PDF chữ thật (chưa kiểm trên file). **Còn cần:** đường dẫn file sách PDF trên máy.
- **Q2.** Bạn dịch **từng chương** hay **cả cuốn**? Khoảng bao nhiêu chương, mỗi chương bao nhiêu trang?
- **Q3.** Khâu nào bạn **tốn công sửa nhất**: lỗi OCR, thuật ngữ, văn phong, hình/bố cục DOCX, hay tài liệu tham khảo? Nếu là văn phong, xin 3–5 ví dụ câu "trước và sau khi bạn sửa".

**Cho cờ OCR**

- **Q4.** Chọn phương án A (không thêm gì) hay B (thêm danh sách từ tiếng Anh, cần bạn đồng ý tải một file có giấy phép mở)?
- **Q5.** Ai đối chiếu và khóa danh sách lỗi cho H2? Mức cờ giả ≤ 10/100 dòng có chấp nhận được không?

**Cho thuật ngữ**

- **Q6.** 101 mục `approved` đã được bác sĩ xem từng mục chưa, hay duyệt gộp? Có mục nào cần mở lại?
- **Q7.** Trả lời T1–T9 và hai điểm về nghĩa ở mục 2.2.
- **Q8.** Có muốn sửa lại ch457 theo các quyết định mới, hay chỉ áp dụng từ chương sau?

**Duyệt**

- **Q9.** Duyệt thứ tự mới ở mục 0 (hoãn cờ OCR, làm tách chương tối thiểu) và các ngưỡng ở mục 0.1 và 2.4? Q4 và Q5 tạm hoãn cùng mục 1.
