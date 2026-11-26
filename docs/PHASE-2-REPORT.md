# Báo cáo Phase 2: tối ưu token và workflow

Ngày 2026-11-26.

## 0. Kết luận

- **Đã xong:** M1–M5, N1, N3–N8, và N2 ở dạng chỉ thử nghiệm. N3b hoãn. Không làm Phase 3.
- **Test:** 75/75 đạt (40 test Phase 1 không sửa, 35 test mới). Test kỹ thuật và hồi quy trên dữ liệu ch457 đạt.
- **A/B tổng thể: CHƯA CHẠY.** Chưa có số liệu nào về chất lượng dịch hay số lần gọi model. Lý do ở mục 5.
- **Chưa áp dụng vào dự án thật.** Trước khi viết báo cáo này, mọi file trong dự án thật trùng SHA-256 với backup (không tính `backups/`, `.venv`). Việc thêm vào chỉ gồm thư mục backup và báo cáo này.
- **Chưa nên nghiệm thu Phase 2**, vì các tiêu chí 8.3 chưa được đánh giá.

| Request cho 9 batch, TM rỗng (ký tự, đo bằng code cuối) | Ký tự | So Phase 1 |
|---|---|---|
| Phase 1, JSON | 125.195 | |
| Định dạng chữ, đầy đủ | 111.196 | −11,2% |
| Luồng `--continue` (chỉ A/B) | 47.828 | −61,8% |

- Đề xuất trước ước tính định dạng chữ giảm **20%**. Số thật là **11,2%**, vì thêm mốc kiểm tra giao nhận (M5), dàn ý và chữ viết tắt (N7), cùng ID trong ngữ cảnh.
- **Chế độ mặc định không đạt mức giảm 50%.** Chỉ luồng `--continue` đạt, mà luồng này chưa được dùng ngoài A/B.
- Đây là ký tự, không phải token, không phải hạn mức Pro.

## 1. Vị trí

| Nội dung | Đường dẫn |
|---|---|
| Backup (108 file, 0 file lệch) | `backups/2026-11-26_pre-phase2/` và `.sha256.json` |
| Bản sao chứa mọi thay đổi | `<Desktop>\NTA-phase2-work` |
| Môi trường A/B đã dựng, chưa dịch | `<Desktop>\NTA-ab` |

Test chạy bằng Python trong `.venv` sẵn có, `PYTHONPATH` trỏ vào mã bản sao. Không cài thêm thư viện.

## 2. Đã triển khai

| Mục | Kết quả |
|---|---|
| M1 | `usage-report` (khử trùng lần gọi; trường thiếu được báo thiếu; không có tiền hay quota). `state/metrics.jsonl` ghi ký tự request, ký tự nộp, số lần bị từ chối |
| M2 | `ab-setup`, `--no-tm`, `ab-audit`, `ab-compare` (số liệu tự động và gói chấm mù) |
| M3 | `build`/`finish` không thay file đã có nếu thiếu `--overwrite`; khi ghi đè thì giữ bản cũ ở `out/previous/`. File đã `protect` không bao giờ bị thay, kể cả khi gọi `build` từ Python. `--suffix` tạo bản mới |
| M4 | `review-pack` chỉ đọc qua `committed_translations`, không ghi gì. `reviewer.md` đã sửa |
| M5 | Xem mục 3 |
| N1 | `batch --format text`. **JSON vẫn là mặc định** |
| N2 | `--continue` bị từ chối nếu thư mục không có `ab_arm.json` cho phép. Tự quay về đầy đủ khi: batch đầu; khác phiên; batch trước chưa commit hoặc không dịch trong phiên này; không có ID phiên; không thấy nhật ký; có nén ngữ cảnh |
| N3, N4 | `submit --next` (kết quả ngắn, không in lại `new_terms`); `submit --patch` kiểm tra lại cả batch. Mọi lần nộp được lưu nháp |
| N5 | Skill `.claude/skills/dich-chuong/` |
| N6 | `finish`; `glossary-merge` (mặc định chạy thử, chỉ nối thêm dòng `proposed`); tắt log INFO (`--verbose` để bật) |
| N7 | Chế độ đầy đủ dạng chữ có dàn ý đề mục và chữ viết tắt đã định nghĩa trước đó (tạo bằng code) |
| N8 | Gợi ý TM chỉ lược dòng EN khi trùng **từng ký tự** với đơn vị nguồn |

