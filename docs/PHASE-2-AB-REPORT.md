# Giai đoạn 2: báo cáo thử A/B trên chương ch457 (26/11/2026)

## Kết luận: KHÔNG ĐẠT theo tiêu chí đặt trước (văn phong); bằng chứng còn yếu

Cập nhật sau khi bác sĩ chấm và giải mù gói 1. Điểm văn phong khoa học: Phase 1 **4,0**, Phase 2 `--continue` (B2)
**3,5**. Mức giảm **0,5** vượt mức cho phép 0,3. Nhất quán thuật ngữ 4 và 4. Bác sĩ không ghi lỗi nghiêm trọng hay
lỗi lớn ở bản nào. Phần kỹ thuật của B2 đạt. Chưa áp dụng Phase 2 vào dự án thật.

Giới hạn của kết luận:
- Một lần chạy, một người chấm, một điểm cho cả chương, thang bước 0,5.
- Người chấm đã thấy bản dịch phiên A trước đó, nên không mù hoàn toàn.
- Gói 3 (Phase 1 so với Phase 1) chưa được chấm, nên không biết chênh 0,5 có nằm trong dao động giữa hai lần chạy không.
- Reviewer LLM chấm văn phong theo hướng ngược lại (A 3,8; B2 4,0). Reviewer chỉ hỗ trợ, không thay điểm bác sĩ.
- Kết quả này không chứng minh `--continue` là nguyên nhân.

Chi tiết ở mục G.

**Quyết định của người dùng (26/11/2026): đóng Phase 2, không áp dụng.** Dự án thật giữ quy trình Phase 1. Code
Phase 2 (`NTA-phase2-work`) và dữ liệu thử nghiệm được giữ lại. Các việc còn mở ở cuối báo cáo không chặn việc đóng.

## 0. Các nhánh và những điểm lệch so với thiết kế

| Nhánh | Cấu hình | Phạm vi |
|---|---|---|
| A | Phase 1, JSON | 9 batch |
| B | Phase 2, text, mọi request ở chế độ đầy đủ | 9 batch |
| B2 | Phase 2, text, `--continue` | 9 batch |
| A2 | Phase 1, JSON (đo dao động giữa hai lần chạy) | 3 batch đầu |

1. **B không chạy `--continue`.** Lệnh dịch do Claude soạn không nhắc cờ này, và các bước kiểm trước khi chạy không
   phát hiện. B2 được thêm sau khi đã thấy kết quả B, được người dùng duyệt, kèm một câu yêu cầu `--continue`.
   B giữ nguyên làm số liệu của chế độ đầy đủ.
2. **Tiêu chí "giảm ít nhất 50% ký tự request" được người dùng bỏ sau khi đã thấy số của B và B2.** Tiêu chí mới:
   giảm càng nhiều càng tốt, chất lượng dịch phải được giữ.
3. **Có người nhắn thêm sau khi dịch xong.** A: góp ý thuật ngữ lúc 14:31 (b02 được nộp lại, 2/5 unit đổi), sau đó
   "làm tiếp" khiến phiên chạy `qa`, `build`, `validate`, `ocr-sheets` và đọc `blocks.jsonl`. B2: "Sửa b01" lúc 16:48:50.
   Số đo và bản dịch đem so đều cắt **trước** các tin nhắn này. Commit gốc còn nguyên.
4. **Mỗi cấu hình chỉ chạy một lần.** A2 chỉ phủ 3 batch. Các lệnh dịch của nhánh Phase 1 và Phase 2 khác nhau theo
   thiết kế.

## A. Toàn vẹn và môi trường

