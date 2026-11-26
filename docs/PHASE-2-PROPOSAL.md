# Đề xuất Phase 2: tối ưu token và workflow

Ngày 2026-11-26. **Trạng thái: chờ duyệt.** Lượt này chỉ khảo sát: không sửa code, không cài thư viện, không dịch lại.

Nhãn nguồn:
- **[Mã]**: đọc từ source.
- **[Đo]**: đo hôm nay. Phép gọi `next_batch` chạy trên bản sao trong thư mục tạm.
- **[Audit]**: lấy từ `PDF-TOKEN-AUDIT-2026-11-26.md` (phần lớn đọc qua bản tóm tắt), chưa đo lại.
- **[Ước tính]**: chưa kiểm chứng.

## 0. Tóm tắt

| Request cho cả chương (9 batch, translation memory rỗng) | Ký tự | So hiện tại |
|---|---|---|
| Hiện tại, JSON [Đo] | 125.195 | |
| A: định dạng chữ gọn, mỗi batch một phiên mới [Đo trên nguyên mẫu định dạng] | 100.331 | −20% |
| B: định dạng gọn, một phiên, luật và `previous_context` chỉ gửi ở batch đầu [Đo như trên] | 40.839 | −67% |

- Đây là **ký tự của request**, không phải token, cũng không phải % hạn mức Pro.
- Glossary liên quan vẫn gửi đầy đủ ở mọi batch.
- Theo [Audit], phần lớn token đến từ việc mỗi lần gọi đọc lại ngữ cảnh. Vì vậy giảm số lần gọi và dùng phiên dịch riêng, ngắn quan trọng không kém việc thu nhỏ request.

Năm việc phát hiện cần xử lý trước khi tối ưu hoặc A/B:

1. **Translation memory (TM) làm nhiễu A/B.** [Đo] TM có 39 đoạn, tất cả của chương mẫu. Dịch lại thì request nhận 36 gợi ý lấy từ bản dịch cũ và phình từ 125.195 lên 184.330 ký tự.
2. **`build` ghi đè DOCX đã duyệt.** [Mã] Tên file cố định (`docx_path`). File `.md` và `out/figure_map.json` cũng bị ghi đè.
3. **`agents/reviewer.md` trỏ sai dữ liệu.** [Mã] Nó đọc `work/translated/*.json`, thư mục Phase 1 không còn dùng. Reviewer có thể chấm bản dịch cũ.
4. **Có công cụ tóm tắt file dài trong môi trường này.** [Đo] Trong lượt khảo sát, đọc file dài trả về ghi chú do Haiku viết, không phải nguyên văn. Nếu phiên dịch đọc file request kiểu này, Claude sẽ không thấy đúng chữ nguồn. Công cụ này không thuộc mã dự án.
5. **Skill và agent của dự án không được nạp.** [Đo] `medical-translator`, `translator`, `reviewer` không có trong danh sách skill và agent của phiên này. Hướng dẫn trong đó chỉ có tác dụng khi Claude tự mở file.

## 1. Workflow hiện tại

```
prepare (import -> extract -> figures -> plan)          Python
ocr-check, ocr-sheets -> xem ảnh -> ocr-apply           Python + Claude
lặp: nsta batch -> Claude dịch -> ghi JSON -> nsta submit
glossary-add / gộp pending_new_terms                    Claude, một phần bằng mã tạm [Audit]
qa -> build -> validate                                 Python
review độc lập                                          chưa từng chạy [Audit]
```

Python không gọi model. [Audit] ghi 17 lần gọi "dịch thuần" cho 9 batch (khoảng 1,9 lần mỗi batch) trong cả vòng dịch 42 lần gọi. Phần chênh gồm sửa lỗi và việc xen giữa.

### 1.1. Thành phần một request [Mã + Đo, TM rỗng]

