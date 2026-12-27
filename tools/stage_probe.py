#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""在给定秒数上读出"哪些判定线亮着、在哪、朝哪、多长"。

用途：把渲染视频里看到的画面和谱面数据对上，避免"看起来乱但不知道是谁在乱"。
RPE 的事件语义是"取最后一个 startTime <= t 的事件，再在它的区间里插值"，
不是"取第一个包住 t 的事件"——这个区别会让整张谱的判断完全反过来。
"""
import argparse
import json
import math
import sys


def bt(value):
    return value[0] + value[1] / value[2]


def value_at(events, beat, default=0.0):
    last = None
    for event in events or []:
        if bt(event["startTime"]) <= beat + 1e-9:
            last = event
        else:
            break
    if last is None:
        return default
    start, end = bt(last["startTime"]), bt(last["endTime"])
    if end <= start + 1e-9:
        return float(last["end"])
    k = min(1.0, max(0.0, (beat - start) / (end - start)))
    return float(last["start"]) + (float(last["end"]) - float(last["start"])) * k


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("chart")
    ap.add_argument("seconds", nargs="+", type=float)
    ap.add_argument("--min-alpha", type=float, default=4.0)
    args = ap.parse_args()

    chart = json.load(open(args.chart, encoding="utf-8"))
    bpm = float(chart["BPMList"][0]["bpm"])
    for seconds in args.seconds:
        beat = seconds * bpm / 60.0
        print(f"\n== {seconds:.2f}s  beat {beat:.1f}")
        rows = []
        for line in chart["judgeLineList"]:
            layer = (line.get("eventLayers") or [{}])[0] or {}
            alpha = value_at(layer.get("alphaEvents"), beat, 0.0)
            if alpha < args.min_alpha:
                continue
            x = value_at(layer.get("moveXEvents"), beat)
            y = value_at(layer.get("moveYEvents"), beat)
            rot = value_at(layer.get("rotateEvents"), beat)
            scale = value_at((line.get("extended") or {}).get("scaleXEvents"), beat, 1.0)
            rows.append((line.get("Name", "?"), alpha, x, y, rot, scale,
                         math.hypot(x, y)))
        rows.sort(key=lambda r: -r[1])
        print(f"{len(rows)} lines lit")
        for name, alpha, x, y, rot, scale, radius in rows:
            print(f"  {name:14s} a={alpha:5.0f} x={x:7.1f} y={y:7.1f} rot={rot:6.1f} "
                  f"scale={scale:.3f} len={scale * 6800:6.0f} r={radius:6.0f}")


if __name__ == "__main__":
    sys.exit(main())