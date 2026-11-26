# Neurosurgery Book Translation Agent

Plugin cho Claude Code và CLI `nsta` để dịch sách ngoại thần kinh tiếng Anh (PDF chọn được chữ) sang tiếng Việt,
xuất DOCX sửa được. Hình được giữ nguyên, thuật ngữ theo glossary, và việc dịch dở có thể làm tiếp. Ưu tiên số một
là **độ chính xác y khoa**. Python làm các bước xác định; Claude Code tự dịch, mã không gọi API dịch nào.

*English: a Claude Code plugin plus the `nsta` CLI that translates English neurosurgery textbooks (text-layer PDF)
into editable Vietnamese DOCX, keeping figures, enforcing a glossary and resuming interrupted work.*

> **Trạng thái (2026-11-26): chưa hoàn chỉnh** theo tiêu chí tự đặt. Chưa kiểm trọn quy trình trên chương có bảng
> thật, và ở lần chạy đầu trên chương mới, bước kiểm trích xuất sót một lỗi ảnh. Xem
> [COMPLETION-REPORT](docs/COMPLETION-REPORT.md).
>
> **Bản dịch do công cụ tạo ra phải được bác sĩ soát trước khi dùng.** Đây không phải tài liệu hay thiết bị y tế.

## Tính năng
- Tách chương theo khoảng trang khai báo rõ, so từng trang với sách gốc (không tự đoán ranh giới).
- Trích xuất chữ từ lớp chữ PDF, bố cục bằng Docling; OCR cho chữ bị vẽ thành nét vector (PDF "Print to PDF").
- Hình được chép nguyên dữ liệu gốc, hoặc render 300 DPI khi gồm nhiều lớp; không OCR, không vẽ lại.
- Bước kiểm trích xuất bắt buộc trước khi dịch: hình, chú thích, thứ tự đọc, số trang lẫn vào chữ, bảng.
- Dịch theo batch tuần tự, có glossary, bộ nhớ dịch và ngữ cảnh trước đó; chỉ bản đã commit mới tồn tại.
- QA số liệu, đơn vị, trích dẫn, marker, thuật ngữ; dựng DOCX và kiểm lại DOCX.