| Thành phần | Ký tự | Tỷ lệ | Bắt buộc? |
|---|---|---|---|
| `previous_context`: 4 đơn vị trước, cả EN và VI | 53.500 | 43% | Chỉ khi Claude không còn bản dịch trước trong ngữ cảnh |
| `units` | 32.893 | 26% | Có (chữ nguồn 29.109) |
| `glossary` (219 lượt mục, 92 mục khác nhau) | 24.475 | 20% | Có |
| `rules` (lặp 9 lần) | 8.487 | 7% | Có, ít nhất một lần mỗi phiên |
| `batch_id`, `book`, `src_hash` | 936 | <1% | Giữ `batch_id`; `src_hash` vẫn lưu trong file |
| `translation_memory` | 18 | 0% | Chỉ khi có gợi ý |

Phần còn lại là dấu ngoặc và dòng ngoài các giá trị. Bản JSON không thụt lề là 112.492 ký tự, ít hơn khoảng 10%.

Ghi chú:
- 9 file request đang lưu trong `work/batches/` có từ trước Phase 1 (ID cũ, không có `src_hash`). Không dùng chúng để đo format hiện tại.
- Bản dịch Claude trả về là 28.553 ký tự JSON.
- `submit` in lại toàn bộ `new_terms`: 5.065 ký tự trong cả chương (44 mục).
- `nsta batch` vừa in ra màn hình vừa ghi file. Đọc thêm file là đưa cùng nội dung vào ngữ cảnh lần thứ hai.

### 1.2. Context management (câu A)

**Thông tin bị gửi lặp:** `rules`, glossary (127 trong 219 lượt là mục đã gửi), `previous_context` (32 lượt đơn vị), nội dung `new_terms` vọng lại. Khi TM có gợi ý, mỗi gợi ý còn lặp lại cả đoạn EN nguồn, kể cả khi khớp 100%.

**Có cần `previous_context` không?**

| Tình huống | Cần? |
|---|---|
| Cùng phiên, chưa nén ngữ cảnh, batch liền trước do chính phiên này dịch | Không. Bản đã nộp vẫn nằm trong ngữ cảnh |
| Phiên mới, tiếp tục sau khi dừng | Có |
| Sau khi ngữ cảnh bị nén, hoặc không chắc | Có |
| Dịch lại một batch ở giữa chương | Có |

Python không biết Claude còn nhớ gì. Vì vậy **mặc định luôn gửi đủ**. Chỉ khi Claude chủ động gọi `--continue` thì mới bỏ `rules` và `previous_context`.

**Handoff và TM có thay được không?**
- Handoff do Claude viết: không dùng thay. Nó tốn output và là bản diễn lại, có thể sai. Phiên mới chỉ cần `nsta status` rồi `nsta batch` chế độ đầy đủ, vì ngữ cảnh lấy từ commit.
- TM: không thay được. TM tìm theo độ giống chuỗi, không theo thứ tự chương. Nó chỉ có ích cho đoạn lặp giữa các chương hoặc sách. Lần dịch tuần tự đầu không có gợi ý nào [Audit].
- TM nhận đoạn ngay khi `submit` đạt kiểm tra tự động, **chưa qua bác sĩ duyệt**. Chỉ coi là gợi ý.

**Giữ nhất quán mà không gửi lại lịch sử:**
- Glossary liên quan ở mọi batch (cơ chế chính).
- Một phiên dịch cho một chương, batch đúng thứ tự.
- Khi mở phiên mới: gửi `previous_context`, thêm dàn ý đề mục và danh sách chữ viết tắt đã giới thiệu, đều do Python tạo từ mã. Cái sau phục vụ quy tắc "lần nhắc đầu tiên".
- Cuối chương: QA và review kiểm tra nhất quán giữa các batch.

### 1.3. Translation request (câu B)