**File sửa (11):** `AGENTS.md`, `agents/reviewer.md`, `agents/translator.md`, 5 file `SKILL.md` (docx-builder, medical-translator, neurosurgery-glossary, translation-memory, translation-reviewer), `src/nsta/cli.py`, `glossary.py`, `pipeline.py`.

**File mới (11):** `.claude/skills/dich-chuong/SKILL.md`, `src/nsta/` gồm `ab.py`, `delivery.py`, `flow.py`, `metrics.py`, `outputs.py`, `render.py`, `review.py`, `sessionlog.py`, `usage.py`, và `tests/test_phase2.py`.

**Không sửa:** `store.py`, `ids.py`, `migrate.py`, `qa.py`, `coverage.py`, `extract.py`, `docx_build.py`, `figures.py`; `submit` và commit; `RULES`; `BATCH_WORDS`; glossary CSV. Quy tắc dịch trong `AGENTS.md` và skill giữ nguyên, chỉ thêm hướng dẫn.

**Khác so với đề xuất:**
- `pipeline.py` sửa cả `build` (hậu tố, chốt chặn file đã duyệt), không chỉ `next_batch`.
- Số module mới nhiều hơn danh sách đề xuất.
- `submit` đọc được file có BOM; JSON hỏng trả lỗi rõ ràng thay vì dừng chương trình.

## 3. M5: kiểm tra nguyên văn

**Phát hiện về môi trường:**
- Input Router thay đầu ra `Read`, và đầu ra Bash của các lệnh đọc file (như `cat`) khi dài, bằng ghi chú do Haiku viết. Theo README, lệnh có chương trình ngoài danh sách của nó (`uv`, `python`...) được cho qua. Một request thật in qua `sh nsta.sh` trong phiên này đến nguyên văn.
- Nhật ký phiên lưu **đúng nội dung model nhận**: bốn lần bị tóm tắt đều hiện ra là ghi chú.
- `effort-optimizer` ghi effort cho từng lần gọi. Nhật ký dự án có ba mức: `high` 261, `low` 22, `medium` 2.

**Ba lớp (luồng định dạng chữ):**
1. Mỗi đơn vị có thẻ mở và đóng; dòng cuối có mã biên nhận. Request vượt 28.000 ký tự bị từ chối in.
2. `submit` đòi đúng mã, rồi tìm trong nhật ký phiên đoạn request khớp SHA-256. Bị cắt, bị sửa, bị thay bằng ghi chú, thiếu `END`, hoặc không có nhật ký đều bị từ chối.
3. Có nén ngữ cảnh sau khi giao request (hoặc sau request đầy đủ mà nó dựa vào) thì từ chối, kể cả khi dùng `--allow-unverified`. Lỗ hổng này được phát hiện khi viết báo cáo, đã sửa và thêm test.

Thử trực tiếp với nhật ký thật (batch b08): mã sai bị từ chối; mã đúng cho `delivery: verified`. Lần thử này diễn ra trước khi thêm lớp 3.