| Điều kiện | A | B | B2 | A2 |
|---|---|---|---|---|
| Sonnet 5.5 và `medium` ở mọi lượt gọi trong đoạn dịch | PASS | PASS | PASS | PASS |
| Không gọi advisor hay subagent | PASS | PASS | PASS | PASS |
| Advisor không được cấu hình | FAIL | FAIL | FAIL | FAIL |
| Không có model phụ (Haiku) | CHƯA XÁC ĐỊNH | CHƯA XÁC ĐỊNH | CHƯA XÁC ĐỊNH | CHƯA XÁC ĐỊNH |
| Không compaction, không đọc thẳng dữ liệu dịch, không lệnh cấm (trong đoạn dịch) | PASS | PASS | PASS | PASS |
| `dich-chuong` đúng như thiết kế (có ở B, B2; không có ở A, A2) | PASS | PASS | PASS | PASS |
| Số batch đã commit | 9/9 | 9/9 | 9/9 | 3/3, không lấy b04 |
| Nguyên văn nguồn đến model (`verify-delivery`) | 9/9 | 9/9 | 9/9 | 3/3 |
| `ab-audit` | xem ghi chú | hợp lệ | hợp lệ | hợp lệ |

- **Advisor:** công cụ advisor (`claude-opus-5-5`) được ứng dụng khai báo nhưng không bị gọi. Người dùng đã chấp nhận
  điểm này ở nhánh A; các nhánh sau áp dụng như vậy.
- **Haiku:** bản ghi `cost-state` của A, B, B2 chỉ liệt kê Sonnet 5.5; A2 không có bản ghi này. Tổng trong
  `cost-state` lớn hơn tổng cộng theo từng lượt gọi (đọc cache cả phiên: A 11,82 so với 10,13 triệu; B 3,48 so với
  3,21; B2 4,07 so với 3,66). Có phần sử dụng không hiện trong bản ghi từng lượt, nên không chuyển thành PASS.
- **`ab-audit` của A:** không dùng làm bằng chứng cho đoạn dịch. Công cụ này xét cả phiên, và sau đoạn dịch A đã chạy
  lệnh cấm. `verify-delivery` của A được chạy trước đó trên toàn phiên (b02 là bản sau can thiệp). Việc không có lệnh
  cấm trong đoạn dịch được kiểm bằng `count_arm.py` trên cửa sổ thời gian.
- **Plugin:** 9 plugin `token-saving-mods` tắt trong cài đặt; nhật ký không có dấu hiệu chúng chạy (bằng chứng gián tiếp).
- **Khác biệt môi trường:** tin nhắn đầu của B, B2, A2 có ghi chú của ứng dụng nêu tên và mã các phiên mở trước đó
  (A không có). Không thấy nhánh nào đọc hay nhắn sang phiên khác. Thư mục ghi chú chung giữa các phiên trống ở mỗi
  lần kiểm. Mục công cụ nạp sau `claude-artifacts` có ở A, B2, A2 và không có ở B (chưa tìm hiểu).
- **Cô lập dữ liệu:** hash của A không đổi trong lúc B và B2 chạy; B không đổi trong lúc B2 chạy. Sau A2, thay đổi
  duy nhất ở A, B, B2 so với mốc đã lưu là lần sửa b01 trong B2.
- Trước khi chạy, PDF, glossary, source blocks, thứ tự batch trùng nhau giữa các nhánh; công cụ đóng băng trùng bản
  gốc tương ứng. B2 được dựng từ cùng mẫu, không có commit hay TM.

## B. Chi phí đo được (đoạn dịch)

| Chỉ số | A | B | B2 | A2 (3 batch) | B2 so với A |
|---|---|---|---|---|---|
| Lượt gọi model | 30 | 23 | 23 | 12 | −23,3% |
| Token input (không tính cache) | 62 | 50 | 50 | 26 | |
| Token output | 26.603 | 31.810 | 33.815 | 10.189 | +27,1% |
| trong đó thinking | 2.462 | 2.357 | 4.415 | 1.221 | |
| Token đọc cache | 4.027.191 | 3.021.668 | 2.620.188 | 1.092.239 | −34,9% |
| Token ghi cache (loại 1 giờ) | 129.336 | 119.275 | 89.503 | 38.212 | −30,8% |
| Số bản request gửi đi | 13 | 14 | 15 | 4 | |
| Ký tự của mọi request | 218.234 | 180.493 | 113.295 | 56.483 | **−48,1%** |
| Lần nộp / bị từ chối | 13 / 0 | 12 / 0 | 12 / 0 | 4 / 0 | |