- **Chỉ gửi glossary liên quan:** đã làm rồi (`gl.subset_for`). [Đo] 13/219 lượt mục chỉ khớp qua chữ viết tắt, ví dụ ICA kéo theo "internal carotid artery". Nên giữ, vì cần cho quy tắc lần nhắc đầu và tiết kiệm được rất ít.
- Phép khớp theo chuỗi có thể bỏ sót dạng rút gọn như "superior and inferior ophthalmic veins" [Mã + skill glossary]. Cắt glossary chặt hơn sẽ làm rủi ro này tăng.
- **Chỉ gửi glossary mới (delta):** không khuyên. Nguyên mẫu gọn gửi đủ mọi batch tốn khoảng 8 nghìn ký tự glossary cho cả chương. Delta chỉ bớt thêm khoảng 5 nghìn [Ước tính từ 92/219 mục]. Đổi lại Claude phải nhớ cách dịch từ xa và Python phải theo dõi trạng thái phiên. Đây là điểm khác với đề xuất mục 4 trong [Audit].
- **Không gửi lại đoạn đã dịch:** `units` chỉ chứa batch được yêu cầu. Văn bản đã dịch chỉ quay lại qua `previous_context` và TM, xử lý bằng `--continue` và `--no-tm`.

### 1.4. Workflow (câu C)

| Việc đang làm tay | Tự động hóa |
|---|---|
| Gọi `submit`, rồi gọi `batch` | `submit --next`: đạt thì in tóm tắt và batch kế |
| Gửi lại cả JSON khi vài đơn vị bị từ chối | `submit --patch`: chỉ gửi đơn vị lỗi, Python ghép vào bản nháp rồi kiểm tra **toàn bộ** |
| Chạy rời `qa`, `build`, `validate` | `finish`, dừng ở lỗi đầu tiên |
| Gộp thuật ngữ chờ bằng mã tạm | `glossary-merge`, chỉ thêm `proposed`, không sửa mục đã có |
| Tự ghép nguồn và bản dịch cho reviewer | `review-pack`, chỉ đọc qua `committed_translations` |
| Cộng usage bằng script tạm | `usage-report` |

**Một lệnh đơn giản?** Python không thể tự gửi yêu cầu dịch cho model khi không dùng API. Phương án phù hợp kiến trúc là một **skill dịch** (ví dụ `/dich-chuong <book>`) điều khiển vòng lặp: `batch` → dịch → `submit --next` → lặp → `finish`. Người dùng gõ một lệnh. Không đề xuất để Python gọi `claude -p`.

**Một chu trình mỗi batch:**
- Bước 1: Claude ghi JSON bằng công cụ Write, rồi gọi `submit --next`. Còn 2 lượt công cụ mỗi batch, có thể không tách thành 2 lần gọi model. Phải đo.
- Bước 2 (sau khi qua test mã hóa): `submit ... -` nhận JSON qua stdin bằng heredoc trong Git Bash. Một lượt công cụ vừa nộp vừa lấy batch kế. Python lưu bản nháp **trước khi** kiểm tra. Không dùng pipe của PowerShell 5.1 vì dễ hỏng tiếng Việt.
- Mục tiêu: khoảng 1 lần gọi mỗi batch, cộng 1 lần cho mỗi lần bị từ chối [Ước tính].

**Tách hai workflow:**

| | Phát triển phần mềm | Dịch sách |
|---|---|---|
| Phiên | Riêng | Riêng, một chương một phiên |
| Đọc | `docs/`, `src/`, `tests/` | Skill dịch, `AGENTS.md` (đã tự nạp), đầu ra lệnh `nsta` |
| Không làm | Dịch nội dung thật | Sửa code, đọc `docs/` và `src/`, hỏi việc khác |
| Khi lỗi công cụ | Sửa ở đây | Dừng, chuyển sang phiên phát triển |

Skill dịch đặt ở `.claude/skills/` để được tự nhận. Phải kiểm tra trong phiên mới.

[Đo] Phiên khảo sát này có phần nền khoảng 55,4 nghìn token: công cụ hệ thống 22,2 nghìn, công cụ MCP 13,7 nghìn, system prompt 10,5 nghìn, skill 7,5 nghìn, memory 1,4 nghìn. Tắt connector và plugin không dùng trong phiên dịch có thể giảm một phần hai mục MCP và skill. Mức giảm chưa đo, và đây là cài đặt do bạn quyết định.

## 2. Những điểm gây lãng phí token (xếp theo mức tin là lớn)