**Giới hạn, cần đọc:**
- Python **chặn commit**, không chặn được việc Claude bắt đầu dịch. Trước lúc nộp, việc dừng khi nguồn thiếu phụ thuộc vào Claude làm theo skill.
- Dựa vào định dạng nhật ký không được công bố và biến `CLAUDE_CODE_SESSION_ID`. Bản cập nhật ứng dụng có thể làm chốt này từ chối nhầm.
- Tên mốc `compact_boundary` và `isCompactSummary` có trong chương trình Claude Code, nhưng **chưa quan sát một lần nén thật**. Công cụ khác (ví dụ plugin `handoff`) nếu đổi ngữ cảnh mà không để lại mốc thì không phát hiện được. Tôi chưa kiểm tra plugin này.
- **Luồng JSON mặc định không có chốt này.** Với nó chỉ kiểm được sau khi dịch (`verify-delivery`).
- `--allow-unverified` tồn tại cho việc dùng ngoài Claude. Skill cấm dùng.
- Quy tắc "không dùng Haiku" được bảo vệ cho **chữ nguồn** ở lệnh `nsta` đứng riêng. Các tổng usage cấp phiên trong dự án vẫn có `claude-haiku-5-5`. Muốn loại hẳn, bạn cần tắt các plugin liên quan.

## 4. Kết quả kiểm thử

### 4.1. Unit test
- 40/40 Phase 1 và 35/35 Phase 2.
- **Kiểm tra ngược:** lần lượt tắt 8 chốt (giao nhận, mã biên nhận, phát hiện nén cho `--continue`, kiểm tra cùng phiên, giới hạn `--continue`, bảo vệ file đã duyệt, chặn ghi đè, khử trùng usage). Test bắt **8/8**. Phép này chạy trước khi thêm lớp 3 của M5. Lớp 3 có test riêng nhưng chưa được kiểm tra ngược.

So với bộ test đề xuất: T8 (stdin) hoãn cùng N3b; thay bằng test đầu ra UTF-8 khi console dùng cp1252. T14 dựa vào test Phase 1. **Chưa chạy thử skill dịch trong một phiên mới.**

### 4.2. Test kỹ thuật theo mục C (9 batch ch457, trên bản sao)

"Bài dịch" nộp vào là bản đã commit sẵn. Phép này **không đánh giá chất lượng dịch**.

| So sánh | Kiểm tra | Kết quả |
|---|---|---|
| JSON và chữ | JSON mặc định của code mới trùng từng byte với Phase 1 | 9/9 |
| | Đơn vị nguồn trong bản chữ bằng JSON | 9/9 |
| | Glossary (mục, đích, trạng thái, viết tắt) bằng JSON | 9/9 |
| Đầy đủ và `--continue` | Đơn vị và glossary giống nhau | 9/9 |
| | Chỉ bỏ `rules` và ngữ cảnh (batch đầu vẫn đầy đủ); dàn ý và viết tắt cũng chỉ có ở bản đầy đủ | 9/9 |
| `submit` và `submit --next` | Bản ghi commit giống nhau (trừ thời điểm), cả với Phase 1 | 9/9 |
| Giao nhận | `verified` (nhật ký giả lập) và kiểm sau cả hai luồng | 9/9, đạt |
| TM có và không | Đơn vị không đổi; `--no-tm` không bao giờ có gợi ý | đạt |

Trong lần chạy đầu, so sánh JSON chỉ đạt 1/9 do **script đo** không nộp bài ở nhánh so sánh nên thiếu `previous_context`. Sửa script, chạy lại đạt 9/9.

TM chứa sẵn chương này: JSON 184.330, chữ 142.144, chữ với `--no-tm` 111.196 ký tự; 36 gợi ý, cả 36 trùng từng ký tự. Request lớn nhất: 18.897 (không TM), 21.187 (có TM), giới hạn đặt là 28.000.

### 4.3. Hồi quy (bản sao đầy đủ, code cũ so code mới)

| Chức năng | Kết quả |
|---|---|
| `status`, `validate`, `qa` | Đầu ra trùng; 0 lỗi, 8 cảnh báo, 50/50 |
| `build` | Nội dung DOCX (20 phần, trừ `docProps`), Markdown, `figure_map` giống nhau |
| `extract`, `figures` | `blocks.jsonl` và 12 file hình giống bản hiện có; batch không đổi; không còn dòng INFO |
| DOCX đã duyệt (bản chép) | `build` không cờ bị từ chối; sau `protect`, `build`/`finish --overwrite` bị từ chối, file bàn giao không đổi; `finish --suffix v2` chạy được |
| `review-pack` | 9 batch, lớn nhất 10.002 ký tự, không ghi file |
| `glossary-merge` chạy thử | CSV không đổi. Hàng đợi hiện không có mục nào, nên việc gộp chỉ được kiểm bằng unit test |

