# Chạy TỰ ĐỘNG mỗi ngày ở máy (giống cron của GitHub, dùng khi chạy local).
#   .\scripts\run_scheduler.ps1            mỗi ngày lúc 08:00 (giờ VN)
#   .\scripts\run_scheduler.ps1 09:30      mỗi ngày lúc 09:30
#   .\scripts\run_scheduler.ps1 ngay       chạy đúng 1 lần ngay bây giờ rồi thoát
# Cửa sổ PowerShell phải để mở, máy không tắt. Ctrl+C để dừng.
# Vẫn tôn trọng công tắc Bật/Tắt trên web (đang Tắt thì bỏ qua, không ghi).
param([string]$Gio = "08:00")
. "$PSScriptRoot\_setup.ps1"

if ($Gio -eq "ngay") {
    .\.venv\Scripts\python exchange_rate.py
} else {
    Write-Host "Tự lấy tỷ giá mỗi ngày lúc $Gio (giờ VN). Ctrl+C để dừng." -ForegroundColor Green
    .\.venv\Scripts\python exchange_rate.py --daily $Gio
}
exit $LASTEXITCODE
