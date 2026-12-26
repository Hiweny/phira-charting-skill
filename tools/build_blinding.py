"""Blinding Lights — IN 12（86 BPM，200 秒）。

结构（秒 → 拍，86 BPM 下 1 拍 = 0.6977s）：
  0–11 intro / 11–58 verse / 58–62 pre / 62–159 chorus / 159–185 break+chorus2 / 185–200 outro
手法：
  verse  单线跳位（每拍一个，句尾留白）
  chorus 双押和弦 + 8 分短串，BPM 低所以可以放 1/2 拍
  break  抽空 + Hold
"""

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.dirname(__file__))

from chart_builder import Chart, event  # noqa: E402
from chartlib import lane, smooth_jumps, frange  # noqa: E402

BPM = 86.0
DURATION = 200.05
OFFSET_MS = 0

SECTIONS = [
    ("intro", 0, 16),
    ("verse", 16, 83),
    ("pre", 83, 89),
    ("chorus", 89, 228),
    ("break", 228, 245),
    ("chorus2", 245, 266),
    ("outro", 266, 287),
]


def build():
    chart = Chart(
        bpm=BPM,
        song="Blinding Lights.mp3",
        name="Blinding Lights",
        charter="雨檐",
        level="IN 12",
        difficulty=12.0,
        composer="The Weeknd",
        duration=DURATION,
        offset_ms=OFFSET_MS,
    )
    chart.meta["background"] = "illustration.jpg"
    chart.meta["illustration"] = "illustration.jpg"

    main = chart.add_line("Main", group=0)
    neon = chart.add_line("Neon", group=chart.add_group("Neon"))
    rail = chart.add_line("Rail", group=chart.add_group("Rail"))

    neon.alpha([event(0, 287, 110, 110)])
    rail.alpha([event(0, 287, 60, 60)])
    main.speed([event(0, 287, 1.0, 1.0)])

    for index, (name, start, end) in enumerate(SECTIONS):
        span = max(1, end - start)
        if name == "intro":
            main.movex([event(0, 10, -520, 0, 5)])
            main.movey([event(0, 10, 40, 0, 5)])
            neon.movey([event(0, 16, 240, 200, 6)])
            rail.rotate([event(0, 16, -6, 6, 6)])
        elif name == "verse":
            main.movey([event(start, start + 6, 0, -70, 6), event(start + 6, end, -70, -70, 1)])
            for b in frange(start, end, 16):
                main.movex([event(b, b + 16, lane(index) * 0.25, lane(index + 1) * 0.25, 6)])
            neon.movex([event(start, end, 280, -280, 6)])
        elif name == "pre":
            main.scale(1.15, start=start, end=start + 4)
            main.rotate([event(start, end, 0, 5, 6)])
            rail.alpha([event(start, end, 60, 130, 6)])
        elif name in ("chorus", "chorus2"):
            main.scale(1.35, start=start, end=start + 3)
            main.movey([event(start, start + 3, 0, -110, 6)])
            for b in frange(start, end, 8):
                main.rotate([event(b, b + 4, 0, -3, 6), event(b + 4, b + 8, -3, 3, 6)])
            neon.movex([event(start, end, -340, 340, 6)])
        elif name == "break":
            main.alpha([event(start, start + 2, 255, 70, 6), event(end - 2, end, 70, 255, 6)])
            main.scale(1.0, start=start, end=end)
        elif name == "outro":
            main.scale(0.92, start=start, end=start + 8)
            main.movey([event(start, start + 8, -110, 30, 6)])
            neon.alpha([event(start, start + 12, 110, 0, 6)])
            rail.alpha([event(start, start + 12, 60, 0, 6)])

        if name == "intro":
            for i, b in enumerate([2, 6, 10, 14]):
                main.tap(b, lane(i * 2 - 2 if i else 1))
        elif name == "verse":
            for i, b in enumerate(frange(start, end - 1, 1.0)):
                if i % 8 == 7:
                    main.flick(b, lane(i + 2))
                elif i % 12 == 9:
                    main.hold(b, b + 1.0, lane(i))
                else:
                    main.tap(b, lane(i))
        elif name == "pre":
            for i, b in enumerate(frange(start, end - 1, 0.5)):
                main.tap(b, lane(i))
        elif name == "chorus":
            for i, b in enumerate(frange(start, end - 1, 0.5)):
                if abs(b - round(b)) < 1e-6 and int(round(b)) % 4 == 0:
                    main.tap(b, -184)
                    main.tap(b, 184)
                    continue
                if abs(b - round(b)) < 1e-6 and int(round(b)) % 4 == 2:
                    main.flick(b, lane(i + 2))
                    continue
                main.tap(b, lane(i))
        elif name == "break":
            for i, b in enumerate([start + 3, start + 7, start + 11]):
                main.tap(b, lane(i * 2))
            main.hold(start + 14, start + 16, 0)
        elif name == "chorus2":
            for i, b in enumerate(frange(start, end - 1, 0.5)):
                if int(round(b)) % 4 == 0 and abs(b - round(b)) < 1e-6:
                    main.tap(b, -368)
                    main.tap(b, 368)
                    continue
                main.tap(b, lane(i))
        elif name == "outro":
            for i, b in enumerate(frange(start, start + 12, 1.0)):
                main.tap(b, lane(i))
            main.drag(start + 14, start + 16, 0)
            main.hold(start + 17, start + 20, 0)

    smooth_jumps(chart)
    return chart


def fix_info(path):
    text = open(path, encoding="utf-8").read()
    text = text.replace("format: null", "format: rpe").replace("aspectRatio: 1.0", "aspectRatio: 1.7777778")
    open(path, "w", encoding="utf-8").write(text)


def main():
    out = os.path.join(os.path.dirname(__file__), "..", "charts", "BlindingLights-IN12")
    os.makedirs(out, exist_ok=True)
    chart = build()
    chart.save(os.path.join(out, "chart.json"))
    info = os.path.join(out, "info.yml")
    chart.save_info(info)
    fix_info(info)
    print("notes", sum(len(line.notes) for line in chart.lines))


if __name__ == "__main__":
    main()