#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""编排层：把"乐句计划 + 舞台图形"合成一张可玩的谱。

设计依据全部来自对社区谱的实测（见 docs/04-reference/31、32）：

  - 社区谱同屏只有 5~8 条亮线，而且多数是**镜像成对**的长线（±85°、满长度）
  - 图形来自长线之间的**负空间**，不是短线围出的多边形轮廓
  - 下落速度中位 8.8（不是 10），音符因此可见得更久
  - 重音基本是双押

所以这里的舞台由三种东西组成：
  1. 一条主载线（Main）——唯一贯穿全屏的水平线，负责读谱锚点
  2. 每句一组镜像图形（6 条线，左右对称），句末熄灭，下一句从上一句终态长出来
  3. 偶尔（每 4 句一次的高能句）换成走廊：3 对竖线 + 一条地板，做"舞台被切开"
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from chart_builder import Chart, event  # noqa: E402
from stage import Stage, Shape, seg_scale  # noqa: E402

LANES = [-420, -300, -180, -60, 60, 180, 300, 420]
WIDE = 460

DEFAULTS = {
    "flash_peak": 235,
    "note_scale": 1.0,
}


class Show:
    """一句一图形，句间靠 end_poses/morph_to 接力。

    alpha 只有三段（appear → hold+flash → vanish），不复用图形池：
    复用会让整首歌的 alpha 事件叠在一条时间线上，出现"该熄了还亮着"。
    """

    def __init__(self, chart, stage, profile=None):
        self.chart = chart
        self.stage = stage
        self.p = dict(DEFAULTS, **(profile or {}))
        self.relay = None

    def show_phrase(self, phrase):
        idx, energy = phrase["index"], phrase["energy"]
        start, end = phrase["start"], phrase["end"]
        if energy == "low":
            # 低能段：不造图形、不放闪烁，但保留一对暗线在场（社区谱的覆盖率 98% 就这么来的）
            amb = self.stage.ambient(f"A{idx:03d}", span=680, angle=82, y=0)
            amb.appear(start, dur=1.0, peak=58)
            amb.linear(start, end, dx=0, dy=14, drot=2)
            # 慢歌（68 BPM 的《泡沫》整曲只有 13 个乐句）句与句之间空隙很长，
            # 暗线要一直拖到下一句起来，否则覆盖率掉到 64%。
            amb.vanish(min(end + 6.0, getattr(self, "total", end + 6.0) - 0.5), dur=0.8)
            self.relay = amb.end_poses()
            return None, "ambient"

        kinds = ("gate", "chevron", "cross", "arrow")
        kind = "corridor" if (energy == "high" and idx % 4 == 3) else kinds[idx % len(kinds)]

        if kind == "corridor":
            shape = self.stage.corridor(f"S{idx:03d}", pairs=3, x=560, gap=120, angle=80, parent=True)
            floor = self.chart.add_line(f"S{idx:03d}-floor", group=shape.lines[0].group,
                                        father=shape.hub_index)
            floor.speed([event(0, 100, 8.0, 8.0)])
            floor.movey([event(0, 100, -140 - 20, -140 - 20)])   # 父线模式：相对 hub 的局部 y
            floor.rotate([event(0, 100, 0, 0)])
            floor.alpha([event(0, 0, 0, 0)])
            floor.scale(x=seg_scale(1200), y=1.0)
            shape.lines.append(floor)
            shape.poses.append([0.0, -140.0, 0.0])

            def _pose(u):
                if u < 0.62:                     # 收拢
                    k = u / 0.62
                    return (0.0, -70 * k, 0.0, 1.0 - 0.16 * k)
                k = (u - 0.62) / 0.38            # 炸开
                return (0.0, -70 + 90 * k, 0.0, 0.84 + 0.34 * k)
            shape.morph(start, end - 0.5, _pose, spp=3)
        else:
            shape = self.stage.mirror(f"S{idx:03d}", kind=kind,
                                      span=520 - 40 * (idx % 3), gap=110, center=(0, 20),
                                      parent=True)

            def _pose(u):
                if u < 0.6:                      # 收拢
                    k = u / 0.6
                    return (0.0, -40 * k, 0.0, 1.0 - 0.12 * k)
                k = (u - 0.6) / 0.4              # 张开
                return (0.0, -40 + 55 * k, 0.0, 0.88 + 0.18 * k)
            shape.morph(start, end - 0.5, _pose, spp=3)

        base = 235
        # 起亮稍晚、句末提前熄：相邻两句在画面上不重叠（社区同屏 5~8 条亮线）
        shape.appear(start + 0.15, dur=0.45, peak=base)
        beat = math.ceil(start)
        flashes = 0
        while beat < end - 0.9 and flashes < 4:
            shape.flash(beat, dur=0.30, peak=self.p["flash_peak"], floor=base)
            flashes += 1
            beat += 2.0
        shape.vanish(end - 0.45, dur=0.35)

        self.relay = shape.end_poses()
        return shape, kind


def _carriers(chart):
    main = chart.add_line("Main", group=0)
    main.speed([event(0, 0.01, 8.5, 8.5)])
    main.movey([event(0, 0.01, 0, 0)])
    main.rotate([event(0, 0.01, 0, 0)])
    main.alpha([event(0, 0.01, 255, 255)])
    return main


def _lane_x(index, phrase_index, mirror, span=WIDE):
    lanes = [x * span / 460 for x in LANES]
    seq = [0, 2, 4, 6, 7, 5, 3, 1]
    return lanes[seq[(index + phrase_index) % len(seq)]] * (-1 if mirror else 1)