1. Phiên dài, lẫn gỡ lỗi và hỏi đáp: mỗi lần gọi đọc lại toàn bộ lịch sử [Audit].
2. Phần nền cố định của mỗi lần gọi [Đo, mục 1.4].
3. Số lần gọi dư: lệnh rời, in lại request, đầu ra dài, log INFO [Audit].
4. `previous_context` trong cùng phiên: 43% request [Đo].
5. Định dạng JSON và `rules` lặp lại [Đo].
6. `new_terms` vọng lại: khoảng 5 nghìn ký tự [Đo].
7. TM khi dịch lại: thêm 59 nghìn ký tự [Đo].
8. Gửi lại cả batch khi bị từ chối. Chưa đo, vì `progress.log` không ghi lần từ chối [Mã].

## 3. Thay đổi đề xuất và phân loại

### Bắt buộc

| ID | Nội dung | Lý do |
|---|---|---|
| M1 | `usage-report` và ghi số đo payload (ký tự request, ký tự trả về, số lần nộp, số lần bị từ chối) | Không có mốc trước thì không kết luận được |
| M2 | Môi trường A/B cô lập, TM rỗng, thêm cờ `--no-tm` | Tránh nhiễm bản dịch cũ |
| M3 | Chặn ghi đè DOCX đã có. `build` và `finish` từ chối nếu thiếu `--overwrite`, kiểm tra trước khi ghi bất cứ gì | Bảo vệ bản đã duyệt. Phải xong trước `finish` |
| M4 | `review-pack` và sửa `agents/reviewer.md` | Reviewer phải chấm đúng bản đã commit |
| M5 | Phiên dịch chỉ nhận chữ nguồn từ đầu ra lệnh. Request kết thúc bằng dòng `END units=N`. Thiếu dòng này, hoặc nội dung bị tóm tắt hay cắt, thì dừng | Chặn dịch từ nội dung không nguyên văn. Cũng giữ yêu cầu dịch bằng Sonnet 5.5 |

### Nên thực hiện

| ID | Nội dung | Tác dụng |
|---|---|---|
| N1 | In request dạng chữ gọn (`batch --format text`). JSON đầy đủ vẫn là mặc định và vẫn lưu file | −20% [Đo nguyên mẫu] |
| N2 | `--continue`: bỏ `rules` và `previous_context` khi cùng phiên | Cùng N1: −67% [Đo nguyên mẫu]. Nếu A/B cho thấy Claude lơi quy tắc, gửi lại `rules` mỗi batch, vẫn khoảng −61% [Ước tính] |
| N3 | `submit --next`, đầu ra ngắn: số `new_terms` thay cho nội dung, cảnh báo giữ đầy đủ | Ít lần gọi |
| N3b | Nộp qua stdin, chỉ sau khi test mã hóa đạt | Hướng tới 1 lượt mỗi batch |
| N4 | `submit --patch` | Giảm output khi sửa lỗi |
| N5 | Skill dịch riêng, quy tắc tách phiên; cập nhật `medical-translator` cho khớp `--continue` | Giảm lịch sử và nhầm việc |
| N6 | `finish`, `glossary-merge`, giảm log INFO | Ít thao tác tay |
| N7 | Chế độ đầy đủ thêm dàn ý đề mục và chữ viết tắt đã giới thiệu | Bù nhất quán, tốn thêm ít ký tự (chưa nằm trong số −20% và −67%) |
| N8 | Gợi ý TM khớp 100% **và nguồn trùng từng ký tự** thì không lặp lại EN | Khớp 100% hiện bỏ qua hoa thường và khoảng trắng nên cần kiểm tra thêm |

### Chưa nên thực hiện

| Nội dung | Lý do |
|---|---|
| Glossary delta | Lợi thêm nhỏ, tăng rủi ro lệch thuật ngữ |
| Cắt glossary khớp qua chữ viết tắt, rút gọn `rules` hoặc glossary | Trái nguyên tắc, lợi nhỏ |
| Bỏ hay cắt ngắn `previous_context` ở phiên mới | Mất mạch nối |
| Handoff hoặc TM thay `previous_context` | Xem mục 1.2 |
| Gửi toàn văn chương đầu phiên ([Audit] mục 3) | Tốn thêm khoảng 29 nghìn ký tự, lợi ích chưa chứng minh. Có thể thử riêng sau |
| Tăng `BATCH_WORDS` | Đổi kế hoạch batch, tăng rủi ro bỏ sót, làm nhiễu A/B |
| Đổi model, giảm mức suy nghĩ, dịch song song | Trái nguyên tắc |
| API, hoặc Python gọi `claude -p` | Đổi kiến trúc |
| Cờ OCR bằng từ vựng, tự tách chương | Thuộc Phase 3 trở đi |

