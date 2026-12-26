"""按"结构分析 + 几何积木"批量产谱：给定音频分析结果，生成一张多线演出谱。

用法：
    python3 tools/build_from_song.py --analysis analysis.json --song "x.mp3" \
        --name "曲子名" --level "IN 13" --out ../charts/xxx --style starburst

风格预设：
    starburst  副歌星芒 + 边框 + 主线密集
    orbit      主歌公转 + 副歌扫线
    rose       尾声玫瑰线
"""

import argparse
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "phira-charting-skill", "tools"))

from chart_builder import Chart, event  # noqa: E402
from chartlib import lane, smooth_jumps  # noqa: E402
import geometry as geo  # noqa: E402


def beat_at(seconds, bpm):
    return seconds * bpm / 60.0


def sections_from(analysis, bpm):
    bounds = analysis["structure"]["boundaries"]
    out = []
    for index, (start, end) in enumerate(bounds):
        out.append((f"S{index}", beat_at(start, bpm), beat_at(end, bpm)))
    return out


def build(args):
    analysis = json.load(open(args.analysis, encoding="utf-8"))
    bpm = round(analysis["bpm"]["detected"], 2)
    duration = analysis["duration_seconds"]
    sections = sections_from(analysis, bpm)
    total = beat_at(duration, bpm)

    chart = Chart(bpm=bpm, song=args.song, name=args.name, charter="雨檐",
                  level=args.level, difficulty=float(args.level.split()[-1]), duration=duration)
    chart.meta["background"] = "illustration.jpg"
    chart.meta["illustration"] = "illustration.jpg"

    main = chart.add_line("Main", group=0)
    # speed 用社区默认值 10（屏高/拍），实测在编辑器里能正常下坠。
    main.speed([event(0, 1.0, 10.0, 10.0)])
    main.movey([event(0, 1.0, 0, 0)])
    main.rotate([event(0, 1.0, 0, 0)])
    main.alpha([event(0, 1.0, 255, 255)])
    for note in main.notes:
        pass

    rays = [chart.add_line(f"Ray{i:02d}", group=chart.add_group("Rays")) for i in range(12)]
    frame = [chart.add_line(f"Frame{i}", group=chart.add_group("Frame")) for i in range(4)]
    orbits = [chart.add_line(f"Orbit{i}", group=chart.add_group("Orbit")) for i in range(2)]
    curve = chart.add_line("Curve", group=chart.add_group("Curve"))
    for line in rays + frame + orbits + [curve]:
        geo.spawn(line, 0)
        line.alpha([event(0, 0.01, 0, 0)])

    geo.build_frame(frame, center=(-300, 60), size=280, beat=0)
    for line in frame:
        geo.pulse(line, 0, total, period=8, peak=90)

    # 每个段落按自己的能量选演出：高能段星芒，低能段公转
    for index, (name, start, end) in enumerate(sections):
        span = max(1.0, end - start)
        high = span > 20 and index % 2 == 1
        if high:
            beats = [b for b in range(int(start), int(end), 4)]
            geo.starburst(rays, start, beats, duration=0.45, alpha=170)
            geo.sweep(orbits[0], start, start + 4, -60, 60)
        else:
            geo.orbit(orbits[0], start, end, cx=-120, cy=40, radius=280, samples=32, turns=2)
        # 主线音符：高能段 1/4，低能段 1/2 或 1 拍
        step = 0.25 if high else (0.5 if span > 12 else 1.0)
        i = 0
        b = start
        while b < end - 1e-6:
            if step <= 0.25 and abs(b - round(b)) < 1e-6 and int(round(b)) % 4 == 0:
                main.tap(b, -184)
                main.tap(b, 184)
            elif i % 8 == 7 and step >= 0.5:
                main.flick(b, lane(i + 2))
            elif i % 32 == 24:
                main.hold(b, b + 1.0, lane(i))
                b += 1.0
                i += 1
                continue
            else:
                main.tap(b, lane(i))
            i += 1
            b += step

    if args.style == "rose":
        geo.rose(curve, max(0, total - 40), total, radius=300, petals=5, samples=96)
    else:
        geo.lissajous(curve, total * 0.55, total * 0.55 + 8, ax=320, ay=220, fx=3, fy=2, samples=64)

    smooth_jumps(chart)
    # RPE 默认可见时间是 0.0；0 会按"0 秒可见"渲染成一片方块/白点，统一补 999999
    for line in chart.lines:
        for note in line.notes:
            note["visibleTime"] = 999999
            note["size"] = 0.5 if line is not main else 1
            note["alpha"] = 255
            note["speed"] = 1
    return chart


def fix_info(path, song):
    text = open(path, encoding="utf-8").read()
    text = text.replace("format: null", "format: rpe").replace("aspectRatio: 1.0", "aspectRatio: 1.7777778")
    text = text.replace("illustration: illustration.png", "illustration: illustration.jpg")
    open(path, "w", encoding="utf-8").write(text)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--analysis", required=True)
    parser.add_argument("--song", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--level", default="IN 13")
    parser.add_argument("--out", required=True)
    parser.add_argument("--style", default="starburst")
    args = parser.parse_args()

    chart = build(args)
    os.makedirs(args.out, exist_ok=True)
    chart.save(os.path.join(args.out, "chart.json"))
    info = os.path.join(args.out, "info.yml")
    chart.save_info(info)
    fix_info(info, args.song)
    print("lines", len(chart.lines), "notes", sum(len(line.notes) for line in chart.lines), "out", args.out)


if __name__ == "__main__":
    main()