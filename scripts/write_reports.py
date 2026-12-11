"""Báo cáo từ lược đồ thật và kết quả kiểm tra của chính lần dựng hiện tại."""
from contextlib import closing
from common import CORE_TABLES, METADATA, REPORTS, ROOT, connect, metadata_dir, read_json


def run():
    manifest = read_json(METADATA / 'dataset_manifest.json')
    dictionary = ['# Từ điển dữ liệu']
    quality = ['# Kiểm tra dữ liệu']
    network = ['# Mạng vận tải']
    sources = ['# Nguồn dữ liệu']
    summary = ['# Kết quả dựng dữ liệu', 'CSDL mặc định `' + manifest['csdl_demo_mac_dinh'] + '`']
    for key, item in manifest['bo_du_lieu'].items():
        mode = 'real' if key == 'thuc_lai' else 'synthetic'
        db = ROOT / item['csdl']
        title = '## ' + ('Lịch sử và ước lượng' if mode == 'real' else 'Mô phỏng')
        with closing(connect(db)) as con:
            if set(item['so_dong']) != set(CORE_TABLES):
                raise ValueError(f'Lược đồ ngoài dự kiến ở {db.name}')
            dictionary.append(title)
            for table in CORE_TABLES:
                rows = [f'### {table} ({item["so_dong"][table]} dòng)', '',
                        '| Trường | Kiểu | Bắt buộc | Vị trí trong khóa chính | Tham chiếu |',
                        '|---|---|---|---|---|']
                fk = {r[3]: f'{r[2]}.{r[4]}' for r in con.execute(f'PRAGMA foreign_key_list("{table}")')}
                for _, name, dtype, required, _, pk in con.execute(f'PRAGMA table_info("{table}")'):
                    rows.append(f'| {name} | {dtype} | {"Có" if required or pk else "Không"} | {pk or ""} | {fk.get(name, "")} |')
                dictionary.append('\n'.join(rows))
            violations = len(con.execute('PRAGMA foreign_key_check').fetchall())
        checks = read_json(REPORTS / f'validation_{mode}.json')['tong_hop']
        stats = read_json(REPORTS / f'network_{mode}.json')['thong_ke']
        quality.extend([title, f'Vi phạm khóa ngoại: {violations}. Lỗi bắt buộc: {checks["fail_hard"]}.',
                        f'Xem [kết quả chi tiết](validation_{mode}.json).'])
        network.extend([title, f'{stats["so_nut"]} nút, {stats["so_canh_chay_xe"]} cạnh xe, '
                        f'{stats["so_canh_di_bo"]} cạnh đi bộ, {stats["diem_co_lap"]} điểm cô lập.',
                        f'Xem [kiểm tra liên thông](network_{mode}.json).'])
        sources.append(title)
        for record in read_json(metadata_dir(db) / 'nguon_du_lieu.json'):
            sources.append(f'**{record["TEN_NGUON"]}** — {record["GIA_DINH"]}')
        summary.extend([title, f'{len(CORE_TABLES)} bảng. SHA-256 `{item["sha256"]}`.'])
    for name, paragraphs in [('DATA_DICTIONARY', dictionary), ('DATA_QUALITY_REPORT', quality),
                             ('NETWORK_REPORT', network), ('DATA_SOURCES', sources), ('FINAL_REPORT', summary)]:
        (REPORTS / (name + '.md')).write_text('\n\n'.join(paragraphs) + '\n', encoding='utf-8')


if __name__ == '__main__':
    run()