## 4. File và module dự kiến sửa

| File | Việc |
|---|---|
| `src/nsta/render.py` (mới) | Định dạng chữ, chỉ để hiển thị (N1, N2, M5, N8) |
| `src/nsta/usage.py` (mới) | `usage-report` (M1) |
| `src/nsta/cli.py` | Cờ và lệnh mới, chặn ghi đè (M2–M4, N1–N4, N6) |
| `src/nsta/pipeline.py` | Chỉ phần `next_batch` (`--no-tm`, N7). `submit` giữ nguyên, `--patch` và `--next` gọi nó từ bên ngoài |
| `skills/medical-translator/SKILL.md`, `agents/reviewer.md`, `agents/translator.md` | Cập nhật hướng dẫn |
| `.claude/skills/dich-chuong/SKILL.md` (mới) | Skill dịch |
| `tests/test_phase2.py` (mới) | Test mục 7 |
| `AGENTS.md` | Chỉ thêm tên lệnh mới. Không đổi quy tắc dịch |

**Không sửa:** `store.py`, `ids.py`, `migrate.py`, `qa.py`, `coverage.py`, `extract.py`; quy tắc trong `RULES`; glossary CSV.

**Dữ liệu:** không đổi manifest, commit, block hay request JSON hiện có. Chỉ thêm file mới: bản nháp submit và log số đo.

**Thứ tự:** backup `backups/<ngày>_pre-phase2/` kèm SHA-256 (dự án chưa dùng git) → làm và test trên bản sao → M1–M5 → đo mốc → N → A/B → chỉ chép vào dự án thật khi bạn duyệt.

## 5. Rủi ro cho chất lượng dịch

| Rủi ro | Từ đâu | Giảm thiểu |
|---|---|---|
| Lệch thuật ngữ ngoài glossary, đại từ, văn phong giữa batch | N2 | Mặc định đầy đủ; A/B soát kỹ ranh giới batch |
| Dùng `--continue` sau khi ngữ cảnh bị nén | N2 | Skill yêu cầu bỏ cờ sau khi nén, tiếp tục phiên hoặc khi nghi ngờ. Python không tự phát hiện được: **rủi ro còn lại** |
| Quên quy tắc cuối phiên dài | N2 | A/B; phương án gửi `rules` mỗi batch |
| Sai ranh giới đơn vị hoặc mất ký tự | N1 | Test từng đơn vị đúng từng ký tự; chặn nếu chữ nguồn chứa chuỗi phân cách; dòng `END` |
| Đầu ra bị cắt ở khoảng 30.000 ký tự | N1, N3 | Request gọn lớn nhất đo được 17.685 ký tự [Đo]; cảnh báo khi gần giới hạn |
| Hỏng dấu tiếng Việt khi nộp qua stdin | N3b | So từng byte; không đạt thì giữ cách ghi file |
| Ghép nhầm bản sửa | N4 | Bản nháp gắn `batch_id` và `src_hash`; chạy lại toàn bộ kiểm tra |
| Phiên ít ngữ cảnh dịch khác phiên cũ vốn đọc rất nhiều về chương | Tách phiên | A/B và bác sĩ chấm |

**Giới hạn của QA hiện tại** [Mã]: không phát hiện đảo phủ định, nhầm trái/phải hay nhầm cùng bên/đối bên; không so đơn vị đo như một mục riêng; chữ viết tắt chỉ kiểm tra có mặt, không đếm số lần. "0 lỗi QA" không chứng minh chất lượng không giảm.

## 6. Đo trước và sau (câu D)

### 6.1. Lấy được gì

