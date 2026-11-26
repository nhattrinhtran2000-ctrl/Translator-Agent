# Rà soát kiến trúc: cơ chế dịch, mức độ độc lập, phương án Claude API

Ngày 2026-11-26. **Không sửa code, không đổi `plugin.json`, không cài thêm gì.** File này là thay đổi duy nhất trong dự án.
Quy ước: **[Mã]** = đọc từ source; **[Log]** = file trạng thái/log; **[Tài liệu]** = trang chính thức tra hôm nay; **[Ước lượng]** = chưa đo.

## 0. Tóm tắt

1. **Claude Code trong phiên làm việc đã dịch cả 9 batch. Python không gọi API nào.**
2. **Đóng Claude Code thì không thể dịch một PDF mới bằng một lệnh Python.** Chỉ dựng lại được DOCX của chương đã dịch.
3. **Gói Pro không thay được API key** cho Anthropic SDK. API tính tiền riêng.
4. **Phát hiện một lỗi thiết kế ở cơ chế chạy tiếp** (mục 5). Nên sửa trước khi tự động hóa.
5. Đề xuất: Python điều phối toàn bộ, bộ dịch là một thành phần thay được, trạng thái và token lưu trong SQLite.

## 1. Cơ chế dịch hiện tại

**Trả lời: Claude Code trực tiếp xử lý nội dung dịch trong phiên.**

Bằng chứng **[Mã]**:
- Tìm trong `src/` các chuỗi `anthropic`, `openai`, `api_key`, `messages.create`, `requests.`, `httpx`, `urllib`, `subprocess`, `os.environ`, `getenv`, `http(s)://`: không có lệnh gọi LLM nào. Các kết quả khớp chỉ là chữ "Claude" trong docstring và chú thích.
- `anthropic`, `openai`, `claude-agent-sdk`, `litellm`, `google-genai` không có trong `uv.lock`, không có trong `.venv`, không có trong `pyproject.toml`.
- Mạng chỉ được thư viện bên thứ ba dùng để tải model layout/OCR chạy cục bộ. Đó không phải model dịch.

Vì không có đoạn gọi API nên không có file hay function nào để chỉ ra. Cơ chế thật là **trao đổi qua file**:

| Bước | Ai làm | Vị trí |
|---|---|---|
| 1. Tạo yêu cầu: luật dịch, glossary liên quan, TM, 4 đơn vị ngữ cảnh trước, các đơn vị cần dịch | Python | [pipeline.py:116](../src/nsta/pipeline.py) `next_batch`, ghi `work/batches/<id>.request.json` (dòng 148); lệnh `nsta batch` ([cli.py:90](../src/nsta/cli.py)) |
| 2. **Đọc yêu cầu và viết bản dịch** | **Claude Code** | Trong phiên: dùng công cụ ghi file để tạo `tr_b01.json`…`tr_b09.json` ở thư mục tạm của phiên |
| 3. Kiểm tra và lưu | Python | [pipeline.py:159](../src/nsta/pipeline.py) `submit`; lệnh `nsta submit` ([cli.py:100](../src/nsta/cli.py)) |

`submit` nhận một dict có sẵn bản dịch, kiểm tra đủ ID, marker, số liệu (dòng 169–182), rồi lưu vào `work/translated/` và cập nhật manifest, TM, hàng đợi thuật ngữ (dòng 183–200). Nó không sinh ra bản dịch.

Hai điểm ảnh hưởng đến việc chuyển sang API:
- **Model:** theo thông tin môi trường của phiên hôm dịch, model là Claude Sonnet 5.5. Dự án **không ghi** model vào dữ liệu.
- **Ngữ cảnh:** khi dịch, Claude còn thấy cả những gì đã có trong hội thoại (nội dung chương đã in ra lúc gỡ lỗi, các batch trước). Một lệnh API chỉ thấy những gì được gửi trong request. Vì vậy **chất lượng bản API chưa chắc bằng bản bạn đã hài lòng** nếu chỉ gửi nguyên `request.json` hiện tại. Cần thử và so sánh.

## 2. Mức độ độc lập của Python

**Không.** Không có lệnh nào dịch 8 trang rồi xuất DOCX khi không có Claude Code.

