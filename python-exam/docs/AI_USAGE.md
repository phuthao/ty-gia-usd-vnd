# Ghi chú sử dụng công cụ AI (yêu cầu 5)

**Công cụ:** Claude Code (tiện ích trong VS Code), dùng xuyên suốt từ thiết kế, viết mã, kiểm thử đến viết tài liệu.
**Nguyên tắc:** AI viết bản nháp và chạy kiểm tra. Tôi đặt yêu cầu, quyết định các lựa chọn nghiệp vụ, đọc lại mã và thử trên Google Sheet thật.

---

## AI đã làm gì ở từng bước

| Bước | AI làm | Tôi làm / quyết định |
|---|---|---|
| **Thiết kế** | Đề xuất kiến trúc (Apps Script hay Python + GitHub Actions + web), cách lưu trạng thái Bật/Tắt trong Sheet (developer metadata) | Chọn Python + web để nhân viên có giao diện bấm được; bỏ tính năng "Tạm dừng" cho đơn giản, chỉ giữ công tắc Bật/Tắt |
| **Yêu cầu 2 (chạy 2 lần không trùng)** | Phân tích các cách hiểu (bỏ qua / ghi đè / luôn ghi thêm), liệt kê ưu nhược điểm | Chọn quy tắc cuối: so với **dòng gần nhất trong ngày**, giống thì **tăng số đếm** (tách 2 cột *Số lần tự động* / *Số lần thủ công*), khác thì **thêm dòng mới, không đè dòng cũ** |
| **Viết mã** | Viết `exchange_rate.py`, backend FastAPI, giao diện web, biểu đồ, workflow GitHub Actions, script chạy local | Đọc lại logic so sánh giá trị, múi giờ Việt Nam, quyền truy cập Sheet; yêu cầu sửa giao diện cho người không rành máy tính |
| **Kiểm thử** | Viết bộ test với Google Sheet giả (51 test: 9 case quy tắc trong ngày, lỗi API, công tắc, lọc ngày của biểu đồ…), gọi API thật để xác nhận cấu trúc dữ liệu, chụp màn hình web để soát bố cục | Chạy thử trên Sheet thật: bấm đồng bộ nhiều lần, bật/tắt, sửa tay dữ liệu để xem hệ thống xử lý ra sao |
| **Tài liệu** | Soạn bản nháp README, hướng dẫn cài đặt, hướng dẫn sử dụng 1 trang | Rút gọn câu chữ, đổi từ ngữ cho dễ hiểu ("Bấm tay" → "Thủ công"), thử làm theo từng bước |
