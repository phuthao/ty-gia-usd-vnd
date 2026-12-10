"""Test lõi exchange_rate.py – đối chiếu từng yêu cầu của đề bài."""
import json
from datetime import datetime, timedelta, timezone

import pytest
import requests

import exchange_rate


def dat_cong_tac(ss, tt: dict):
    ss.meta = [{"metadataKey": exchange_rate.META_KEY, "metadataValue": json.dumps(tt), "metadataId": 99}]


def iso(d: datetime) -> str:
    return d.isoformat().replace("+00:00", "Z")


# ============ Yêu cầu 1: chạy tự động (cron gọi `python exchange_rate.py`) ============

def test_cron_chay_lan_dau_them_dong_tu_dong(ss, api):
    assert exchange_rate.chay_mot_lan(dry_run=False) == 0
    assert len(ss.data()) == 1
    ngay, ty_gia, nguon, ghi_luc, kieu, lan_td, lan_tc = ss.data()[0]
    assert ngay == exchange_rate.now_vn().strftime("%Y-%m-%d")
    assert ty_gia == 26005.75
    assert nguon == "09/12/2026 07:02"          # UTC → giờ VN
    assert kieu == "Tự động" and (lan_td, lan_tc) == (1, 0)


def test_tao_dung_2_tab_va_tieu_de(ss, api):
    exchange_rate.chay_mot_lan(dry_run=False)
    assert set(ss.tabs) == {"TyGiaQuyDoi"}            # chưa lỗi thì chưa cần tab Lỗi
    assert ss.tabs["TyGiaQuyDoi"].rows[0] == exchange_rate.HEADERS_DATA


# ============ Yêu cầu 2: chạy 2 lần trong ngày không trùng dòng ============

def test_chay_2_lan_trong_ngay_khong_trung_dong(ss, api):
    """Chạy lần 2 cùng giá trị: KHÔNG thêm dòng, chỉ tăng số đếm (1 tự động + 1 thủ công)."""
    exchange_rate.dong_bo(ss)
    kq = exchange_rate.dong_bo(ss, force=True)
    assert kq["ket_qua"] == "KHONG_DOI" and kq["so_lan"] == 2
    assert (kq["so_lan_tu_dong"], kq["so_lan_thu_cong"]) == (1, 1)
    assert len(ss.data()) == 1 and ss.data()[0][5:] == [1, 1]


def test_nguon_co_so_moi_trong_ngay_them_dong_rieng(ss, api):
    exchange_rate.dong_bo(ss)
    api.utc, api.vnd = "Wed, 09 Dec 2026 11:00:00 +0000", 26009.10
    kq = exchange_rate.dong_bo(ss, force=True)
    assert kq["ket_qua"] == "THANH_CONG"
    assert len(ss.data()) == 2
    assert ss.data()[1][1] == 26009.10 and ss.data()[1][4] == "Thủ công"


def test_so_trong_sheet_bi_sua_tay_thi_them_dong_dung(ss, api):
    """Tình huống thật: người dùng sửa tỷ giá trong Sheet thành 27.005,76."""
    exchange_rate.dong_bo(ss)
    ss.data()[0][1] = 27005.76
    kq = exchange_rate.dong_bo(ss, force=True)
    assert kq["ket_qua"] == "THANH_CONG"
    assert [r[1] for r in ss.data()] == [27005.76, 26005.75]   # dòng sửa tay giữ nguyên
    assert exchange_rate.dong_bo(ss, force=True)["ket_qua"] == "KHONG_DOI"


def test_cung_so_lam_tron_2_chu_so():
    assert exchange_rate.cung_so(26005.753081, 26005.75)
    assert exchange_rate.cung_so("26005.75", 26005.75)
    assert not exchange_rate.cung_so(27005.76, 26005.75)
    assert not exchange_rate.cung_so("", 26005.75)


# ============ Yêu cầu 3: API lỗi → ghi tab "Lỗi" ============

