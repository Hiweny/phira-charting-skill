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
from stage import Stage, Shape, seg_scale, mirror_poses  # noqa: E402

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

    # 表演段：每 8 句，让一条**不接音符**的线从画面外飞进来、转身、再飞出去。
    # 这不是"陪衬"——它有自己的起落（alpha 0→200→0 + Y 从 ±760 扫到 ±240 + 旋转 ±26°），
    # 社区谱里那两条只带 1 个音符的线干的就是这件事。
    for i, line in enumerate(spine):
        ev_alpha, ev_y, ev_rot = [], [], []
        prev_a, prev_y, prev_r = [255, 0, 0][i], (-300, 0, 300)[i], 0.0
        for k, (st, en, ci) in enumerate(active_spans):
            if k % 8 != (i + 3) % 8 or ci == i:
                continue
            t_in, t_out = st + 0.4, st + min(3.6, max(1.2, en - st))
            if t_out - t_in < 1.0:
                continue
            side = -1 if i == 0 else 1
            ev_alpha.append(event(t_in, t_in + 0.5, 0, 200))
            ev_alpha.append(event(t_in + 0.5, t_out - 0.5, 200, 200))
            ev_alpha.append(event(t_out - 0.5, t_out, 200, 0))
            ev_y.append(event(t_in, t_in + 1.6, side * 760, side * 240))
            ev_y.append(event(t_in + 1.6, t_out - 0.6, side * 240, side * 240))
            ev_y.append(event(t_out - 0.6, t_out, side * 240, side * 760))
            ev_rot.append(event(t_in, t_in + 1.6, side * 26.0, 0.0))
            ev_rot.append(event(t_in + 1.6, t_out, 0.0, -side * 18.0))
        if ev_alpha:
            line.alpha(ev_alpha)
            line.movey(ev_y)
            line.rotate(ev_rot)

    # 装饰线只做尖脉冲：每 accent_every 句闪 0.55 秒，其余时间 alpha 恒 0。
    # 社区谱任意一帧通常只看到 2~3 条线；装饰常驻会让画面永远"线很多"。
    if accent_spikes:
        # 关键：RPE 的事件是**连续插值**的——两个事件之间有间隙时，引擎会从上一个
        # 事件的 end 线性补到下一个事件的 start。所以"只在句头闪"必须把 0 也写成
        # 事件铺满整段，否则装饰线会在两次闪现之间缓慢爬升，永远半亮。
        for line in accent.lines:
            ev, prev = [], 0.0
            for sp in accent_spikes:
                a, b, c = max(0.0, sp - 0.10), sp + 0.16, sp + 0.55
                ev.append(event(prev, a, 0, 0))
                ev.append(event(a, b, 0, 50))
                ev.append(event(b, c, 50, 0))
                prev = c
            ev.append(event(prev, total * 60.0 / bpm, 0, 0))
            line.alpha(ev)

    # 载线高亮：接音符的那条亮到 255，另外两条压到 70 当"辅助导轨"。
    # 社区谱里没在接音符的线都是暗的，玩家靠亮度就能判断该打哪条。
    if active_spans:
        for i, line in enumerate(spine):
            base = [255, 0, 0][i]
            ev, prev = [], base
            for k, (st, en, ci) in enumerate(active_spans):
                want = 255 if ci == i else 0
                nxt = active_spans[k + 1][0] - 0.30 if k + 1 < len(active_spans) else en
                seg_in = max(prev_t := (st - 0.30 if k else 0.0), 0.0)
                ev.append(event(seg_in, st, prev, want))
                ev.append(event(st, max(st + 0.05, nxt), want, want))
                prev = want
            line.alpha(ev)

    for line in chart.lines:
        for note in line.notes:
            note["visibleTime"] = 999999
            note["size"] = 1.0
            note["alpha"] = 255
            note["speed"] = 1
    chart.phrase_plans = phrases
    chart.stats_extra = {"doubles": twins, "shapes": len(stage.shapes)}
    return chart

