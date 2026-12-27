#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""舞台编排引擎：把"一组判定线"当成一个可旋转/缩放/平移的刚体来动。

为什么要这一层：
    以前的做法是"给每条线单独 K 几个关键帧"，结果只能得到几条线各自蠕动。
    社区谱的做法是——一次动 6~20 条线，让它们保持固定的相对关系，
    整体旋转/收缩/漂移，于是无数根线在屏幕上"拼"出会呼吸的几何图形。

坐标约定（RPE / Phira 与编辑器一致）：
    x 向右为正，y 向上为正，单位是 1/1000 屏幕高度；旋转角度为度，顺时针为正。
    speed 默认 10（屏高/拍），这是社区谱最常用的下落速度。

用法：
    stage = Stage(chart)
    ring = stage.ring("Ring", n=6, r=210, center=(0, 40), scale=0.055)
    ring.bake(start, end, lambda u: (0, 30 * u, 90 * u, 1 + .12 * math.sin(6.28 * u)))
    ring.flash(start, peak=235)
"""

import math

from chart_builder import event

DEFAULT_SPEED = 8.5   # 社区谱实测中位 8.8；10 会让音符只在命中前 0.35 秒可见
SongSpan = 100000  # 覆盖全曲的哑事件长度（拍）
# 判定线贴图默认 4000 宽。实测（见 docs/04-reference/31-line-geometry.md）：
# 屏幕单位 ≈ 6800 × scaleX，所以"要一段 N 单位的线段"就写 scaleX = N / 6800。
UNITS_PER_SCALE = 6800.0


def seg_scale(units: float) -> float:
    """把"想要的线段长度（谱面单位）"换算成 scaleX。"""
    return max(0.004, min(1.0, float(units) / UNITS_PER_SCALE))


def _rot(x, y, deg):
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    return x * c - y * s, x * s + y * c


class Shape:
    """一组共享同一变换的判定线。"""

    def __init__(self, stage, name, poses, center, texture_scale=0.06, alpha=0.0,
                 thickness=2.2, parent=False):
        self.stage = stage
        self.name = name
        self.center = center
        self.poses = poses  # [(x, y, deg)]
        self.lines = []
        self.end = 0.0
        # ---- 父线模式 -------------------------------------------------
        # 实测（TestFather 实验）：父线旋转 0→90° 时，子线自身 rotate 一直是 0，
        # 但画面上它的朝向从 18° 变到 90°——说明父线的坐标系把旋转传给了子线。
        # 于是"整组刚体旋转"只需要动父线一条，子线的 move/rotate 全部变成常量。
        self.parent_mode = bool(parent)
        self.hub = None
        if self.parent_mode:
            self.hub = stage.chart.add_line(f"{name}-hub", group=stage.chart.add_group(name))
            self.hub.speed([event(0, 0.01, DEFAULT_SPEED, DEFAULT_SPEED)])
            self.hub.movex([event(0, 0.01, center[0], center[0])])
            self.hub.movey([event(0, 0.01, center[1], center[1])])
            self.hub.rotate([event(0, 0.01, 0, 0)])
            self.hub.alpha([event(0, 0, 0, 0)])
            self.hub_index = len(stage.chart.lines) - 1
        for index, (x, y, deg) in enumerate(poses):
            line = stage.chart.add_line(
                f"{name}-{index:02d}", group=stage.chart.add_group(name),
                father=self.hub_index if self.parent_mode else -1)
            # 每条线的速度略有差异（7.2~8.8），不同深度的音符可见时长不同，
            # 画面上会自然形成"近快远慢"的层次；社区谱的速度也不是一个常数。
            line.speed([event(0, 1.0, DEFAULT_SPEED - 0.6 * (index % 3), DEFAULT_SPEED - 0.6 * (index % 3))])
            # line.png 原始只有 5px 高，缩到几百单位后细成发丝；
            # scaleY 拉一点厚度，画面里才看得出"这是一根线"。
            line.scale(x=texture_scale, y=thickness)
            if self.parent_mode:   # 局部坐标：相对父线锚点
                line.movex([event(0, 0.01, x - center[0], x - center[0])])
                line.movey([event(0, 0.01, y - center[1], y - center[1])])
            else:
                line.movex([event(0, 0.01, x, x)])
                line.movey([event(0, 0.01, y, y)])
            line.rotate([event(0, 0.01, deg, deg)])
            # 初始 alpha：0 拍上的零长事件。
            # 不能写"覆盖全曲的长事件"——它和后面同拍开始的事件排序时，
            # 按 endTime 排会把整首歌都锁在初始值（线永远不亮）。
            line.alpha([event(0, 0, alpha, alpha)])
            self.lines.append(line)

    # ------------------------------------------------------------------
    def bake(self, t0, t1, pose_fn, spp=4, easing=1):
        """把 pose_fn(u) -> (dx, dy, drot, scale) 烘成逐线关键帧。

        spp = 每拍采样次数。4 即 1/4 拍一个关键帧，与社区谱的事件密度同量级；
        软件光栅下再密没有视觉收益，只会让谱面文件膨胀。
        """
        if t1 <= t0:
            return self
        self.end = max(self.end, t1)
        steps = max(1, int(round((t1 - t0) * spp)))
        frames = []
        for i in range(steps + 1):
            u = i / steps
            frames.append((t0 + (t1 - t0) * u, pose_fn(u)))
        if getattr(self, "parent_mode", False) and self.hub is not None:
            # 父线模式：hub 承担平移与旋转；子线只需在缩放变化时补两个关键帧。
            hx = [(beat, self.center[0] + dx) for beat, (dx, dy, drot, scale) in frames]
            hy = [(beat, self.center[1] + dy) for beat, (dx, dy, drot, scale) in frames]
            hr = [(beat, drot) for beat, (dx, dy, drot, scale) in frames]
            self.hub.movex(_points(hx, easing))
            self.hub.movey(_points(hy, easing))
            self.hub.rotate(_points(hr, easing))
            s0, s1 = frames[0][1][3], frames[-1][1][3]
            if abs(s0 - s1) > 1e-4:
                # 父线的坐标系不带缩放，所以"收拢/张开"仍要写子线的 scaleX。
                # 每个子线只补两个关键帧，代价可以忽略。
                for line in self.lines:
                    thick = line._tex_scale_y if hasattr(line, "_tex_scale_y") else 1.0
                    line.extended.setdefault("scaleXEvents", []).append(
                        event(t0, t1, s0, s1, easing=easing))
                    line.extended.setdefault("scaleYEvents", []).append(
                        event(t0, t1, thick, thick, easing=easing))
            self.last = frames[-1][1]
            self.last_beat = t1
            return self
        for line, (bx, by, bdeg) in zip(self.lines, self.poses):
            xs, ys, rots = [], [], []
            for beat, (dx, dy, drot, scale) in frames:
                px, py = bx - self.center[0], by - self.center[1]
                rx, ry = _rot(px * scale, py * scale, drot)
                xs.append((beat, self.center[0] + rx + dx))
                ys.append((beat, self.center[1] + ry + dy))
                rots.append((beat, bdeg + drot))
            line.movex(_points(xs, easing))
            line.movey(_points(ys, easing))
            line.rotate(_points(rots, easing))
        self.last = frames[-1][1]
        self.last_beat = t1
        return self

    def pulse(self, start, end, peak=225):
        """在既有线上闪一下（复用重音时用，不新建线）。"""
        for line in self.lines:
            line.alpha([event(start, start + (end - start) * 0.25, 0, peak),
                        event(start + (end - start) * 0.7, end, peak, 0)])
        return self

    def end_poses(self):
        """算出"这一句结束那一刻"每条线的实际位姿 [(x, y, deg)]。

        句子之间的接力靠它：下一句的图形可以从这里接着长出来，
        而不是突然在画面中心重新出现。
        """
        if getattr(self, "last", None) is None:
            if getattr(self, "parent_mode", False):
                return [[bx - self.center[0] + self.center[0],
                         by - self.center[1] + self.center[1], bdeg] for bx, by, bdeg in self.poses]
            return [list(p) for p in self.poses]
        dx, dy, drot, scale = self.last
        out = []
        for bx, by, bdeg in self.poses:
            px, py = bx - self.center[0], by - self.center[1]
            rx, ry = _rot(px * scale, py * scale, drot)
            out.append([self.center[0] + rx + dx, self.center[1] + ry + dy, bdeg + drot])
        return out

    def morph_to(self, target, t0, t1, easing=6):
        """从当前位姿平滑长成 target 位姿（接力/变形用）。

        target 与 self.poses 长度必须一致；角度取最短路径，避免 350°→10°
        绕一整圈。
        """
        if len(target) != len(self.poses):
            raise ValueError("morph_to 需要相同的线数")
        for line, (bx, by, bdeg), (tx, ty, tdeg) in zip(self.lines, self.poses, target):
            delta = ((tdeg - bdeg + 180) % 360) - 180
            line.movex([event(t0, t1, bx, tx, easing=easing)])
            line.movey([event(t0, t1, by, ty, easing=easing)])
            line.rotate([event(t0, t1, bdeg, bdeg + delta, easing=easing)])
        self.poses = [[float(p[0]), float(p[1]), float(p[2])] for p in target]
        return self

    def linear(self, t0, t1, dx=0.0, dy=0.0, drot=0.0, scale=1.0):
        """纯线性变换：只要两个关键帧就够了。常驻极慢公转必须用这个，
        否则 bake 会为几千拍生成上万个事件。"""
        for line, (bx, by, bdeg) in zip(self.lines, self.poses):
            px, py = bx - self.center[0], by - self.center[1]
            rx, ry = _rot(px * scale, py * scale, drot)
            line.movex([event(t0, t1, bx, self.center[0] + rx + dx)])
            line.movey([event(t0, t1, by, self.center[1] + ry + dy)])
            line.rotate([event(t0, t1, bdeg, bdeg + drot)])
        return self

    def spin(self, t0, t1, turns=1.0, radius_pulse=0.0, drift=(0.0, 0.0), spp=4):
        """整体绕中心旋转，可选半径呼吸与整体漂移。"""
        total = 360.0 * turns
        return self.bake(t0, t1,
                         lambda u: (drift[0] * u, drift[1] * u, total * u,
                                    1.0 + radius_pulse * math.sin(math.pi * u)), spp=spp)

    def breathe(self, t0, t1, amount=0.15, cycles=2.0, rot=0.0, spp=4):
        return self.bake(t0, t1,
                         lambda u: (0.0, 0.0, rot * u, 1.0 + amount * math.sin(2 * math.pi * cycles * u)),
                         spp=spp)

    def slide(self, t0, t1, dx=0.0, dy=0.0, rot=0.0, ease_curve=None, spp=4):
        curve = ease_curve or (lambda u: u)
        return self.bake(t0, t1, lambda u: (dx * curve(u), dy * curve(u), rot * curve(u), 1.0), spp=spp)

    def morph(self, t0, t1, fn, spp=4):
        """任意变换：fn(u) -> (dx, dy, drot, scale)。"""
        return self.bake(t0, t1, fn, spp=spp)

    # ------------------------------------------------------------------
    def flash(self, beat, dur=0.32, peak=235, floor=0):
        """整组同时闪一下：几何图形"点亮"的那一下，比单线闪更有仪式感。

        floor 默认 0：闪完就熄，避免整组常亮把舞台糊成一片。
        """
        for line in self.lines:
            line.alpha([event(beat, beat + 0.01, floor, peak, easing=4),
                        event(beat + 0.01, beat + dur, peak, floor, easing=3)])
        return self

    def appear(self, beat, dur=0.75, peak=210):
        for line in self.lines:
            line.alpha([event(beat, beat + dur, 0, peak, easing=6)])
        return self

    def vanish(self, beat, dur=0.6):
        for line in self.lines:
            line.alpha([event(beat, beat + dur, 210, 0, easing=3)])
        return self

    def hold_alpha(self, from_beat, to_beat, value=210):
        for line in self.lines:
            line.alpha([event(from_beat, from_beat + 0.01, value, value),
                        event(to_beat, to_beat + 0.01, value, value)])
        return self


def _points(pairs, easing=1):
    """[(beat, value), ...] -> 首尾相接的事件列表。"""
    out = []
    for (b0, v0), (b1, v1) in zip(pairs, pairs[1:]):
        if b1 - b0 <= 1e-9:
            continue
        out.append(event(b0, b1, v0, v1, easing=easing))
    return out


MIRROR_SPECS = {
    "gate": [(0.0, 0.0), (56.0, -110.0), (-56.0, 110.0)],
    "chevron": [(-12.0, -60.0), (62.0, -180.0), (-118.0, 120.0)],
    "cross": [(58.0, 0.0), (-58.0, 0.0), (86.0, 0.0)],
    "arrow": [(-45.0, -70.0), (45.0, 70.0), (-86.0, 0.0)],
}


def mirror_poses(kind="gate", span=520, gap=110, center=(0, 20)):
    """算出镜像家族的 6 条线位姿，但不建线。

    复用同一组线做重音时（社区谱的常规做法），需要"只换位姿、不新建线"，
    所以把位姿计算和建线拆开。
    """
    spec = MIRROR_SPECS.get(kind, MIRROR_SPECS["gate"])
    poses = []
    for i, (deg, dy) in enumerate(spec):
        x = span + gap * i
        for sign in (-1, 1):
            poses.append((center[0] + sign * x, center[1] + dy, sign * deg))
    return poses


class Stage:
    """舞台：负责造线、造图形、以及"哪一句用哪个图形"的编排。"""

    def __init__(self, chart):
        self.chart = chart
        self.shapes = []

    # ---- 图形库 -------------------------------------------------------
    def ring(self, name, n=6, r=210, center=(0, 0), phase=0.0, texture_scale=None,
             alpha=0.0, tangent=True):
        """n 条线围成一圈（切线构型），整体旋转时就是一个"线做的圆"。

        texture_scale 缺省按正 n 边形的边长自动取，线才不会互相压住或留缺口。
        """
        if texture_scale is None:
            texture_scale = seg_scale(2 * r * math.sin(math.pi / n) * 1.18)
        poses = []
        for i in range(n):
            deg = phase + 360.0 * i / n
            rad = math.radians(deg)
            if tangent:
                poses.append((center[0] + r * math.cos(rad), center[1] + r * math.sin(rad), deg + 90))
            else:
                poses.append((center[0] + r * math.cos(rad), center[1] + r * math.sin(rad), deg))
        return self._add(Shape(self, name, poses, center, texture_scale, alpha))

    def polygon(self, name, n=4, r=230, center=(0, 0), texture_scale=None, alpha=0.0):
        """n 条线首尾相接构成正 n 边形的边（视觉上是真的"闭合图形"）。"""
        if texture_scale is None:
            texture_scale = seg_scale(2 * r * math.sin(math.pi / n) * 1.14)
        poses = []
        for i in range(n):
            a0 = 2 * math.pi * i / n + math.pi / n
            a1 = 2 * math.pi * (i + 1) / n + math.pi / n
            x0, y0 = r * math.cos(a0), r * math.sin(a0)
            x1, y1 = r * math.cos(a1), r * math.sin(a1)
            mx, my = (x0 + x1) / 2, (y0 + y1) / 2
            deg = math.degrees(math.atan2(y1 - y0, x1 - x0))
            poses.append((center[0] + mx, center[1] + my, deg))
        return self._add(Shape(self, name, poses, center, texture_scale, alpha))

    def star(self, name, points=6, r=260, center=(0, 0), texture_scale=None, alpha=0.0):
        """从圆心放射的 n 条线：转动时像星芒扫过。"""
        if texture_scale is None:
            texture_scale = seg_scale(r * 2)
        poses = [(center[0], center[1], 360.0 * i / points) for i in range(points)]
        return self._add(Shape(self, name, poses, center, texture_scale, alpha))

    def arc(self, name, n=5, r=250, center=(0, 0), span=120.0, phase=0.0,
            texture_scale=None, alpha=0.0):
        """一段圆弧上的切线：比整圈更"局部"，适合单侧强调。"""
        if texture_scale is None:
            step = math.radians(span / max(1, n - 1))
            texture_scale = seg_scale(2 * r * math.sin(step / 2) * 1.30)
        poses = []
        for i in range(n):
            deg = phase + (span * (i / max(1, n - 1)) - span / 2)
            rad = math.radians(deg)
            poses.append((center[0] + r * math.cos(rad), center[1] + r * math.sin(rad), deg + 90))
        return self._add(Shape(self, name, poses, center, texture_scale, alpha))

    def ambient(self, name, span=680, angle=82.0, y=0.0):
        """低能段的"背景几何"：只有一对镜像长线，暗、慢、不抢音符。

        为什么要它：社区十张谱的"有额外线在场"覆盖率是 73~100%（中位 98%），
        而我们的低能段是一条图形都不给，覆盖率只有 36~54%。
        社区的做法是——**音符可以留白，线不能全撤**：
        安静段落仍然有慢速的几何在呼吸，只是很暗、很少动。
        """
        poses = [(-span, y, -angle), (span, y, angle)]
        shape = self._add(Shape(self, name, poses, (0.0, y), texture_scale=1.0,
                                thickness=0.8, parent=False))
        shape.ambient = True
        return shape

    def mirror(self, name, kind="gate", span=520, gap=110, angle=62.0, center=(0, 0), parent=False):
        """镜像成对图形：左右两侧完全对称，是社区谱的母语。

        反推依据：社区 86597 在 148s 的 6 条竖线就是 (±680,−475,±85°)、(±580,475,±85°)、(±480,475,±85°)
        —— 三对镜像线。姿态表见 `MIRROR_SPECS`，位姿计算在 `mirror_poses()` 里，
        这样"复用同一组线换姿态"时不需要再建线。
        """
        poses = mirror_poses(kind, span=span, gap=gap, center=center)
        # 满长度（scale=1.0 = 4000 宽贴图 × 屏宽）：社区谱的线都是一整条贯穿画面，
        # 截成 560 单位的"线段"会让画面碎成一截一截，读者看不到"空间被切开"。
        shape = self._add(Shape(self, name, poses, center, texture_scale=1.0, thickness=1.0,
                                parent=parent))
        shape.pairs = 3
        return shape

    def corridor(self, name, pairs=3, x=520, gap=120, angle=86.0, center=(0, 0),
                 width=1.0, parent=False):
        """左右镜像的长线走廊：这正是社区谱最常用的"几何"语言。

        反推自社区谱实测（`stage_probe.py samples/86597 ... 148`）：
        8 条亮线里有 6 条是 (±680, -475, ±85°)、(±580, 475, ±85°)、(±480, 475, ±85°)
        这种"镜像成对、接近竖直、满长度"的线，配合一两条水平地板线。
        观众读到的图形来自这些长线之间的**负空间**，而不是短线拼的多边形。
        """
        poses = []
        for i in range(pairs):
            offset = gap * i
            for sign in (-1, 1):
                poses.append((center[0] + sign * (x + offset), center[1], sign * angle))
        shape = self._add(Shape(self, name, poses, center,
                                texture_scale=1.0, thickness=1.0, parent=parent))
        shape.pairs = pairs
        return shape

    def funnel(self, name, pairs=3, x=520, gap=120, angle=86.0, center=(0, 0), parent=False):
        """走廊的变体：把成对线的 y 错开，形成上下张口的漏斗。"""
        poses = []
        for i in range(pairs):
            offset = gap * i
            for sign in (-1, 1):
                poses.append((center[0] + sign * (x + offset), center[1] + (offset if sign > 0 else -offset) * 0.6,
                              sign * angle))
        shape = self._add(Shape(self, name, poses, center, texture_scale=1.0, thickness=1.0,
                                parent=parent))
        shape.pairs = pairs
        return shape

    def ladder(self, name, n=5, gap=90, center=(0, 0), angle=0.0, texture_scale=None, alpha=0.0):
        """平行阶梯：n 条平行线整体剪切/漂移，是"推进感"最省的写法。"""
        if texture_scale is None:
            texture_scale = seg_scale(1100)
        poses = []
        rad = math.radians(angle)
        for i in range(n):
            off = (i - (n - 1) / 2) * gap
            poses.append((center[0] + off * math.cos(rad), center[1] + off * math.sin(rad), angle + 90))
        return self._add(Shape(self, name, poses, center, texture_scale, alpha))

    def wave(self, name, n=7, width=520, amp=90, center=(0, 0), texture_scale=None, alpha=0.0):
        """一列横线按相位错开上下浮动：像水波/琴键。"""
        if texture_scale is None:
            texture_scale = seg_scale(width / max(1, n - 1) * 1.5)
        poses = []
        for i in range(n):
            x = width * ((i / max(1, n - 1)) - 0.5)
            poses.append((center[0] + x, center[1], 0.0))
        shape = self._add(Shape(self, name, poses, center, texture_scale, alpha))
        shape.wave_amp = amp
        shape.wave_n = n
        return shape

    def wave_run(self, shape, t0, t1, cycles=2.0, amp=None):
        """让 wave 图形的每条线按相位错开：真正的"波"而不是整体平移。"""
        amp = amp if amp is not None else getattr(shape, "wave_amp", 90)
        n = getattr(shape, "wave_n", len(shape.lines))
        steps = max(8, int(round((t1 - t0) * 4)))
        for index, line in enumerate(shape.lines):
            phase = 2 * math.pi * index / max(1, n)
            pts = []
            for i in range(steps + 1):
                u = i / steps
                beat = t0 + (t1 - t0) * u
                pts.append((beat, amp * math.sin(2 * math.pi * cycles * u + phase)))
            line.movey(_points(pts))
        return shape

    def _add(self, shape):
        self.shapes.append(shape)
        return shape