def test_api_loi_ghi_tab_loi_va_thoat_ma_1(ss, api):
    api.loi = "HTTP 503 Service Unavailable"
    assert exchange_rate.chay_mot_lan(dry_run=False) == 1
    assert len(ss.loi()) == 1
    thoi_gian, noi_dung = ss.loi()[0]
    assert "503" in noi_dung
    datetime.strptime(thoi_gian, "%Y-%m-%d %H:%M:%S")   # đúng định dạng thời gian
    assert ss.data() == []                               # không ghi rác vào TyGiaQuyDoi


class _Resp:
    def __init__(self, status=200, body=None, text=None):
        self.status_code, self.reason = status, {200: "OK", 404: "Not Found", 503: "Service Unavailable"}.get(status, "")
        self._body, self.text = body, text if text is not None else json.dumps(body)

    def json(self):
        if self._body is None:
            raise ValueError("not json")
        return self._body


@pytest.mark.parametrize("resp, thong_diep", [
    (_Resp(404, text="<html> Not Found </html>"), "HTTP 404"),
    (_Resp(200, text="<html>bao tri</html>"), "không phải JSON"),
    (_Resp(200, body={"result": "error", "error-type": "unsupported-code"}), "unsupported-code"),
    (_Resp(200, body={"result": "success", "rates": {"USD": 1}}), "VND"),
    (_Resp(200, body={"result": "success", "rates": {"VND": -1}}), "VND"),
])
def test_goi_api_bat_moi_loai_loi(monkeypatch, resp, thong_diep):
    monkeypatch.setattr(requests, "get", lambda *a, **k: resp)
    monkeypatch.setattr(exchange_rate.time, "sleep", lambda s: None)
    with pytest.raises(RuntimeError, match=thong_diep):
        exchange_rate.goi_api()


def test_goi_api_thu_lai_roi_thanh_cong(monkeypatch):
    lan = {"n": 0}
    def fake_get(*a, **k):
        lan["n"] += 1
        if lan["n"] < 3:
            raise requests.ConnectionError("mất mạng")
        return _Resp(200, body={"result": "success", "rates": {"VND": 26000.0}})
    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(exchange_rate.time, "sleep", lambda s: None)
    assert exchange_rate.goi_api()["rates"]["VND"] == 26000.0
    assert lan["n"] == 3


# ============ Bật / Tắt / Tạm dừng ============

def test_tat_thi_cron_bo_qua(ss, api):
    dat_cong_tac(ss, {"trang_thai": "TAT"})
    assert exchange_rate.chay_mot_lan(dry_run=False) == 0
    assert ss.data() == [] and api.so_lan_goi == 0     # không gọi API luôn


def test_tam_dung_chua_het_han_thi_bo_qua(ss, api):
    dat_cong_tac(ss, {"trang_thai": "TAM_DUNG", "tam_dung_den": iso(datetime.now(timezone.utc) + timedelta(hours=2))})
    assert exchange_rate.dong_bo(ss)["ket_qua"] == "BO_QUA"


def test_tam_dung_het_han_thi_tu_chay_lai(ss, api):
    dat_cong_tac(ss, {"trang_thai": "TAM_DUNG", "tam_dung_den": iso(datetime.now(timezone.utc) - timedelta(minutes=1))})
    assert exchange_rate.dong_bo(ss)["ket_qua"] == "THANH_CONG"


def test_bam_tay_van_chay_khi_dang_tat(ss, api, monkeypatch):
    dat_cong_tac(ss, {"trang_thai": "TAT"})
    monkeypatch.setenv("FORCE", "true")
    assert exchange_rate.chay_mot_lan(dry_run=False) == 0
    assert ss.data()[0][4] == "Thủ công"