| Dữ liệu | Nguồn | Độ tin cậy |
|---|---|---|
| Từng lần gọi: model, input mới, output, cache đọc, cache ghi (tách 5 phút và 1 giờ), thời điểm, `requestId`; có trường chi tiết output | Transcript `~/.claude/projects/<dự án>/*.jsonl` [Đo] | Số do phiên ghi lại. Định dạng không có tài liệu công bố trong dự án, có thể đổi theo phiên bản |
| Số lần gọi model | Đếm `message.id` duy nhất | Phải khử trùng |
| Tổng theo model của phiên, **có cả Haiku**, tách thinking tokens | Bản ghi `cost-state` [Đo] | Phạm vi cộng chưa rõ, xem bên dưới |
| % hạn mức 5 giờ và hạn mức tuần | App (`get_usage`) [Đo] | Số thật của tài khoản, nhưng là phần trăm làm tròn, gộp mọi phiên, không tách theo batch |
| Kích thước ngữ cảnh theo nhóm | `get_usage` [Đo] | Ảnh chụp tại một thời điểm |
| Ký tự request và bản dịch, số lần bị từ chối | Python (sau M1) | Chính xác theo ký tự |

Ba bẫy đã thấy [Đo]:
- Một lần gọi nằm trên nhiều dòng: một file có 630 dòng chứa usage nhưng chỉ 242 lần gọi.
- Hai file transcript **trùng nhau 213 lần gọi**. Cộng thẳng sẽ đếm đôi.
- `cost-state` không khớp tổng theo dòng. Một phiên có input 27.089 so với 456, cache đọc 82,5 triệu so với 74,0 triệu. Phiên khác lệch theo chiều ngược về cache đọc (53,1 so với 97,9 triệu). Dòng tin nhắn không thấy lần gọi Haiku nào.

**Chỉ ước tính được:** token của từng thành phần request (không cài tokenizer, không gọi API đếm token); phần token thuộc riêng một batch khi lần gọi làm nhiều việc; mức tiết kiệm trước khi chạy thật.

**Không suy ra được:** mức tiêu thụ quota Pro từ token. `costUSD` và giá API quy đổi **không phải tiền đã trả và không phải mức tiêu thụ quota**. Báo cáo usage không dùng chúng làm kết quả.

### 6.2. Quy trình đo

1. Mỗi nhánh A/B chạy trong phiên mới, thư mục riêng, cùng model, cùng mức effort, cùng danh sách connector và skill.
2. Đánh dấu lần gọi đầu và cuối của vòng dịch. Tách chuẩn bị, dịch, sửa lỗi, QA, review.
3. Chỉ số chính: số lần gọi; input mới, cache ghi, cache đọc, output (ghi riêng từng loại); ngữ cảnh mỗi lần gọi = input + cache đọc + cache ghi; ký tự request; số lần bị từ chối.
4. Báo cáo cả `cost-state` nếu có, để lộ lần gọi model phụ.
5. `get_usage` ghi trước và sau, khi không có phiên hay cuộc chat nào khác. Chỉ ghi như quan sát. (Lúc khảo sát: Pro, 5 giờ 38%, tuần 53%.)
6. Ghi thời gian nghỉ, vì nghỉ lâu làm cache phải ghi lại.

## 7. Bộ test

Tất cả chạy trên bản sao.

