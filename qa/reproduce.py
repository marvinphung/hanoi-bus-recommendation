"""Tái hiện trực tiếp lỗi trước và sau sửa."""
from demo import may_chu
from demo.dinh_tuyen import topsis


def main():
    may_chu.nap()
    base = dict(diem_di=[21.005, 105.842], diem_den=[20.980, 105.842])
    failures = 0
    for key, value in [('vo_hieu', [1]),
                       ('di_bo', True), ('ngan_sach', 7000.5),
                       ('diem_di', [10**400, 105.842])]:
        try:
            may_chu.tim_kiem(dict(base, **{key: value}))
        except ValueError:
            print('PASS', key)
        except Exception as exc:
            failures += 1
            print('FAIL', key, type(exc).__name__)
        else:
            failures += 1
            print('FAIL', key, 'accepted')
    _, calc = topsis([], [1e308] * 4)
    print('normalized weights:', calc['trong_so'])
    failures += sum(calc['trong_so']) != 1
    p = may_chu.tim_kiem(dict(base, diem_den=base['diem_di']))
    print('same-OD options:', len(p['phuong_an']), p['thong_bao'])
    failures += bool(p['phuong_an']) or 'trùng' not in p['thong_bao']
    raise SystemExit(bool(failures))


if __name__ == '__main__':
    main()
