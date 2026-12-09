"""Chạy bộ kiểm tra JavaScript của biểu đồ (lọc ngày) bằng Node. Máy không có Node thì bỏ qua."""
import shutil
import subprocess
from pathlib import Path

import pytest

GOC = Path(__file__).resolve().parent.parent


@pytest.mark.skipif(not shutil.which("node"), reason="máy không cài Node.js")
@pytest.mark.parametrize("tz", ["", "UTC"])
def test_bieu_do_loc_ngay_dung(tz):
    env = {**__import__("os").environ, **({"TZ": tz} if tz else {})}
    kq = subprocess.run(["node", str(GOC / "tests/chart_filter.test.js"), str(GOC / "web/static/index.html")],
                        capture_output=True, text=True, encoding="utf-8", env=env)
    assert kq.returncode == 0, kq.stdout + kq.stderr
    assert "14 kiểm tra đều đạt" in kq.stdout
