#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从社区谱里挖"判定线动作词汇表"，而不是只看截图。

回答四个问题：
  1. 一条线一次动作有多大/多久？（旋转、位移、透明度、速度）
  2. 同一时刻有多少条线在动？舞台是靠几条线撑起来的？
  3. 带音符的线在空间上是否构成图形（圆/多边形）？半径和角间距有多规整？
  4. 音符在线上如何分布（同一 x 反复 / 沿线滑动 / 跨线跳）？

用法：
    python3 tools/mine_moves.py samples/*/  -o frames/moves.json
    python3 tools/mine_moves.py samples/87917/
"""
import argparse
import json
import math
import os
import sys

EVENT_KEYS = ("rotateEvents", "moveXEvents", "moveYEvents", "alphaEvents", "speedEvents")


def bt(value):
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, list) and len(value) == 3:
        return value[0] + value[1] / value[2]
    return 0.0


def iter_layers(line):
    """产出 (layer_index, layer_dict)；跳过 null 槽位。"""
    for index, layer in enumerate(line.get("eventLayers") or []):
        if isinstance(layer, dict):
            yield index, layer


def sample(events, beat, default=0.0):
    """线性求值（easing 对几何判断影响很小，这里只求"位置大约在哪"）。"""
    if not events:
        return default
    value = default
    for ev in events:
        t0, t1 = bt(ev.get("startTime")), bt(ev.get("endTime"))
        if beat < t0:
            break
        if t1 <= t0:
            value = float(ev.get("end", ev.get("start", value)))
            continue
        if beat <= t1:
            s, e = float(ev.get("start", value)), float(ev.get("end", value))
            k = (beat - t0) / (t1 - t0)
            return s + (e - s) * k
        value = float(ev.get("end", value))
    return value


def gestures(layer, key):
    """把一串事件转成"动作"：delta 幅度、持续拍数、速度。"""
    out = []
    for ev in layer.get(key) or []:
        t0, t1 = bt(ev.get("startTime")), bt(ev.get("endTime"))
        if t1 - t0 <= 1e-6:
            continue
        s, e = float(ev.get("start", 0)), float(ev.get("end", 0))
        out.append({"t0": t0, "t1": t1, "dur": t1 - t0, "from": s, "to": e,
                    "delta": e - s, "rate": (e - s) / (t1 - t0)})
    return out


def percentile(values, q):
    if not values:
        return 0.0
    s = sorted(values)
    idx = min(len(s) - 1, max(0, int(round(q * (len(s) - 1)))))
    return s[idx]


def mine(path):
    chart = json.load(open(path, encoding="utf-8"))
    lines = [ln for ln in chart.get("judgeLineList") or [] if isinstance(ln, dict)]
    bpm = float((chart.get("BPMList") or [{"bpm": 120}])[0]["bpm"])
    end_beat = max([bt(n["startTime"]) for ln in lines for n in ln.get("notes") or []] or [0])

    rot, mov, spd, alp = [], [], [], []
    rotate_lines = set()
    speed_trick = 0
    alpha_flash = 0
    for index, line in enumerate(lines):
        main = dict(iter_layers(line)).get(0, {})
        rot += gestures(main, "rotateEvents")
        mov += gestures(main, "moveXEvents") + gestures(main, "moveYEvents")
        spd += gestures(main, "speedEvents")
        alp += gestures(main, "alphaEvents")
        if gestures(main, "rotateEvents"):
            rotate_lines.add(index)
        for g in gestures(main, "speedEvents"):
            if abs(g["from"]) > 500 or abs(g["to"]) > 500:
                speed_trick += 1
        for g in gestures(main, "alphaEvents"):
            if g["dur"] <= 1.0 and g["to"] < g["from"]:
                alpha_flash += 1

    # ---- 并发：每拍有多少条线在旋转/位移 ----
    step = 0.5
    concurrency = []
    b = 0.0
    while b < end_beat:
        moving = 0
        for line in lines:
            main = dict(iter_layers(line)).get(0, {})
            for key in ("rotateEvents", "moveXEvents", "moveYEvents"):
                for ev in main.get(key) or []:
                    if bt(ev["startTime"]) <= b < bt(ev["endTime"]):
                        moving += 1
                        break
                else:
                    continue
                break
        concurrency.append(moving)
        b += step

    # ---- 带音符的线在空间上是否成图形 ----
    note_lines = [i for i, ln in enumerate(lines) if ln.get("notes")]
    shapes = []
    for window_start in range(0, max(1, int(end_beat)), 8):
        poses = []
        for index in note_lines:
            line = lines[index]
            main = dict(iter_layers(line)).get(0, {})
            x = sample(main.get("moveXEvents"), window_start)
            y = sample(main.get("moveYEvents"), window_start)
            if abs(x) < 1e-6 and abs(y) < 1e-6:
                continue
            poses.append((x, y))
        if len(poses) < 3:
            continue
        r = [math.hypot(x, y) for x, y in poses]
        mean_r = sum(r) / len(r)
        spread = (max(r) - min(r)) / mean_r if mean_r else 1.0
        angs = sorted(math.degrees(math.atan2(y, x)) % 360 for x, y in poses)
        gaps = [angs[i + 1] - angs[i] for i in range(len(angs) - 1)]
        gaps.append(360 - (angs[-1] - angs[0]))
        shapes.append({"beat": window_start, "n": len(poses), "radius": round(mean_r, 1),
                       "radius_spread": round(spread, 3),
                       "gap_min": round(min(gaps), 1), "gap_max": round(max(gaps), 1)})

    # ---- 音符在线上怎么走 ----
    per_line_notes, distinct_x, note_types = [], [], {1: 0, 2: 0, 3: 0, 4: 0}
    for index in note_lines:
        notes = lines[index]["notes"]
        per_line_notes.append(len(notes))
        xs = {round(float(n.get("positionX", 0)), 1) for n in notes}
        distinct_x.append(len(xs))
        for n in notes:
            note_types[n.get("type", 1)] = note_types.get(n.get("type", 1), 0) + 1

    def summary(gs, key):
        vals = [abs(g[key]) for g in gs]
        return {"n": len(gs), "p50": round(percentile(vals, .5), 2),
                "p90": round(percentile(vals, .9), 2), "max": round(max(vals), 2) if vals else 0}

    return {
        "file": os.path.basename(path),
        "bpm": bpm,
        "beats": round(end_beat, 1),
        "lines": len(lines),
        "lines_with_notes": len(note_lines),
        "notes": sum(note_types.values()),
        "note_types": note_types,
        "rotate": {"lines_used": len(rotate_lines), **summary(rot, "delta")},
        "rotate_rate": summary(rot, "rate"),
        "move": summary(mov, "delta"),
        "speed": {"n": len(spd), "instant_tricks": speed_trick,
                  "p50": round(percentile([abs(g["from"]) for g in spd], .5), 2)},
        "alpha": {"n": len(alp), "flashes": alpha_flash},
        "concurrency": {"p50": percentile(concurrency, .5), "p90": percentile(concurrency, .9),
                        "max": max(concurrency) if concurrency else 0},
        "notes_per_line": {"p50": percentile(per_line_notes, .5),
                           "max": max(per_line_notes) if per_line_notes else 0},
        "distinct_x_per_line": {"p50": percentile(distinct_x, .5),
                                "max": max(distinct_x) if distinct_x else 0},
        "shape_windows": shapes,
        "regular_shape_ratio": round(sum(1 for s in shapes if s["radius_spread"] < .25) / len(shapes), 3) if shapes else 0,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("-o", "--out", default="")
    args = ap.parse_args()

    files = []
    for p in args.paths:
        if os.path.isdir(p):
            for name in sorted(os.listdir(p)):
                if name.endswith(".json") and name not in ("extra.json", "analysis.json", "render-window.json"):
                    full = os.path.join(p, name)
                    try:
                        data = json.load(open(full, encoding="utf-8"))
                    except Exception:
                        continue
                    if isinstance(data, dict) and "judgeLineList" in data:
                        files.append(full)
                        break
        else:
            files.append(p)

    results = [mine(f) for f in files]
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        json.dump(results, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for r in results:
        print(f"{r['file'][:22]:22s} lines={r['lines']:3d} withNotes={r['lines_with_notes']:3d} "
              f"notes={r['notes']:5d} rotLines={r['rotate']['lines_used']:3d} "
              f"rotΔp50={r['rotate']['p50']:6.1f} p90={r['rotate']['p90']:7.1f} "
              f"moveΔp50={r['move']['p50']:7.1f} flash={r['alpha']['flashes']:3d} "
              f"conc p50/p90={r['concurrency']['p50']:4.1f}/{r['concurrency']['p90']:5.1f} "
              f"shape={r['regular_shape_ratio']}")


if __name__ == "__main__":
    main()