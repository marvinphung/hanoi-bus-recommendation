"""Kiểm thử bộ nhập GTFS: BOM, giờ > 24:00, gom mẫu dừng, gộp feed bổ sung, tệp tùy chọn thiếu."""
import pandas as pd

from import_gtfs import build_patterns, merge_supplementary, read_feed


def _write(d, name, text, bom=False):
    (d / name).write_bytes((b"\xef\xbb\xbf" if bom else b"") + text.encode("utf-8"))


def make_feed(d, extra_trip=False):
    d.mkdir(parents=True, exist_ok=True)
    _write(d, "routes.txt", "route_id,route_short_name,route_long_name,route_type\nR1_1,R1,Tuyến thử,3\nM1,M,Metro,1\n", bom=True)
    _write(d, "stops.txt", "stop_id,stop_name,stop_lat,stop_lon\nA,Điểm Á,21.0,105.8\nB,Điểm Bê,21.01,105.81\nC,Điểm Xê,21.02,105.82\n")
    trips = "route_id,service_id,trip_id,direction_id\nR1_1,S,T1,0\nR1_1,S,T2,0\nM1,S,MT,0\n" + ("R1_1,S,T3,0\n" if extra_trip else "")
    _write(d, "trips.txt", trips)
    st = ("trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
          "T1,23:50:00,23:50:00,A,1\nT1,24:05:00,24:06:00,B,2\nT1,25:10:00,25:10:00,C,3\n"
          "T2,06:00:00,06:00:00,A,5\nT2,06:05:00,06:05:00,B,7\nT2,06:10:00,06:10:00,C,9\n"
          "MT,06:00:00,06:00:00,A,1\nMT,06:03:00,06:03:00,C,2\n")
    if extra_trip:
        st += "T3,07:00:00,07:00:00,A,1\nT3,07:09:00,07:09:00,C,2\n"
    _write(d, "stop_times.txt", st)
    _write(d, "calendar.txt", "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\nS,1,1,1,1,1,1,1,20180101,20181231\n")


def test_bom_and_overnight(tmp_path):
    make_feed(tmp_path / "f")
    fd = read_feed(tmp_path / "f", "MD", "TEST")
    assert "route_id" in fd.tables["routes"].columns            # BOM bị loại khỏi tên cột
    st = fd.tables["stop_times"]
    assert st.arr_s.max() == 25 * 3600 + 600                     # 25:10:00 không bị cắt
    assert "shapes.txt" in fd.missing and "routes.txt" in fd.present
    assert fd.tables["stops"].stop_name.iloc[0] == "Điểm Á"


def test_patterns_group_trips_and_skip_non_bus(tmp_path):
    make_feed(tmp_path / "f")
    fd = read_feed(tmp_path / "f", "MD", "TEST")
    pats, trips = build_patterns(fd)
    assert len(pats) == 1 and pats.n_trips.iloc[0] == 2          # 2 chuyến cùng chuỗi → 1 mẫu; metro bị loại
    assert pats.stop_ids.iloc[0] == ("A", "B", "C")             # thứ tự theo stop_sequence, không sắp theo tên
    assert set(trips.route_id) == {"R1_1"}


def test_merge_supplementary_rules(tmp_path):
    make_feed(tmp_path / "base")
    make_feed(tmp_path / "sup", extra_trip=True)
    bp, _ = build_patterns(read_feed(tmp_path / "base", "MD", "TEST"))
    _, st = build_patterns(read_feed(tmp_path / "sup", "AM", "TEST"))
    acc, rej = merge_supplementary(bp, st, cutoff_s=9 * 3600 + 1800)
    assert set(acc.trip_id) == {"T2"}                            # khớp mẫu + trước mốc
    reasons = dict(zip(rej.trip_id, rej.reject_reason))
    assert reasons["T3"] == "CHUOI_DIEM_DUNG_KHONG_KHOP_FEED_NEN"
    assert reasons["T1"] == "TRUNG_KHUNG_GIO_FEED_NEN"