Chưa chạy lại: `import`, `prepare`, `ocr-check`, `ocr-sheets`, `ocr-apply`, `migrate` trên dữ liệu thật; không mở DOCX bằng Word.

Báo cáo QA (`out/qa_report.*`) và `docx_validation.json` vẫn được tạo lại mỗi lần chạy, kể cả khi `build` bị từ chối.

### 4.4. `usage-report` trên nhật ký thật (thời điểm đo trong lúc triển khai)
285 lần gọi phân biệt; 213 lần có mặt ở hai file và chỉ được tính một lần; 1.368 dòng chứa usage; 0 dòng hỏng. Các phiên này là phiên phát triển, **không phải mốc để so A/B**.

## 5. A/B tổng thể: chưa chạy

**Vì sao dừng:**
1. `effort-optimizer` đổi effort theo lần gọi, trái yêu cầu "giữ nguyên effort". Đây là cài đặt của bạn, tôi không tự đổi.
2. Mỗi nhánh cần một phiên mới đặt tại thư mục của nhánh. Phiên phát triển này không dùng làm nhánh được.
3. Tiêu chí 8.3 cần **bác sĩ chấm mù**.

**Đã chuẩn bị:** `NTA-ab\A`, `\B`, `\A2`. Cùng PDF, cùng glossary đóng băng, cùng 9 batch, tất cả đang chờ, chưa có TM, không có commit, `out/`, `docs/` hay hàng đợi thuật ngữ. A và A2 chạy mã trùng backup Phase 1; B chạy mã trùng bản sao đã test.

**Giới hạn cô lập:** các nhánh nằm cùng ổ đĩa và không có chặn quyền ở mức hệ điều hành. Cô lập dựa vào chỉ dẫn và `ab-audit` sau khi chạy. Nhánh nào vi phạm thì bỏ kết quả. Nếu muốn, có thể thêm quy tắc từ chối quyền đọc trong từng nhánh; tôi chưa làm vì đó là thay đổi cài đặt bảo mật.

### 5.1. Bạn làm trước khi chạy
1. Gõ `/effort-optimizer off`.
2. Gõ `/input-router off file`.
3. Nên tắt thêm `model-router` và `handoff` trong thời gian A/B (giao diện plugin của ứng dụng). Giữ cùng một cài đặt cho cả ba nhánh, xong thì bật lại. Tôi chưa kiểm chứng lệnh tắt có đủ loại mọi lần gọi Haiku.
4. Mở ba phiên mới, lần lượt đặt tại thư mục `A`, `B`, `A2`: Sonnet 5.5, **cùng effort**, cùng chế độ quyền và connector. Không làm việc khác trong các phiên đó. Ghi lại % hạn mức trước và sau, chỉ để quan sát.

### 5.2. Câu lệnh cho từng phiên

**A:**
> Dịch chương ch457 của sách carotid-cavernous-fistula trong thư mục này, theo AGENTS.md và skills/medical-translator/SKILL.md. Ở đây thay `uv run nsta` bằng `sh nsta.sh`. Dịch tuần tự đủ 9 batch rồi dừng. Không build, không dùng subagent, không đọc hay sửa gì ngoài thư mục này.

**B:**
> Dùng skill dich-chuong để dịch sách carotid-cavernous-fistula trong thư mục này. Dịch đủ 9 batch rồi dừng. Không build, không dùng subagent, không đọc hay sửa gì ngoài thư mục này.

**A2:** như A, nhưng "chỉ dịch 3 batch đầu rồi dừng".