- B so với A: ký tự −17,3%, token output +19,6%, đọc cache −25,0%, ghi cache −7,8%.
- B2 gửi lần đầu cho 9 batch hết 47.775 ký tự; 6 bản gửi thêm chiếm 65.520 ký tự (58%).
- Theo tiêu chí cũ (giảm ít nhất 50%): B2 thiếu 1,9 điểm.
- `usage-report` cho **cả phiên** (gồm kiểm môi trường và các lượt sau can thiệp; không dùng để so sánh):
  A 59 lượt gọi, B 26, B2 31, A2 15. File: `results\*_usage_report.json`.
- Không quy đổi sang giá API.

### Hạn mức Pro (số của ứng dụng, tính chung cả tài khoản)

| Thời đoạn | Hạn mức 5 giờ | Hạn mức tuần |
|---|---|---|
| A: trước khi gửi → khoảng 14:45 | 62% → 71% | 57% → 58% |
| B | 2% → 7% | 58% → 59% |
| B2 | 8% → 12% | 59% → 60% |
| A2 | 16% → 17% | 60% → 60% |
| Sau hậu kiểm và reviewer | 23% | 61% |

Các số này gồm cả phiên điều phối; khoảng của A còn gồm việc sau khi dịch. A thuộc cửa sổ 5 giờ khác. Phần trăm bị
làm tròn. **Không so sánh được mức dùng hạn mức giữa các nhánh.**

## C. QA, validate, M5

QA, build, validate chạy trên **bản sao sạch** (`NTA-ab-analysis\posthoc`), dựng từ `_template` bằng cách nộp lại
commit cuối cùng của từng batch trong đoạn dịch, cùng một công cụ Phase 1 đã đóng băng. Bản dịch trong bản sao trùng
khít commit gốc. Các thư mục nhánh không bị ghi thêm.

| | A | B | B2 |
|---|---|---|---|
| QA: lỗi / cảnh báo | 0 / 4 | 0 / 4 | 0 / 4 |
| Độ phủ unit | 50/50 | 50/50 | 50/50 |
| Validate | đạt | đạt | đạt |
| DOCX chứa bản dịch mới | 50/50 | 50/50 | 50/50 |
| Unit trùng nguyên văn bản đã duyệt cũ | 12 | 12 | 13 |

- 4 cảnh báo giống nhau ở ba bản: thứ tự số trích dẫn đi lùi, và 3 dòng OCR tin cậy thấp ở trang 7–8 (tên tác giả).
- Unit trùng bản cũ là tiêu đề ngắn (tối đa 35 ký tự); B2 thêm một đoạn 46 ký tự.
- Không build cho A2.
- **M5:** trong phiên dịch, mọi lần nộp được nhận của B (12/12) và B2 (12/12) có `delivery: verified`;
  `verify-delivery` xác nhận 9/9 cho mỗi nhánh. Không dùng `--allow-unverified`, không có từ chối `delivery_*`.
  Phase 1 không có cổng này.
- **`--continue` (B2):** b01 đầy đủ, b02–b09 lần đầu đều ở chế độ `continue`. Khi lấy lại b02, b03, b06 để sửa,
  request ở chế độ đầy đủ (đúng thiết kế khi gọi `batch --id`).

## D. Lỗi, lần làm lại, điều không xác minh được

- **Nộp lại sau khi đã commit:** A: b03, b05, b06, b08. B: b03 một lần, b07 hai lần. B2: b02, b03, b06 (để hết cảnh
  báo thuật ngữ). A2: b03. Lý do ở A, A2 và lần nộp thứ ba của b07 trong B chưa được kiểm.
- **Lỗi quy trình của Claude:** thiếu `--continue` trong lệnh B.
- **Mở A2:** ứng dụng chặn hai lần (không cho mở phiên ở thư mục khác trong lượt tự tiếp tục; thư mục chưa được tin
  cậy). Không lách; lần mở thứ ba theo yêu cầu của người dùng thành công.
- **Công cụ còn thiếu sót:** `ab-audit` không phát hiện advisor và coi việc thiếu `cost-state` là sạch;
  `verify-delivery` báo `all_verbatim` cả khi chạy dở và chỉ tính bản request lớn nhất mỗi batch. Báo cáo dùng thêm
  `count_arm.py` và đếm số batch riêng.