## Yêu cầu
| Thành phần | Ghi chú |
|---|---|
| Hệ điều hành | Phát triển và thử trên Windows 11; hệ khác chưa thử |
| [uv](https://docs.astral.sh/uv/) | quản lý môi trường; `setup.ps1` cài bằng winget nếu thiếu |
| Python | 3.11 hoặc 3.12 (`>=3.11,<3.13`) |
| [Claude Code](https://claude.com/claude-code) | phần dịch |
| Mạng | lần đầu tải thư viện và mô hình Docling (vài trăm MB) |
| Word hoặc LibreOffice | tùy chọn, để xem DOCX |

## Cài đặt
```powershell
git clone https://github.com/nhattrinhtran2000-ctrl/Translator-Agent.git
```
```powershell
cd Translator-Agent
```
```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
```

## Cách dùng (mỗi lần một chương)
Cách đơn giản nhất: mở thư mục này bằng Claude Code và yêu cầu dịch một chương; quy tắc nằm ở
[AGENTS.md](AGENTS.md) và `skills/`. Các lệnh chính:

```powershell
uv run nsta split-hints "<book>.pdf"
```
```powershell
uv run nsta split splits\<spec>.split-spec.json --chapter <n>
```
```powershell
uv run nsta prepare "splits\<child>.pdf" --book <id>
```
```powershell
uv run nsta check <id>
```
```powershell
uv run nsta batch <id>
```
```powershell
uv run nsta submit <id> <batch_id> <file>
```
```powershell
uv run nsta qa <id>
```
```powershell
uv run nsta build <id>
```
```powershell
uv run nsta validate <id>
```

- Spec tách chương (`pages` là số trang PDF, tính cả trang đầu và cuối; xác nhận bằng cách xem trang):
  `{"source": "../Book.pdf", "chapters": [{"chapter": 10, "title": "...", "pages": [44, 46]}]}`.
  Ví dụ: [splits/seven-aneurysms.split-spec.json](splits/seven-aneurysms.split-spec.json).
- `batch` từ chối giao bài khi bước kiểm còn lỗi; không có cờ bỏ qua.
- Lệnh khác: `status` (tiến độ), `import`, `extract`, `figures`, `plan`, `ocr-check`, `ocr-sheets`, `ocr-apply`,
  `glossary-mine`, `glossary-add`, `migrate`. Xem `uv run nsta --help`.
- Một chương được coi là xong khi `qa` 0 lỗi **và** `validate` đạt.

## Cấu trúc
| Đường dẫn | Nội dung |
|---|---|
| `src/nsta/` | CLI và toàn bộ xử lý |
| `skills/`, `agents/`, `.claude-plugin/` | hướng dẫn và khai báo plugin cho Claude Code |
| `AGENTS.md`, `CLAUDE.md` | quy tắc bắt buộc |
| `glossary/neurosurgery_en_vi.csv` | thuật ngữ Anh–Việt |
| `tests/` | 62 test, dùng dữ liệu nhỏ tự tạo |
| `scripts/setup.ps1` | cài đặt trên Windows |
| `docs/` | bàn giao, tiêu chí, kết quả và lịch sử thiết kế |
| `books/<id>/` | dữ liệu từng sách, tạo khi chạy, **không đưa lên git** |

Chạy test:

```powershell
uv run python -m pytest -q
```

## Glossary
Mục `approved` hoặc `locked` là bắt buộc khi dịch; `proposed` chỉ là gợi ý. Claude chỉ được thêm `proposed`. Các
mục `approved` hiện có được **duyệt gộp** theo chỉ dẫn người dùng, chưa soát từng mục. Một số mục còn ghi chú
"cần bác sĩ xác nhận". `roll`, `pitch`, `yaw` đang dễ gây cảnh báo nhầm.

## Giới hạn
- Chỉ dùng cho PDF chọn được chữ; PDF quét ảnh nằm ngoài phạm vi.
- Mới thử trên một cuốn sách chữ thật và một chương Print to PDF. Bố cục khác có thể gây lỗi trích xuất mới.
- Bước kiểm không thấy: hình chỉ có nét vector và không có chú thích; bảng không có chú thích "Table N" bị bỏ
  sót; hàng, cột bảng bị chia sai; chú thích ghép nhầm hình trên cùng trang. Vẫn phải xem từng ảnh hình và so bảng.
- Với trang có OCR, nhiều phép so không áp dụng được; phải soát mọi dòng bằng `ocr-sheets`.
- Ô gộp của bảng chưa được hỗ trợ trong DOCX. Số trang La Mã ở phần đầu sách chưa được loại.

## Bản quyền và dữ liệu không có trong kho
Kho **không** chứa sách nguồn, chữ hay hình trích từ sách, bản dịch, DOCX, bộ nhớ dịch, bản sao lưu, đáp án kiểm
thử trích câu từ sách (`docs/COMPLETION-answer-key.json`) và thư mục `docs/completion-evidence/`. Một số tài liệu
trong `docs/` có nhắc tới các tệp này; chúng chỉ nằm trên máy của tác giả, nên các số liệu dựa trên chúng không
tái lập được từ riêng kho này. `.gitignore` dùng danh sách cho phép để tránh đưa nhầm. Người dùng tự chịu trách
nhiệm về quyền sử dụng và dịch tài liệu nguồn.

## Thư viện chính và giấy phép
| Thư viện | Giấy phép |
|---|---|
| PyMuPDF | **AGPL-3.0** hoặc giấy phép thương mại của Artifex |
| Docling, python-docx, RapidFuzz, ONNX Runtime | MIT |
| RapidOCR | Apache-2.0 |
| lxml, click | BSD-3-Clause |
| NumPy | BSD-3-Clause và các giấy phép đi kèm |

**Kho này chưa chọn giấy phép**, nên chưa cấp quyền sử dụng lại cho người khác. Nếu sau này mở mã nguồn hoặc phân
phối, cần xem điều kiện AGPL của PyMuPDF khi chọn.

## Tài liệu
- [Bàn giao và trạng thái](docs/HANDOFF.md) (mục trên cùng là mới nhất)
- [Tiêu chí hoàn chỉnh](docs/COMPLETION-CRITERIA.md) và [kết quả](docs/COMPLETION-REPORT.md)
- [Phân tích kiến trúc ban đầu](docs/PHASE-1-3_ANALYSIS_AND_ARCHITECTURE.md),
  [kết quả nguyên mẫu](docs/PHASE-4-FINDINGS.md)
