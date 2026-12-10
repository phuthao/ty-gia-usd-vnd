# Phần chuẩn bị dùng chung cho run_web.ps1 và run_scheduler.ps1 (không chạy trực tiếp file này).
#   1. Về thư mục python-exam
#   2. Kiểm tra / nạp cấu hình từ file .env
#   3. Tạo môi trường .venv và cài thư viện (lần đầu)
$ErrorActionPreference = "Stop"
$SetupOK = $false   # script gọi kiểm tra biến này (exit trong file dot-source KHÔNG dừng script gọi)
Set-Location (Split-Path $PSScriptRoot -Parent)

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"   # .env.example đã điền sẵn Sheet đang dùng → chạy luôn
    Write-Host "Đã tạo file .env từ .env.example (Sheet đang dùng). Muốn đổi cấu hình thì sửa file .env." -ForegroundColor Yellow
}
Get-Content ".env" -Encoding utf8 | Where-Object { $_ -match '^\s*[A-Z_]+=' } | ForEach-Object {
    $k, $v = $_ -split '=', 2
    Set-Item "env:$($k.Trim())" $v.Trim()
}
if (-not $env:SHEET_ID) {
    Write-Host "File .env chưa có SHEET_ID. Mở .env để điền rồi chạy lại." -ForegroundColor Yellow
    return
}
if ($env:GOOGLE_CREDENTIALS_FILE) {
    if (-not (Test-Path $env:GOOGLE_CREDENTIALS_FILE)) {
        Write-Host "Không tìm thấy file key: $env:GOOGLE_CREDENTIALS_FILE (kiểm tra GOOGLE_CREDENTIALS_FILE trong .env)" -ForegroundColor Red
        return
    }
    $env:GOOGLE_CREDENTIALS_FILE = (Resolve-Path $env:GOOGLE_CREDENTIALS_FILE).Path
}
$env:PYTHONIOENCODING = "utf-8"

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "Lần đầu: tạo môi trường .venv và cài thư viện (1-2 phút)..." -ForegroundColor Cyan
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) { Write-Host "Không chạy được python. Cài Python 3.12 và tick 'Add python.exe to PATH'." -ForegroundColor Red; return }
}
.\.venv\Scripts\python -m pip install -q --disable-pip-version-check -r requirements.txt
if ($LASTEXITCODE -ne 0) { return }
$SetupOK = $true