def build(analysis, bpm, name, level, charter="雨檐", profile=None, planner_phrases=None):
    from phrase_engine import plan_phrases

    duration = analysis["duration_seconds"]
    total = duration * bpm / 60.0
    chart = Chart(bpm=bpm, song="song.mp3", name=name, charter=charter,
                  level=level, difficulty=float(str(level).split()[-1]), duration=duration)
    chart.meta["background"] = "bg.png"
    chart.meta["illustration"] = "illustration.jpg"

    main = _carriers(chart)
    # 主线自身"呼吸"：每个整拍一个 Y 事件（0 → 14 → 0，quad-out / quad-in）。
    # 技法来自社区谱师的经验（"主线也可以让它自己动起来：一拍一声的鼓点给主线写 Y 事件"），
    # 幅度压得很小（14 单位），既让画面有脉动，又不影响读谱。
    bob_beats = int(total) + 1
    for b in range(bob_beats):
        main.movey([event(b, b + 0.5, 0.0, 14.0, easing=4),
                    event(b + 0.5, b + 1.0, 14.0, 0.0, easing=5)])
    stage = Stage(chart)
    show = Show(chart, stage, profile)
    show.total = total

    phrases = planner_phrases or plan_phrases(analysis, bpm)
    # 图形覆盖率下限：社区谱里"有条线/图形在场"的时间占 80% 上下，
    # 而按 RMS 三分位判能量时，有些歌（如 175 BPM 的 87651）会被判成 63% 低能，
    # 结果整首歌大半时间只有一条主线在动——正是"点了点"的那种观感。
    # 这里给一个硬下限：低能乐句最多占 45%，超出的按"音符多"优先升成中能。
    low = [p for p in phrases if p["energy"] == "low"]
    cap = int(len(phrases) * 0.45)
    if len(low) > cap:
        promote = sorted(low, key=lambda p: -len(p["notes"]))[: len(low) - cap]
        for p in promote:
            p["energy"] = "mid"
            p["promoted"] = True
    last_note_beat = None
    last_flick = -99.0
    hold_until = -99.0
    flick_gap = 2.0
    twins = 0
    last_twin_beat = -99.0

    for phrase in phrases:
        start, end, energy = phrase["start"], phrase["end"], phrase["energy"]
        shape, kind = show.show_phrase(phrase)
        notes = phrase["notes"]
        if not notes:
            continue
        showcase = energy == "high" and phrase["index"] % 3 == 0 and shape is not None
        mirror = phrase["index"] % 2 == 1

        for j, item in enumerate(notes):
            b = item.get("raw_beat", item["beat"])
            if b < hold_until:            # Hold 未释放，同一手不叠音符
                continue
            accent = bool(item.get("accent"))
            gap_next = (notes[j + 1].get("raw_beat", notes[j + 1]["beat"]) - b) if j + 1 < len(notes) else 8.0

            # ---- 落点：展示句把音符放到图形自己身上，其余走主载线 ----
            if showcase and j % 2 == 0:
                line = shape.lines[(j // 2) % len(shape.lines)]
                x = ((j // 2) % 3 - 1) * 110 + (25 if mirror else -25)
            else:
                line = main
                x = _lane_x(j, phrase["index"], mirror)

            # ---- 类型：按音乐角色分 ----
            note_kind = "tap"
            if accent and b - last_flick >= flick_gap and energy != "low":
                note_kind = "flick"
                last_flick = b
            elif gap_next >= 2.0 and energy != "high" and b >= hold_until:
                note_kind = "hold"
                hold_until = b + min(1.5, gap_next - 0.5)
            elif gap_next <= 0.5 and not accent and j % 3 != 0:
                note_kind = "drag"

            if note_kind == "hold":
                line.hold(b, min(b + min(1.5, gap_next - 0.5), end), x, above=1)
            elif note_kind == "flick":
                line.flick(b, x, above=1)
            elif note_kind == "drag":
                line.drag(b, None, x, above=1)
            else:
                # 社区谱的"心跳"来自重音双押（约每 10 个音符 1 个）。
                on_beat = abs(item["beat"] - round(item["beat"])) < 1e-6
                want_twin = accent or (on_beat and (energy == "high" or (energy == "mid" and j % 2 == 0)))
                # 与"上一对双押"至少隔 0.35 秒（之前拿上一个音符判，密集段永远不成立）
                can_twin = want_twin and (b - last_twin_beat) * 60.0 / bpm >= 0.35
                place = b
                if can_twin:
                    # 重音吸到正拍：raw_beat 离网格 ≤0.08 拍时整体挪到网格，
                    # 既踩在声音上，又让 sync_check 的"正拍双押"判定成立。
                    snap = float(round(item["beat"]))
                    if abs(item["beat"] - snap) <= 0.08:
                        place = snap
                line.tap(place, x, above=1)
                if can_twin:
                    twin = -x if abs(x) > 60 else (WIDE * 0.55 if place <= 0 else -WIDE * 0.55)
                    main.tap(place, twin)
                    twins += 1
                    last_twin_beat = place
            last_note_beat = b

    for line in chart.lines:
        for note in line.notes:
            note["visibleTime"] = 999999
            note["size"] = 1.0
            note["alpha"] = 255
            note["speed"] = 1
    chart.phrase_plans = phrases
    chart.stats_extra = {"doubles": twins, "shapes": len(stage.shapes)}
    return chart