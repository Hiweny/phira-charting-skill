#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用新的编排引擎（perform.py + stage.py 父线模式）批量重建十张研究谱。

与 `build-onset-batch.py` 的区别：
  - 那个走的是旧生成器（formations/patterns 直接铺线铺音符）
  - 这个走 `perform.build()`：乐句 → 镜像图形家族（父线驱动）→ 主载线落音符

输出到 charts/Stage-<id>/，并写一份 charts/stage-batch-summary.json 记录
每首的线数、音符数、事件数、同屏亮线数、镜像率、同步与双押。
"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = Path(__file__).resolve().parent
sys.path.insert(0, str(SKILL))

import perform  # noqa: E402

PROJECTS = [
    ("78646", "Own-78646-v2", "瑠璃色"),
    ("86597", "Own-86597-v2", "MOTTAI"),
    ("87516", "Own-87516-v2", "MOTAGEM NADA TROPICA"),
    ("87651", "Own-87651-v2", "Colourful Snow Magic"),
    ("87917", "Own-87917-v2", "モニタリング"),
    ("88074", "Own-88074-v2", "こんなはずじゃなくて"),
    ("88137", "Own-88137-v2", "地区 Shangri-LA"),
    ("88254", "Own-88254-v2", "泡沫"),
    ("88258", "Own-88258-v2", "遗失的心跳"),
    ("BlindingLights", "Own-BlindingLights-v2", "Blinding Lights"),
]


def bt(v):
    return v[0] + v[1] / v[2]


def value_at(events, beat, default=0.0):
    last = None
    for e in events or []:
        if bt(e["startTime"]) <= beat + 1e-9:
            last = e
        else:
            break
    if last is None:
        return default
    s, t = bt(last["startTime"]), bt(last["endTime"])
    if t <= s + 1e-9:
        return last["end"]
    k = min(1.0, max(0.0, (beat - s) / (t - s)))
    return last["start"] + (last["end"] - last["start"]) * k


def scene_stats(chart_json, samples=200):
    """同屏亮线数与镜像配对率：与社区谱用同一把尺子。

    取样点要够密（200 个），只看 6 个点会全部落在某一句里，
    得出"整曲只有 1 条线"的假结论。
    """
    c = json.load(open(chart_json, encoding="utf-8"))
    bpm = c["BPMList"][0]["bpm"]
    # 曲长取所有通道里最晚的事件结尾（只看 alpha 会被最早熄灭的那条线骗到）
    last = 0.0
    for line in c["judgeLineList"]:
        for layer in line.get("eventLayers") or []:
            for k, v in layer.items():
                if k.endswith("Events") and isinstance(v, list) and v:
                    last = max(last, bt(v[-1]["endTime"]))
        for k, v in (line.get("extended") or {}).items():
            if isinstance(v, list) and v:
                last = max(last, bt(v[-1]["endTime"]))
    total = last
    lit_all, mirror_all = [], []
    for i in range(samples):
        beat = total * (i + 1) / (samples + 1)
        xs = [round(value_at(l["eventLayers"][0].get("moveXEvents"), beat))
              for l in c["judgeLineList"]
              if value_at(l["eventLayers"][0].get("alphaEvents"), beat, 0) > 5]
        lit_all.append(len(xs))
        if xs:
            paired = sum(1 for x in xs if any(abs(x + y) < 25 and abs(x) > 25 for y in xs))
            mirror_all.append(paired / len(xs))
    return {
        "lit_median": sorted(lit_all)[len(lit_all) // 2],
        "mirror_median": round(sorted(mirror_all)[len(mirror_all) // 2], 2) if mirror_all else 0,
    }


def build_one(cid, project, name):
    src = ROOT / "charts" / project
    out = ROOT / "charts" / f"Stage-{cid}"
    out.mkdir(parents=True, exist_ok=True)
    for f in ("song.mp3", "song.ogg", "song.wav", "bg.png", "illustration.jpg", "line-short.png"):
        p = src / f
        if p.exists() and not (out / f).exists():
            os.link(p, out / f) if False else __import__("shutil").copy2(p, out / f)

    analysis = json.load(open(src / "analysis.json", encoding="utf-8"))
    bpm = round(float(analysis["bpm"].get("static") or analysis["bpm"]["detected"]), 2)
    chart = perform.build(analysis, bpm, name, "IN 14")
    chart.save(out / "chart.json")
    chart.save_info(out / "info.yml")

    # 交付要求：format=rpe、曲绘用 jpg、歌曲文件名要对得上
    info = (out / "info.yml").read_text(encoding="utf-8")
    info = info.replace("format: null", "format: rpe").replace("illustration.png", "illustration.jpg")
    (out / "info.yml").write_text(info, encoding="utf-8")

    data = json.load(open(out / "chart.json", encoding="utf-8"))
    events = 0
    for line in data["judgeLineList"]:
        for layer in line.get("eventLayers") or []:
            for k, v in layer.items():
                if k.endswith("Events") and isinstance(v, list):
                    events += len(v)
        for k, v in (line.get("extended") or {}).items():
            if isinstance(v, list):
                events += len(v)

    subprocess.run([sys.executable, str(SKILL / "validate_chart.py"), str(out)],
                   check=False, stdout=subprocess.DEVNULL)
    sync_json = out / "sync.json"
    with open(sync_json, "w", encoding="utf-8") as f:
        subprocess.run([sys.executable, str(SKILL / "sync_check.py"), str(out / "chart.json"),
                        "--audio", str(out / "song.mp3"), "--bpm", str(bpm), "--json"],
                       check=False, stdout=f)
    sync = json.load(open(sync_json, encoding="utf-8"))
    return {
        "id": cid,
        "name": name,
        "bpm": bpm,
        "lines": len(data["judgeLineList"]),
        "parented": sum(1 for l in data["judgeLineList"] if l.get("father", -1) >= 0),
        "notes": sum(len(l.get("notes") or []) for l in data["judgeLineList"]),
        "events": events,
        "shapes": chart.stats_extra.get("shapes"),
        "doubles": chart.stats_extra.get("doubles"),
        "sync40": sync.get("sync_under40_pct"),
        "dual_on_beat": sync.get("dual_on_beat_pct"),
        "fails": sync.get("fails"),
        "warns": sync.get("warns"),
        **scene_stats(out / "chart.json"),
    }


def main():
    rows = []
    for cid, project, name in PROJECTS:
        try:
            row = build_one(cid, project, name)
            rows.append(row)
            print(json.dumps(row, ensure_ascii=False), flush=True)
        except Exception as exc:  # noqa: BLE001
            rows.append({"id": cid, "error": f"{type(exc).__name__}: {exc}"})
            print(f"!! {cid} {exc}", flush=True)
    (ROOT / "charts" / "stage-batch-summary.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()