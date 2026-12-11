"""Đánh dấu bỏ qua kiểm thử khi một bộ dữ liệu không được dựng (ví dụ nhánh dự phòng chỉ có mô phỏng)."""
import pytest

from common import DB_REAL, DB_SYNTHETIC

needs_real = pytest.mark.skipif(not DB_REAL.exists(), reason="Không có CSDL thực/lai (nhánh dự phòng mô phỏng)")
needs_synth = pytest.mark.skipif(not DB_SYNTHETIC.exists(), reason="Không có CSDL mô phỏng")
