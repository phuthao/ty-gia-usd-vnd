# Cấu trúc source

## Tổng quan
```
 Nhân viên ──(trình duyệt)──▶ Web FastAPI (Render) ──┐
   • xem tỷ giá, biểu đồ, lịch sử, lỗi               │  gspread + Service Account
   • 🔄 Đồng bộ ngay  • công tắc Bật / Tắt           ├──▶ Google Sheet: tab TyGiaQuyDoi, tab Lỗi
                                                      │                (+ trạng thái Bật/Tắt ẩn)
 Apps Script trigger ──▶ GitHub Actions ──── python exchange_rate.py ────┘
   (mỗi ngày ~08:00, Cron.gs) (workflow_dispatch, kieu=tu_dong)
```
- **`exchange_rate.py` là lõi duy nhất.** Cron và nút *Đồng bộ ngay* cùng gọi hàm `dong_bo()`, nên logic chống trùng và ghi lỗi chỉ viết một lần.
- **Lịch (Apps Script → GitHub Actions) độc lập với web.** Web ngủ hay sập thì dữ liệu vẫn được ghi.

## Cây thư mục
```
PhuThao-CobiPet-Exam/
├── README.md                   tổng quan bài nộp: nguồn dữ liệu, cách hiểu yêu cầu, bàn giao
├── .github/workflows/
│   ├── exchange-rate.yml       job lấy tỷ giá (GitHub Actions), được Apps Script gọi mỗi ngày ~08:00
│   └── test.yml                tự chạy bộ test mỗi lần push
├── render.yaml                 cấu hình đưa web lên Render
└── python-exam/
    ├── README.md               hướng dẫn cài đặt, chạy trên máy, deploy (cho IT)
    ├── docs/                   tài liệu bàn giao
    │   ├── USER_GUIDE.md       hướng dẫn sử dụng 1 trang (cho nhân viên); web hiển thị qua nút "📖 Hướng dẫn"
    │   ├── USER_GUIDE.pdf      bản PDF để in / gửi nhân viên
    │   ├── AI_USAGE.md         ghi chú sử dụng công cụ AI (Claude Code)
    │   └── SOURCE_STRUCTURE.md file này
    ├── exchange_rate.py        lõi: gọi API, chống trùng, ghi tab TyGiaQuyDoi / Lỗi, đọc/ghi Bật/Tắt, lịch chạy ở máy
    ├── web/
    │   ├── app.py              máy chủ web FastAPI: /api/data, /api/sync, /api/trang-thai, /api/huong-dan
    │   └── static/index.html   giao diện một trang (HTML/JS thuần, không cần build)
    ├── google-sheet/
    │   ├── Cron.gs             lịch mỗi ngày ~08:00: trigger Apps Script gọi GitHub Actions (kiểu Tự động)
    │   └── Menu.gs             (tuỳ chọn) menu Bật/Tắt ngay trong Google Sheet
    ├── tests/                  bộ test tự động (Sheet giả + API giả, không cần mạng)
    │   ├── conftest.py         Google Sheet giả, API giả
    │   ├── test_exchange_rate.py   quy tắc chống trùng, ghi lỗi, công tắc, lịch chạy
    │   ├── test_web.py         các API của web
    │   ├── test_chart_filter.py    gọi chart_filter.test.js (cần Node.js)
    │   └── chart_filter.test.js    kiểm tra lọc ngày của biểu đồ
    ├── scripts/                lệnh chạy trên Windows
    │   ├── run_web.ps1         chạy web trên máy
    │   ├── run_scheduler.ps1   chạy lịch riêng không cần web (web đã tự chạy lịch theo CRON_GIO)
    │   ├── run_tests.ps1       chạy bộ test
    │   └── _setup.ps1          phần chuẩn bị dùng chung (nạp .env, tạo .venv)
    ├── requirements.txt        thư viện để chạy
    ├── requirements-dev.txt    thư viện để chạy test
    ├── pytest.ini              cấu hình pytest
    └── .env.example            mẫu cấu hình khi chạy trên máy
```
`.github/` và `render.yaml` phải nằm ở **gốc repo** vì GitHub và Render chỉ tìm ở đó.

## Muốn sửa gì thì mở file nào
| Muốn | File |
|---|---|
| Đổi lịch chạy tự động | Bản deploy: `GIO_CHAY` trong `google-sheet/Cron.gs` (rồi chạy lại `caiDatLich`). Chạy ở máy: `CRON_GIO` trong `.env` |
| Đổi quy tắc chống trùng, cách ghi lỗi | `exchange_rate.py` (hàm `ghi_ty_gia`, `ghi_loi`, `dong_bo`) |
| Đổi tên tab, tên cột trong Sheet | `exchange_rate.py` (`SHEET_DATA`, `SHEET_ERROR`, `HEADERS_DATA`) |
| Sửa giao diện web | `web/static/index.html` |
| Thêm / sửa API của web | `web/app.py` |
| Đổi người / số điện thoại IT (nút 🆘 Báo lỗi) | `IT_LIEN_HE` trong `web/static/index.html` + mục 4 của `docs/USER_GUIDE.md` |
| Sửa hướng dẫn cho nhân viên | `docs/USER_GUIDE.md` (web tự cập nhật), rồi xuất lại `USER_GUIDE.pdf` |

## File chỉ có trên máy, không đưa lên GitHub
Đã chặn bằng `.gitignore`:
- File key Google `*.json`.
- `python-exam/.env`: cấu hình chạy ở máy.
- `python-exam/.venv/`: môi trường Python, script tự tạo.
- `__pycache__/`, `.pytest_cache/`: file tạm, tự sinh khi chạy.