Nếu ở phiên B skill không được tự nhận, dừng và báo; đó cũng là một kết quả cần ghi.

**Thử gián đoạn** (nối lại ở batch 5) cần một bản sao phụ, chạy sau khi B xong. Môi trường này chưa được dựng.

### 5.3. Sau khi chạy (tôi làm ở phiên phát triển)
- `verify-delivery`, `ab-audit` (cấm: dự án thật, `NTA-phase2-work`, hai nhánh còn lại), `usage-report` cho từng phiên.
- `qa`, `build`, `validate` trong từng nhánh A và B.
- `ab-compare A B <thư mục ngoài các nhánh> --seed <số>`; reviewer chỉ đọc; gói mù cho bác sĩ.

`ab-audit` có thể báo Haiku do chính ứng dụng gọi (ví dụ đặt tiêu đề). Khi đó phải xem lần gọi đó nhận nội dung gì trước khi kết luận.

## 6. Tiêu chí nghiệm thu

| Tiêu chí | Trạng thái |
|---|---|
| 0 lỗi QA, `validate` đạt cho bản dịch mới | Chưa đánh giá |
| Không có lỗi nghiêm trọng do workflow mới | Chưa đánh giá (cần bác sĩ) |
| Thuật ngữ và đầy đủ không kém | Chưa đánh giá |
| Nhất quán không kém | Chưa đánh giá |
| Văn phong không giảm quá 0,3/5 | Chưa đánh giá |
| Request giảm ≥50% ký tự khi dùng phương án tối ưu | Đạt ở **test kỹ thuật** (−61,8%); cần xác nhận ở phiên B. Chế độ mặc định: không đạt |
| Số lần gọi model giảm thực tế | **Chưa đo** |
| Không dùng giá API để suy ra quota Pro | Đạt: `usage-report` không xuất giá |

## 7. Hạn chế còn tồn tại

- **Dự án thật chưa được bảo vệ.** Cho đến khi áp dụng, `nsta build` ở đó vẫn ghi đè DOCX đã duyệt.
- Chốt bảo vệ chỉ áp dụng cho lệnh `nsta`; không ngăn được chỉnh tay hay công cụ khác. File chỉ được coi là đã duyệt sau khi `protect`.
- Các giới hạn M5 ở mục 3.
- QA vẫn không phát hiện đảo phủ định, nhầm trái/phải, cùng bên/đối bên, hay sai nghĩa. `ab-compare` cũng vậy; phần so đơn vị đo của nó chỉ nhận một danh sách ký hiệu sau con số.
- Reviewer LLM chưa từng chạy. Skill dịch chưa được thử trong phiên mới.
- Một chương 8 trang không đủ kết luận cho cả sách.
- Dự án chưa dùng git.
- Script đo và so sánh (`tech_compare.py`, `regress.py`, `mutate.py`, `snapshot.py`) nằm trong thư mục tạm của phiên và có thể bị dọn. Muốn giữ làm bằng chứng thì cần chép vào dự án.

## 8. Áp dụng vào dự án thật (chỉ sau khi bạn duyệt)

1. So lại dự án thật với `backups/2026-11-26_pre-phase2.sha256.json`; có thay đổi lạ thì dừng.
2. Chép đúng 22 file ở mục 2 từ `NTA-phase2-work`, đối chiếu SHA-256.
3. Chạy 75 test, `status`, `qa`, `validate`.
4. Khi bạn xác nhận file nào đã duyệt, chạy `nsta protect` cho các file đó. Đề xuất: DOCX, file `.md` cùng tên và `out/figure_map.json`.
5. Khôi phục khi cần: chép lại 11 file đã sửa từ backup và xóa 11 file mới.

**Đề xuất thứ tự:** chạy A/B trước, rồi mới quyết định áp dụng. Nếu bạn muốn có chốt bảo vệ DOCX ngay, có thể duyệt áp dụng riêng M3. Phương án này cần tách `outputs.py` cùng phần CLI liên quan và test lại.