| # | Test | Đạt khi |
|---|---|---|
| T1 | Bộ test hiện có | 40/40 (theo HANDOFF; lượt này chưa chạy lại) |
| T2 | Định dạng chữ so với JSON | Mọi đơn vị đúng từng ký tự và đúng thứ tự; tập glossary, ID, marker giống nhau; có ô bảng; chuỗi phân cách trong nguồn bị chặn |
| T3 | `batch` không cờ | Request JSON giống trước thay đổi |
| T4 | `--continue` | Chỉ thiếu `rules` và `previous_context`; mặc định đầy đủ |
| T5 | `--no-tm` | Không có gợi ý dù TM có dữ liệu |
| T6 | `submit --next` | Từ chối thì không in batch kế; commit cùng cấu trúc và nội dung như `submit` thường; hết batch thì báo rõ |
| T7 | `--patch` | Từ chối ID lạ, `src_hash` cũ, thiếu nháp; kiểm tra toàn batch |
| T8 | Nộp qua stdin | Tiếng Việt dựng sẵn và tổ hợp, `μ`, `–`, `≥`, nháy, `$`, backslash giữ nguyên byte; JSON bị cắt thì từ chối |
| T9 | Chặn ghi đè | Thiếu `--overwrite` thì hash của mọi file trong `out/` không đổi |
| T10 | `finish` | Dừng khi `qa`, `build` hoặc `validate` lỗi |
| T11 | `review-pack` | Chỉ dùng commit hợp lệ; file trong `work/translated/` bị bỏ qua |
| T12 | `glossary-merge` | Không đổi mục đã có, không tạo `approved` hay `locked` |
| T13 | `usage-report` trên dữ liệu giả | Khử trùng trong file và giữa các file; trường lạ hoặc thiếu thì báo, không âm thầm tính 0 |
| T14 | Tiếp tục sau khi ngắt, nguồn đổi giữa chừng | Hành vi Phase 1 giữ nguyên |
| T15 | Hash trước và sau | `source/`, `work/commits/`, manifest, DOCX đã duyệt, glossary và TM của dự án thật không đổi |

Thêm một lần chạy thử skill dịch trong phiên mới trên 1 batch của bản sao.

## 8. Kế hoạch A/B trên cùng chương (`ch457`)

### 8.1. Chuẩn bị

- Hai thư mục **ngoài dự án**. Có `AGENTS.md`, `CLAUDE.md`, nguồn, `blocks.jsonl`, hình, bản chép glossary đóng băng.
- **Không có** commit cũ, `work/translated/`, `out/`, request cũ, `docs/`, hàng đợi thuật ngữ. TM rỗng.
- Tạo một bản mẫu, chạy `nsta plan` một lần, rồi nhân đôi để hai nhánh có batch và hash giống nhau. Không sửa manifest bằng tay.
- Chỉ dùng `nsta --root <thư mục nhánh>`. Phiên dịch không được mở dự án gốc.

| | Nhánh A (mốc) | Nhánh B (tối ưu) |
|---|---|---|
| Request | JSON hiện tại | Định dạng gọn + `--continue` |
| Lệnh | `batch`, `submit` | Skill dịch, `submit --next` |
| Giống nhau | Sonnet 5.5, effort, glossary, TM rỗng, thứ tự batch, một phiên mới mỗi nhánh, không sửa code trong phiên | |

DOCX đã duyệt **không** làm nhánh A: nó được dịch trong phiên khác điều kiện, và trạng thái glossary khi đó có thể khác. Chỉ dùng làm mốc tham khảo khi hai nhánh bất đồng.

- Thử gián đoạn: ở nhánh B, mở phiên mới tại batch 5 trên một bản sao phụ để kiểm tra chế độ đầy đủ nối lại ổn.
- Hai lần dịch của cùng một model vẫn khác nhau. Nếu hạn mức cho phép, chạy thêm A2 (ít nhất 3 batch) để biết mức dao động tự nhiên.
- A/B tốn hạn mức thật. Cần bạn đồng ý trước khi chạy.

### 8.2. So sánh chất lượng

Ghép theo ID đơn vị. Trộn ngẫu nhiên nhãn thành X và Y ở từng đơn vị cho người chấm. Chấm **trước khi** xem số token. Riêng tiêu chí nhất quán cần giữ nhãn ổn định cả chương, nên chấm sau trên hai bản đã ẩn tên nhánh.

