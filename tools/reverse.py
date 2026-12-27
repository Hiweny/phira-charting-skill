#!/usr/bin/env python3
"""reverse.py —— 社区谱逆推器：把一张现成谱拆成"可复刻的配方"。

输出两样东西：
  1. 每条判定线的"职责画像"（有没有 note、什么时候亮、怎么动、动多快）
  2. 按乐句切分的"谁在接音符"，用来判断换线是段落级还是刻级

用法：
  python3 tools/reverse.py samples/80383 --bpm 174
"""
import json, math, sys, argparse, pathlib
import yaml


def load(cid_dir):
    d = pathlib.Path(cid_dir)
    info = yaml.safe_load(open(d / "info.yml", encoding="utf-8"))
    return json.load(open(d / info["chart"], encoding="utf-8"))


def bt(v):
    return v[0] + v[1] / v[2]


def sample(events, t, default=0.0):
    """按秒取事件值；RPE 事件是连续插值的，间隙里取上一条的 end。"""
    last = default
    for e in events:
        s = bt(e["startTime"])
        if s > t:
            return last
        d = e["endTime"][0] if isinstance(e["endTime"], list) else e["endTime"]
        # endTime 是 [x, y, z] 形式：秒
        d = bt(e["endTime"]) - s
        if t <= s + d + 1e-9:
            k = (t - s) / max(1e-6, d)
            return e["start"] + (e["end"] - e["start"]) * k
        last = e["end"]
    return last


def dominant_period(series, dt):
    """粗糙自相关找主周期（秒）。series 是等间隔采样。"""
    n = len(series)
    if n < 8:
        return None
    m = sum(series) / n
    xs = [v - m for v in series]
    best, bl = 0.0, None
    for lag in range(2, min(n // 2, 200)):
        num = sum(xs[i] * xs[i + lag] for i in range(n - lag))
        den = math.sqrt(sum(xs[i] ** 2 for i in range(n - lag)) * sum(xs[i + lag] ** 2 for i in range(n - lag))) or 1
        c = num / den
        if c > best:
            best, bl = c, lag
    return (round(bl * dt, 2), round(best, 2)) if bl else None


def profile(chart, bpm, dt=0.25):
    total = bt(chart["judgeLineList"][0]["eventLayers"][0]["alphaEvents"][-1]["endTime"]) if chart["judgeLineList"][0]["eventLayers"][0]["alphaEvents"] else 180
    total = max(total, 1.0)
    ts = [i * dt for i in range(int(total / dt))]
    rows = []
    for i, l in enumerate(chart["judgeLineList"]):
        lay = l["eventLayers"][0]
        notes = l.get("notes") or []
        rot = [sample(lay["rotateEvents"], t) for t in ts]
        my = [sample(lay["moveYEvents"], t) for t in ts]
        mx = [sample(lay["moveXEvents"], t) for t in ts]
        al = [sample(lay["alphaEvents"], t) for t in ts]
        sp = [sample(lay["speedEvents"], t, 1.0) for t in ts]
        types = {}
        for n in notes:
            k = {1: "tap", 2: "drag", 3: "hold", 4: "flick"}.get(n.get("type"), str(n.get("type")))
            types[k] = types.get(k, 0) + 1
        xs = [n["positionX"] for n in notes]
        rows.append({
            "line": i,
            "notes": len(notes),
            "types": types,
            "t_span": [round(min(bt(n["startTime"]) for n in notes), 1), round(max(bt(n["startTime"]) for n in notes), 1)] if notes else None,
            "alpha": [round(min(al)), round(max(al)), round(sum(al) / len(al))],
            "rot": [round(min(rot), 1), round(max(rot), 1), dominant_period(rot, dt)],
            "moveY": [round(min(my), 1), round(max(my), 1), dominant_period(my, dt)],
            "moveX": [round(min(mx), 1), round(max(mx), 1), dominant_period(mx, dt)],
            "speed": sorted({round(v, 1) for v in sp})[:6],
            "x_span": [round(min(xs), 0), round(max(xs), 0)] if xs else None,
            "x_unique": len({round(x / 10) for x in xs}) if xs else 0,
            "texture": l.get("Texture"),
        })
    return rows


def carrier_timeline(chart, bpm, bar=4.0):
    """按小节看谁在接音符：判断换线粒度。"""
    beats_per_bar = 4
    sec_per_bar = beats_per_bar * 60.0 / bpm
    out = {}
    for i, l in enumerate(chart["judgeLineList"]):
        for n in (l.get("notes") or []):
            b = int(bt(n["startTime"]) / sec_per_bar)
            out.setdefault(b, {}).setdefault(i, 0)
            out[b][i] += 1
    return out, sec_per_bar


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sample")
    ap.add_argument("--bpm", type=float, required=True)
    a = ap.parse_args()
    ch = load(a.sample)
    rows = profile(ch, a.bpm)
    print(f"# {a.sample} 逆推画像  bpm={a.bpm}")
    print("\n| 线 | 音符 | 类型 | 时间跨度 | alpha(min/max/avg) | 旋转(min/max/主周期) | Y(min/max/周期) | X(min/max/周期) | 流速 | x 跨度 | x 离散度 | 纹理 |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        print(f"| {r['line']} | {r['notes']} | {r['types'] or '-'} | {r['t_span'] or '-'} | {r['alpha']} | {r['rot']} | {r['moveY']} | {r['moveX']} | {r['speed']} | {r['x_span'] or '-'} | {r['x_unique']} | {r['texture']} |")
    tl, spb = carrier_timeline(ch, a.bpm)
    print(f"\n## 换线粒度（每小节 {spb:.2f}s）")
    multi = sum(1 for v in tl.values() if len(v) > 1)
    print(f"有音符的小节 {len(tl)}，其中两条以上线同时接 {multi} ({multi/max(1,len(tl)):.0%})")


if __name__ == "__main__":
    main()
