#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 Phira 官方 API 抓社区谱面（含音频与曲绘），按 info.txt/info.yml 落盘。

用法：
    python3 tools/fetch_community.py --pick 6            # 抓评分最高的 6 张
    python3 tools/fetch_community.py --ids 88310 202 18280

落盘结构（与已有 samples/<id>/ 一致）：
    samples/<id>/info.txt      原样保留（Name/Path/Song/Picture/Chart/Level/...）
    samples/<id>/info.yml      Phira 元数据
    samples/<id>/<key>.json    谱面
    samples/<id>/<key>.mp3     音频
    samples/<id>/<key>.jpg     曲绘

注意：
  - 必须带 User-Agent，否则 phira.5wyxi.com 会回空内容；
  - 谱面包是 zip，里面文件名是数字 key，跟着 info.txt 走，不要硬编码。
"""
import argparse
import io
import json
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
API = "https://api.phira.cn"
UA = {"User-Agent": "Mozilla/5.0 (charting-research)"}


def get_json(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=40) as resp:
        return json.load(resp)


def get_bytes(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.read()


def list_charts(pages=12, page_size=30):
    out = []
    for page in range(1, pages + 1):
        try:
            data = get_json(f"{API}/chart?page={page}&pageSize={page_size}")
        except Exception as exc:  # noqa: BLE001
            print(f"  第 {page} 页失败：{exc}")
            break
        out.extend(data.get("results") or [])
        time.sleep(0.15)
    return out


def pick_top(rows, want=6, lo=12.0, hi=17.0):
    cand = [r for r in rows
            if lo <= float(r.get("difficulty") or 0) <= hi
            and r.get("reviewed")
            and (r.get("ratingCount") or 0) >= 3]
    cand.sort(key=lambda r: -(r.get("rating") or 0))
    picked, seen = [], set()
    for r in cand:
        key = r["name"].strip().lower()
        if key in seen:          # 同名只取评分最高的那一版
            continue
        seen.add(key)
        picked.append(r)
        if len(picked) >= want:
            break
    return picked


def fetch(cid, out_root):
    meta = get_json(f"{API}/chart/{cid}")
    out = out_root / str(cid)
    out.mkdir(parents=True, exist_ok=True)
    blob = get_bytes(meta["file"])
    with zipfile.ZipFile(io.BytesIO(blob)) as zf:
        names = zf.namelist()
        if "info.txt" in names:
            (out / "info.txt").write_bytes(zf.read("info.txt"))
        if "info.yml" in names:
            (out / "info.yml").write_bytes(zf.read("info.yml"))
        for n in names:
            if n in ("info.txt", "info.yml"):
                continue
            ext = Path(n).suffix.lower()
            if ext in (".json", ".mp3", ".ogg", ".wav", ".jpg", ".png", ".jpeg"):
                (out / n).write_bytes(zf.read(n))
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "id": cid,
        "name": meta["name"],
        "charter": meta.get("charter"),
        "level": meta.get("level"),
        "difficulty": round(float(meta.get("difficulty") or 0), 2),
        "rating": round(float(meta.get("rating") or 0), 3),
        "ratingCount": meta.get("ratingCount"),
        "files": sorted(p.name for p in out.iterdir()),
        "size_mb": round(sum(p.stat().st_size for p in out.iterdir()) / 1048576, 2),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", nargs="*", default=None)
    ap.add_argument("--pick", type=int, default=0)
    ap.add_argument("--pages", type=int, default=12)
    ap.add_argument("--lo", type=float, default=12.0)
    ap.add_argument("--hi", type=float, default=17.0)
    ap.add_argument("--out", default=str(ROOT / "samples"))
    args = ap.parse_args()

    out_root = Path(args.out)
    ids = args.ids or []
    if args.pick:
        print(f"拉取 {args.pages} 页列表…")
        rows = list_charts(args.pages)
        print(f"  共 {len(rows)} 条")
        picked = pick_top(rows, args.pick, args.lo, args.hi)
        for r in picked:
            print(f"  选中 {r['id']} {r['name']} ({r['level']}) rating={round(float(r.get('rating') or 0), 3)}")
        ids = [r["id"] for r in picked]

    done = []
    for cid in ids:
        try:
            info = fetch(cid, out_root)
            print(json.dumps(info, ensure_ascii=False))
            done.append(info)
        except Exception as exc:  # noqa: BLE001
            print(f"!! {cid} 失败：{type(exc).__name__}: {exc}")
    (ROOT / "samples" / "new-fetched.json").write_text(
        json.dumps(done, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()