| Tiêu chí | Tự động | Người chấm |
|---|---|---|
| **Độ chính xác thuật ngữ ngoại thần kinh** | Với mỗi lần thuật ngữ glossary xuất hiện: tỷ lệ dùng đúng dạng đã duyệt | Bác sĩ xét mọi cảnh báo (có thể báo nhầm), và thuật ngữ ngoài glossary: giải phẫu, mạch máu, kỹ thuật can thiệp, phân loại |
| **Đầy đủ nội dung** | 50/50 đơn vị; số câu và tỷ lệ độ dài từng đơn vị, soi nơi A và B lệch nhiều; đề mục, chú thích, danh sách | Đối chiếu từng câu nguồn: thiếu, thêm, gộp làm mất ý; mất mức độ chắc chắn ("may", "rarely", "usually") |
| **Nhất quán thuật ngữ** | Bảng thuật ngữ × batch từ glossary và hợp các `new_terms` | Một khái niệm có mấy cách dịch; chữ viết tắt giới thiệu đúng một lần ở đúng chỗ; đại từ và đề mục; xem kỹ ranh giới batch |
| **Số liệu, đơn vị, viết tắt** | So tập và số lần của số, %, đơn vị, chữ viết tắt, marker, số hình, chuỗi trích dẫn (viết trong script A/B, không đổi `qa.py`) | Soát mọi liều, ngưỡng, khoảng, so sánh hơn kém; phủ định; trái/phải; cùng bên/đối bên; trên/dưới; động mạch/tĩnh mạch |
| **Văn phong khoa học** | Không chấm tự động | Bác sĩ chấm mù thang 1–5 (chính xác diễn đạt, tự nhiên, trang trọng) trên ít nhất 15 đoạn, có các đoạn đầu mỗi batch |

**Reviewer:** một phiên Claude mới, chỉ đọc, nhận nguồn, hai bản mù và glossary, ghi lỗi theo `đơn vị | loại | mức | bằng chứng`. Nó cùng model với người dịch nên có thể cùng bỏ sót. Chỉ dùng để lọc; **bác sĩ quyết định**.

**Mức lỗi:**
- **Nghiêm trọng:** đổi nghĩa lâm sàng (số, đơn vị, phủ định, bên, giải phẫu, thủ thuật), bỏ hoặc thêm một ý.
- **Lớn:** sai thuật ngữ, câu có thể hiểu lầm.
- **Nhỏ:** văn phong.

### 8.3. Tiêu chí giữ thay đổi (đề xuất, bạn chốt trước khi chạy)

B chỉ đạt khi **tất cả** đúng:
1. 0 lỗi QA và `validate` đạt.
2. 0 lỗi nghiêm trọng do khác biệt quy trình.
3. Số lỗi lớn không nhiều hơn A, tính cả dao động A2 nếu có. Từng lỗi chỉ có ở B phải được xem nguyên nhân.
4. Tỷ lệ đúng glossary và số trường hợp không nhất quán không kém A.
5. Điểm văn phong trung bình không thấp hơn A quá 0,3 điểm.
6. Số lần gọi và token đo được giảm. Mục tiêu: ký tự request giảm ít nhất 50%, khoảng 1 lần gọi mỗi batch không bị từ chối.

Chất lượng không đạt thì tắt `--continue` (còn lại A: −20% và ít lần gọi), tìm nguyên nhân rồi thử lại. Một chương 8 trang **không đủ** để kết luận cho cả sách. Chương thứ hai nên được theo dõi cùng tiêu chí.

## 9. Cần bạn quyết định

1. Duyệt M1–M5 và N1–N8 (gồm N3b)?
2. Đồng ý dùng A/B làm điều kiện giữ `--continue`, với tiêu chí mục 8.3?
3. Ai chấm chuyên môn, và có chạy A2 không?
4. Trong phiên dịch, bạn có đồng ý tắt công cụ tóm tắt bằng Haiku và các connector, plugin không dùng không? Đây là cài đặt trên máy bạn, tôi không tự đổi.

## 10. Giới hạn của khảo sát

- Chỉ một chương. Số −20% và −67% đo bằng script định dạng nguyên mẫu, chưa phải code cuối.
- Mô phỏng "TM rỗng" dùng trạng thái commit cuối cùng, nên `previous_context` có thể khác đôi chút lúc dịch thật.
- Chưa chạy lại test, `qa`, `build`, `validate`.
- Không đọc nội dung hội thoại trong transcript để phân tích. Script chỉ lấy tên trường và số liệu.
- Script đo nằm trong thư mục tạm của phiên và có thể bị dọn.
