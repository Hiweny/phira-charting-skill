"""用 note 画图形：36 条线各转一个角度、各放一个音符 → 拼成大圆。

思路（RPE 坐标）：
- 每条线摆到屏幕中心，`rotate = θ`；
- 线上一个音符 `positionX = R`，世界坐标就是 (R·cosθ, -R·sinθ)；
- 36 条线 × 1 个音符 = 圆上的 36 个点；让它们按 1/16 拍依次出现，就是"画出来"的动效。
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "phira-charting-skill", "tools"))

from chart_builder import Chart, event  # noqa: E402
from chartlib import lane, smooth_jumps  # noqa: E402
import geometry as geo  # noqa: E402

BPM = 86.0
DURATION = 200.05
CIRCLE_BEAT = 89.0   # 副歌第一拍：开始画圆
RADIUS = 300
POINTS = 36


def build():
    chart = Chart(bpm=BPM, song="Blinding Lights.mp3", name="Circle Demo", charter="雨檐",
                  level="IN 13", difficulty=13.0, composer="The Weeknd", duration=DURATION)
    chart.meta["background"] = "illustration.jpg"
    chart.meta["illustration"] = "illustration.jpg"

    main = chart.add_line("Main", group=0)
    main.speed([event(0, 287, 1.0, 1.0)])
    # 主演奏线固定在下三分之一，明确"音符落到哪"，并保证 alpha 常亮
    main.movex([event(0, 0.01, 0, 0)])
    main.movey([event(0, 0.01, -180, -180)])
    main.rotate([event(0, 0.01, 0, 0)])
    main.alpha([event(0, 0.01, 255, 255)])
    circle = [chart.add_line(f"Dot{i:02d}", group=chart.add_group("Circle")) for i in range(POINTS)]

    # 圆：每条线绕中心转一个角度，音符落在 R 处；按 1/16 拍依次亮起
    for index, line in enumerate(circle):
        angle = 360.0 * index / POINTS
        geo.spawn(line, 0)
        line.movex([event(0, 0.01, 0, 0)])
        line.movey([event(0, 0.01, 0, 0)])
        line.rotate([event(0, 0.01, angle, angle)])
        line.alpha([event(0, 0.01, 0, 0)])
        line.rotate([event(0, 0.01, angle, angle)])
        appear = CIRCLE_BEAT + index * 0.0625
        line.alpha([event(appear - 0.02, appear, 0, 200, 1), event(appear + 2.0, appear + 3.0, 200, 0, 6)])
        line.notes.append({
            "type": 1, "startTime": [int(appear), int(round((appear - int(appear)) * 16)), 16],
            "endTime": [int(appear), int(round((appear - int(appear)) * 16)), 16],
            "positionX": RADIUS, "above": 1, "isFake": 0, "speed": 1, "size": 0.32,
            "yOffset": 0, "visibleTime": 999999, "alpha": 255,
        })

    # 主线：大幅提高密度（0.25 拍 ≈ 5.7 NPS），并按段落改形态
    def tap(beat, x, kind=1):
        main.notes.append({
            "type": kind, "startTime": [int(beat), int(round((beat - int(beat)) * 16)), 16],
            "endTime": [int(beat), int(round((beat - int(beat)) * 16)), 16],
            "positionX": int(x), "above": 1, "isFake": 0, "speed": 1, "size": 1,
            "yOffset": 0, "visibleTime": 999999, "alpha": 255,
        })

    b = 16.0
    i = 0
    while b < 287:
        if b < 89 or (168 <= b < 180):
            tap(b, lane(i))            # 主歌：单点跳位，1 拍
            b += 1.0
        elif 89 <= b < 168 or b >= 180:
            tap(b, lane(i))            # 副歌：1/4 拍连打
            b += 0.25
        else:
            tap(b, lane(i))
            b += 0.5
        i += 1

    smooth_jumps(chart)
    return chart


def fix_info(path):
    text = open(path, encoding="utf-8").read()
    text = text.replace("format: null", "format: rpe").replace("aspectRatio: 1.0", "aspectRatio: 1.7777778")
    text = text.replace("illustration: illustration.png", "illustration: illustration.jpg")
    open(path, "w", encoding="utf-8").write(text)


def main():
    out = os.path.join(os.path.dirname(__file__), "..", "..", "charts", "CircleDemo")
    os.makedirs(out, exist_ok=True)
    chart = build()
    chart.save(os.path.join(out, "chart.json"))
    info = os.path.join(out, "info.yml")
    chart.save_info(info)
    fix_info(info)
    print("lines", len(chart.lines), "notes", sum(len(line.notes) for line in chart.lines))


if __name__ == "__main__":
    main()