def test_ghi_trang_thai_tam_dung_den_thoi_diem(ss):
    den = datetime(2027, 1, 1, 8, 0, tzinfo=exchange_rate.TZ)
    exchange_rate.ghi_trang_thai(ss, "TAM_DUNG", den=den)
    tt = exchange_rate.doc_trang_thai(ss)
    assert tt["trang_thai"] == "TAM_DUNG" and tt["tam_dung_den"] == "2027-01-01T01:00:00Z"
    assert len(ss.meta) == 1                                    # ghi đè, không nhân bản
    exchange_rate.ghi_trang_thai(ss, "BAT")
    assert exchange_rate.mo_ta_trang_thai(ss)["trang_thai"] == "BAT" and len(ss.meta) == 1


# ============ Tiện ích ============

def test_gio_nguon_vn():
    assert exchange_rate.gio_nguon_vn("Wed, 09 Dec 2026 00:02:32 +0000") == "09/12/2026 07:02"
    assert exchange_rate.gio_nguon_vn("khong hop le") == "khong hop le"


def test_so_vn():
    assert exchange_rate.so_vn(26005.753081) == "26.005,75"


def test_mo_ta_trang_thai_kem_lich_chay(ss, monkeypatch):
    monkeypatch.setattr(exchange_rate, "LICH_CHAY", "mỗi ngày lúc 8:00")
    tt = exchange_rate.mo_ta_trang_thai(ss)
    assert tt["trang_thai"] == "BAT" and tt["lich"] == "mỗi ngày lúc 8:00"
    assert "mỗi ngày lúc 8:00" in tt["mo_ta"]


def test_khong_doi_bao_ro_ten_nguon_va_lan_cap_nhat_toi(ss, api):
    exchange_rate.dong_bo(ss)
    kq = exchange_rate.dong_bo(ss)
    assert kq["ket_qua"] == "KHONG_DOI"
    assert kq["ten_nguon"] == "open.er-api.com"
    assert kq["lan_toi"] == "10/12/2026 07:21"
    assert "không thay đổi" in kq["thong_bao"] and "10/12/2026 07:21" in kq["thong_bao"]


# ============ Quy tắc ghi trong 1 ngày (như nhau cho Tự động và Thủ công) ============
# Giá trị KHÁC dòng gần nhất → thêm dòng (đếm 1 theo kiểu chạy). GIỐNG → không thêm,
# tăng "Số lần tự động" hoặc "Số lần thủ công" tuỳ lần này chạy kiểu gì.
# Không bao giờ sửa tỷ giá / giờ ghi / kiểu chạy của dòng cũ.

def dat_gio(monkeypatch, ngay_gio: str):
    """Giả lập giờ VN hiện tại, vd "2026-12-09 08:00"."""
    t = datetime.strptime(ngay_gio, "%Y-%m-%d %H:%M").replace(tzinfo=exchange_rate.TZ)
    monkeypatch.setattr(exchange_rate, "now_vn", lambda: t)


def bang(ss):
    """Rút gọn tab dữ liệu thành [(ngày, tỷ giá, kiểu chạy, số lần tự động, số lần thủ công)]."""
    return [(r[0], r[1], r[4], r[5], r[6]) for r in ss.data()]


def test_case1_cron_chay_nhieu_lan_cung_gia_tri_1_dong_dem_so_lan(ss, api, monkeypatch):
    for gio in ("08:00", "08:05", "08:10", "12:00"):
        dat_gio(monkeypatch, f"2026-12-09 {gio}")
        exchange_rate.dong_bo(ss)
    assert bang(ss) == [("2026-12-09", 26005.75, "Tự động", 4, 0)]
    assert ss.data()[0][3].endswith("08:00:00")                  # giờ ghi giữ nguyên lần đầu


def test_case2_cron_gia_tri_doi_them_dong_moi_khong_de(ss, api, monkeypatch):
    dat_gio(monkeypatch, "2026-12-09 06:00")
    exchange_rate.dong_bo(ss)
    exchange_rate.dong_bo(ss)                                    # số lần = 2
    dat_gio(monkeypatch, "2026-12-09 07:05")
    api.vnd = 26100.00                                           # 7h nguồn ra số mới
    assert exchange_rate.dong_bo(ss)["ket_qua"] == "THANH_CONG"
    assert bang(ss) == [("2026-12-09", 26005.75, "Tự động", 2, 0),  # dòng cũ giữ nguyên
                        ("2026-12-09", 26100.00, "Tự động", 1, 0)]


