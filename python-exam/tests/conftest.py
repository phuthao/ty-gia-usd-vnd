"""
Fixture dùng chung: Google Sheet GIẢ (chạy trong bộ nhớ) + API tỷ giá GIẢ.
Nhờ vậy test chạy được ở bất kỳ máy nào: không cần key Google, không cần mạng.
"""
import re
import sys
from pathlib import Path

import gspread
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import exchange_rate  # noqa: E402


class FakeWorksheet:
    """Giả lập gspread.Worksheet: chỉ những hàm exchange_rate.py dùng tới."""

    def __init__(self, title: str, sheet_id: int, cols: int = 26):
        self.title, self.id, self.col_count = title, sheet_id, cols
        self.rows: list[list] = []

    def add_cols(self, n):
        self.col_count += n

    def row_values(self, r):
        return [str(x) for x in self.rows[r - 1]] if len(self.rows) >= r else []

    def update(self, values, range_name, value_input_option=None):
        m = re.match(r"([A-Z])(\d+)", range_name)
        col, row = ord(m.group(1)) - 65, int(m.group(2))
        for i, dong in enumerate(values):          # ghi được nhiều dòng (vd "F2:G9")
            while len(self.rows) < row + i:
                self.rows.append([])
            r = self.rows[row + i - 1]
            for j, v in enumerate(dong):
                while len(r) <= col + j:
                    r.append("")
                r[col + j] = v

    def get_values(self, range_name=None, value_render_option=None):
        return [list(r) for r in self.rows[1:]]

    def append_row(self, values, **kwargs):
        self.rows.append(list(values))

    def acell(self, a1):
        class Cell:  # noqa: D401
            value = None
        c = Cell()
        m = re.match(r"([A-Z])(\d+)", a1)
        col, row = ord(m.group(1)) - 65, int(m.group(2))
        if len(self.rows) >= row and len(self.rows[row - 1]) > col:
            c.value = self.rows[row - 1][col]
        return c


class FakeSpreadsheet:
    """Giả lập gspread.Spreadsheet, kể cả developer metadata (công tắc BẬT/TẮT)."""

    def __init__(self):
        self.tabs: dict[str, FakeWorksheet] = {}
        self.meta: list[dict] = []
        self.requests: list[dict] = []
        self._next_id = 1

    # --- tab
    def worksheet(self, title):
        if title not in self.tabs:
            raise gspread.WorksheetNotFound(title)
        return self.tabs[title]

    def add_worksheet(self, title, rows, cols):
        self.tabs[title] = FakeWorksheet(title, len(self.tabs) + 1, cols)
        return self.tabs[title]

    def worksheets(self):
        return list(self.tabs.values())

    # --- metadata / batch
    def fetch_sheet_metadata(self, params=None):
        return {"developerMetadata": list(self.meta), "sheets": []}

    def batch_update(self, body):
        for req in body["requests"]:
            self.requests.append(req)
            if "deleteDeveloperMetadata" in req:
                mid = req["deleteDeveloperMetadata"]["dataFilter"]["developerMetadataLookup"]["metadataId"]
                self.meta = [m for m in self.meta if m["metadataId"] != mid]
            if "createDeveloperMetadata" in req:
                m = dict(req["createDeveloperMetadata"]["developerMetadata"], metadataId=self._next_id)
                self._next_id += 1
                self.meta.append(m)

    # --- đọc nhiều vùng một lúc (web/app.py dùng)
    def values_batch_get(self, ranges, params=None):
        out = []
        for rng in ranges:
            ten = re.match(r"'(.+)'!", rng).group(1)
            ws = self.tabs.get(ten)
            out.append({"values": [list(r) for r in ws.rows[1:]] if ws else []})
        return {"valueRanges": out}

    # --- tiện cho test
    def data(self):
        return self.tabs[exchange_rate.SHEET_DATA].rows[1:] if exchange_rate.SHEET_DATA in self.tabs else []

    def loi(self):
        return self.tabs[exchange_rate.SHEET_ERROR].rows[1:] if exchange_rate.SHEET_ERROR in self.tabs else []


class FakeApi:
    """API tỷ giá giả: test đổi .vnd / .utc / .loi để tạo từng tình huống."""

    def __init__(self):
        self.vnd = 26005.75
        self.utc = "Wed, 09 Dec 2026 00:02:32 +0000"   # = 09/12/2026 07:02 giờ VN
        self.loi = None
        self.so_lan_goi = 0

    def __call__(self):
        self.so_lan_goi += 1
        if self.loi:
            raise RuntimeError(self.loi)
        return {"result": "success", "rates": {"VND": self.vnd}, "time_last_update_utc": self.utc,
                "time_next_update_utc": "Thu, 10 Dec 2026 00:21:42 +0000"}


@pytest.fixture
def ss(monkeypatch):
    fake = FakeSpreadsheet()
    monkeypatch.setattr(exchange_rate, "mo_sheet", lambda: fake)
    return fake


@pytest.fixture
def api(monkeypatch):
    fake = FakeApi()
    monkeypatch.setattr(exchange_rate, "goi_api", fake)
    return fake


@pytest.fixture(autouse=True)
def _khong_force(monkeypatch):
    monkeypatch.delenv("FORCE", raising=False)
