"""
Web UI cho công cụ tỷ giá – Google Sheet làm database.

  GET  /                 trang giao diện (static/index.html)
  GET  /api/data         lịch sử TyGiaQuyDoi, Lỗi, trạng thái  (đọc từ Sheet)
  POST /api/sync         đồng bộ ngay (gọi đúng hàm exchange_rate.dong_bo mà cron dùng)
  POST /api/trang-thai   BẬT / TẮT / TẠM DỪNG
  GET  /healthz          kiểm tra sống (Render dùng)

Biến môi trường: GOOGLE_CREDENTIALS hoặc GOOGLE_CREDENTIALS_FILE, SHEET_ID
                 CRON_GIO=08:00 / CRON_PHUT=5 (chạy local): web tự chạy lịch "Tự động" mỗi ngày / mỗi N phút

Chạy local:  cd python-exam && uvicorn web.app:app --reload --port 8000
"""
import os
import sys
import threading
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import exchange_rate  # noqa: E402

STATIC = Path(__file__).resolve().parent / "static"
HUONG_DAN = Path(__file__).resolve().parent.parent / "docs" / "USER_GUIDE.md"   # nút "Hướng dẫn" hiển thị đúng file này

_ss = None
_ss_lock = threading.Lock()
_sync_lock = threading.Lock()  # không cho 2 lần đồng bộ (bấm tay / lịch) chạy chồng nhau
_dung_lich = threading.Event()


def chay_lich_1_lan() -> dict:
    """1 lần chạy theo lịch local: giống cron GitHub (Tự động, tôn trọng công tắc Bật/Tắt)."""
    with _sync_lock:
        return exchange_rate.dong_bo(sheet(), force=False)


def _vong_lap_lich(phut: int, gio: str | None) -> None:
    """Chạy nền: mỗi `phut` phút (chạy ngay lần đầu), hoặc mỗi ngày lúc `gio` (chờ tới giờ mới chạy)."""
    while not _dung_lich.is_set():
        if gio:
            toi = exchange_rate.lan_chay_toi(exchange_rate.now_vn(), gio)
            print(f"Lịch tự động: lần chạy tới {toi:%H:%M %d/%m/%Y} (giờ VN).", flush=True)
            if _dung_lich.wait((toi - exchange_rate.now_vn()).total_seconds()):
                return
        try:
            kq = chay_lich_1_lan()
            print(f"[{exchange_rate.now_vn():%d/%m %H:%M:%S}] Lịch {exchange_rate.LICH_CHAY}: "
                  f"{kq['ket_qua']} – {kq.get('thong_bao', '')}", flush=True)
        except Exception as e:
            print(f"[{exchange_rate.now_vn():%d/%m %H:%M:%S}] Lịch tự động lỗi: {e}", flush=True)
        if phut and _dung_lich.wait(phut * 60):
            return


@asynccontextmanager
async def _vong_doi(app):
    """Khởi động web: có CRON_GIO / CRON_PHUT thì bật luôn lịch chạy nền; tắt web là lịch dừng theo."""
    phut, gio = exchange_rate.CRON_PHUT, exchange_rate.CRON_GIO
    if phut or gio:
        _dung_lich.clear()
        threading.Thread(target=_vong_lap_lich, args=(phut, gio), daemon=True, name="lich-ty-gia").start()
        print(f"Đã bật lịch tự động: {exchange_rate.LICH_CHAY}.", flush=True)
    yield
    _dung_lich.set()


app = FastAPI(title="Tỷ giá USD → VND", docs_url=None, redoc_url=None, lifespan=_vong_doi)


# ---------------------------------------------------------------- tiện ích

def sheet():
    """Mở Sheet 1 lần rồi dùng lại; lần đầu tạo sẵn 2 tab để đọc không bị lỗi."""
    global _ss
    with _ss_lock:
        if _ss is None:
            try:
                ss = exchange_rate.mo_sheet()
                exchange_rate.lay_tab(ss, exchange_rate.SHEET_DATA, exchange_rate.HEADERS_DATA)
                exchange_rate.lay_tab(ss, exchange_rate.SHEET_ERROR, exchange_rate.HEADERS_ERROR)
            except Exception as e:
                raise HTTPException(503, f"Không mở được Google Sheet: {e}")
            _ss = ss
        return _ss


_GOC_SHEETS = datetime(1899, 12, 30)   # ngày số 0 của Google Sheets (ô kiểu ngày trả về dạng số)


def _chuan_ngay(v) -> str | None:
    """Ô "Ngày" → "YYYY-MM-DD". Chấp nhận: chữ "2026-12-09" (do code ghi), số ngày của Sheets
    (khi ai đó gõ tay ngày vào ô), "09/12/2026". Không đọc được → None (bỏ dòng)."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return (_GOC_SHEETS + timedelta(days=float(v))).strftime("%Y-%m-%d")
    t = str(v).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(t, fmt).strftime("%Y-%m-%d")
        except ValueError:
            pass
    return None


def _chuan_gio(v) -> str:
    """Ô "Ghi lúc" → "YYYY-MM-DD HH:MM:SS" (hoặc "" nếu không đọc được)."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return (_GOC_SHEETS + timedelta(days=float(v))).strftime("%Y-%m-%d %H:%M:%S")
    t = str(v).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M"):
        try:
            return datetime.strptime(t, fmt).strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            pass
    return ""


