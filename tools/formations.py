#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""短寿命几何演奏线组：让 note 本身成为圆、扇、框、菱形的顶点。

每个线组只活一个 8 拍乐句；低能句和每第 4 句回到静态锚点，避免持续花哨。
"""
import math
from chart_builder import event


def _pose(kind, count):
    if kind == 'ring':
        return [(220 * math.cos(2 * math.pi * i / count),
                 150 * math.sin(2 * math.pi * i / count),
                 math.degrees(2 * math.pi * i / count) + 90) for i in range(count)]
    if kind == 'diamond':
        return [(230 * math.cos(math.pi / 4 + math.pi * i / 2),
                 160 * math.sin(math.pi / 4 + math.pi * i / 2),
                 45 + 90 * i + 90) for i in range(4)]
    if kind == 'frame':
        return [(0, 150, 0), (220, 0, 90), (0, -150, 0), (-220, 0, 90)]
    if kind == 'fan':
        return [(0, -80, deg) for deg in (-50, -25, 0, 25, 50)]
    return [(0, 0, 0)]


def create_cast(chart, phrase):
    """返回 (lines, kind)；低能句/每第 4 句返回空，使用主锚点。"""
    idx = phrase['index']
    energy = phrase['energy']
    if energy == 'low' or idx % 4 == 0:
        return [], 'anchor'
    kind = {'high': ('ring', 'fan', 'frame')[idx % 3],
            'mid': ('diamond', 'frame', 'fan')[idx % 3]}.get(energy, 'frame')
    count = 6 if kind == 'ring' else 5 if kind == 'fan' else 4
    start, end = phrase['start'], phrase['end']
    group = chart.add_group(f'P{idx:02d}-{kind}')
    lines = []
    for i, (x, y, deg) in enumerate(_pose(kind, count)):
        line = chart.add_line(f'Cast-P{idx:02d}-{i}', group=group)
        line.cast_cx = x
        line.cast_deg = deg
        line.speed([event(0, 1.0, 10.0, 10.0)])
        # 从收拢姿态展开，句尾略收；一个线组共享同一时间窗和变换。
        line.movex([event(start, start + 0.5, x * 0.55, x, easing=6),
                    event(max(start + 0.5, end - 0.5), end + 0.01, x, x * 0.82, easing=3)])
        line.movey([event(start, start + 0.5, y * 0.55, y, easing=6),
                    event(max(start + 0.5, end - 0.5), end + 0.01, y, y * 0.82, easing=3)])
        lead = -18 if i % 2 == 0 else 18
        line.rotate([event(start, start + 0.5, deg + lead, deg, easing=6),
                     event(max(start + 0.5, end - 0.5), end + 0.01, deg, deg - lead * 0.4, easing=3)])
        line.alpha([event(0, 0.01, 0, 0),
                    event(start, start + 0.01, 0, 0),
                    event(start + 0.01, start + 0.5, 0, 230, easing=4),
                    event(max(start + 0.5, end - 0.5), end + 0.01, 230, 0, easing=3)])
        lines.append(line)
    return lines, kind


def place_note(lines, kind, j, fallback_x):
    """返回 (line, 局部 x, above, 屏幕 x)，供重音双押按真实左右侧布点。"""
    def result(line, local_x):
        screen_x = getattr(line, 'cast_cx', 0) + local_x * math.cos(math.radians(getattr(line, 'cast_deg', 0)))
        return line, local_x, 1, screen_x

    if not lines:
        return None, fallback_x, 1, fallback_x
    n = len(lines)
    if kind == 'ring':
        # 相邻走位 + 端点折返：圆仍完整，但不把 1/4 拍写成对角瞬移。
        order = [0, 1, 2, 3, 4, 5, 4, 3, 2, 1] if n == 6 else list(range(n))
        line = lines[order[j % len(order)]]
        return result(line, 0)
    if kind == 'diamond':
        order = [0, 1, 2, 3, 2, 1]
        return result(lines[order[j % len(order)]], 0)
    if kind == 'fan':
        order = [0, 1, 2, 3, 4, 3, 2, 1] if n == 5 else list(range(n))
        line = lines[order[j % len(order)]]
        radius = (184, 276, 368)[(j // len(order)) % 3]
        return result(line, radius)
    # frame：沿相邻边走，禁止左、右边在 1/4 拍内直接对穿。
    order = [0, 1, 0, 3, 0, 1, 2, 1, 2, 3, 2, 3]
    return result(lines[order[j % len(order)]], max(-220, min(220, fallback_x * 0.65)))