# ---------------------------------------------------------------------------
# spine 模式：少数几条线、持续旋转、音符在线上排成"行"
#
# 依据：新抓的六张高评分谱（rating 0.951~0.957）里，
#   - VEZZELiX（348 票）只有 5 条线，4 条载音符，每条 160~207 个 rotate 事件
#   - Wind Again 25 条线，主力线 810 个音符横跨 x −487~+487，45 个不同 x
#   - Never Say Goodbye 103 条线但 97 条都载音符（宽面谱）
# 共同点不是"线多"，而是**线少但一直在动**，音符在线上横向铺开成行。
# 我们之前的做法是每句新建 7 条线，50 句就是 350 条，每条只动几次，
# 画面碎、也不像人在打谱。spine 模式改成：3 条载线全程复用、持续慢转。
# ---------------------------------------------------------------------------

SPINE_LANES = [-480, -360, -240, -120, 0, 120, 240, 360, 480]

# 十拍一个循环，约等于 tap 50% / drag 30% / hold 10% / flick 10%
NOTE_CYCLE = ("tap", "tap", "drag", "tap", "drag", "hold", "tap", "drag", "tap", "flick")


def build_spine(analysis, bpm, name, level, charter="雨檐", accent_every=4):
    from phrase_engine import plan_phrases

    duration = analysis["duration_seconds"]
    total = duration * bpm / 60.0
    chart = Chart(bpm=bpm, song="song.mp3", name=name, charter=charter,
                  level=level, difficulty=float(str(level).split()[-1]), duration=duration)
    chart.meta["background"] = "bg.png"
    chart.meta["illustration"] = "illustration.jpg"

    # 三条载线：主线居中，上下各一条卫星线。全程复用，只写运动事件。
    spine = []
    # 三条线必须**真正分开**：实测 VEZZELiX 的五条线在 y=-300 / 0 / +600 这种量级上，
    # 而我之前写 ±95 又叠了同步漂移，148s 时三条线挤在 y=130/134/135，
    # 画面上就是"一根粗线"——这就是被骂"三条线在一块"的原因。
    for i, (dy, alpha) in enumerate(((-300, 235), (0, 255), (300, 235))):
        line = chart.add_line(f"Spine{i}", group=0)
        line.speed([event(0, 0.01, 8.2, 8.2)])
        line.movey([event(0, 0.01, dy, dy)])
        line.movex([event(0, 0.01, 0, 0)])
        line.rotate([event(0, 0.01, 0, 0)])
        line.alpha([event(0, 0.01, alpha, alpha)])
        spine.append(line)

    # 持续慢转：每 8 拍一个正弦弧（±3.2°/±2.2°），三条线错相位。
    # 这比"每句换一个图形"更接近社区谱的呼吸感，事件量也小。
    steps = int(total * 2)
    # 段落级"甩出去再拉回来"：每 8 句，让**接这一段音符的那条线**整条滑出画面外再回来。
    # 依据：80564（Never Say Goodbye）的 moveY 出现 −12110 这种值，就是整线甩飞；
    # 这比"小幅度摆动"更像表演，也让画面在段落交界处有明确的换气点。
    _ph = plan_phrases(analysis, bpm)
    sweeps = []
    for _p in _ph:
        if _p["index"] % 8 == 0 and _p["energy"] != "low" and _p["end"] - _p["start"] > 4.5:
            sweeps.append((_p["start"], _p["start"] + 3.4, _p["index"] % 3))

    def sweep_offset(t, idx):
        for (s0, s1, ci) in sweeps:
            if ci == idx and s0 <= t <= s1:
                env = min(1.0, (t - s0) / 1.0) * min(1.0, (s1 - t) / 1.0)
                side = -1.0 if idx == 0 else 1.0
                return side * 900.0 * env
        return 0.0
    # 三条线**共享同一个角度**（只差 ±1.5°），整体像一块转动的判定面。
    # 之前每条线各走各的正弦，三条线散成扇形，音符也被摊开——
    # 社区五线谱（VEZZELiX）的三条线基本是平行的，只是整块一起转。
    for idx, line in enumerate(spine):
        # 注意：这里必须重新取基准 y。之前用的是上一个循环泄漏出来的 dy（恒为 300），
        # 结果三条线全被写到底部 y≈300，间距只有几十像素——正是"三条线在一块"的元凶。
        base_y = (-300, 0, 300)[idx]
        # 三条线基准角必须拉开：0 / +8.5° / -8.5°。
        # 之前只差 ±1.5°，画面上等于三条同方向的平行线，音符落在哪条根本分不清。
        skew = (0.0, 5.0, -5.0)[idx]
        rots = [event(b / 2.0, (b + 1) / 2.0,
                      11.0 * math.sin(0.6 + (b - 1) * math.pi / 10) + skew,
                      11.0 * math.sin(0.6 + b * math.pi / 10) + skew)
                for b in range(1, steps)]
        line.rotate(rots)
        # 纵向漂移：每条线在自己的基准 y 上下走 0~70，与旋转错开相位
        # 纵向各自漂移，但相位要拉开（idx*2.1 弧度）：相位差太小时三条线会同时上下、
        # 在某些时刻重叠成一条。幅度压到 ±55，保证任何时刻两线间距 ≥ 180。
        ph = idx * 2.1
        dys = []
        for b in range(1, steps):
            t0b, t1b = b / 2.0 * 60.0 / bpm, (b + 1) / 2.0 * 60.0 / bpm
            y0 = base_y + 55 * math.sin(ph + (b - 1) * math.pi / 16) + sweep_offset(t0b, idx)
            y1 = base_y + 55 * math.sin(ph + b * math.pi / 16) + sweep_offset(t1b, idx)
            dys.append(event(b / 2.0, (b + 1) / 2.0, y0, y1))
        line.movey(dys)

    stage = Stage(chart)
    show = Show(chart, stage, {"flash_peak": 70})
    show.total = total
    phrases = plan_phrases(analysis, bpm)
    low = [p for p in phrases if p["energy"] == "low"]
    cap = int(len(phrases) * 0.45)
    if len(low) > cap:
        for p in sorted(low, key=lambda p: -len(p["notes"]))[: len(low) - cap]:
            p["energy"] = "mid"
            p["promoted"] = True

    twins = 0
    last_twin = -99.0
    active_spans = []
    accent_spikes = []
    accent = None
    for phrase in phrases:
        idx, energy = phrase["index"], phrase["energy"]
        start, end = phrase["start"], phrase["end"]
        notes = phrase["notes"]

        # 每 accent_every 句给一次几何重音（镜像对闪一下），其余时间只有三条载线
        # 重音复用**同一组 6 条线**（社区做法：24 条线演完整曲）。
        # 之前每 4 句新建一套 7 条线，80 句下来就是几十条永远不再亮的死线。
        if accent is None:
            accent = stage.mirror("Accent", kind="cross", span=520, gap=110, center=(0, 20),
                                  parent=True)
            accent.appear(0.0, dur=0.2, peak=0)   # 先全灭，靠 pulse 点起来
        if energy != "low" and idx % accent_every == 0:
            accent_spikes.append(start)
            # 每句都让重音组亮一下（弱脉冲 120），每 accent_every 句换姿态 + 强脉冲。
            # 之前只有每 4 句才亮一次，8 秒窗口里可能一次都没有，画面只剩 3 条平行线。
            strong = idx % accent_every == 0
            if strong:
                # 装饰只用"门框/箭头"这类短结构（span 380），不要再用 cross：
                # 交叉长线的角度和载线差得太多，玩家会当成第 4、第 5 条判定线。
                kind = ("gate", "chevron", "arrow")[(idx // accent_every) % 3]
                accent.morph_to(mirror_poses(kind, span=380 - 30 * (idx % 3), center=(0, 20)),
                                start, start + 2.0, easing=6)

            shape = accent
        else:
            shape = None

        if not notes:
            continue
        mirror = idx % 2 == 1
        anchors = (-330, -110, 110, 330, -220, 220)
        anchor = anchors[idx % len(anchors)]
        offsets = (0, 90, -90, 180, -180, 45)
        # 每句只用**一条**载线接音符；另外两条只做几何（alpha 低）。
        # 社区谱的换线是"这一段用这条、下一段换那条"，不是同一刻并行。
        carrier = spine[idx % 3]
        active_spans.append((start, end, idx % 3))

        for j, item in enumerate(notes):
            b = item.get("raw_beat", item["beat"])
            # 簇内落点：锚点 + 小偏移，保证"成团"而不是铺满全屏
            off = offsets[(j * 5 + idx) % len(offsets)]
            x = anchor + off * (-1 if mirror else 1)
            x = max(-470.0, min(470.0, x))
            if j % 2:
                x += 12                       # 轻微错位，避免整齐网格感
            accent_note = bool(item.get("accent"))
            gap = (notes[j + 1].get("raw_beat", notes[j + 1]["beat"]) - b) if j + 1 < len(notes) else 8

            # 重音和弦吸到正拍（raw onset 不会正好落在整数拍上）
            place = b
            snap = float(round(item["beat"]))
            if accent_note and abs(item["beat"] - snap) <= 0.09:
                place = snap
            # 音符类型按社区配比排：tap 45~67% / drag 18~34% / hold 5~19% / flick 0~11%
            # （六张社区谱实测；Phira 规范 type 1=Tap 2=Hold 3=Flick 4=Drag）。
            # 我之前的配比是 flick 37%，几乎是社区的四倍——满屏红键，手感完全不对。
            kind = NOTE_CYCLE[j % len(NOTE_CYCLE)]
            if gap >= 1.5 and j % 5 == 0:
                kind = "hold"           # 有空隙的地方补长条，把 hold 拉到 10% 左右
            if accent_note and energy == "high" and idx % 2 == 0:
                kind = "flick"          # 重音只在一半的高能句上出 flick（社区 0~11%）
            if kind == "hold" and gap < 1.0:
                kind = "drag"           # 太挤就退成 drag，免得 hold 长度忽长忽短
            if kind == "hold":
                carrier.hold(place, place + min(1.25, max(0.4, gap - 0.5)), x)
            elif kind == "drag":
                carrier.drag(place, None, x)
            elif kind == "flick":
                carrier.flick(place, x)
            else:
                carrier.tap(place, x)

            # 重音成"行"：同拍再补 1~2 个音符横向铺开（社区谱的行读法）
            if accent_note and (energy == "high" or (energy == "mid" and j % 2 == 0)):
                if (place - last_twin) * 60.0 / bpm >= 0.40:
                    # 同拍在另外两条载线上补音：纵向一列三颗，读起来是"和弦"
                    # 和弦必须落在**同一条线**上、靠 x 拉开距离。
                    # 三条载线是平行的，同一时刻在两条平行线上各放一颗，
                    # 玩家根本分不清哪颗属于哪条线（社区谱同刻多线出音符只有 1%~8%）。
                    chord = x - 280 if x > 0 else x + 280
                    chord = max(-470.0, min(470.0, chord))
                    carrier.tap(place, chord)
                    twins += 1
                    last_twin = place

    # 装饰线只做尖脉冲：每 accent_every 句闪 0.55 秒，其余时间 alpha 恒 0。
    # 社区谱任意一帧通常只看到 2~3 条线；装饰常驻会让画面永远"线很多"。
    if accent_spikes:
        # 关键：RPE 的事件是**连续插值**的——两个事件之间有间隙时，引擎会从上一个
        # 事件的 end 线性补到下一个事件的 start。所以"只在句头闪"必须把 0 也写成
        # 事件铺满整段，否则装饰线会在两次闪现之间缓慢爬升，永远半亮。
        for line in accent.lines:
            ev, prev = [], 0.0
            for sp in accent_spikes:
                a, b, c = max(0.0, sp - 0.10), sp + 0.16, sp + 0.55
                ev.append(event(prev, a, 0, 0))
                ev.append(event(a, b, 0, 50))
                ev.append(event(b, c, 50, 0))
                prev = c
            ev.append(event(prev, total * 60.0 / bpm, 0, 0))
            line.alpha(ev)

    # 载线高亮：接音符的那条亮到 255，另外两条压到 70 当"辅助导轨"。
    # 社区谱里没在接音符的线都是暗的，玩家靠亮度就能判断该打哪条。
    if active_spans:
        for i, line in enumerate(spine):
            base = [255, 0, 0][i]
            ev, prev = [], base
            for k, (st, en, ci) in enumerate(active_spans):
                want = 255 if ci == i else 0
                nxt = active_spans[k + 1][0] - 0.30 if k + 1 < len(active_spans) else en
                seg_in = max(prev_t := (st - 0.30 if k else 0.0), 0.0)
                ev.append(event(seg_in, st, prev, want))
                ev.append(event(st, max(st + 0.05, nxt), want, want))
                prev = want
            line.alpha(ev)

    for line in chart.lines:
        for note in line.notes:
            note["visibleTime"] = 999999
            note["size"] = 1.0
            note["alpha"] = 255
            note["speed"] = 1
    chart.phrase_plans = phrases
    chart.stats_extra = {"doubles": twins, "shapes": len(stage.shapes), "mode": "spine"}
    return chart