def test_case3_cron_roi_thu_cong_cung_gia_tri_khong_them_tang_dem(ss, api, monkeypatch):
    dat_gio(monkeypatch, "2026-12-09 08:00")
    exchange_rate.dong_bo(ss)
    dat_gio(monkeypatch, "2026-12-09 10:00")
    kq = exchange_rate.dong_bo(ss, force=True)
    assert kq["ket_qua"] == "KHONG_DOI" and kq["so_lan"] == 2
    assert bang(ss) == [("2026-12-09", 26005.75, "Tự động", 1, 1)]  # kiểu chạy giữ nguyên, đếm tách riêng


def test_case4_cron_roi_thu_cong_gia_tri_doi_them_dong(ss, api, monkeypatch):
    dat_gio(monkeypatch, "2026-12-09 08:00")
    exchange_rate.dong_bo(ss)
    api.vnd = 26100.00
    assert exchange_rate.dong_bo(ss, force=True)["ket_qua"] == "THANH_CONG"
    assert bang(ss) == [("2026-12-09", 26005.75, "Tự động", 1, 0),
                        ("2026-12-09", 26100.00, "Thủ công", 0, 1)]


def test_case5_thu_cong_bam_3_lan_cung_gia_tri_1_dong_dem_3(ss, api, monkeypatch):
    dat_gio(monkeypatch, "2026-12-09 09:00")
    for _ in range(3):
        exchange_rate.dong_bo(ss, force=True)
    assert bang(ss) == [("2026-12-09", 26005.75, "Thủ công", 0, 3)]


def test_case6_sau_thu_cong_cron_cung_gia_tri_tang_dem_dong_thu_cong(ss, api, monkeypatch):
    dat_gio(monkeypatch, "2026-12-09 08:00")
    exchange_rate.dong_bo(ss)
    api.vnd = 26100.00
    exchange_rate.dong_bo(ss, force=True)                        # dòng Thủ công 26.100
    dat_gio(monkeypatch, "2026-12-09 08:05")
    assert exchange_rate.dong_bo(ss)["ket_qua"] == "KHONG_DOI"
    assert bang(ss) == [("2026-12-09", 26005.75, "Tự động", 1, 0),
                        ("2026-12-09", 26100.00, "Thủ công", 1, 1)]   # 1 thủ công + 1 tự động


def test_case7_xen_ke_khong_dong_nao_bi_de(ss, api, monkeypatch):
    dat_gio(monkeypatch, "2026-12-09 08:00")
    exchange_rate.dong_bo(ss)                                    # Tự động 26.005,75
    api.vnd = 26100.00
    exchange_rate.dong_bo(ss, force=True)                        # Thủ công 26.100
    api.vnd = 26005.75
    exchange_rate.dong_bo(ss)                                    # quay lại số cũ: khác dòng gần nhất → thêm
    assert bang(ss) == [("2026-12-09", 26005.75, "Tự động", 1, 0),
                        ("2026-12-09", 26100.00, "Thủ công", 0, 1),
                        ("2026-12-09", 26005.75, "Tự động", 1, 0)]


def test_case8_sang_ngay_moi_them_dong_moi(ss, api, monkeypatch):
    dat_gio(monkeypatch, "2026-12-09 08:00")
    exchange_rate.dong_bo(ss)
    exchange_rate.dong_bo(ss)
    dat_gio(monkeypatch, "2026-12-10 08:00")
    exchange_rate.dong_bo(ss)                                    # cùng giá trị nhưng khác ngày
    assert bang(ss) == [("2026-12-09", 26005.75, "Tự động", 2, 0),
                        ("2026-12-10", 26005.75, "Tự động", 1, 0)]


