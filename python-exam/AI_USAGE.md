# Ghi chú sử dụng công cụ AI (yêu cầu 5)

**Công cụ:** Claude Code (tiện ích trong VS Code), dùng xuyên suốt từ thiết kế, viết mã, kiểm thử đến viết tài liệu.
**Nguyên tắc:** AI viết bản nháp và chạy kiểm tra. Tôi đặt yêu cầu, quyết định các lựa chọn nghiệp vụ, đọc lại mã và thử trên Google Sheet thật.

---

## 1. AI đã làm gì ở từng bước

| Bước | AI làm | Tôi làm / quyết định |
|---|---|---|
| **Thiết kế** | Đề xuất kiến trúc (Apps Script hay Python + GitHub Actions + web), cách lưu trạng thái Bật/Tắt trong Sheet (developer metadata) | Chọn Python + web để nhân viên có giao diện bấm được; bỏ tính năng "Tạm dừng" cho đơn giản, chỉ giữ công tắc Bật/Tắt |
| **Yêu cầu 2 (chạy 2 lần không trùng)** | Phân tích các cách hiểu (bỏ qua / ghi đè / luôn ghi thêm), liệt kê ưu nhược điểm | Chọn quy tắc cuối: so với **dòng gần nhất trong ngày**, giống thì **tăng cột "Số lần chạy"**, khác thì **thêm dòng mới, không đè dòng cũ** |
| **Viết mã** | Viết `exchange_rate.py`, backend FastAPI, giao diện web, biểu đồ, workflow GitHub Actions, script chạy local | Đọc lại logic so sánh giá trị, múi giờ Việt Nam, quyền truy cập Sheet; yêu cầu sửa giao diện cho người không rành máy tính |
| **Kiểm thử** | Viết bộ test với Google Sheet giả (49 test: 9 case quy tắc trong ngày, lỗi API, công tắc, lọc ngày của biểu đồ…), gọi API thật để xác nhận cấu trúc dữ liệu, chụp màn hình web để soát bố cục | Chạy thử trên Sheet thật: bấm đồng bộ nhiều lần, bật/tắt, sửa tay dữ liệu để xem hệ thống xử lý ra sao |
| **Tài liệu** | Soạn bản nháp README, hướng dẫn cài đặt, hướng dẫn sử dụng 1 trang | Rút gọn câu chữ, đổi từ ngữ cho dễ hiểu ("Bấm tay" → "Thủ công"), thử làm theo từng bước |

## 2. Lỗi AI mắc phải và đã được phát hiện
- **Diễn giải sai nguồn dữ liệu:** ban đầu giao diện nói nguồn "cập nhật lúc 7h" mà không ghi rõ nguồn nào, gây nhầm giữa giờ nguồn cập nhật và giờ hệ thống chạy. Tôi yêu cầu ghi rõ nguồn **open.er-api.com** và trích theo [tài liệu nhà cung cấp](https://www.exchangerate-api.com/docs/free).
- **Lọc ngày của biểu đồ:** bản đầu chọn "giá trị của ngày" theo thứ tự dòng trong Sheet, và không đọc được ngày gõ tay kiểu `09/12/2026`. Khi tôi yêu cầu rà soát lại, AI tìm ra 4 lỗi, sửa và viết thêm test.
- **Phát hiện nhờ kiểm thử trên môi trường thật:** gọi API từ trình duyệt bị chặn CORS và một đường dẫn API trả HTTP 404 (AI kiểm tra API thật rồi đổi cách gọi); lỗi quyền 403 khi Sheet chưa chia sẻ cho tài khoản máy chưa được bắt; bố cục web tràn ngang trên điện thoại.
- **Lỗi kỹ thuật vặt:** sinh mã JavaScript bị ngắt dòng sai, một test tự tính sai mốc ngày, thiếu thư viện `tzdata` trên Windows, script PowerShell lỗi font tiếng Việt. Tất cả đều lộ ra nhờ chạy test hoặc chạy thử, và đã được sửa.

## 3. Bảo mật khi dùng AI
- File khoá Google (`*.json`), `.env` và mật khẩu **không** được dán vào cuộc trò chuyện với AI, và **không** đưa lên GitHub (đã chặn bằng `.gitignore`).
- AI chỉ đọc file khoá qua đường dẫn trên máy để chạy thử, không in nội dung ra.

## 4. Nhận xét
AI giúp làm nhanh phần viết mã, test và tài liệu. Các quyết định nghiệp vụ (hiểu yêu cầu 2 thế nào, giữ hay bỏ tính năng nào, chữ trên giao diện) vẫn phải do người quyết, và mọi kết quả đều được kiểm lại bằng test và bằng Sheet thật trước khi nộp.
