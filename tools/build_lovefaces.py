"""Love Faces — IN 13，代码路线生成器（云端版）。

设计原则（来自 10 张社区高分谱的体检 + 手感经验）：
- 主歌单线跳位，chorus 用双押和弦 + 1/4 短串；每段只允许两个因子爆表。
- 装饰线不承载音符，只做视觉；音符落离散 lane（±368/±184/0），不铺正弦。
- 每 8 拍一个乐句，句尾留 1 拍空，玩家有落点。
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from chart_builder import Chart, bt, note, event  # noqa: E402

BPM = 120.0
LANES = [-368, -184, 0, 184, 368]

# 段落（拍）
SECTIONS = [
    ("intro", 0, 16),
    ("verse1", 16, 80),
    ("pre1", 80, 128),
    ("chorus1", 128, 176),
    ("post1", 176, 208),
    ("break", 208, 224),
    ("verse2", 224, 272),
    ("build", 272, 320),
    ("chorus2", 320, 368),
    ("chorus3", 368, 400),
    ("outro", 400, 480),
]


def lane(i):
    return LANES[i % len(LANES)]


def build():
    chart = Chart(
        bpm=BPM,
        song="Love Faces.mp3",
        name="Love Faces",
        charter="雨檐",
        level="IN 13",
        difficulty=13.0,
        composer="Trey Songz",
        duration=243.8,
        offset_ms=-290,
    )
    chart.meta["background"] = "illustration.png"
    chart.meta["illustration"] = "illustration.png"
    main = chart.add_line("Main", group=0)
    echo = chart.add_line("Echo", group=chart.add_group("Echo"))
    rail = chart.add_line("Rail", group=chart.add_group("Rail"))

    # 线的底噪：装饰线常驻轻微倾斜，避免“死线”
    echo.alpha([event(0, 480, 90, 90)])
    rail.alpha([event(0, 480, 70, 70)])
    main.speed([event(0, 480, 1.0, 1.0)])

    for index, (name, start, end) in enumerate(SECTIONS):
        span = end - start
        # ---- 判定线编排：每段一个视觉重心，相邻段不重复 ----
        if name == "intro":
            main.movex([event(0, 8, -420, 0, 5)])
            main.movey([event(0, 8, 60, 0, 5)])
            echo.movex([event(0, 16, 420, 380, 6)])
            rail.rotate([event(0, 16, -8, 8, 6)])
        elif name in ("verse1", "verse2"):
            base = -60 if name == "verse1" else 60
            main.movey([event(start, start + 8, base * -1, base, 6), event(start + 8, end, base, base, 1)])
            for b in range(start, end, 16):
                main.movex([event(b, b + 16, lane(index) * 0.3, lane(index + 1) * 0.3, 6)])
            echo.movey([event(start, end, 220, 180, 6)])
            rail.rotate([event(start, end, 12, -12, 6)])
        elif name in ("pre1", "build"):
            for b in range(start, end, 8):
                main.scale(1.0 + (b - start) / span * 0.35, start=b, end=b + 8)
            main.rotate([event(start, end, 0, 6, 6)])
            echo.movex([event(start, end, -300, 300, 6)])
            rail.alpha([event(start, end, 70, 140, 6)])
        elif name.startswith("chorus"):
            main.scale(1.45, start=start, end=start + 4)
            main.movey([event(start, start + 4, 0, -120, 6), event(start + 4, end, -120, -120, 1)])
            for b in range(start, end, 8):
                main.rotate([event(b, b + 4, 0, -4, 6), event(b + 4, b + 8, -4, 4, 6)])
            echo.movex([event(start, end, 360, -360, 6)])
            rail.alpha([event(start, end, 120, 90, 6)])
        elif name == "post1":
            main.scale(1.2, start=start, end=start + 8)
            main.movey([event(start, start + 8, -120, -40, 6)])
            echo.movex([event(start, end, 0, 240, 6)])
        elif name == "break":
            main.alpha([event(start, start + 2, 255, 60, 6), event(end - 2, end, 60, 255, 6)])
            main.scale(1.0, start=start, end=end)
            echo.movey([event(start, end, 260, 200, 6)])
        elif name == "outro":
            main.scale(0.9, start=start, end=start + 16)
            main.movey([event(start, start + 16, -40, 40, 6)])
            echo.alpha([event(start, start + 24, 90, 0, 6)])
            rail.alpha([event(start, start + 24, 70, 0, 6)])

        # ---- 音符：按段落换手法，句尾留白 ----
        if name == "intro":
            for i, b in enumerate([4, 9, 12.5]):
                main.tap(b, lane(i * 2 - 2 if i else 0))
        elif name in ("verse1", "verse2"):
            step = 1.0 if name == "verse1" else 0.5
            b = start
            i = 0
            while b < end - 1:
                main.tap(b, lane(i))
                if i % 8 == 7:
                    main.flick(b, lane(i + 2))
                    b += 1.5  # 句尾留白
                elif i % 16 == 12:
                    main.hold(b, b + 1.5, lane(i))
                    b += 2.0
                else:
                    b += step
                i += 1
        elif name == "pre1":
            for i, b in enumerate(frange(start, end - 1, 0.5)):
                main.tap(b, lane(i))
                if i % 16 == 15:
                    main.flick(b + 0.25, lane(i + 2))
        elif name in ("chorus1", "chorus2", "chorus3"):
            # 双押和弦落正拍 + 1/4 短串
            for i, b in enumerate(frange(start, end - 1, 0.5)):
                if abs(b - round(b)) < 1e-6 and int(round(b)) % 4 == 0:
                    main.tap(b, -184)
                    main.tap(b, 184)
                    continue
                if abs(b - round(b)) < 1e-6 and int(round(b)) % 4 == 2:
                    main.flick(b, lane(i + 2))
                    continue
                main.tap(b, lane(i))
            for b in frange(start + 8, end - 8, 8):
                for k in range(4):
                    main.tap(b + k * 0.25, lane(k * 2 - 2))
        elif name == "post1":
            for i, b in enumerate(frange(start, end - 1, 1.0)):
                main.tap(b, lane(i + 1))
        elif name == "break":
            for i, b in enumerate([start + 2, start + 5, start + 8, start + 11]):
                main.tap(b, lane(i * 2))
            main.hold(start + 13, start + 15, 0)
        elif name == "build":
            for i, b in enumerate(frange(start, end - 1, 0.25 if index % 2 else 0.5)):
                if i % 8 == 6:
                    main.drag(b, b + 1.0, lane(i))
                else:
                    main.tap(b, lane(i))
        elif name == "outro":
            for i, b in enumerate(frange(start, start + 40, 1.0)):
                main.tap(b, lane(i))
            main.drag(start + 44, start + 46, 0)
            main.hold(start + 48, start + 52, 0)

    smooth_jumps(chart)
    return chart


def smooth_jumps(chart):
    """短间隔（<=0.35 拍）内不允许出现 368px 以上的跳位（大跳/撞键的主要来源）。
    做法：按时间排序，逐个检查与最近 0.35 拍内所有音符的距离，超限就换到最近的合法 lane。"""
    lanes = LANES
    for line in chart.lines:
        notes = sorted(line.notes, key=lambda n: (n["startTime"][0] + n["startTime"][1] / n["startTime"][2], n["positionX"]))
        kept = []
        seen = set()
        for note in notes:
            beat = note["startTime"][0] + note["startTime"][1] / note["startTime"][2]
            key = (round(beat, 4), note["positionX"], note["type"])
            if key in seen:
                continue
            seen.add(key)
            recent = [k for k in kept if beat - k[0] <= 0.6]
            x = note["positionX"]
            if recent and any(abs(x - k[1]) > 368 or abs(x - k[1]) < 184 for k in recent):
                allowed = [c for c in lanes if all(184 <= abs(c - k[1]) <= 368 for k in recent)]
                if allowed:
                    x = min(allowed, key=lambda c: (abs(c - x), abs(c - recent[-1][1])))
            note["positionX"] = int(x)
            kept.append((beat, note["positionX"], note))
        line.notes[:] = [k[2] for k in kept]


def frange(start, stop, step):
    value = start
    while value < stop - 1e-9:
        yield round(value, 4)
        value += step


def fix_info(path):
    """chart_builder 的 info.yml 是 Phira schema，但 format/aspect/曲绘名要按 Phira 的要求补。"""
    text = open(path, encoding="utf-8").read()
    text = text.replace("format: null", "format: rpe")
    text = text.replace("illustration: illustration.png", "illustration: illustration.png")
    text = text.replace("aspectRatio: 1.0", "aspectRatio: 1.7777778")
    open(path, "w", encoding="utf-8").write(text)


def main():
    out = os.path.join(os.path.dirname(__file__), "..", "charts", "Love-Faces-IN13")
    os.makedirs(out, exist_ok=True)
    chart = build()
    chart.save(os.path.join(out, "chart.json"))
    info = os.path.join(out, "info.yml")
    chart.save_info(info)
    fix_info(info)
    print("notes", sum(len(l.notes) for l in chart.lines))


if __name__ == "__main__":
    main()