# Chạy bộ test ở máy:   cd python-exam ; .\scripts\run_tests.ps1
# Test dùng Google Sheet giả + API giả -> không cần key, không ghi gì vào Sheet thật.
# Truyền thêm tham số cho pytest được, vd:  .\scripts\run_tests.ps1 -k web   hoặc   .\scripts\run_tests.ps1 -v
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)   # về thư mục python-exam

$py = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "Tạo môi trường .venv ..." -ForegroundColor Cyan
    python -m venv .venv
}
Write-Host "Cài thư viện test (requirements-dev.txt) ..." -ForegroundColor Cyan
& $py -m pip install -q --disable-pip-version-check -r requirements-dev.txt
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$env:PYTHONIOENCODING = "utf-8"
& $py -m pytest @args
exit $LASTEXITCODE