def test_case9_dong_cu_chua_co_cot_dem_coi_nhu_1(ss, api, monkeypatch):
    """Dòng ghi từ bản cũ chưa có số đếm: coi như 1 lần theo Kiểu chạy, lần trùng tiếp theo cộng thêm."""
    dat_gio(monkeypatch, "2026-12-09 08:00")
    exchange_rate.dong_bo(ss)
    ss.data()[0][5:] = ["", ""]
    kq = exchange_rate.dong_bo(ss, force=True)
    assert (kq["so_lan_tu_dong"], kq["so_lan_thu_cong"]) == (1, 1)


def test_khong_doi_bao_ro_ten_nguon_va_lan_cap_nhat_toi(ss, api):
    exchange_rate.dong_bo(ss)
    kq = exchange_rate.dong_bo(ss)
    assert kq["ket_qua"] == "KHONG_DOI"
    assert kq["ten_nguon"] == "open.er-api.com"
    assert kq["lan_toi"] == "10/12/2026 07:21"
    assert "không thay đổi" in kq["thong_bao"] and "10/12/2026 07:21" in kq["thong_bao"]


def test_tab_cu_5_cot_tu_nang_cap_them_cot_lan_chay(ss, api):
    """Sheet tạo từ bản cũ (5 cột, chưa có "Số lần chạy") tự được thêm cột và tiêu đề mới."""
    import gspread  # noqa: F401
    ws = ss.add_worksheet(title=exchange_rate.SHEET_DATA, rows=1000, cols=5)
    ws.rows = [exchange_rate.HEADERS_DATA[:5], ["2026-12-01", 26000.0, "01/12/2026 07:02", "2026-12-01 08:00:00", "Tự động"]]
    exchange_rate.dong_bo(ss, force=True)
    assert ws.col_count == 7
    assert ws.rows[0] == exchange_rate.HEADERS_DATA
    assert ws.rows[-1][5:] == [0, 1]                             # dòng mới thủ công → (0 tự động, 1 thủ công)


def test_tab_cu_cot_so_lan_chay_chung_tu_tach_thanh_2_cot(ss, api):
    """Sheet bản trước (cột F "Số lần chạy" đếm chung) → tách sang F tự động / G thủ công theo Kiểu chạy."""
    ws = ss.add_worksheet(title=exchange_rate.SHEET_DATA, rows=1000, cols=6)
    ws.rows = [exchange_rate.HEADERS_DATA[:5] + ["Số lần chạy"],
               ["2026-12-01", 26000.0, "x", "2026-12-01 08:00:00", "Tự động", 4],
               ["2026-12-02", 26010.0, "x", "2026-12-02 10:00:00", "Thủ công", 3],
               ["2026-12-03", 26020.0, "x", "2026-12-03 08:00:00", "Tự động", ""]]
    exchange_rate.lay_tab(ss, exchange_rate.SHEET_DATA, exchange_rate.HEADERS_DATA)
    assert ws.rows[0] == exchange_rate.HEADERS_DATA
    assert [r[5:] for r in ws.rows[1:]] == [[4, 0], [0, 3], [1, 0]]
    exchange_rate.lay_tab(ss, exchange_rate.SHEET_DATA, exchange_rate.HEADERS_DATA)   # chạy lại: không tách lần 2
    assert [r[5:] for r in ws.rows[1:]] == [[4, 0], [0, 3], [1, 0]]


def test_lich_mac_dinh_moi_ngay_8h_va_lan_chay_toi():
    from datetime import datetime
    assert exchange_rate.GIO_CHAY == "08:00"
    toi = exchange_rate.lan_chay_toi
    assert toi(datetime(2026, 12, 10, 7, 59, 59), "08:00") == datetime(2026, 12, 10, 8, 0)   # chưa tới giờ → hôm nay
    assert toi(datetime(2026, 12, 10, 8, 0), "08:00") == datetime(2026, 12, 11, 8, 0)        # đúng/qua giờ → ngày mai
    assert toi(datetime(2026, 12, 31, 9, 0), "08:00") == datetime(2027, 1, 1, 8, 0)          # qua năm mới