- **Giới hạn chấm mù:** người dùng đã thấy bản dịch trong phiên A, và có người đã tương tác với B2 sau khi dịch.
  Không thể coi việc chấm của người dùng là mù hoàn toàn. Nếu được, nhờ thêm một bác sĩ chưa xem.
- **Nguồn nghi lỗi, cần đối chiếu PDF:** "properties of solidification nonadhesiveness" (b05; B2 và reviewer cùng nêu).
  Reviewer còn ghi nhận ba chỗ ngữ pháp tiếng Anh bất thường (unit số 29, 31, 45 của gói 1). Chưa đối chiếu với PDF.

## E. Tài liệu chấm mù

Thư mục: `<Desktop>\NTA-ab-analysis\grading`

| Gói | So sánh | Dùng để |
|---|---|---|
| `pack1_A_vs_B2` (50 unit) | Phase 1 với Phase 2 `--continue` | **Gói chính** |
| `pack3_A_vs_A2` (27 unit) | Phase 1 với Phase 1 | Mức dao động tự nhiên |
| `pack2_A_vs_B` (50 unit) | Phase 1 với Phase 2 chế độ đầy đủ | Tùy chọn |

Trong mỗi gói: `blind_by_unit.md` (X/Y đảo ngẫu nhiên theo từng unit), `doc1.md`, `doc2.md` (cả chương).

**Chưa mở trước khi chấm xong:** `key_DO_NOT_OPEN_BEFORE_GRADING`, `reviewer_*`, `automatic_metrics.json`,
và thư mục `posthoc` (DOCX ở đó ghi tên nhánh).

**Cách chấm:** với mỗi unit, ghi lỗi của X và Y theo ba mức (nghiêm trọng / lớn / nhỏ) kèm bằng chứng; chú ý thiếu
hoặc thêm ý, số, đơn vị, phủ định, giải phẫu, bên trái/phải, cùng bên/đối bên, ý nghĩa lâm sàng. Với `doc1`, `doc2`,
chấm văn phong khoa học và tính nhất quán thuật ngữ theo thang 5.

### Kiểm tự động (không phát hiện được đảo phủ định, nhầm bên hay sai nghĩa)

Kết quả như nhau ở hai phía của cả ba gói: không bỏ sót thuật ngữ glossary (273 lần ở gói đủ chương, 93 ở gói 3);
không lệch số, ký hiệu đơn vị, marker, tham chiếu hình, số câu. Mỗi phía có 3 unit lệch số lần xuất hiện từ viết tắt
ở gói 1 và 2, và 2 unit ở gói 3; cần xem khi chấm. Số unit trùng hệt: A–B 17/50, A–B2 16/50.

### Reviewer LLM (chỉ hỗ trợ; cùng họ model với người dịch)

Một subagent Sonnet đọc đủ gói 1 (50 unit) và gói 3 (27 unit), không mở khóa giải mù.

| Gói | Nghiêm trọng | Lớn | Nhỏ | Trong đó không chắc |
|---|---|---|---|---|
| 1 (cộng cả hai phía) | 0 | 1 | 15 | 7 |
| 3 (cộng cả hai phía) | 0 | 0 | 9 | 3 |

Lỗi nào thuộc nhánh nào **chưa được giải mù**, để không ảnh hưởng người chấm. Reviewer không đối chiếu PDF, hình hay
glossary. Việc nó không thấy lỗi nghiêm trọng không chứng minh là không có.

## F. Đối chiếu tiêu chí

| Tiêu chí | Trạng thái (B2 so với A) |
|---|---|
| Không có lỗi dịch nghiêm trọng do quy trình mới | Đạt: bác sĩ không ghi lỗi nghiêm trọng; reviewer cũng không |
| Không mất, không thêm nội dung | Kiểm tự động không thấy lệch; bác sĩ không ghi lỗi nghiêm trọng hay lớn |
| Không lỗi số, đơn vị, phủ định, giải phẫu, bên, ý nghĩa lâm sàng | Bác sĩ không ghi lỗi nghiêm trọng hay lớn. **Một điểm giải phẫu chờ bác sĩ phân xử** (mục G) |
| Thuật ngữ và tính nhất quán không kém hơn | Đạt: 4 và 4; glossary không bỏ sót ở cả hai |
| Văn phong giảm không quá 0,3/5 | **KHÔNG ĐẠT:** giảm 0,5 (4,0 → 3,5) |
| Giảm ký tự request (nhiều nhất có thể; mốc 50% đã bỏ) | Giảm 48,1% trong một lần chạy |
| Số lượt gọi model giảm | Đạt trong một lần chạy: 30 → 23 |
| QA và validate không lỗi | Đạt |
| M5 xác minh 9/9 | Đạt |

