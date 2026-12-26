"""几何演出工具箱：把"无数判定线 + 旋转 + 闪白"写成可复用的谱面积木。

全部来自对社区谱的实测解剖（samples/88254《泡沫》等）：
- 装饰线靠 `speedEvents=10000` 瞬间出现、`=0` 冻结，配合 `alpha 180→0` 做一次光线；
- 一条线只演 0.5–4 拍就消失，靠**数量**堆出几何感，不是靠一条线扭；
- 线的姿态只有几种：居中旋转扫光、贴边 45°/90° 做边框、绕点公转。
"""

import math

from chart_builder import event


# ---------------------------------------------------------------- 基础积木

def spawn(line, beat):
    """线在这一拍瞬间出现（speed 10000），之后冻结（speed 0）。"""
    line.speed([event(beat, beat, 10000, 10000), event(beat + 0.01, beat + 0.01, 0, 0)])


def park(line, x, y, degrees, beat):
    """把线摆到指定位置与角度（瞬间到位，用于贴边/构图）。"""
    line.movex([event(beat, beat, x, x)])
    line.movey([event(beat, beat, y, y)])
    line.rotate([event(beat, beat, degrees, degrees)])


def ray(line, beat, degrees, duration=0.6, alpha=180, spin=0):
    """一次光线：先把线转到 degrees（瞬间），亮起到 alpha，再在 duration 内淡出并带一点自转。"""
    line.rotate([event(beat, beat + 0.01, degrees, degrees, 1),
                 event(beat + 0.01, beat + duration, degrees, degrees + spin, 6)])
    line.alpha([event(beat, beat + 0.01, 0, alpha, 1),
                event(beat + 0.01, beat + duration, alpha, 0, 6),
                event(beat + duration, beat + duration + 0.01, 0, 0, 1)])


def sweep(line, start, end, from_deg, to_deg, alpha=200, easing=6):
    """扫线：整条线从一个角度扫到另一个角度，结束时淡出。"""
    line.rotate([event(start, end, from_deg, to_deg, easing)])
    line.alpha([event(start, start, 0, alpha), event(end - 0.01, end, alpha, 0, easing)])


def spin(line, start, end, turns=1.0, easing=1, alpha=160):
    """持续旋转（一条线转整圈），用于长音段落。"""
    line.rotate([event(start, end, 0, 360 * turns, easing)])
    line.alpha([event(start, start, 0, alpha)])
    line.alpha([event(end - 0.5, end, alpha, 0, 6)])


def pulse(line, start, end, period=1.0, peak=200):
    """按拍呼吸的闪白：每 period 拍一次 0→peak→0。"""
    t = start
    while t < end - 1e-6:
        line.alpha([event(t, t + period / 2, 0, peak, 6), event(t + period / 2, t + period, peak, 0, 6)])
        t += period


# ---------------------------------------------------------------- 轨迹形状

def _points(line, times, xs, ys):
    line.movex([event(a, b, x1, x2, 1) for (a, b), x1, x2 in times_x(xs)])
    line.movey([event(a, b, y1, y2, 1) for (a, b), y1, y2 in times_x(ys)])


def times_x(values):
    raise NotImplementedError


def orbit(line, start, end, cx=0.0, cy=0.0, radius=260.0, samples=48, turns=1.0, phase=0.0):
    """绕 (cx,cy) 公转：用 samples 段折线逼近圆。"""
    events_x, events_y = [], []
    for i in range(samples):
        t0 = start + (end - start) * i / samples
        t1 = start + (end - start) * (i + 1) / samples
        a0 = phase + turns * 2 * math.pi * i / samples
        a1 = phase + turns * 2 * math.pi * (i + 1) / samples
        events_x.append(event(t0, t1, cx + radius * math.cos(a0), cx + radius * math.cos(a1), 1))
        events_y.append(event(t0, t1, cy + radius * math.sin(a0), cy + radius * math.sin(a1), 1))
    line.movex(events_x)
    line.movey(events_y)


def lissajous(line, start, end, ax=260.0, ay=200.0, fx=2, fy=3, samples=64, phase=math.pi / 2):
    """利萨如曲线：x=A·sin(fx·t+φ)，y=B·sin(fy·t)，几何感最强的单线轨迹之一。"""
    ex, ey = [], []
    for i in range(samples):
        t0 = start + (end - start) * i / samples
        t1 = start + (end - start) * (i + 1) / samples
        u0 = 2 * math.pi * i / samples
        u1 = 2 * math.pi * (i + 1) / samples
        ex.append(event(t0, t1, ax * math.sin(fx * u0 + phase), ax * math.sin(fx * u1 + phase), 1))
        ey.append(event(t0, t1, ay * math.sin(fy * u0), ay * math.sin(fy * u1), 1))
    line.movex(ex)
    line.movey(ey)


def rose(line, start, end, radius=280.0, petals=5, samples=96):
    """玫瑰线 r=cos(kθ)：花瓣形，适合副歌高潮的"花"形构图。"""
    ex, ey = [], []
    for i in range(samples):
        t0 = start + (end - start) * i / samples
        t1 = start + (end - start) * (i + 1) / samples
        a0 = 2 * math.pi * i / samples
        a1 = 2 * math.pi * (i + 1) / samples
        r0 = radius * math.cos(petals * a0)
        r1 = radius * math.cos(petals * a1)
        ex.append(event(t0, t1, r0 * math.cos(a0), r1 * math.cos(a1), 1))
        ey.append(event(t0, t1, r0 * math.sin(a0), r1 * math.sin(a1), 1))
    line.movex(ex)
    line.movey(ey)


def starburst(lines, start, beats, duration=0.5, alpha=190, center=(0, 0)):
    """星芒：每条线固定在中心，按自己的角度亮起再淡出；每个 beat 换一个偏转角。"""
    for line in lines:
        line.movex([event(0, 0, center[0], center[0])])
        line.movey([event(0, 0, center[1], center[1])])
    for index, beat in enumerate(beats):
        for k, line in enumerate(lines):
            angle = 360.0 * k / len(lines) + index * 7.5
            ray(line, beat, angle, duration=duration, alpha=alpha, spin=4)


def build_frame(lines, center=(-260, 0), size=300, beat=0):
    """把若干条线摆成菱形/方框边框（贴边 45°）。"""
    for line, (x, y, deg) in zip(lines, [
        (center[0] - size, center[1], 45),
        (center[0] + size, center[1], -45),
        (center[0], center[1] - size, 0),
        (center[0], center[1] + size, 180),
    ]):
        park(line, x, y, deg, beat)
        line.alpha([event(beat, beat, 0, 120)])