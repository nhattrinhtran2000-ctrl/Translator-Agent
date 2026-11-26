# Kết quả theo tiêu chí (2026-11-26)

## Kết luận
**Bộ agent CHƯA hoàn chỉnh theo tiêu chí đã chốt.** Hai tiêu chí không đạt: **T1** (chưa có chương chứa bảng
thật) và **H3** (lần chạy đầu trên chương mới, bước kiểm sót một lỗi). Các tiêu chí còn lại đạt, theo bằng chứng
dưới đây. Tiêu chí và đáp án không bị sửa sau khi thấy kết quả.

Bằng chứng: `docs/completion-evidence/` (script chấm và kết quả).

| # | Kết quả | Bằng chứng |
|---|---|---|
| S1 | Đạt | 21/21 PDF con đúng trang đầu, trang cuối (`final_run.txt`). Lưu ý: spec được chép từ đáp án, nên phép này chứng minh lệnh cắt đúng khoảng khai báo, không chứng minh lệnh tự tìm được ranh giới (lệnh không làm việc đó) |
| S2 | Đạt | 210/210 trang khớp bốn phép. `glyph_outline_paths`: ch7 1, ch10 16, ch13 13, ch14 1, còn lại 0 |
| S3 | Đạt | SHA-256 `10cb41e5…f4b4a` không đổi |
| S4 | Đạt | ch10–ch13 đặt tên `ch10`…`ch13`; `ch2`, `ch457` giữ nguyên |
| K1 | Đạt | Mẫu cũ: 24 lỗi, gồm mất 2.5, ảnh thứ hai của 6.1, gộp 2.2/2.3, chú thích 6.1/6.4/6.5/6.6 bị cắt, số trang trong thân bài. Đây là bộ phát triển |
| K2 | Đạt | Phần I: 0 lỗi, thân bài 58290/58290 ký tự (sau khi sửa một lỗi giả của chính bước kiểm lúc phát triển) |
| K3 | Đạt | CCF: 0 lỗi; 5 phép không áp dụng vì có 72 dòng OCR (chữ chú thích, thân bài và thứ tự, số trang, chữ bảng, bảng mất) |
| K4 | Đạt | `batch` chạy lại bước kiểm mỗi lần; có test: xóa ảnh sau khi đã đạt thì bị từ chối |
| K5 | Đạt | 93/93 lỗi cấy bị bắt, thử trên mọi hình, chú thích, đoạn của chương 10–13 |
| H1 | Đạt | Chương 10–13: tách đạt, bước kiểm 0 lỗi (sau khi sửa mã, xem H3) |
| H2 | Đạt | 7/7 hình, đúng trang, chú thích đúng đầu và cuối, 0 bảng, đề mục và câu mở đầu đoạn đúng thứ tự; đã xem ảnh 7 hình, đủ các ô. Script chấm còn 1 cờ ở ch10: số "30" trong "30 degrees of lateral rotation". Đó là chữ có trong sách (trang PDF 44), không phải số trang |
| H3 | **Không đạt** | Xem dưới |
| T1 | **Không đạt** | Xem dưới |
| R1 | Đạt (bản sao) | Trích xuất lại hai sách: `blocks.jsonl`, `figure_map.json`, manifest, `ocr_lines.json` giống hệt; 16 và 9 ảnh đang dùng giống từng byte; 0 batch retire; QA 0 lỗi (22 và 10 cảnh báo như trước), validate đạt. Thư mục ảnh của dự án còn 7 và 3 ảnh cũ không được tham chiếu, bản trích xuất mới không tạo lại chúng. Kiểm trong dự án thật: `after_transfer.txt` |
| R2 | Đạt | 62/62 (44 cũ, 18 mới) |
| D1 | Đạt | HANDOFF, ba skill (`chapter-manager`, `pdf-book-reader`, `figure-preservation`), `AGENTS.md`, `README.md` |

## H3: lần chạy đầu trên chương mới
Mã lúc đó: `code_before_heldout.sha256.txt`. Cả bốn chương trích xuất **sai** và bước kiểm báo lỗi cả bốn
(`first_run_score.txt`, `first_run_check.txt`):