| Bước | Chạy được không cần Claude Code? |
|---|---|
| `import`, `extract`, `figures`, `plan` | Được (lệnh gộp `prepare` **chưa từng chạy thử**) |
| `ocr-check`, `ocr-sheets` | Được |
| **Phân xử dòng OCR lệch** (nhìn ảnh, viết bản sửa) | **Không**: cần Claude hoặc người. `ocr-apply` chỉ lưu kết quả |
| **Dịch** | **Không**: phụ thuộc hoàn toàn |
| Đề xuất thuật ngữ mới | Không (`glossary-mine` chỉ liệt kê chuỗi ứng viên, còn nhiễu) |
| Gộp thuật ngữ chờ duyệt | Chưa có lệnh; lần gộp vừa rồi dùng đoạn mã viết một lần trong phiên |
| `submit`, `qa`, `build`, `validate`, `status` | Được |
| Review độc lập | Chưa từng chạy, cần LLM hoặc người |
| **Sửa mã khi bố cục mới làm trích xuất sai** | **Không**: ở chương mẫu, Claude sửa `extract.py` nhiều lần. Đây là phụ thuộc dễ bị bỏ sót nhất |

Với **chương mẫu đã dịch**, `nsta qa`, `nsta build`, `nsta validate` dựng lại DOCX từ bản dịch đã lưu mà không cần Claude.

Lưu ý **[Mã]**: dòng OCR chưa kiểm chứng chỉ sinh **cảnh báo** ([pipeline.py:251-255](../src/nsta/pipeline.py)), nên `build` vẫn chạy. Nếu tự động hóa mà giữ nguyên, chữ OCR chưa soát sẽ đi thẳng vào bản dịch.

## 3. Chuyển sang Claude API

### 3.1 Module cần thay đổi

| Module | Thay đổi |
|---|---|
| Mới `translator/` | Giao diện chung `translate(request) -> kết quả + usage`; bản gọi API; bản giả để test không tốn tiền; giữ đường trao đổi file hiện tại |
| Mới `runner.py` | Vòng lặp tuần tự, thử lại, dừng khi cần người, chạy tiếp |
| Mới `config.py`, `usage.py` | Model, effort, đơn giá, trần chi phí; sổ ghi token |
| `pipeline.py` | **Sửa lỗi `assemble`** (mục 5); tách phần dựng request khỏi phần ghi file; `submit` ghi theo một giao dịch; chuyển `RULES` thành system prompt có đánh phiên bản |
| `extract.py` | ID khối ổn định (hiện đánh số theo thứ tự, dòng 637); đưa thông số bố cục đang cố định ra cấu hình |
| `cli.py` | Thêm `run`, `translate`, `usage`, `glossary-review` |
| `tm.py` | Lưu model, phiên bản prompt, phiên bản glossary, trạng thái đã review |
| `glossary.py` | Mã phiên bản của bảng; quyết định `approved` có chặn lỗi hay không (hiện chỉ `locked` chặn) |
| `verify.py`, `qa.py` | OCR chưa kiểm chứng thành lỗi chặn; tùy chọn gửi ảnh qua API để phân xử |
| `pyproject.toml`, `tests/` | Thêm SDK `anthropic`; test cho runner và chạy tiếp |
| `figures.py`, `docx_build.py`, `util.py` | Về cơ bản giữ nguyên |

Yêu cầu kỹ thuật cho bản gọi API **[Tài liệu]** (mặc định đề xuất `claude-opus-5-5`):
- Dùng SDK chính thức, gọi dạng streaming; đặt `effort` rõ ràng vì mặc định của Opus 5.5 là `medium`; không gửi `temperature` hay `budget_tokens`.
- Dùng structured outputs (`output_config.format`). Schema phải có `additionalProperties: false`, nên đổi đầu ra từ dict khóa động `{id: text}` sang **mảng `{id, text}`** rồi chuyển về dict trước khi `submit`.
- Luôn kiểm tra `stop_reason`. `max_tokens`: chia nhỏ hoặc thử lại. `refusal`: bộ lọc an toàn có thể từ chối nhầm nội dung y sinh; nên bật `fallbacks` phía server và ghi lại model nào đã trả lời, vì có thể khác model đã chọn.
- Gửi thêm ngữ cảnh cấp chương (bản gốc cả chương, quyết định thuật ngữ đã dùng) ở phần đầu ổn định của prompt để có thể dùng prompt cache.

