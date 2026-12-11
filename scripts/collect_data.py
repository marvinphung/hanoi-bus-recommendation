"""Thu thập & lưu đệm dữ liệu nguồn (GTFS World Bank, OSM).

- Thử từng URL ứng viên theo thứ tự ưu tiên với timeout, số lần thử giới hạn và backoff.
- Lưu nhật ký mọi lần thử (thành công/thất bại kèm lý do) vào data/metadata/source_attempts.json.
- Dữ liệu thô là bất biến: nếu đã có trong cache thì không tải lại (trừ khi --refresh).
- Chế độ --offline chỉ kiểm tra cache cục bộ (sha256) và không truy cập mạng.
"""
from __future__ import annotations

import argparse
import gzip
import io
import shutil
import time
import zipfile
from pathlib import Path

import requests

from common import METADATA, RAW, ROOT, get_logger, load_yaml, now_iso, read_json, rel, sha256_file, write_json

log = get_logger("collect")
ATTEMPTS = METADATA / "source_attempts.json"
RAW_MANIFEST = RAW / "RAW_MANIFEST.json"


def _get(url: str, http: dict) -> bytes:
    last = None
    for i in range(http["max_retries"] + 1):
        try:
            r = requests.get(url, timeout=http["timeout_seconds"], headers={"User-Agent": http["user_agent"]})
            if r.status_code == 200 and r.content:
                return r.content
            last = f"HTTP {r.status_code}"
            if r.status_code in (401, 402, 403, 404):
                break                                       # không thử lại lỗi quyền/không tồn tại
        except requests.RequestException as e:            # mạng bị chặn, timeout, ...
            last = f"{type(e).__name__}: {str(e)[:160]}"
        time.sleep(http["backoff_seconds"] * (i + 1))
    raise RuntimeError(last or "không rõ lỗi")


def _extract_zip(content: bytes, files: list[str], dest: Path) -> list[str]:
    z = zipfile.ZipFile(io.BytesIO(content))
    names = {Path(n).name: n for n in z.namelist() if not n.endswith("/")}
    missing = [f for f in files if f not in names]
    if missing:
        raise RuntimeError(f"zip thiếu tệp bắt buộc {missing}")
    dest.mkdir(parents=True, exist_ok=True)
    got = []
    for base, full in names.items():
        if base.endswith(".txt"):
            (dest / base).write_bytes(z.read(full))
            got.append(base)
    return got


def fetch_feed(feed: dict, http: dict, refresh: bool, attempts: list) -> dict:
    dest = ROOT / feed["local_dir"]
    if not refresh and all((dest / f).exists() for f in feed["files"]):
        log.info("%s: dùng bản cache %s", feed["key"], rel(dest))
        return {"status": "cached", "local_dir": rel(dest)}
    for cand in feed["candidates"]:
        url = cand.get("url") or cand.get("base_url")
        rec = {"source_key": feed["key"], "url": url, "kind": cand["kind"], "note": cand.get("note"), "time": now_iso()}
        try:
            tmp = dest.with_name(dest.name + ".partial")
            shutil.rmtree(tmp, ignore_errors=True)
            if cand["kind"] == "zip":
                content = _get(url, http)
                got = _extract_zip(content, feed["files"], tmp)
                rec["sha256_zip"] = __import__("hashlib").sha256(content).hexdigest()
            else:
                tmp.mkdir(parents=True)
                got = []
                for f in feed["files"]:
                    (tmp / f).write_bytes(_get(cand["base_url"] + f, http))
                    got.append(f)
            shutil.rmtree(dest, ignore_errors=True)
            tmp.rename(dest)                                  # ghi nguyên tử
            rec.update(status="downloaded", files=got)
            attempts.append(rec)
            log.info("%s: tải thành công từ %s", feed["key"], url)
            return {"status": "downloaded", "url": url, "local_dir": rel(dest)}
        except Exception as e:                               # noqa: BLE001 – ghi lại mọi lý do thất bại
            rec.update(status="inaccessible", reason=str(e))
            attempts.append(rec)
            log.warning("%s: thất bại %s (%s)", feed["key"], url, e)
    return {"status": "unavailable"}


