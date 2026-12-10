# Chạy WEB ở máy:   cd python-exam ; .\scripts\run_web.ps1
# Lần đầu tự tạo .venv và cài thư viện. Cấu hình đọc từ file .env.
. "$PSScriptRoot\_setup.ps1"
if (-not $SetupOK) { exit 1 }   # thiếu .env / SHEET_ID / key, hoặc cài thư viện lỗi

Write-Host "Mở trình duyệt: http://localhost:8000   (Ctrl+C để dừng)" -ForegroundColor Green
.\.venv\Scripts\python -m uvicorn web.app:app --reload --port 8000
