"""几何演出样张：用 geometry.py 在 Blinding Lights 上搭一套"多线几何"的副歌。

对照对象：samples/88254《泡沫》（31 条线、255 音符、20 条纯演出线）。
本样张：22 条线，其中 18 条是纯演出线（星芒 / 边框 / 公转 / 利萨如 / 玫瑰线）。
"""

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "phira-charting-skill", "tools"))

from chart_builder import Chart, event  # noqa: E402
from chartlib import lane, smooth_jumps  # noqa: E402
import geometry as geo  # noqa: E402

BPM = 86.0
DURATION = 200.05
SECTIONS = [("intro", 0, 16), ("verse", 16, 83), ("pre", 83, 89), ("chorus", 89, 168),
            ("break", 168, 180), ("chorus2", 180, 260), ("outro", 260, 287)]


def build():
    chart = Chart(bpm=BPM, song="Blinding Lights.mp3", name="Blinding Lights (Geo)", charter="雨檐",
                  level="IN 12", difficulty=12.0, composer="The Weeknd", duration=DURATION)
    chart.meta["background"] = "illustration.jpg"
    chart.meta["illustration"] = "illustration.jpg"

    main = chart.add_line("Main", group=0)
    rays = [chart.add_line(f"Ray{i:02d}", group=chart.add_group("Rays")) for i in range(12)]
    frame = [chart.add_line(f"Frame{i}", group=chart.add_group("Frame")) for i in range(4)]
    orbits = [chart.add_line(f"Orbit{i}", group=chart.add_group("Orbit")) for i in range(2)]
    lissa = chart.add_line("Lissa", group=chart.add_group("Curve"))
    rose = chart.add_line("Rose", group=chart.add_group("Curve"))

    for line in rays + frame + orbits + [lissa, rose]:
        geo.spawn(line, 0)
        line.alpha([event(0, 0, 0, 0)])
    main.speed([event(0, 287, 1.0, 1.0)])

    # 边框：四条线贴边成菱形，整段低频呼吸
    geo.build_frame(frame, center=(-300, 0), size=280, beat=0)
    for line in frame:
        geo.pulse(line, 16, 287, period=8, peak=90)

    # 星芒：副歌每个正拍一轮（12 条线各射一角）
    for start, end in [(89, 168), (180, 260)]:
        beats = [b for b in range(int(start), int(end), 4)]
        geo.starburst(rays, start, beats, duration=0.45, alpha=170)

    # 公转：主歌与 break 段两条线绕椭圆
    geo.orbit(orbits[0], 16, 83, cx=-120, cy=60, radius=300, samples=40, turns=3)
    geo.orbit(orbits[1], 83, 89, cx=120, cy=-40, radius=220, samples=16, turns=1)
    geo.orbit(orbits[0], 168, 180, cx=0, cy=0, radius=340, samples=20, turns=2)

    # 利萨如与玫瑰线：预副歌与尾声的"图形"
    geo.lissajous(lissa, 83, 89, ax=320, ay=220, fx=3, fy=2, samples=72)
    geo.rose(rose, 260, 287, radius=300, petals=5, samples=120)

    # 音符：主线上按段落密度
    for name, start, end in SECTIONS:
        if name == "intro":
            for i, b in enumerate([2, 6, 10, 14]):
                main.tap(b, lane(i * 2 - 2 if i else 1))
        elif name in ("verse", "break"):
            step = 1.0
            i = 0
            for b in [round(start + k * step, 3) for k in range(int((end - start) / step))]:
                if i % 8 == 7:
                    main.flick(b, lane(i + 2))
                else:
                    main.tap(b, lane(i))
                i += 1
        elif name in ("chorus", "chorus2", "pre"):
            step = 0.5 if name != "pre" else 0.5
            i = 0
            b = start
            while b < end - 1:
                if abs(b - round(b)) < 1e-6 and int(round(b)) % 4 == 0:
                    main.tap(b, -184)
                    main.tap(b, 184)
                elif abs(b - round(b)) < 1e-6 and int(round(b)) % 4 == 2:
                    main.flick(b, lane(i + 2))
                else:
                    main.tap(b, lane(i))
                i += 1
                b += step
        elif name == "outro":
            i = 0
            for b in [start + k for k in range(12)]:
                main.tap(b, lane(i))
                i += 1
            main.hold(start + 14, start + 18, 0)

    smooth_jumps(chart)
    return chart


def fix_info(path):
    text = open(path, encoding="utf-8").read()
    text = text.replace("format: null", "format: rpe").replace("aspectRatio: 1.0", "aspectRatio: 1.7777778")
    text = text.replace("illustration: illustration.png", "illustration: illustration.jpg")
    open(path, "w", encoding="utf-8").write(text)


def main():
    out = os.path.join(os.path.dirname(__file__), "..", "..", "charts", "BlindingLights-Geo")
    os.makedirs(out, exist_ok=True)
    chart = build()
    chart.save(os.path.join(out, "chart.json"))
    info = os.path.join(out, "info.yml")
    chart.save_info(info)
    fix_info(info)
    print("lines", len(chart.lines), "notes", sum(len(line.notes) for line in chart.lines))


if __name__ == "__main__":
    main()