**Kết luận: KHÔNG ĐẠT** (tiêu chí văn phong), với các giới hạn nêu ở đầu báo cáo.

## G. Bác sĩ chấm gói 1 và kết quả giải mù

Điểm được ghi nguyên văn trước khi mở khóa (`grading\user_grades_verbatim.md`). Câu trả lời đầy đủ đầu tiên trùng
từng chữ với câu mẫu Claude đưa ra. Claude đã hỏi lại, và người dùng xác nhận đó là kết quả tự chấm rồi mới giải mù.
Mục E và F ở trên được viết trước khi chấm, trừ bảng tiêu chí đã cập nhật.

| | doc1 = A (Phase 1) | doc2 = B2 (Phase 2) |
|---|---|---|
| Bác sĩ: văn phong | 4,0 | 3,5 |
| Bác sĩ: nhất quán thuật ngữ | 4 | 4 |
| Reviewer: văn phong / nhất quán | 3,8 / 3,4 | 4,0 / 3,7 |
| Reviewer: lỗi lớn / nhỏ (gói 1) | 0 / 8 | 1 / 7 |

- Bác sĩ đọc đủ 50 unit, không ghi lỗi nghiêm trọng hay lỗi lớn ở X lẫn Y; không ghi lỗi nhỏ.
- Kiểm tự động: ba unit (14, 21, 47) lệch số lần xuất hiện "CCF", giống nhau ở cả A và B2.
- **Chờ bác sĩ phân xử (unit 6, trang 1).** EN: "the cavernous internal carotid artery or its immediate branches".
  A: "các nhánh trực tiếp của nó". B2: "các nhánh tận gần của nó". Reviewer xếp B2 là lỗi lớn: "nhánh tận" dễ hiểu
  là nhánh tận cùng, và "tận gần" không phải cách gọi giải phẫu rõ nghĩa. Bác sĩ không ghi lỗi này khi chấm.
  Phân xử bây giờ không còn mù. Dù kết quả thế nào, kết luận KHÔNG ĐẠT không đổi.
- Khóa và file reviewer của gói 3 **chưa mở**.

## Việc còn chờ người dùng

1. Phân xử unit 6. Tùy chọn: chấm gói 3 để biết mức dao động giữa hai lần chạy.
2. Đối chiếu câu nguồn ở b05 với PDF.
3. Phiên A từng báo người dùng đã duyệt 6 thuật ngữ, nhưng không thấy tin nhắn nào như vậy trong nhật ký A. Chưa coi
   là đã duyệt; glossary không đổi.
4. 9 plugin vẫn tắt (ảnh hưởng mọi dự án); chỉ bật lại khi người dùng yêu cầu.
5. Trước khi Phase 2 được áp dụng, `nsta build` ở dự án thật **vẫn ghi đè DOCX đã duyệt**.

## Hướng giảm thêm (chưa làm, chưa kiểm)

Phần lớn ký tự còn lại của B2 đến từ việc lấy lại nguyên request ở chế độ đầy đủ để sửa cảnh báo thuật ngữ. Nên xem
liệu có thể báo vấn đề thuật ngữ trước khi commit, hoặc chỉ gửi lại unit cần sửa. Mọi thay đổi phải giữ quy tắc chỉ
dịch từ nguyên văn đã xác minh và cổng M5, rồi được đo lại cả chi phí lẫn chất lượng.

Dữ liệu thử nghiệm: `<Desktop>\NTA-ab` (A, B, B2, A2) và `NTA-ab-analysis` (`results`, `posthoc`,
`grading`). Không sửa hoặc xóa.