def fetch_osm(osm: dict, http: dict, refresh: bool, attempts: list) -> dict:
    dest = ROOT / osm["local_dir"]
    dest.mkdir(parents=True, exist_ok=True)
    ok = 0
    for f in osm["files"]:
        out = dest / (f + ".gz")
        if out.exists() and not refresh:
            ok += 1
            continue
        url = osm["base_url"] + f
        rec = {"source_key": osm["key"], "url": url, "kind": "file", "time": now_iso()}
        try:
            content = _get(url, http)
            with gzip.open(out.with_suffix(".tmp"), "wb", compresslevel=6) as g:
                g.write(content)
            out.with_suffix(".tmp").replace(out)
            rec["status"] = "downloaded"
            ok += 1
        except Exception as e:                               # noqa: BLE001
            rec.update(status="inaccessible", reason=str(e))
        attempts.append(rec)
    # Thử truy cập Overpass trực tiếp (chỉ để ghi nhận khả năng truy cập, không phụ thuộc)
    if refresh or not ATTEMPTS.exists():
        rec = {"source_key": "overpass_live", "url": osm["overpass_live_endpoint"], "kind": "probe", "time": now_iso()}
        try:
            _get(osm["overpass_live_endpoint"].replace("interpreter", "status"), {**http, "max_retries": 0})
            rec["status"] = "reachable"
        except Exception as e:                               # noqa: BLE001
            rec.update(status="inaccessible", reason=str(e))
        attempts.append(rec)
    return {"status": "cached" if ok == len(osm["files"]) else ("partial" if ok else "unavailable"),
            "local_dir": rel(dest), "files_ok": ok}


def probe_other(cfg: dict, http: dict, attempts: list):
    for s in cfg.get("other_sources_checked", []):
        rec = {"source_key": s["name"], "url": s["url"], "kind": "probe", "time": now_iso()}
        try:
            _get(s["url"], {**http, "max_retries": 0, "timeout_seconds": 20})
            rec["status"] = "reachable"
        except Exception as e:                               # noqa: BLE001
            rec.update(status="inaccessible", reason=str(e))
        attempts.append(rec)


def write_raw_manifest():
    entries = []
    for p in sorted(RAW.rglob("*")):
        if p.is_file() and p.name != RAW_MANIFEST.name:
            entries.append({"path": rel(p), "bytes": p.stat().st_size, "sha256": sha256_file(p)})
    write_json(RAW_MANIFEST, {"generated": now_iso(), "files": entries})


def verify_offline() -> dict:
    if not RAW_MANIFEST.exists():
        return {"ok": False, "reason": "không có RAW_MANIFEST.json"}
    man = read_json(RAW_MANIFEST)
    bad = [e["path"] for e in man["files"] if not (ROOT / e["path"]).exists() or sha256_file(ROOT / e["path"]) != e["sha256"]]
    return {"ok": not bad, "mismatch_or_missing": bad, "n_files": len(man["files"])}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--offline", action="store_true", help="không truy cập mạng; chỉ kiểm tra cache")
    ap.add_argument("--refresh", action="store_true", help="bỏ qua cache và tải lại")
    ap.add_argument("--probe", action="store_true", help="thử truy cập cả các nguồn tham khảo khác")
    a = ap.parse_args(argv)
    cfg = load_yaml("data_sources.yaml")
    if a.offline:
        res = verify_offline()
        log.info("Kiểm tra cache offline: %s", res)
        return res
    attempts = read_json(ATTEMPTS)["attempts"] if ATTEMPTS.exists() and not a.refresh else []
    results = {f["key"]: fetch_feed(f, cfg["http"], a.refresh, attempts) for f in cfg["gtfs_feeds"]}
    results[cfg["osm"]["key"]] = fetch_osm(cfg["osm"], cfg["http"], a.refresh, attempts)
    if a.probe:
        probe_other(cfg, cfg["http"], attempts)
    write_json(ATTEMPTS, {"updated": now_iso(), "attempts": attempts})
    write_raw_manifest()
    write_json(METADATA / "collect_status.json", {"updated": now_iso(), "results": results})
    return results


if __name__ == "__main__":
    main()