### 3.2 API key

**Hiện không có API key nào trong dự án.** SDK mặc định đọc `ANTHROPIC_API_KEY`; cũng hỗ trợ đăng nhập hồ sơ bằng `ant auth login` **[Tài liệu]** (máy này chưa có `ant`).

Đề xuất:
- Tạo key riêng cho dự án trong Claude Console, đặt giới hạn chi tiêu.
- Lưu trong **Windows Credential Manager** (thư viện `keyring`) hoặc biến môi trường tên riêng, ví dụ `NSTA_ANTHROPIC_API_KEY`, rồi truyền vào client.
- **Tránh đặt `ANTHROPIC_API_KEY` cố định cho cả tài khoản Windows:** Claude Code trên cùng máy có thể dùng key đó và tính tiền API thay vì dùng gói Pro.
- Không ghi key vào code, CSV, log, request JSON. Nếu dùng `.env` thì phải loại khỏi mọi bản sao lưu và chia sẻ.
- Shell của phiên này có sẵn biến `ANTHROPIC_BASE_URL` (em chỉ xem tên). SDK sẽ làm theo biến đó, nên bản chạy độc lập cần kiểm tra địa chỉ đang dùng.

### 3.3 Claude Pro có thay được API key không?

- **Không, với Anthropic SDK.** Gói trả phí trên claude.ai không bao gồm API; API thanh toán riêng qua Console. Trang hỗ trợ nêu một số gói có tín dụng API hằng tháng (Max, Ultra, Team), không nêu Pro. **[Tài liệu]** [Hỗ trợ: vì sao API tính riêng](https://support.claude.com/en/articles/9876003-i-have-a-paid-claude-subscription-pro-max-team-or-enterprise-plans-why-do-i-have-to-pay-separately-to-use-the-claude-api-and-console)
- **Có một đường vòng:** Python gọi `claude -p` (Claude Code chế độ không tương tác) đã đăng nhập bằng Pro. Hiện việc này trừ vào hạn mức gói; thay đổi từng công bố cho cách dùng này đang tạm hoãn. **[Tài liệu]** [Agent SDK với gói Claude](https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan)
- Giới hạn của đường vòng: vẫn phụ thuộc Claude Code; chung hạn mức với phiên làm việc thường; chính sách có thể đổi. Điều khoản yêu cầu người phát triển sản phẩm dùng API key, và cấm chuyển yêu cầu của người dùng khác qua gói cá nhân; hạn mức gói giả định cách dùng cá nhân thông thường. **[Tài liệu]** [Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance)

Kết luận: chỉ nên coi `claude -p` là phương án cá nhân tạm thời. Mục tiêu "Python chạy độc lập" cần API key.

### 3.4 Chi phí và theo dõi token

Tính theo token: input, output (gồm cả phần suy nghĩ của model), ghi cache, đọc cache. Đơn giá USD mỗi 1 triệu token **[Tài liệu]** [Pricing](https://platform.claude.com/docs/en/about-claude/pricing):

| Model | Input | Output | Đọc cache | Ghi cache 5 phút | Batch API (in / out) |
|---|---|---|---|---|---|
| Claude Opus 5.5 | 4 | 20 | 0,20 | 5 | 2 / 10 |
| Claude Sonnet 5.5 | 2 | 10 | 0,10 | 2,50 | 1 / 5 |

Batch API không hợp với bước dịch tuần tự, vì batch sau cần bản dịch batch trước. Nó hợp hơn với bước review. Prompt cache có ngưỡng độ dài tối thiểu tùy model; phải xem `usage` để biết có cache thật hay không.

**[Ước lượng] Chương mẫu.** Đo được: 9 file request tổng 117.171 ký tự, 9 kết quả tổng 32.265 ký tự. **Số token chưa đo.** Giả định 40–60 nghìn token input và 20–60 nghìn token output (gồm suy nghĩ và vài lần thử lại):

| | Dịch 1 chương mẫu | Ngoại suy sách 150–250 nghìn từ (×36–60) |
|---|---|---|
| Opus 5.5 | khoảng 0,6–1,5 USD | khoảng 20–90 USD |
| Sonnet 5.5 | khoảng 0,3–0,7 USD | khoảng 10–45 USD |

Chưa gồm review, phân xử OCR bằng ảnh, gửi thêm cả chương làm ngữ cảnh (làm input tăng đáng kể) và dịch lại. Coi đây là cỡ độ lớn, không phải báo giá.

**Theo dõi từng batch: làm được.** Mỗi phản hồi API có `usage` (`input_tokens`, `output_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens`). Đề xuất ghi **mỗi lần gọi**, kể cả lần bị từ chối: sách, batch, lần thử, model thực tế, request ID, `stop_reason`, bốn loại token, đơn giá lúc gọi, chi phí. `count_tokens` dùng để ước lượng trước khi gọi; trang Usage trong Console dùng để đối chiếu. **Hiện dự án không ghi token nào**, nên không biết chương mẫu đã tốn bao nhiêu.

## 4. Kiến trúc đề xuất

```
nsta run <book>                       Python điều phối, không cần Claude Code
 |
 |- prepare: import -> extract -> figures -> plan            (cục bộ)
 |- CỔNG 1: dòng OCR lệch -> người hoặc API ảnh phân xử      (chặn)
 |- translate: TUẦN TỰ từng batch
 |     dựng request -> Translator -> lưu phản hồi thô + usage
 |     -> kiểm tra -> đạt: commit | lỗi: gửi lại kèm lỗi, tối đa 2 lần
 |     -> vẫn lỗi: needs_human, DỪNG chương
 |- review: API, ngữ cảnh mới, chỉ đọc -> danh sách vấn đề -> sửa batch bị nêu
 |- CỔNG 2: người duyệt thuật ngữ mới và chỗ review chưa chắc
 '- qa -> build -> validate -> DOCX

Translator (thay được): AnthropicAPI | Fake (test) | File (cách hiện tại) | claude -p (tùy chọn)
```

**Lưu trữ lâu dài**

| Dữ liệu | Nơi lưu | Lý do |
|---|---|---|
| Glossary | Giữ CSV; mỗi lần chạy chụp mã phiên bản | Bạn sửa được bằng Excel |
| Translation memory | SQLite, thêm nguồn gốc và trạng thái review | Biết đoạn nào đáng tin để tái dùng |
| Trạng thái batch, lần gọi, token, bản dịch đã commit | `state.db` (SQLite) trong từng sách; xuất JSON để đọc | Ghi theo giao dịch, không lệch giữa các file |
| API key | Credential Manager | Nằm ngoài dự án |
| Sao lưu | `books/`, `glossary/`, `memory/` | Dự án hiện không phải git repo; nên đưa code và glossary vào git |

**Quy tắc chạy tiếp**
1. Bản dịch chỉ hợp lệ khi **mã băm nguồn khớp** và trạng thái là đã commit.
2. Lưu phản hồi thô **trước** khi kiểm tra, để gián đoạn không phải trả tiền gọi lại.
3. Mỗi sách chỉ một tiến trình chạy (file khóa).
4. Đổi glossary: đánh dấu `needs_recheck` đúng các batch bị ảnh hưởng.
5. Đổi model hoặc prompt: không tự dịch lại; ghi nhận và để bạn quyết định.
6. Lỗi mạng và 429/5xx: SDK tự thử lại. Vượt trần chi phí: dừng.

"Python chạy độc lập" **không có nghĩa là không cần người**: cổng OCR, duyệt thuật ngữ và đọc kiểm tra y khoa vẫn còn. Bố cục sách lạ vẫn có thể cần sửa mã.

**Lộ trình (mỗi bước có tiêu chí nghiệm thu)**

| Bước | Việc | Đạt khi | Tốn tiền API? |
|---|---|---|---|
| A | Sửa lỗi chạy tiếp, ID ổn định, cổng OCR | Test tái hiện lỗi chuyển từ đỏ sang xanh | Không |
| B | Giao diện Translator, runner, `state.db`, bản giả | Ngắt giữa chừng rồi chạy tiếp: không mất, không lặp | Không |
| C | Gọi API thật 1 batch, sổ token | Biết token thật; ước lượng mục 3.4 được thay bằng số đo | Rất ít |
| D | Cả chương mẫu, so Opus 5.5 với Sonnet 5.5, đối chiếu bản bạn đã hài lòng | Bạn chọn model dựa trên bản dịch và chi phí | Có |
| E | Review tự động | Bắt được lỗi cố ý cài vào | Có |
| F | Chương thứ hai có bảng; sau đó tự tách chương | Chạy không phải sửa mã, hoặc biết rõ phải sửa gì | Có |

**Liên quan đến `plugin.json`:** trong kiến trúc này plugin chỉ là lớp giao diện tùy chọn bên ngoài `nsta`. Lỗi xác thực (khai báo `agents` phải trỏ tới file `.md`) không ảnh hưởng đến đường API, nên quyết định sửa lúc nào cũng được. Nếu giữ plugin, luật dịch nên có một nguồn duy nhất thay vì lặp ở `RULES`, `AGENTS.md` và skill.

## 5. Lỗi và sai lệch phát hiện khi rà soát

**5.1 Cơ chế chạy tiếp có thể ghép nhầm bản dịch cũ [Mã]** (suy ra từ mã, **chưa chạy thử tái hiện**)
- `assemble` đọc **mọi** file trong `work/translated/`, không kiểm tra trạng thái hay mã băm trong manifest ([pipeline.py:211-212](../src/nsta/pipeline.py)).
- ID khối đánh theo thứ tự ([extract.py:637](../src/nsta/extract.py)). Trích xuất lại làm thêm hoặc bớt khối thì ID phía sau bị dịch chuyển.
- `plan` trả batch bị đổi về `pending` ([pipeline.py:74-83](../src/nsta/pipeline.py)) nhưng file dịch cũ vẫn còn và vẫn được ghép.
- Dòng 224 lọc bỏ ID lạ trước khi gọi `check_structure`, nên kiểm tra `unknown_block` không bao giờ kích hoạt.
- Kiểm tra số và marker bắt được nhiều trường hợp, nhưng đoạn ngắn không có số (ví dụ heading) có thể bị ghép nhầm mà không bị phát hiện.

Chương mẫu: lần kiểm tra gần nhất đủ 50/50, 0 lỗi, và các lần trích xuất lại trong lúc dịch không làm đổi ID của batch đã dịch (em quan sát khi đó). Rủi ro nằm ở các lần chạy sau.

**5.2 Tính năng đã mô tả nhưng chưa có:** tài liệu thiết kế (mục 2.4) nói đổi thuật ngữ `locked` sẽ tự đánh dấu `needs_recheck`. Trong `src/` không có. Mã băm batch cũng không tính glossary, luật dịch hay model.

**5.3 Điều em đã nói sai ở các câu trả lời trước**
- Em nói **dịch là phần chậm nhất**. **[Log]** không ủng hộ: batch 1 nộp lúc 21:47:36, batch 9 lúc 22:00:10, khoảng **13 phút**, gồm cả vài lần sửa mã xen giữa (chưa tính thời gian dịch batch 1). Từ lúc nhập file (21:10:34) đến batch 1 là khoảng 37 phút, chủ yếu cho trích xuất và gỡ lỗi. Phần trích xuất và gỡ lỗi mới là phần tốn nhất.
- Vì vậy nhận định "cả cuốn mất nhiều ngày làm việc" thiếu cơ sở. Nhân tuyến tính thời gian dịch cho 36–60 lần được cỡ 8–15 giờ chạy máy **[Ước lượng rất thô]**, chưa gồm trích xuất, soát và duyệt.
- Em nói 8 trang đã dùng "một phần đáng kể" của phiên Pro. **Em không có số đo nào** cho câu đó. Việc sách 500 trang có vừa một phiên 5 giờ hay không cũng chưa được đo.

## 6. Quyết định cần bạn đưa ra sau khi đọc
1. Đi đường API (cần Console, key, trần chi phí) hay tiếp tục dùng Claude Code với gói Pro?
2. Có làm bước A trước không? Em khuyên có, **dù chọn đường nào**, vì lỗi ở mục 5.1 ảnh hưởng cả cách dùng hiện tại.
3. Nếu dùng API: trần chi phí cho bước C và D là bao nhiêu?
