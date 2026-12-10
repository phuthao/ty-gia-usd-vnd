# Tỷ giá USD → VND – Python + Web UI + GitHub Actions (Google Sheet làm database)

Sơ đồ hoạt động, cây thư mục và "muốn sửa gì thì mở file nào": xem **[docs/SOURCE_STRUCTURE.md](docs/SOURCE_STRUCTURE.md)**.

## Đáp ứng yêu cầu
| # | Cách làm |
|---|---|
| 1 | Trigger **Apps Script** mỗi ngày ~08:00 giờ VN (`google-sheet/Cron.gs`) gọi **GitHub Actions** chạy `exchange_rate.py` (kiểu *Tự động*), chạy kể cả khi không ai mở web. Không dùng cron của GitHub vì hay trễ / bỏ lượt. Chạy ở máy: web tự chạy lịch theo `CRON_GIO=08:00` trong `.env`. |
| 2 | Trong 1 ngày, so với **dòng gần nhất**: giá trị giống → **không thêm dòng**, chỉ tăng cột **"Số lần tự động"** hoặc **"Số lần thủ công"** (tuỳ lần chạy); giá trị khác → **thêm dòng mới**, không đè dòng cũ. Áp dụng như nhau cho cron và thủ công. Chi tiết và ví dụ: [README gốc](../README.md#cách-hiểu-yêu-cầu-2); 9 case được kiểm thử trong `tests/test_exchange_rate.py` (`test_case1…9`). Chống bấm chồng: khoá trong web (trả 409) và `concurrency` trong workflow. |
| 3 | Thử lại 3 lần (chờ 2s, 4s). Vẫn lỗi → ghi **thời gian + nội dung lỗi** vào tab **Lỗi**, web hiện ở thẻ *Lỗi gần đây*. Cron lỗi thì workflow báo đỏ và GitHub gửi email. |
| 4 | `docs/USER_GUIDE.md` (1 trang: bật/tắt, xem kết quả, khi có lỗi). Nhân viên mở ngay trên web bằng nút **📖 Hướng dẫn**, không cần GitHub. |
| 5 | `docs/AI_USAGE.md`. |

## Hướng dẫn cài đặt (từng bước)
Làm lần lượt từ trên xuống:
- **Bước 1–2:** bắt buộc.
- **Bước 3:** cài source và chạy trên máy (web, lịch chạy, test).
- **Bước 4–5:** đưa lên mạng.
- **Bước 6:** đổi giờ chạy (chỉ khi cần).

### Bước 1 – Tạo key Google (Service Account)
1. Vào https://console.cloud.google.com, chọn hoặc tạo một **Project**.
2. Menu **APIs & Services → Library**: tìm và bấm **Enable** cho **Google Sheets API**, rồi làm tương tự cho **Google Drive API**.
3. Menu **IAM & Admin → Service Accounts** → **Create service account** → đặt tên (vd `ty-gia`) → **Done**. Bỏ qua phần phân quyền.
4. Bấm vào service account vừa tạo → tab **Keys** → **Add key → Create new key → JSON**. File `.json` sẽ tự tải về.
5. Cất file này vào thư mục dự án.
   > ⚠️ File này **tương đương mật khẩu**. Không commit lên GitHub (`.gitignore` đã chặn sẵn) và không gửi qua chat.

### Bước 2 – Chia sẻ Google Sheet cho key
1. Tạo mới hoặc mở Google Sheet dùng để lưu dữ liệu.
2. Mở file JSON ở Bước 1 bằng Notepad, copy giá trị `client_email` (dạng `...@....iam.gserviceaccount.com`).
3. Trong Sheet bấm **Chia sẻ** → dán email đó → chọn quyền **Người chỉnh sửa** → **Gửi**.
4. Copy **Sheet ID** trên thanh địa chỉ: là đoạn nằm giữa `/d/` và `/edit`.

Không cần tạo tab sẵn. Lần chạy đầu tiên sẽ tự tạo và định dạng 2 tab **TyGiaQuyDoi** và **Lỗi**.

### Bước 3 – Cài source và chạy trên máy (Windows)

#### 3.1. Cài phần mềm (một lần)
1. Cài **Python 3.12** từ https://www.python.org/downloads/. Ở màn hình cài đặt đầu tiên, **tick ô "Add python.exe to PATH"** rồi bấm *Install Now*.
2. Mở **PowerShell** mới, gõ `python --version`. Thấy `Python 3.12.x` là được.
   *Nếu Microsoft Store tự mở ra: vào **Settings → Apps → Advanced app settings → App execution aliases**, tắt 2 mục `python.exe` / `python3.exe`, rồi mở lại PowerShell.*
3. *(Tuỳ chọn)* Cài **Git** từ https://git-scm.com nếu muốn lấy source bằng `git clone`.

#### 3.2. Lấy source về máy
- **Cách A – dùng Git:**
  ```powershell
  git clone <link repo GitHub>
  cd <tên-thư-mục-repo>\python-exam
  ```
- **Cách B – file zip:**
  1. Giải nén file zip ra một thư mục, ví dụ `D:\ty-gia`.
  2. Mở PowerShell rồi chạy:
     ```powershell
     cd D:\ty-gia\python-exam
     Get-ChildItem -Recurse | Unblock-File   # gỡ chặn file tải từ Internet
     ```

**Từ đây trở đi, mọi lệnh đều gõ trong thư mục `python-exam`.**

#### 3.3. Cho phép PowerShell chạy script (một lần)
Windows mặc định chặn file `.ps1`. Chạy lệnh sau một lần:
```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```
Gõ `Y` khi được hỏi. *Nếu không muốn đổi cài đặt máy, có thể chạy từng script theo cách này:*
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_web.ps1
```

#### 3.4. Điền cấu hình `.env`
1. Chép file key JSON ở Bước 1 vào thư mục dự án, ví dụ đặt cạnh thư mục `python-exam`.
2. Tạo file `.env` từ file mẫu:
   ```powershell
   Copy-Item .env.example .env
   notepad .env
   ```
3. Điền các dòng sau rồi lưu file:

   | Dòng | Điền gì |
   |---|---|
   | `GOOGLE_CREDENTIALS_FILE=` | Đường dẫn tới file key, tính từ thư mục `python-exam`. Vd `../ten-file-key.json` |
   | `SHEET_ID=` | ID của Sheet (Bước 2) |
   | `CRON_GIO=` | Lịch tự động khi chạy web ở máy: `08:00` = mỗi ngày lúc 08:00. Bỏ trống = tắt. **Không** đặt trên Render |
   | `CRON_PHUT=` | *(Tuỳ chọn)* chạy mỗi N phút thay cho `CRON_GIO`, vd `5` (để thử nhanh) |
   | `LICH_CHAY=` | *(Tuỳ chọn)* chữ mô tả lịch hiện trên web. Mặc định theo lịch ở trên, vd `mỗi ngày lúc 8:00` |

`.env` và file key đã được `.gitignore` chặn, nên **không bị đưa lên GitHub**.

#### 3.5. Chạy web
```powershell
.\scripts\run_web.ps1
```
- Lần đầu mất 1–2 phút: script tự tạo môi trường `.venv` và cài thư viện. Những lần sau chạy ngay.
- Thấy dòng `Mở trình duyệt: http://localhost:8000` thì mở http://localhost:8000.
- Kiểm tra: bấm **🔄 Đồng bộ ngay** rồi mở Sheet. Có dòng mới (hoặc web báo *"Tỷ giá không thay đổi"*) là đúng.
- **Lịch tự động bật luôn cùng web** theo `CRON_GIO` trong `.env`: cửa sổ in *"Đã bật lịch tự động: mỗi ngày lúc 8:00"* và *"lần chạy tới …"*, đến giờ thì tự chạy (đếm vào *Số lần tự động*, tôn trọng công tắc Bật/Tắt). Muốn đổi thì sửa `CRON_GIO` (hoặc `CRON_PHUT`) rồi chạy lại `run_web.ps1`.
- Dừng: quay lại cửa sổ PowerShell, bấm **Ctrl+C** (web và lịch cùng dừng).

#### 3.6. Chạy lịch riêng, không cần web (tuỳ chọn)
Chỉ dùng khi **không** mở web mà vẫn muốn tự ghi Sheet (đang chạy web có `CRON_GIO` / `CRON_PHUT` thì **không** chạy thêm cái này, kẻo đếm trùng). Mở PowerShell và gõ:
```powershell
.\scripts\run_scheduler.ps1            # mỗi ngày lúc 08:00 (giờ VN), giống bản deploy
.\scripts\run_scheduler.ps1 09:30      # mỗi ngày lúc 09:30
.\scripts\run_scheduler.ps1 10         # mỗi 10 phút
.\scripts\run_scheduler.ps1 ngay       # chạy đúng 1 lần ngay bây giờ rồi thoát
```
- Script in ra *"Lần chạy tới: …"* rồi chờ tới giờ đó mới chạy. Chạy xong tự hẹn lần kế tiếp.
- Mỗi lần chạy in ra kết quả: thêm dòng mới, *"không thêm dòng trùng"*, *"bỏ qua"* (khi công tắc đang Tắt), hoặc lỗi.
- Script vẫn tôn trọng công tắc **Bật/Tắt** trên web: đang Tắt thì bỏ qua, không ghi gì.
- Nếu đổi lịch, sửa `LICH_CHAY` trong `.env` cho khớp (vd `LICH_CHAY=mỗi 10 phút`), rồi chạy lại `run_web.ps1` để chữ trên web đổi theo.
- Dừng: bấm **Ctrl+C**. Đóng cửa sổ hoặc tắt máy cũng làm lịch dừng.

#### 3.7. Chạy bộ test
```powershell
.\scripts\run_tests.ps1
```
Thấy `53 passed` là đạt (máy không có Node.js thì 2 test biểu đồ bị bỏ qua — `51 passed, 2 skipped`). Test dùng Sheet giả nên **không cần `.env`** và không ghi gì vào Sheet thật. Chi tiết ở mục [Bộ test tự động](#bộ-test-tự-động).

#### 3.8. Thử gọi API (tuỳ chọn)
```powershell
.\.venv\Scripts\python exchange_rate.py --dry-run
```
Lệnh này chỉ gọi API và in tỷ giá ra màn hình, không cần `.env` và không ghi gì vào Sheet. Dùng để kiểm tra máy có kết nối được nguồn tỷ giá hay không.

#### 3.9. Lỗi thường gặp
| Thông báo | Cách xử lý |
|---|---|
| `running scripts is disabled on this system` | Làm mục 3.3 |
| `python` không chạy được / mở Microsoft Store | Làm lại mục 3.1, nhớ tick *Add python.exe to PATH* và tắt App execution aliases |
| `Đã tạo file .env …` hoặc `File .env chưa có SHEET_ID` | Mở `.env`, điền đủ rồi chạy lại (mục 3.4) |
| `Không tìm thấy file key` | Sửa `GOOGLE_CREDENTIALS_FILE` trong `.env` cho đúng đường dẫn |
| `403` / `The caller does not have permission` | Chưa chia sẻ Sheet cho email trong file key (Bước 2) |
| `404` / `Requested entity was not found` | `SHEET_ID` sai |
| `[Errno 10048]` / port 8000 đang bận | Đang có một web khác chạy. Đóng cửa sổ đó, hoặc đổi `--port 8000` trong `run_web.ps1` |
| Sửa code mà web không đổi | Bấm Ctrl+C rồi chạy lại `run_web.ps1` (chế độ tự nạp lại đôi khi bị treo trên Windows) |

> Máy và web trên Render dùng **chung Sheet** (và chung công tắc Bật/Tắt) nếu cùng `SHEET_ID`. Muốn thử thoải mái thì tạo một Sheet test và trỏ `.env` sang đó.

### Bước 4 – Đưa lên GitHub để tự chạy theo lịch
1. Tạo repo trên GitHub (nên để **Private**) và push toàn bộ thư mục dự án lên. Kiểm tra trên GitHub **không có** file key `.json` và file `.env`.
2. Trong repo vào **Settings → Secrets and variables → Actions → New repository secret** và tạo 2 secret:
   - `GOOGLE_CREDENTIALS`: mở file JSON, copy **toàn bộ** nội dung rồi dán vào.
   - `SHEET_ID`: ID ở Bước 2.
3. Vào tab **Actions** → chọn **Tỷ giá USD-VND hằng ngày** → **Run workflow**. Đợi khoảng 1 phút: thấy dấu ✅ xanh và Sheet có dữ liệu là xong.
4. Lần chạy này ghi **Thủ công** (bấm tay). Lịch tự động cài ở **Bước 4b**. Workflow **Kiểm thử (pytest)** tự chạy mỗi lần push.

### Bước 4b – Cài lịch tự động mỗi ngày (Apps Script gọi GitHub Actions)
1. **Tạo token GitHub**: GitHub → ảnh đại diện → **Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**.
   - *Repository access*: **Only select repositories** → chọn repo này.
   - *Permissions → Repository permissions → Actions*: **Read and write**.
   - Đặt hạn dùng (vd 1 năm) → **Generate token** → copy token (chỉ hiện 1 lần).
2. Mở Google Sheet → **Tiện ích mở rộng → Apps Script**. Tạo file `Cron.gs`, dán nội dung file `google-sheet/Cron.gs`. Sửa `GH_REPO` nếu repo khác tên.
3. **Cài đặt dự án** (biểu tượng ⚙️) → **Thuộc tính tập lệnh → Thêm thuộc tính**: `GITHUB_TOKEN` = token vừa copy → **Lưu**.
4. Quay lại trình soạn thảo → chọn hàm **`caiDatLich`** → **Chạy** → cấp quyền. Nhật ký báo *"Đã cài lịch: mỗi ngày khoảng 8:00…"* là xong. Mục ⏰ **Trình kích hoạt** có dòng `goiGithub` – *Bộ hẹn giờ theo ngày, 8h–9h*.
5. Thử ngay (tuỳ chọn): chọn hàm **`goiGithub`** → **Chạy**. Tab **Actions** trên GitHub có lần chạy **⏰ Tự động (Apps Script)**; trong Sheet cột **Số lần tự động** tăng 1.

- Gỡ lịch: chạy hàm `goLich`. Xem có lịch chưa: chạy `xemLich`.
- Token hết hạn → lịch báo lỗi (Google gửi email). Tạo token mới và sửa `GITHUB_TOKEN`.
- Chỉ cài lịch **một nơi** (đừng vừa Apps Script vừa bật `CRON_GIO` / `CRON_PHUT` ở máy cho cùng Sheet), kẻo *Số lần tự động* bị đếm đôi.
- Đổi giờ: sửa `GIO_CHAY` trong `Cron.gs` → chạy lại `caiDatLich`. Google chạy trong khoảng ±15 phút quanh giờ đặt.

### Bước 5 – Đưa web lên Render
1. Vào https://render.com và đăng nhập bằng GitHub.
2. Bấm **New → Blueprint** → chọn repo ở Bước 4. Render tự đọc file `render.yaml`.
3. Điền 2 biến:
   - `GOOGLE_CREDENTIALS`: toàn bộ nội dung file JSON.
   - `SHEET_ID`
4. Bấm **Apply** và đợi 3–5 phút. Render trả về link dạng `https://ty-gia-usd-vnd.onrender.com`.
5. Mở link, bấm **Đồng bộ ngay** để kiểm tra.
6. Gửi cho nhân viên: link và file `docs/USER_GUIDE.pdf`.

Về sau, mỗi lần push code lên GitHub thì Render tự cập nhật.

### Bước 6 – Đổi lịch chạy (chỉ khi cần)
Mặc định hệ thống chạy **mỗi ngày 1 lần, khoảng 08:00 giờ VN**. Nguồn có số mới khoảng 07:00 VN (theo [tài liệu nhà cung cấp](https://www.exchangerate-api.com/docs/free), mỗi ngày 1 lần), nên 08:00 lấy được tỷ giá của ngày.

Muốn đổi, ví dụ sang 09:00:
1. Bản deploy: trong Apps Script sửa `GIO_CHAY = 9` → chạy lại hàm `caiDatLich`.
2. Chữ hiện trên web: đặt biến `LICH_CHAY=mỗi ngày lúc 9:00` trên Render (hoặc sửa mặc định trong `exchange_rate.py`).
3. Chạy ở máy: sửa `CRON_GIO=09:00` trong `.env` rồi chạy lại `run_web.ps1`.

## Bộ test tự động
Test dùng **Google Sheet giả và API giả** trong bộ nhớ: không cần key, không cần mạng, không ghi gì vào Sheet thật.
```powershell
cd python-exam
.\scripts\run_tests.ps1           # lần đầu tự tạo .venv, cài requirements-dev.txt rồi chạy pytest
.\scripts\run_tests.ps1 -v        # xem tên từng test
.\scripts\run_tests.ps1 -k web    # chỉ chạy test có chữ "web"
```

| File | Kiểm tra gì |
|---|---|
| `tests/test_exchange_rate.py` | <ul><li>Ghi dòng mới; chạy 2 lần không trùng</li><li>9 case quy tắc trong ngày (`test_case1…9`): chạy nhiều lần cùng giá trị chỉ 1 dòng và "Số lần tự động" / "Số lần thủ công" tăng đúng cột; giá trị đổi thì thêm dòng, không đè; cron và thủ công xen kẽ; sang ngày mới; ô đếm bị xoá trắng; Sheet bản cũ (5/6/7 cột, còn "Kiểu chạy") tự chuyển sang 2 cột đếm</li><li>Số trong Sheet bị sửa tay → thêm dòng riêng; sang ngày mới → thêm dòng</li><li>Mọi kiểu lỗi API (HTTP 500, JSON hỏng, `result=error`, thiếu VND, mất mạng) đều được ghi vào tab Lỗi; thử lại 3 lần</li><li>Công tắc: Tắt, Tạm dừng, Tạm dừng hết hạn, chạy thủ công (FORCE)</li><li>Chữ lịch chạy hiện trên web</li></ul> |
| `tests/test_web.py` | <ul><li>`/healthz`, `/api/huong-dan` (trả đúng USER_GUIDE.md), `/api/data` (ngày gõ tay kiểu `dd/mm/yyyy` hay số serial vẫn đọc đúng; dòng rác bị bỏ; sắp theo thời gian)</li><li>`/api/sync`: thành công, không đổi, lỗi, bấm chồng → 409</li><li>`/api/trang-thai`: hợp lệ; dữ liệu sai → 400, 422</li></ul> |
| `tests/test_chart_filter.py` + `tests/chart_filter.test.js` | <ul><li>Lọc ngày của biểu đồ (chạy bằng Node, lấy hàm thật trong `index.html`): 7/30/90 ngày đúng mốc đầu–cuối; mỗi ngày lấy dòng ghi muộn nhất; khoảng tuỳ chọn tính cả 2 đầu, đảo ngược vẫn đúng, bỏ trống 1 đầu; "Trong ngày" chỉ lấy hôm nay, sắp theo giờ, bỏ giờ hỏng; không lệch theo múi giờ máy</li></ul> |

## Bật / Tắt / Tạm dừng hoạt động thế nào
*Phần giải thích này cố ý không đặt trên web, để giao diện gọn cho nhân viên.*

Lịch chạy do **Apps Script** giữ (gọi GitHub Actions), web **không điều khiển được lịch**. Công tắc trên web (và `google-sheet/Menu.gs`) chỉ ghi một **công tắc ẩn** vào Google Sheet (*developer metadata*, không tạo thêm tab). Mỗi lần chạy theo lịch, `exchange_rate.py` đọc công tắc này **trước tiên**:
- **BẬT** → chạy bình thường.
- **TẮT**, hoặc **TẠM DỪNG** chưa hết hạn → thoát ngay, không ghi gì. Lịch sử GitHub Actions vẫn có lần chạy này (khoảng 20 giây, báo ✅).
- **TẠM DỪNG** đã hết hạn → tự chạy lại, không cần bấm Bật.
- Nút **Đồng bộ ngay** trên web và **Run workflow** trên GitHub **luôn chạy**, bỏ qua công tắc.

Trên web chỉ có **một công tắc Bật / Tắt** cho đơn giản. Menu trong Sheet (`Menu.gs`) cũng chỉ có Bật / Tắt. Chức năng **Tạm dừng** (tự bật lại sau một thời gian) chỉ còn ở phía máy chủ cho IT dùng khi cần, bằng cách gọi `POST /api/trang-thai` với `{"trang_thai":"TAM_DUNG","phut":1440}` hoặc `{"trang_thai":"TAM_DUNG","den":"<ISO có múi giờ>"}`. Khi đang tạm dừng, công tắc trên web hiển thị ở vị trí tắt kèm dòng "Đang TẠM DỪNG đến …"; gạt công tắc sang bật là chạy lại ngay.

**Trạng thái lưu ở đâu?** Không lưu trên server hay máy local, mà lưu **trong chính file Google Sheet** (developer metadata, key `tygia_trang_thai`, giá trị JSON `{"trang_thai": "BAT|TAT|TAM_DUNG", "tam_dung_den": ..., "cap_nhat_luc": ...}`). Vì vậy:
- Web local, web Render, GitHub Actions và `Menu.gs` cùng `SHEET_ID` thì dùng **chung một trạng thái**.
- Khởi động lại, deploy lại hay khi Render "ngủ" đều **không mất cấu hình**.
- Sheet chưa từng có trạng thái thì mặc định là **BẬT**.

Web **không làm được** hai việc:
- Đổi giờ chạy: xem Bước 6.
- Tắt hẳn lịch: chạy hàm `goLich` trong Apps Script (hoặc **Actions → Tỷ giá USD-VND hằng ngày → ⋯ → Disable workflow**).

Khi chạy trên máy: công tắc nằm trong **cùng Sheet**, nên bấm nút ở web trên máy cũng ảnh hưởng tới lịch chạy trên GitHub.

## Luồng chạy của `exchange_rate.py`
1. **Mở Sheet** bằng Service Account. Lỗi → in lỗi, thoát mã 1 (GitHub báo đỏ, gửi email).
2. **Kiểm tra trạng thái** (lưu ẩn bằng *developer metadata*):
   - TẮT, hoặc đang TẠM DỪNG chưa hết hạn → bỏ qua.
   - Chạy thủ công (`FORCE` / nút web) → luôn chạy.
3. **Gọi API**, kiểm tra: HTTP 200, đúng JSON, `result = success`, `rates.VND > 0`. Lỗi thì thử lại 3 lần.
4. **Ghi Sheet**: giá trị giống dòng gần nhất trong ngày → không thêm dòng, "Số lần tự động" hoặc "Số lần thủ công" +1; giá trị khác (hoặc dòng đầu ngày) → thêm dòng mới, đếm 1 vào cột tương ứng. Không bao giờ sửa tỷ giá, giờ ghi của dòng cũ. Sheet tạo từ bản cũ (còn cột "Kiểu chạy" / "Số lần chạy") được `lay_tab()` tự chuyển sang 2 cột đếm.
5. **Lỗi ở bước 3–4** → ghi tab **Lỗi**, trả `LOI`.

## Khó khăn khi dùng GitHub Actions + Render (và cách xử lý)
| Khó khăn | Cách xử lý |
|---|---|
| GitHub Actions **không chạy được web**: máy chỉ sống vài phút rồi tắt, và không có địa chỉ để truy cập từ ngoài. | Tách vai: Actions chỉ chạy cron, web chạy trên Render. |
| Cấp quyền Google phức tạp hơn Apps Script (Service Account, key, chia sẻ Sheet). | Có hướng dẫn từng bước (Bước 1–2). Key chỉ nằm trong Secrets / biến môi trường. |
| Rủi ro lộ key. | `.gitignore` chặn `*.json` và `.env`. Nếu lộ: xoá key trong Google Cloud, tạo key mới. |
| Web **không có đăng nhập**: ai có link cũng xem và bấm được nút (kể cả Tắt). | Chỉ gửi link cho nhân viên nội bộ. Mọi lần chạy đều ghi vào Sheet nên dễ kiểm tra lại; không có thao tác nào xoá dữ liệu. |
| Render free **ngủ** sau 15 phút, lần mở đầu chờ 30–50 giây. | Chỉ ảnh hưởng tốc độ mở trang. Lịch vẫn chạy bên Apps Script + GitHub. |
| Cron của GitHub (`schedule`) **trễ rất lâu / bỏ lượt**, nhất là repo mới (thực tế: cả buổi sáng không chạy lần nào). | Bỏ `schedule`. Trigger **Apps Script** mỗi ngày ~08:00 gọi `workflow_dispatch` kèm `kieu=tu_dong` → đúng giờ, vẫn ghi *Tự động*. |
| Apps Script cần **token GitHub**, token có hạn dùng. | Fine-grained token chỉ 1 repo, chỉ quyền Actions; lưu trong Thuộc tính tập lệnh, không nằm trong code. Hết hạn thì Google gửi email lỗi → tạo token mới. |
| Không mở được Sheet thì không ghi được tab Lỗi. | Workflow báo đỏ + GitHub gửi email. Web hiện banner đỏ. |
