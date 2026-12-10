"""
Ghi tỷ giá USD → VND mỗi ngày vào Google Sheet. Chạy tự động bằng GitHub Actions.
Nguồn: https://open.er-api.com/v6/latest/USD

Biến môi trường:
  GOOGLE_CREDENTIALS  nội dung file JSON của Service Account (lưu trong GitHub Secrets)
  SHEET_ID            ID của Google Sheet (đoạn giữa /d/ và /edit trong link)
  FORCE               "true" = bỏ qua trạng thái TẮT/TẠM DỪNG (khi bấm chạy tay)

  GOOGLE_CREDENTIALS_FILE  (chạy local) đường dẫn tới file key JSON, dùng thay cho GOOGLE_CREDENTIALS

Chỉ gọi API, không ghi Sheet:         python exchange_rate.py --dry-run
Chạy ở máy, mỗi ngày lúc 08:00 (VN):  python exchange_rate.py --daily
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests

API_URL = "https://open.er-api.com/v6/latest/USD"
TEN_NGUON = "open.er-api.com"   # tên nguồn hiển thị cho người dùng
TZ = ZoneInfo("Asia/Ho_Chi_Minh")
MAX_RETRIES = 3

SHEET_DATA = "TyGiaQuyDoi"
SHEET_ERROR = "Lỗi"
HEADERS_DATA = ["Ngày", "USD → VND", "Nguồn cập nhật (giờ VN)", "Ghi lúc", "Số lần tự động", "Số lần thủ công"]
COT_KIEU_CU, COT_DEM_CU = "Kiểu chạy", "Số lần chạy"   # cột của bản cũ → tự chuyển khi gặp
HEADERS_ERROR = ["Thời gian", "Nội dung lỗi"]
# Trạng thái BẬT/TẮT/TẠM DỪNG do menu (Menu.gs) lưu trong developer metadata của Sheet
META_KEY = "tygia_trang_thai"

# Lịch chạy bản deploy: Apps Script (google-sheet/Cron.gs, GIO_CHAY = 8) gọi GitHub Actions mỗi ngày ~08:00 VN.
# Cùng giá trị trong ngày thì không thêm dòng, chỉ tăng "Số lần tự động"/"Số lần thủ công" (yêu cầu 2).
PHUT_CHAY = 5          # --every mặc định (chạy ở máy)
GIO_CHAY = "08:00"     # --daily mặc định (chạy ở máy, nếu muốn 1 lần/ngày)

def _so_phut(ten: str) -> int:
    try:
        return max(0, int(os.getenv(ten, "0").strip() or 0))
    except ValueError:
        return 0


def _gio(ten: str) -> str | None:
    """Biến môi trường dạng HH:MM (vd "08:00") → "08:00"; sai / trống → None."""
    try:
        return datetime.strptime(os.getenv(ten, "").strip(), "%H:%M").strftime("%H:%M")
    except ValueError:
        return None


# Chạy local: web (run_web.ps1) tự chạy lịch. Không đặt = tắt (Render, GitHub).
#   CRON_GIO=08:00 → mỗi ngày lúc 08:00 (giờ VN)      CRON_PHUT=5 → mỗi 5 phút (ưu tiên nếu đặt cả 2)
CRON_PHUT = _so_phut("CRON_PHUT")
CRON_GIO = None if CRON_PHUT else _gio("CRON_GIO")
LICH_CHAY = os.getenv("LICH_CHAY") or (
    f"mỗi {CRON_PHUT} phút" if CRON_PHUT
    else f"mỗi ngày lúc {int(CRON_GIO[:2])}:{CRON_GIO[3:]}" if CRON_GIO
    else "mỗi ngày lúc 8:00")   # chữ hiện trên web, cạnh công tắc


def now_vn() -> datetime:
    return datetime.now(TZ)


def so_vn(x: float) -> str:
    """26005.753 → '26.005,75' (kiểu số Việt Nam)."""
    return f"{x:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


def cung_so(gia_tri_sheet, ty_gia: float) -> bool:
    """So tỷ giá trong Sheet với tỷ giá API, làm tròn 2 chữ số thập phân."""
    try:
        return round(float(gia_tri_sheet), 2) == round(float(ty_gia), 2)
    except (TypeError, ValueError):
        return False


def gio_nguon_vn(utc_text: str) -> str:
    """'Wed, 09 Dec 2026 00:02:32 +0000' → '09/12/2026 07:02' (giờ VN)."""
    from email.utils import parsedate_to_datetime
    try:
        return parsedate_to_datetime(utc_text).astimezone(TZ).strftime("%d/%m/%Y %H:%M")
    except (TypeError, ValueError):
        return utc_text


# ============================ API ============================

def goi_api() -> dict:
    """Gọi API, thử lại tối đa MAX_RETRIES lần. Lỗi thì raise RuntimeError."""
    last_err = None
    for i in range(1, MAX_RETRIES + 1):
        try:
            r = requests.get(API_URL, timeout=20)
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code} {r.reason}: {' '.join(r.text.split())[:200]}")
            try:
                data = r.json()
            except ValueError:
                raise RuntimeError("API trả về dữ liệu không phải JSON: " + r.text[:300])
            if data.get("result") != "success":
                raise RuntimeError("API báo lỗi: " + str(data.get("error-type", data))[:300])
            vnd = (data.get("rates") or {}).get("VND")
            if isinstance(vnd, bool) or not isinstance(vnd, (int, float)) or vnd <= 0:
                raise RuntimeError("Không tìm thấy tỷ giá VND hợp lệ trong dữ liệu API.")
            return data
        except Exception as e:  # lỗi mạng, timeout, HTTP, dữ liệu sai...
            last_err = e
            if i < MAX_RETRIES:
                time.sleep(2 * i)  # chờ 2s, 4s rồi thử lại
    raise RuntimeError(f"Thử {MAX_RETRIES} lần vẫn lỗi. Lỗi cuối: {last_err}")


# ========================= GOOGLE SHEET =========================

def mo_sheet():
    import gspread
    if os.environ.get("GOOGLE_CREDENTIALS_FILE"):  # chạy local: trỏ tới file key
        gc = gspread.service_account(filename=os.environ["GOOGLE_CREDENTIALS_FILE"])
    else:                                           # GitHub Actions: nội dung key trong Secret
        gc = gspread.service_account_from_dict(json.loads(os.environ["GOOGLE_CREDENTIALS"]))
    return gc.open_by_key(os.environ["SHEET_ID"])


def lay_tab(ss, ten: str, headers: list):
    """Lấy tab theo tên; chưa có thì tạo, ghi tiêu đề và định dạng.
    Tab cũ thiếu cột / tiêu đề cũ (vd còn cột "Kiểu chạy", "Số lần chạy") thì tự nâng cấp."""
    import gspread
    try:
        ws = ss.worksheet(ten)
    except gspread.WorksheetNotFound:
        ws = ss.add_worksheet(title=ten, rows=1000, cols=len(headers))
    if ws.col_count < len(headers):
        ws.add_cols(len(headers) - ws.col_count)
    tieu_de = ws.row_values(1)
    if tieu_de != headers:
        if ten == SHEET_DATA and len(tieu_de) > 4 and tieu_de[4] == COT_KIEU_CU:
            _bo_cot_kieu_chay(ws, tieu_de)
        ws.update(values=[headers], range_name="A1", value_input_option="RAW")
        dinh_dang_tab(ss, ws)
    return ws


def _bo_cot_kieu_chay(ws, tieu_de: list) -> None:
    """Sheet bản cũ có cột E "Kiểu chạy" → bỏ cột này, chỉ giữ E = Số lần tự động, F = Số lần thủ công.
      - Bản có F/G "Số lần tự động"/"Số lần thủ công": chuyển nguyên số sang E/F.
      - Bản có F "Số lần chạy" (đếm chung) hoặc chưa có cột đếm: không biết lần nào tự động / thủ công
        → dồn cả số đếm (thiếu thì 1) vào cột theo "Kiểu chạy" của dòng.
    Cột G thừa được xoá khi định dạng lại tab (dinh_dang_tab)."""
    from gspread.utils import ValueRenderOption
    rows = ws.get_values("A2:G", value_render_option=ValueRenderOption.unformatted)

    def so(r, i):
        try:
            return int(float(r[i])) if str(r[i]).strip() else None
        except ValueError:
            return None

    moi = []
    for r in rows:
        r = list(r) + [""] * (7 - len(r))
        if not any(str(c).strip() for c in r):
            moi.append(["", "", ""])
        elif len(tieu_de) > 6 and tieu_de[5] != COT_DEM_CU:          # đã tách 2 cột đếm
            moi.append([so(r, 5) or 0, so(r, 6) or 0, ""])
        else:                                                        # đếm chung / chưa đếm
            tong = so(r, 5) or 1
            moi.append([0, tong, ""] if r[4] == KIEU_THU_CONG else [tong, 0, ""])
    if moi:
        ws.update(values=moi, range_name=f"E2:G{len(moi) + 1}", value_input_option="RAW")


# Định dạng 2 tab: (độ rộng cột px, căn lề, định dạng số)
_COT = {
    SHEET_DATA: [(110, "CENTER", None), (130, "RIGHT", "#,##0.00"), (230, "LEFT", None),
                 (160, "CENTER", None), (120, "CENTER", None), (120, "CENTER", None)],
    SHEET_ERROR: [(160, "CENTER", None), (640, "LEFT", None)],
}
_MAU_TIEU_DE = {SHEET_DATA: (0.11, 0.37, 0.65), SHEET_ERROR: (0.75, 0.22, 0.17)}  # xanh dương / đỏ


def dinh_dang_tab(ss, ws) -> None:
    """Tiêu đề đậm nền màu + cố định, độ rộng cột, định dạng số, dòng kẻ xen kẽ, ẩn cột thừa."""
    cot = _COT.get(ws.title)
    if not cot:
        return
    sid, n = ws.id, len(cot)
    r, g, b = _MAU_TIEU_DE[ws.title]
    reqs = [
        {"updateSheetProperties": {"properties": {"sheetId": sid, "gridProperties": {"frozenRowCount": 1}},
                                   "fields": "gridProperties.frozenRowCount"}},
        {"repeatCell": {"range": {"sheetId": sid, "startRowIndex": 0, "endRowIndex": 1, "startColumnIndex": 0, "endColumnIndex": n},
                        "cell": {"userEnteredFormat": {
                            "backgroundColor": {"red": r, "green": g, "blue": b},
                            "textFormat": {"bold": True, "foregroundColor": {"red": 1, "green": 1, "blue": 1}},
                            "horizontalAlignment": "CENTER", "verticalAlignment": "MIDDLE", "wrapStrategy": "WRAP"}},
                        "fields": "userEnteredFormat"}},
        {"updateDimensionProperties": {"range": {"sheetId": sid, "dimension": "ROWS", "startIndex": 0, "endIndex": 1},
                                       "properties": {"pixelSize": 36}, "fields": "pixelSize"}},
    ]
    for i, (rong, can, so) in enumerate(cot):
        reqs.append({"updateDimensionProperties": {
            "range": {"sheetId": sid, "dimension": "COLUMNS", "startIndex": i, "endIndex": i + 1},
            "properties": {"pixelSize": rong}, "fields": "pixelSize"}})
        fmt = {"horizontalAlignment": can, "verticalAlignment": "MIDDLE"}
        if so:
            fmt["numberFormat"] = {"type": "NUMBER", "pattern": so}
        if ws.title == SHEET_ERROR and i == 1:
            fmt["wrapStrategy"] = "WRAP"
        reqs.append({"repeatCell": {
            "range": {"sheetId": sid, "startRowIndex": 1, "startColumnIndex": i, "endColumnIndex": i + 1},
            "cell": {"userEnteredFormat": fmt},
            "fields": "userEnteredFormat(horizontalAlignment,verticalAlignment,numberFormat,wrapStrategy)"}})
    # Dòng kẻ xen kẽ (xoá banding cũ nếu có để không lỗi khi chạy lại)
    info = ss.fetch_sheet_metadata({"fields": "sheets(properties.sheetId,bandedRanges.bandedRangeId)"})
    for sh in info.get("sheets", []):
        if sh["properties"]["sheetId"] == sid:
            reqs += [{"deleteBanding": {"bandedRangeId": br["bandedRangeId"]}} for br in sh.get("bandedRanges", [])]
    reqs.append({"addBanding": {"bandedRange": {
        "range": {"sheetId": sid, "startRowIndex": 1, "startColumnIndex": 0, "endColumnIndex": n},
        "rowProperties": {"firstBandColor": {"red": 1, "green": 1, "blue": 1},
                          "secondBandColor": {"red": 0.95, "green": 0.96, "blue": 0.98}}}}})
    # Ẩn các cột thừa phía sau cho gọn
    if ws.col_count > n:
        reqs.append({"deleteDimension": {"range": {"sheetId": sid, "dimension": "COLUMNS",
                                                   "startIndex": n, "endIndex": ws.col_count}}})
    ss.batch_update({"requests": reqs})


def doc_trang_thai(ss) -> dict:
    """Đọc trạng thái mà menu 💱 Tỷ giá (Menu.gs) đã lưu. Chưa có thì coi như BẬT."""
    meta = ss.fetch_sheet_metadata({"fields": "developerMetadata"})
    for m in meta.get("developerMetadata", []):
        if m.get("metadataKey") == META_KEY:
            try:
                return json.loads(m.get("metadataValue") or "{}")
            except ValueError:
                return {}
    return {}


def ly_do_bo_qua(ss, tt: dict | None = None) -> str | None:
    """None = được chạy. Trả về chuỗi = lý do không chạy (TẮT hoặc đang tạm dừng)."""
    tt = doc_trang_thai(ss) if tt is None else tt
    if tt.get("trang_thai") == "TAT":
        return "Đang TẮT (menu 💱 Tỷ giá)"
    if tt.get("trang_thai") == "TAM_DUNG" and tt.get("tam_dung_den"):
        den = datetime.fromisoformat(tt["tam_dung_den"].replace("Z", "+00:00")).astimezone(TZ)
        if now_vn() < den:
            return f"Đang TẠM DỪNG đến {den:%H:%M %d/%m/%Y}"
    return None  # BẬT, hoặc đợt tạm dừng đã hết → tự chạy lại


KIEU_TU_DONG, KIEU_THU_CONG = "Tự động", "Thủ công"


def dem_lan(r: list) -> tuple[int, int]:
    """(số lần tự động, số lần thủ công) của 1 dòng (cột E, F). Ô trống / không phải số → 0."""
    def so(i):
        try:
            return int(float(r[i])) if len(r) > i and str(r[i]).strip() else None
        except ValueError:
            return None
    return so(4) or 0, so(5) or 0


def ghi_ty_gia(ss, ngay: str, ty_gia: float, nguon: str, kieu: str) -> tuple[bool, int, int]:
    """Quy tắc ghi trong MỘT ngày (như nhau cho Tự động và Thủ công), so theo giá trị tỷ giá:
    - Giá trị KHÁC dòng gần nhất của ngày (hoặc chưa có dòng nào) → THÊM dòng mới, đếm 1 lần theo kiểu chạy.
    - Giá trị GIỐNG → KHÔNG thêm dòng (không trùng dòng), chỉ tăng "Số lần tự động" hoặc "Số lần thủ công"
      của dòng đó thêm 1 (tuỳ lần này chạy kiểu gì).
    Không bao giờ sửa tỷ giá / giờ ghi của dòng cũ.
    Trả về (có thêm dòng mới không, số lần tự động, số lần thủ công) của dòng."""
    from gspread.utils import ValueRenderOption
    ws = lay_tab(ss, SHEET_DATA, HEADERS_DATA)
    rows = ws.get_values("A2:F", value_render_option=ValueRenderOption.unformatted)
    trong_ngay = [(i + 2, r) for i, r in enumerate(rows) if r and str(r[0]).strip() == ngay]
    if trong_ngay:
        so_dong, r = trong_ngay[-1]
        if len(r) > 1 and cung_so(r[1], ty_gia):
            td, tc = dem_lan(r)
            if kieu == KIEU_THU_CONG:
                tc += 1
            else:
                td += 1
            ws.update(values=[[td, tc]], range_name=f"E{so_dong}:F{so_dong}", value_input_option="RAW")
            return False, td, tc
    ghi_luc = now_vn().strftime("%Y-%m-%d %H:%M:%S")
    td, tc = (0, 1) if kieu == KIEU_THU_CONG else (1, 0)
    # RAW: giữ "2026-12-09" ở dạng chữ để lần sau so sánh chính xác
    ws.append_row([ngay, ty_gia, nguon, ghi_luc, td, tc], value_input_option="RAW", table_range="A1")
    return True, td, tc


def ghi_loi(ss, noi_dung: str) -> None:
    try:
        ws = lay_tab(ss, SHEET_ERROR, HEADERS_ERROR)
        ws.append_row([now_vn().strftime("%Y-%m-%d %H:%M:%S"), noi_dung],
                      value_input_option="RAW", table_range="A1")
    except Exception as e:
        print(f"::warning::Không ghi được tab Lỗi: {e}", file=sys.stderr)


# ============================ MAIN ============================

def lan_chay_toi(bay_gio: datetime, gio: str) -> datetime:
    """Mốc HH:MM gần nhất SAU thời điểm bay_gio (hôm nay nếu chưa tới giờ, không thì ngày mai)."""
    h, m = (int(x) for x in gio.split(":"))
    moc = bay_gio.replace(hour=h, minute=m, second=0, microsecond=0)
    return moc if moc > bay_gio else moc + timedelta(days=1)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="Chỉ gọi API và in ra, không ghi Sheet")
    parser.add_argument("--format", action="store_true", help="Định dạng lại 2 tab TyGiaQuyDoi và Lỗi trên Sheet")
    parser.add_argument("--daily", nargs="?", const=GIO_CHAY, metavar="HH:MM",
                        help=f"Chạy ở máy: tự chạy mỗi ngày lúc HH:MM giờ VN (mặc định {GIO_CHAY}). Ctrl+C để dừng")
    parser.add_argument("--every", nargs="?", const=PHUT_CHAY, type=int, metavar="PHUT",
                        help=f"Chạy ở máy: tự chạy mỗi PHUT phút (mặc định {PHUT_CHAY}). Ctrl+C để dừng")
    args = parser.parse_args()

    if args.format:
        ss = mo_sheet()
        for ten, hd in ((SHEET_DATA, HEADERS_DATA), (SHEET_ERROR, HEADERS_ERROR)):
            ws = lay_tab(ss, ten, hd)
            ws.update(values=[hd], range_name="A1", value_input_option="RAW")
            dinh_dang_tab(ss, ws)
        print("Đã định dạng lại tab TyGiaQuyDoi và Lỗi.")
        return 0

    if args.every or args.daily:
        try:
            while True:
                toi = (now_vn() + timedelta(minutes=max(1, args.every)) if args.every
                       else lan_chay_toi(now_vn(), args.daily))
                print(f"Lần chạy tới: {toi:%d/%m/%Y %H:%M} (giờ VN). Ctrl+C để dừng.", flush=True)
                while (con := (toi - now_vn()).total_seconds()) > 0:
                    time.sleep(min(con, 60))          # ngủ từng phút để Ctrl+C phản hồi nhanh
                print(f"\n[{now_vn():%d/%m/%Y %H:%M:%S}] Bắt đầu chạy", flush=True)
                chay_mot_lan(args.dry_run)
        except KeyboardInterrupt:
            print("Đã dừng.")
            return 0
    return chay_mot_lan(args.dry_run)


def dong_bo(ss, force: bool = False) -> dict:
    """MỘT lần đồng bộ: kiểm tra trạng thái → gọi API → ghi TyGiaQuyDoi (hoặc Lỗi).
    Dùng chung cho cron (GitHub Actions) và nút "Đồng bộ ngay" trên web.
    Google Sheet chỉ có 2 tab: TyGiaQuyDoi và Lỗi.
    force=True nghĩa là chạy thủ công (bỏ qua TẮT/TẠM DỪNG).
    Trả về dict: ket_qua = THANH_CONG | KHONG_DOI | BO_QUA | LOI, kèm chi tiết."""
    ly_do = None if force else ly_do_bo_qua(ss)
    if ly_do:
        return {"ket_qua": "BO_QUA", "thong_bao": ly_do}
    try:
        data = goi_api()
        ngay = now_vn().strftime("%Y-%m-%d")
        ty_gia = data["rates"]["VND"]
        nguon = gio_nguon_vn(data.get("time_last_update_utc", ""))
        lan_toi = gio_nguon_vn(data.get("time_next_update_utc", ""))   # lần nguồn dự kiến có số mới
        them, td, tc = ghi_ty_gia(ss, ngay, ty_gia, nguon, KIEU_THU_CONG if force else KIEU_TU_DONG)
        dem = {"so_lan": td + tc, "so_lan_tu_dong": td, "so_lan_thu_cong": tc}
    except Exception as e:
        ghi_loi(ss, str(e))
        return {"ket_qua": "LOI", "thong_bao": str(e)}
    if not them:
        return {"ket_qua": "KHONG_DOI", "ngay": ngay, "ty_gia": ty_gia, "nguon": nguon, "lan_toi": lan_toi,
                "ten_nguon": TEN_NGUON, **dem,
                "thong_bao": f"Tỷ giá không thay đổi so với lần đồng bộ gần nhất vào Google Sheet trong ngày "
                             f"(1 USD = {so_vn(ty_gia)} VND) → không thêm dòng, "
                             f"số lần chạy: tự động {td}, thủ công {tc}. "
                             f"Nguồn có số mới khoảng {lan_toi}."}
    return {"ket_qua": "THANH_CONG", "ngay": ngay, "ty_gia": ty_gia, "nguon": nguon, "lan_toi": lan_toi,
            "ten_nguon": TEN_NGUON, **dem,
            "thong_bao": f"Ngày {ngay}: 1 USD = {so_vn(ty_gia)} VND → đã thêm dòng mới."}


def ghi_trang_thai(ss, trang_thai: str, phut_tam_dung: int = 0, den: datetime | None = None) -> dict:
    """Lưu BAT / TAT / TAM_DUNG vào developer metadata (cùng định dạng với Menu.gs).
    Tạm dừng: truyền số phút (phut_tam_dung) HOẶC thời điểm cụ thể (den, có múi giờ)."""
    from datetime import timedelta, timezone
    tt = {"trang_thai": trang_thai,
          "cap_nhat_luc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")}
    if trang_thai == "TAM_DUNG":
        den = den.astimezone(timezone.utc) if den else datetime.now(timezone.utc) + timedelta(minutes=phut_tam_dung)
        tt["tam_dung_den"] = den.isoformat(timespec="seconds").replace("+00:00", "Z")
    meta = ss.fetch_sheet_metadata({"fields": "developerMetadata"}).get("developerMetadata", [])
    reqs = [{"deleteDeveloperMetadata": {"dataFilter": {"developerMetadataLookup": {"metadataId": m["metadataId"]}}}}
            for m in meta if m.get("metadataKey") == META_KEY]
    reqs.append({"createDeveloperMetadata": {"developerMetadata": {
        "metadataKey": META_KEY, "metadataValue": json.dumps(tt),
        "location": {"spreadsheet": True}, "visibility": "DOCUMENT"}}})
    ss.batch_update({"requests": reqs})
    return tt


def mo_ta_trang_thai(ss) -> dict:
    """Trạng thái hiệu lực hiện tại, cho web hiển thị."""
    tt = doc_trang_thai(ss)
    ly_do = ly_do_bo_qua(ss, tt)
    if tt.get("trang_thai") == "TAT":
        return {"trang_thai": "TAT", "mo_ta": "Đang TẮT", "lich": LICH_CHAY}
    if ly_do:
        return {"trang_thai": "TAM_DUNG", "mo_ta": ly_do, "tam_dung_den": tt.get("tam_dung_den"), "lich": LICH_CHAY}
    return {"trang_thai": "BAT", "mo_ta": f"Đang BẬT – tự chạy {LICH_CHAY}", "lich": LICH_CHAY}


def chay_mot_lan(dry_run: bool) -> int:
    if dry_run:
        data = goi_api()
        print(f"1 USD = {so_vn(data['rates']['VND'])} VND (nguồn cập nhật: {data.get('time_last_update_utc')})")
        return 0
    try:
        ss = mo_sheet()
    except Exception as e:
        # Không mở được Sheet thì không ghi được tab Lỗi → báo đỏ trên GitHub (GitHub sẽ gửi email).
        print(f"::error::Không mở được Google Sheet (kiểm tra Secrets / quyền chia sẻ): {e}", file=sys.stderr)
        return 1
    try:
        kq = dong_bo(ss, force=os.environ.get("FORCE", "").lower() == "true")
    except Exception as e:  # vd. lỗi đọc trạng thái
        print(f"::error::{e}", file=sys.stderr)
        return 1
    if kq["ket_qua"] == "LOI":
        print(f"::error::{kq['thong_bao']}", file=sys.stderr)
        return 1
    print(kq["thong_bao"] + (" → bỏ qua lần chạy này." if kq["ket_qua"] == "BO_QUA" else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