| Chương | Sai lệch | Bước kiểm |
|---|---|---|
| 10 | Mất Hình 10.1; chú thích lẫn vào thân bài | báo |
| 11 | Mất 11.1, 11.2; chú thích 11.2 bị cắt; nhãn ô "A" lẫn vào thân bài | báo |
| 12 | Mất 12.1, 12.2 | báo |
| 13 | Thừa một khối chú thích (nhãn "D."); chữ nhãn hình lẫn vào thân bài | báo |
| 13 | Hình 13.1 bị chia ba khối | **không có mã lỗi riêng cho việc chia** (trang đó bị chặn vì hai lỗi ở dòng trên) |
| 13 | Ảnh phần 2 lấn sang cột chú thích (đến x=315, chú thích bắt đầu x=312) | **sót**. Tôi thấy khi xem ảnh bằng mắt ở vòng sửa sau. Đã thêm phép `figure_covers_text` và sửa `figures.py` |

Sau khi sửa theo các chương này, chúng **không còn là bằng chứng độc lập** cho các luật trích xuất mới và phép
`figure_covers_text`. Chưa có chương giữ riêng nào chạy với mã cuối. Chương mới tiếp theo có khả năng gặp lỗi bố
cục khác; bước kiểm và việc xem ảnh vẫn bắt buộc.

## T1: bảng thật
Xem ảnh thu nhỏ và trang mở đầu của các chương 1–21: không thấy bảng nào. Tìm chữ "Table" trong lớp chữ cả sách
chỉ ra trang 12–14 (Preface). Cần một file PDF chữ thật có chương chứa bảng.

Thử thêm, **không tính cho T1** (Preface không phải chương; `preface_P2_key.json` ghi trước khi chạy):
- Bảng P.2 khớp đáp án đủ 23 hàng × 3 cột, đúng từng ô. Bảng P.1 (60 hàng × 4 cột) qua phép so chữ và số của
  bước kiểm; hàng, cột của P.1 chưa được đếm tay.
- Bước kiểm báo 1 lỗi: số trang La Mã lọt vào bản trích xuất (trích xuất chưa nhận số La Mã; chưa sửa).
- Chưa dịch, chưa build DOCX cho bảng thật. Ô gộp vẫn chưa được hỗ trợ trong DOCX.

## Việc khác đã kiểm
- Chạy `batch` → `submit` → QA → build → validate cho chương 10–13 trong thư mục tạm bằng **bản dịch giả**: QA 0
  lỗi, validate đạt. Chỉ kiểm luồng kỹ thuật và hình trong DOCX. **Không có bản dịch mới nào.**
- Một lượt trích xuất lại mất khoảng 10 phút một cách bất thường; chạy lại chương 11 chỉ mất 16 giây. Chưa rõ
  nguyên nhân.

## Giới hạn còn lại
- Ranh giới chương do người khai báo; spec 21 chương do Claude lập bằng cách xem trang, người dùng chưa soát.
- Mới kiểm trên một cuốn chữ thật và một chương Print to PDF.
- Bước kiểm không thấy: hình chỉ có nét vector và không có chú thích; bảng không có chú thích "Table N" bị bỏ sót
  (chỉ lộ qua sai khác thân bài); hàng, cột của bảng; chú thích ghép nhầm hình khi trang có nhiều hình; nhãn hình
  nằm ngoài vùng ảnh nhưng không có trong khối nào.
- Ngưỡng bố cục (hai cột, lề trên 8%, lề dưới 7%, cỡ ảnh tối thiểu 100×60 pt) có thể sai với sách khác.
- `batch` không có cờ bỏ qua: nếu bước kiểm báo nhầm thì phải sửa mã.
- Bước kiểm có thể mất khoảng một phút khi thân bài có sai khác (so từng ký tự); khi khớp chỉ mất dưới vài giây.
- `roll`, `pitch`, `yaw` trong glossary vẫn gây cảnh báo nhầm.
