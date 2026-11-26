# Tiêu chí hoàn chỉnh bộ agent dịch (chốt ngày 2026-11-26, trước khi viết mã)

Không sửa file này sau khi thấy kết quả. Kết quả được ghi ở `COMPLETION-REPORT.md`.

**Đáp án đối chiếu:** `docs/COMPLETION-answer-key.json`
SHA-256: `3422572dca4368c41ff43de5f17db3cd5e36fecb91ad2feef64bf88325a040c1`

Đáp án được lập bằng cách xem ảnh render của trang, trước khi chạy bất kỳ lệnh `nsta` nào trên chương 10–13.
Gồm ranh giới 21/21 chương và, cho bộ giữ riêng (chương 10–13): 7 hình, 0 bảng, đề mục, câu mở đầu đoạn.
Hạn chế của đáp án: do chính Claude lập (người dùng chưa soát); nhận định "không chương nào có bảng" dựa trên ảnh thu nhỏ.

## Tách chương
| # | Đạt khi |
|---|---|
| S1 | 21/21 PDF con có đúng trang đầu và trang cuối như đáp án. Khoảng trang được khai báo rõ; lệnh không tự đoán ranh giới |
| S2 | 100% trang PDF con khớp trang gốc ở cả bốn phép: chữ, băm ảnh nhúng, số nét vector, ảnh render (100 DPI, giống từng điểm ảnh). Mỗi PDF con có báo `glyph_outline_paths` |
| S3 | SHA-256 của sách gốc không đổi |
| S4 | Sách mới tách có tên chương `ch<số chương đã khai báo>`; hai sách cũ giữ `ch2` và `ch457` |

## Bước kiểm trích xuất
| # | Đạt khi |
|---|---|
| K1 | Trên `backups/2026-11-26_seven-s1-first-extract` báo đủ: mất Hình 2.5; mất ảnh thứ hai của Hình 6.1; gộp 2.2/2.3; chú thích 6.1, 6.4, 6.5, 6.6 bị cắt; số trang trong thân bài |
| K2 | Bản trích xuất phần I hiện tại: 0 lỗi |
| K3 | CCF: 0 lỗi; mỗi phép kiểm không áp dụng được phải được liệt kê kèm lý do |
| K4 | `nsta batch` từ chối khi bước kiểm có lỗi; kết quả cũ không được dùng lại sau khi `blocks.jsonl` hoặc hình đổi |
| K5 | Trên từng chương 10–13, mỗi lỗi cấy sau đều bị bắt (100%): xóa một khối hình; gỡ liên kết một chú thích; cắt 30% cuối một chú thích; chèn số trang vào một đoạn; đổi chỗ hai đoạn liền nhau |

## Chương mới (bộ giữ riêng)
| # | Đạt khi |
|---|---|
| H1 | Chương 10–13 đều qua tách (S2) và bước kiểm với 0 lỗi |
| H2 | Khớp đáp án: đúng số và nhãn hình, không thừa hình không trang trí; mỗi hình đúng trang; chú thích gắn đúng hình, đầu và cuối khớp (so chữ và số); 0 bảng; đề mục đúng thứ tự và đủ; mọi câu mở đầu đoạn xuất hiện đúng thứ tự; không có số trang hay đầu trang trong khối. Ảnh hình trích ra được xem bằng mắt: đủ các ô A, B, C… |
| H3 | Báo riêng kết quả **lần chạy đầu**. Mọi sai lệch so với đáp án ở lần đầu phải được bước kiểm báo (không sót); sai lệch bị sót tính là không đạt K cho lần đầu, kể cả khi sau đó đã sửa. Sau khi sửa mã theo chương nào thì chương đó không còn là bằng chứng độc lập cho chỗ đã sửa |

## Bảng thật
| # | Đạt khi |
|---|---|
| T1 | Ít nhất một **chương** có bảng thật chạy trọn: tách, trích xuất, kiểm, dịch, QA 0 lỗi, build, validate đạt. Số hàng, số cột, chữ và số trong từng ô khớp đáp án đếm tay lập trước khi chạy công cụ (file đáp án và SHA-256 riêng khi có tài liệu). DOCX có bảng sửa được. Bảng giả và bảng ở phần không phải chương (Preface) không được tính |

## An toàn, kiểm thử, tài liệu
| # | Đạt khi |
|---|---|
| R1 | Trên bản sao, trích xuất lại hai sách cũ bằng mã mới: băm `blocks.jsonl` và mọi ảnh hình không đổi, 0 batch bị retire. Trong dự án thật: PDF nguồn, `work/commits/`, `manifest.json`, `blocks.jsonl`, ảnh hình, DOCX đã duyệt và glossary không đổi |
| R2 | Toàn bộ test cũ (44) và test mới đạt |
| D1 | `docs/HANDOFF.md`, skill `chapter-manager` và `pdf-book-reader`, `AGENTS.md`, `README.md` khớp lệnh mới |

Chỉ gọi bộ agent là "hoàn chỉnh" khi **tất cả** các dòng trên đạt.