def _rows(value_range: dict, ncol: int) -> list[list]:
    return [(r + [""] * ncol)[:ncol] for r in value_range.get("values", []) if any(str(c).strip() for c in r)]


def _dem(r: list) -> dict:
    """Số lần tự động / thủ công của 1 dòng (cột E, F)."""
    td, tc = exchange_rate.dem_lan(r)
    return {"so_lan": td + tc, "so_lan_tu_dong": td, "so_lan_thu_cong": tc}


# ---------------------------------------------------------------- routes

@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/")
def trang_chu():
    return FileResponse(STATIC / "index.html")


@app.get("/api/huong-dan")
def huong_dan():
    """Nội dung USER_GUIDE.md (markdown) để trang web hiển thị trong hộp "Hướng dẫn"."""
    return PlainTextResponse(HUONG_DAN.read_text(encoding="utf-8"), media_type="text/markdown; charset=utf-8")


@app.get("/api/data")
def du_lieu():
    ss = sheet()
    try:
        res = ss.values_batch_get(
            [f"'{exchange_rate.SHEET_DATA}'!A2:F", f"'{exchange_rate.SHEET_ERROR}'!A2:B"],
            params={"valueRenderOption": "UNFORMATTED_VALUE"},
        )["valueRanges"]
        trang_thai = exchange_rate.mo_ta_trang_thai(ss)
    except Exception as e:
        raise HTTPException(502, f"Lỗi đọc Google Sheet: {e}")

    ty_gia = []
    for r in _rows(res[0], 6):
        ngay = _chuan_ngay(r[0])
        if ngay:   # bỏ dòng không có ngày hợp lệ để biểu đồ / lọc ngày không bị sai
            ty_gia.append({"ngay": ngay, "ty_gia": r[1], "nguon": r[2], "ghi_luc": _chuan_gio(r[3]),
                           **_dem(r)})
    # Sắp theo thời gian (ngày, giờ ghi) – không phụ thuộc thứ tự dòng trong Sheet (có thể bị ai đó sort lại)
    ty_gia.sort(key=lambda d: (d["ngay"], d["ghi_luc"]))
    loi = [{"thoi_gian": r[0], "noi_dung": r[1]} for r in _rows(res[1], 2)]
    return {
        "ty_gia": ty_gia[-300:],              # các dòng gần nhất, cũ → mới
        "loi": loi[-10:][::-1],               # mới nhất lên đầu
        "trang_thai": trang_thai,
        "hom_nay": exchange_rate.now_vn().strftime("%Y-%m-%d"),
        "sheet_url": f"https://docs.google.com/spreadsheets/d/{os.environ.get('SHEET_ID', '')}/edit",
    }


@app.post("/api/sync")
def dong_bo_ngay():
    ss = sheet()
    if not _sync_lock.acquire(blocking=False):
        raise HTTPException(409, "Đang đồng bộ, vui lòng đợi vài giây.")
    try:
        # Thủ công = chạy luôn, kể cả khi đang TẮT/TẠM DỪNG (giống nút Run workflow trên GitHub)
        return exchange_rate.dong_bo(ss, force=True)
    finally:
        _sync_lock.release()


class TrangThaiIn(BaseModel):
    trang_thai: Literal["BAT", "TAT", "TAM_DUNG"]
    phut: int = Field(0, ge=0, le=60 * 24 * 365)   # tạm dừng N phút, hoặc…
    den: datetime | None = None                     # …tạm dừng đến thời điểm cụ thể (ISO, có múi giờ)


@app.post("/api/trang-thai")
def doi_trang_thai(body: TrangThaiIn):
    if body.trang_thai == "TAM_DUNG":
        if body.den is not None:
            if body.den.tzinfo is None:
                raise HTTPException(400, "Thời điểm tạm dừng phải kèm múi giờ.")
            con_lai = body.den - datetime.now(timezone.utc)
            if con_lai <= timedelta(0):
                raise HTTPException(400, "Thời điểm tạm dừng phải ở tương lai.")
            if con_lai > timedelta(days=365):
                raise HTTPException(400, "Chỉ tạm dừng tối đa 1 năm.")
        elif body.phut <= 0:
            raise HTTPException(400, "Thời gian tạm dừng phải lớn hơn 0.")
    ss = sheet()
    try:
        exchange_rate.ghi_trang_thai(ss, body.trang_thai, body.phut, body.den)
        return exchange_rate.mo_ta_trang_thai(ss)
    except Exception as e:
        raise HTTPException(502, f"Lỗi ghi trạng thái: {e}")
