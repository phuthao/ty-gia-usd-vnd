# Tỷ giá USD → VND – Hướng dẫn chạy ở máy (Windows)

## Bước 1 – Cài Python
1. Tải **Python 3.12** tại https://www.python.org/downloads/.
2. Ở màn hình cài đặt đầu tiên, **tick ô "Add python.exe to PATH"** → bấm **Install Now**.
3. Mở **PowerShell** mới, gõ:
   ```powershell
   python --version
   ```
   Thấy `Python 3.12.x` là được.

## Bước 2 – Lấy source
```powershell
cd $HOME\Desktop
git clone https://github.com/phuthao/ty-gia-usd-vnd.git
cd ty-gia-usd-vnd\python-exam
```
Không có Git: trên GitHub bấm **Code → Download ZIP**, giải nén, rồi `cd` vào thư mục `python-exam`.

## Bước 3 – Đặt file key
Chép file key `.json` (IT cung cấp) vào thư mục gốc của repo:
```
ty-gia-usd-vnd\
├── ty-gia-usd-vnd-xxxxxxxx.json   ← đặt ở đây
└── python-exam\
```

## Bước 4 – Tạo file cấu hình `.env`
```powershell
Copy-Item .env.example .env
notepad .env
```
Điền rồi lưu:

| Dòng | Điền gì |
|---|---|
| `GOOGLE_CREDENTIALS_FILE=` | `../<tên file key>.json` |
| `SHEET_ID=` | Đoạn giữa `/d/` và `/edit` trong link Google Sheet |
| `CRON_GIO=` | Giờ tự chạy mỗi ngày, vd `08:00`. Để trống = không tự chạy |

## Bước 5 – Chạy
```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\run_web.ps1
```
- Lần đầu mất 1–2 phút để cài thư viện.
- Mở trình duyệt: **http://localhost:8000**
- Dừng: bấm **Ctrl+C**.

## Bước 6 – Kiểm tra
1. Trên web bấm **🔄 Đồng bộ ngay**.
2. Mở Google Sheet, tab **TyGiaQuyDoi**: có dòng mới hoặc cột **Số lần thủ công** tăng 1 là chạy đúng.

## Lỗi thường gặp
| Thông báo | Cách xử lý |
|---|---|
| `running scripts is disabled` | Chạy lại lệnh `Set-ExecutionPolicy -Scope Process Bypass` |
| `python` không chạy / mở Microsoft Store | Cài lại Python, nhớ tick *Add python.exe to PATH* |
| `Đã tạo file .env …` / `chưa có SHEET_ID` | Làm Bước 4 rồi chạy lại |
| `Không tìm thấy file key` | Làm Bước 3, kiểm tra `GOOGLE_CREDENTIALS_FILE` |
| `403` / `permission` | Sheet chưa chia sẻ quyền chỉnh sửa cho email trong file key |
| `404` | `SHEET_ID` sai |
| Port 8000 đang bận | Đóng cửa sổ web đang chạy khác |
