"""Test API web (FastAPI) với Sheet giả – không cần mở trình duyệt."""
import base64
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

import exchange_rate
from web import app as web_app


@pytest.fixture
def client(ss, api, monkeypatch):
    monkeypatch.setattr(web_app, "_ss", ss)          # web dùng Sheet giả
    monkeypatch.setattr(web_app, "APP_PASSWORD", "")
    return TestClient(web_app.app)


def test_trang_chu_va_healthz(client):
    assert client.get("/healthz").json() == {"ok": True}
    r = client.get("/")
    assert r.status_code == 200 and "Tỷ giá USD" in r.text


def test_api_data(client, ss):
    exchange_rate.dong_bo(ss)
    d = client.get("/api/data").json()
    assert d["ty_gia"][0]["ty_gia"] == 26005.75 and d["ty_gia"][0]["kieu"] == "Tự động"
    assert d["trang_thai"]["trang_thai"] == "BAT"
    assert d["loi"] == []


def test_sync_lan_2_khong_trung_tang_so_lan_chay(client, ss):
    assert client.post("/api/sync").json()["ket_qua"] == "THANH_CONG"
    kq = client.post("/api/sync").json()
    assert kq["ket_qua"] == "KHONG_DOI" and kq["so_lan"] == 2
    assert len(ss.data()) == 1 and ss.data()[0][4:] == ["Thủ công", 2]
    assert client.get("/api/data").json()["ty_gia"][0]["so_lan"] == 2


def test_sync_api_loi_ghi_tab_loi(client, ss, api):
    api.loi = "HTTP 503 Service Unavailable"
    kq = client.post("/api/sync").json()
    assert kq["ket_qua"] == "LOI" and "503" in kq["thong_bao"]
    assert len(client.get("/api/data").json()["loi"]) == 1


def test_sync_dang_chay_thi_tra_409(client):
    assert web_app._sync_lock.acquire(blocking=False)
    try:
        assert client.post("/api/sync").status_code == 409
    finally:
        web_app._sync_lock.release()


def test_trang_thai_bat_tat_tam_dung(client):
    assert client.post("/api/trang-thai", json={"trang_thai": "TAT"}).json()["trang_thai"] == "TAT"
    r = client.post("/api/trang-thai", json={"trang_thai": "TAM_DUNG", "phut": 60}).json()
    assert r["trang_thai"] == "TAM_DUNG"
    den = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    r = client.post("/api/trang-thai", json={"trang_thai": "TAM_DUNG", "den": den}).json()
    assert r["trang_thai"] == "TAM_DUNG" and "TẠM DỪNG đến" in r["mo_ta"]
    assert client.post("/api/trang-thai", json={"trang_thai": "BAT"}).json()["trang_thai"] == "BAT"


@pytest.mark.parametrize("body, loi", [
    ({"trang_thai": "TAM_DUNG", "phut": 0}, "lớn hơn 0"),
    ({"trang_thai": "TAM_DUNG", "den": "2020-01-01T00:00:00Z"}, "tương lai"),
    ({"trang_thai": "TAM_DUNG", "den": "2027-01-01T08:00"}, "múi giờ"),
    ({"trang_thai": "TAM_DUNG", "den": "2099-01-01T00:00:00Z"}, "1 năm"),
])
def test_trang_thai_tu_choi_gia_tri_sai(client, body, loi):
    r = client.post("/api/trang-thai", json=body)
    assert r.status_code == 400 and loi in r.json()["detail"]


def test_trang_thai_sai_ten(client):
    assert client.post("/api/trang-thai", json={"trang_thai": "XYZ"}).status_code == 422


def test_mat_khau(client, monkeypatch):
    monkeypatch.setattr(web_app, "APP_PASSWORD", "bi-mat")
    assert client.get("/").status_code == 401
    assert client.post("/api/sync").status_code == 401
    sai = base64.b64encode(b"nv:sai").decode()
    assert client.get("/", headers={"Authorization": f"Basic {sai}"}).status_code == 401
    dung = base64.b64encode(b"nv:bi-mat").decode()
    assert client.get("/", headers={"Authorization": f"Basic {dung}"}).status_code == 200
    assert client.get("/healthz").status_code == 200      # healthz luôn mở cho Render kiểm tra


def test_api_data_chuan_hoa_ngay_va_sap_theo_thoi_gian(client, ss):
    """Sheet bị sort lại / ngày gõ tay → web vẫn nhận dữ liệu đúng thứ tự, đúng dạng ngày."""
    ws = exchange_rate.lay_tab(ss, exchange_rate.SHEET_DATA, exchange_rate.HEADERS_DATA)
    ws.rows += [
        ["2026-12-09", 26005.75, "09/12/2026 07:02", "2026-12-09 18:40:21", "Thủ công", 1],
        ["2026-12-09", 27005.76, "09/12/2026 07:02", "2026-12-09 08:00:00", "Tự động", 3],  # sort ngược
        [46000, 25000.00, "x", 46000.5, "Tự động", 1],             # ngày/giờ gõ tay → kiểu số của Sheets
        ["08/12/2026", 25990.10, "x", "08/12/2026 08:00", "Tự động", 1],  # dạng dd/mm/yyyy
        ["rác", 1, "", "", "", ""],                                  # ngày không đọc được → bỏ
    ]
    rows = client.get("/api/data").json()["ty_gia"]
    assert [(r["ngay"], r["ghi_luc"]) for r in rows] == [
        ("2025-12-09", "2025-12-09 12:00:00"),
        ("2026-12-08", "2026-12-08 08:00:00"),
        ("2026-12-09", "2026-12-09 08:00:00"),
        ("2026-12-09", "2026-12-09 18:40:21"),
    ]
    assert rows[-1]["ty_gia"] == 26005.75          # dòng ghi sau cùng của ngày nằm cuối


def test_huong_dan_tra_dung_file_user_guide(client, monkeypatch):
    r = client.get("/api/huong-dan")
    assert r.status_code == 200
    assert r.text == (web_app.HUONG_DAN).read_text(encoding="utf-8")
    for muc in ("Bật / Tắt", "Xem kết quả", "Khi có lỗi"):       # đủ 3 nội dung đề bài yêu cầu
        assert muc in r.text
    monkeypatch.setattr(web_app, "APP_PASSWORD", "bi-mat")
    assert client.get("/api/huong-dan").status_code == 401
