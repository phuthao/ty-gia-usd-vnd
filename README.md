# Bài thực hành – Tự động ghi tỷ giá USD → VND vào Google Sheet

## Nguồn dữ liệu

| | |
|---|---|
| **API** | `https://open.er-api.com/v6/latest/USD` |
| **Nhà cung cấp** | ExchangeRate-API, gói *Open Access* (miễn phí, không cần key) |
| **Giá trị sử dụng** | `rates.VND` = số VND cho 1 USD |
| **Loại tỷ giá** | Tỷ giá tham khảo quốc tế, **không phải** giá mua/bán của ngân hàng |

> [!NOTE]
> **Nguồn chỉ cập nhật tỷ giá MỖI NGÀY MỘT LẦN**
>
> | | |
> |---|---|
> | 📄 **Theo tài liệu nhà cung cấp** | Gói Open Access làm mới tỷ giá **mỗi ngày một lần**, và nhà cung cấp khuyên không gọi API quá dày. Xem: https://www.exchangerate-api.com/docs/free |
> | 🕖 **Giờ cập nhật** | **Không cố định.** Mỗi lần gọi, API tự trả về `time_last_update_utc` (lần cập nhật gần nhất) và `time_next_update_utc` (lần cập nhật dự kiến tiếp theo). Web hiển thị đúng các mốc này. |
> | 👀 **Quan sát thực tế** | Ngày 09/12/2026 nguồn cập nhật lúc **07:02** giờ VN. Vì vậy tài liệu ghi *"khoảng 7h sáng"*, nhưng giờ có thể xê dịch vài chục phút giữa các ngày. |
> | ✅ **Hệ quả** | Hệ thống tự chạy **mỗi ngày 1 lần (~08:00 giờ VN)**, sau giờ nguồn cập nhật: nguồn đổi số thì ghi dòng mới, không đổi thì chỉ tăng số đếm (*Số lần tự động* / *Số lần thủ công*). Bấm *Đồng bộ ngay* nhiều lần trong ngày sẽ báo *"Tỷ giá không thay đổi"* và **không ghi dòng trùng**. |

## Bàn giao
Giải pháp: **Python + Web**. Lịch chạy tự động: trigger Apps Script (mỗi ngày ~08:00) gọi GitHub Actions chạy Python, giao diện web đặt trên Render, dữ liệu lưu trong Google Sheet.

| | File |
|---|---|
| Source | [python-exam/](python-exam/) |
| Hướng dẫn sử dụng 1 trang cho nhân viên (yêu cầu 4); cũng mở được bằng nút **📖 Hướng dẫn** trên web | [USER_GUIDE.md](python-exam/docs/USER_GUIDE.md) · [PDF](python-exam/docs/USER_GUIDE.pdf) |
| Ghi chú sử dụng AI (yêu cầu 5) | [AI_USAGE.md](python-exam/docs/AI_USAGE.md) |
| Cấu trúc source | [SOURCE_STRUCTURE.md](python-exam/docs/SOURCE_STRUCTURE.md) |
| Hướng dẫn cài đặt, chạy trên máy, deploy (cho IT) | [README.md](python-exam/README.md) |

Google Sheet (database) có 2 tab: **TyGiaQuyDoi** (Ngày · USD→VND · Nguồn cập nhật · Ghi lúc · Số lần tự động · Số lần thủ công) và **Lỗi** (Thời gian · Nội dung lỗi).

## Cách hiểu yêu cầu 2
> *"Chạy 02 lần trong cùng một ngày thì không bị trùng dòng."*

Chạy nhiều lần trong ngày thì Sheet **không có hai dòng trùng nhau**, nhưng vẫn ghi nhận được đã chạy bao nhiêu lần. Mỗi lần chạy, so giá trị tỷ giá với **dòng gần nhất trong ngày**. Quy tắc áp dụng **như nhau** cho ⏰ Tự động (cron) và 👆 Thủ công:

| Tình huống | Kết quả |
|---|---|
| Hôm nay chưa có dòng nào | **Thêm dòng**, đếm 1 vào *Số lần tự động* hoặc *Số lần thủ công* (tuỳ lần chạy) |
| Giá trị **giống** dòng gần nhất | **Không thêm dòng**. Lần chạy tự động → *Số lần tự động* +1; thủ công → *Số lần thủ công* +1 |
| Giá trị **khác** dòng gần nhất | **Thêm dòng mới**, đếm 1 như trên. Dòng cũ **giữ nguyên, không bị đè** |
| Sang ngày mới | Thêm dòng mới cho ngày mới |

- 2 cột đếm là ô **duy nhất** được cập nhật trên dòng cũ. Tỷ giá và giờ ghi không bao giờ bị sửa.
- **Ví dụ một ngày:** 8:00 cron ghi dòng 26.005,75 (tự động 1, thủ công 0). Cron 8:05, 8:10 và bấm tay lúc 10:00 cùng giá trị → vẫn 1 dòng, *Số lần tự động* = 3, *Số lần thủ công* = 1. Nếu nguồn đổi sang 26.100 → thêm dòng thứ 2 (tự động 1).
- Người dùng sửa tay số trong Sheet rồi bấm *Đồng bộ ngay*: số thật khác dòng gần nhất nên được ghi thành dòng mới; dòng bị sửa giữ nguyên để đối chiếu.

## Vì sao chọn Python + Web
- **Giao diện thân thiện cho người không rành kỹ thuật:** xem tỷ giá trực tiếp, biểu đồ, lịch sử, lỗi; một nút *Đồng bộ ngay* và một công tắc *Bật/Tắt*.
- **Lịch chạy độc lập với web:** web ngủ hay lỗi thì Apps Script + GitHub Actions vẫn ghi dữ liệu đúng lịch.
- **Có quản lý phiên bản và test tự động:** mọi thay đổi nằm trên GitHub, bộ test chạy lại mỗi lần push.
- Đánh đổi: cài đặt lâu hơn so với chỉ dùng Google Apps Script, vì cần thêm GitHub, Render và key Service Account (khoảng 30 phút, có hướng dẫn từng bước).

## Ghi chú sử dụng công cụ AI (yêu cầu 5)
Dùng **Claude Code** (trong VS Code) xuyên suốt: AI viết bản nháp mã, test và tài liệu; tôi quyết định nghiệp vụ (cách hiểu yêu cầu 2, giữ/bỏ tính năng, chữ trên giao diện), đọc lại mã và chạy thử trên Google Sheet thật. Chi tiết từng bước: **[AI_USAGE.md](python-exam/docs/AI_USAGE.md)**.
