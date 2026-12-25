#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""playability_check.py —— 可玩性 12 项体检（借鉴 dh-114/phira-chart-ai 的 4.3 检查表）

用法：
    python3 tools/playability_check.py <工程目录或 chart.json> [--bpm 92.29] [--json]

12 项检查（数值阈值取自社区实践，可按谱面风格在顶部常量调整）：

 1  音符出界      屏幕位置 |ex| > 675（ex = 线位移 + x·cos(旋转)），非假音符        ERROR
 2  贴边          |ex| > 600 且非垂直判定线（|rot| 不在 90±15）                     WARN
 3  按键碰撞      同刻（±1ms）点击类（Tap/Hold/Flick，Drag 不算）横向间距 < 宽×0.8 WARN
                  < 宽×1.2 → 建议
 4  开局无准备    首个真音符出现时间 < 2.0s（且音频前奏不足）                        WARN
 5  多指超规格    同刻需按下音符数（Drag 不计）> 难度档上限                          WARN
 6  判定线瞬移    单事件位移 > 675 且持续 < 0.1s；或瞬时速度 > 3000 px/s             WARN
 7  可读性        音符可见时间 < 下落时间 × 0.5                                       WARN
 8  长条异常      Hold/Drag 时长 < 0.1s 或 > 4.0s                                   建议
 9  双押间距      双押横向间距 > 900px                                              建议
10  长条内嵌      同线 Hold 区间内、同轨（|Δx|<宽×1.2）出现 Tap/Flick → WARN；Drag 建议
11  手指数（跨音符）Hold 按住期间 + 同刻按下 > 上限                                  WARN
12  撞键/连打/大跳 同线相邻：<140ms 且 <170px 撞键；<0.6s 且 <70px 连打；<0.3s 且 >400px 大跳 WARN
"""
import argparse
import json
import math
import os
import sys
import collections

NOTE_WIDTH = 2 * 0.13175016 * 675.0     # ≈ 177.86 RPE px（prpr core.rs NOTE_WIDTH_RATIO_BASE）
SPEED_RATIO = 10.0 / 45.0 / 0.83175     # ≈ 0.26717 世界单位/秒/每 speed
FALL_H = 450.0                          # 屏幕半高（世界单位）


# --------------------------------------------------------------------------
# 基础
# --------------------------------------------------------------------------
def beat_of(tri):
    return tri[0] + tri[1] / max(tri[2], 1)


class Timing:
    def __init__(self, bpm_list):
        self.list = sorted(bpm_list or [{'bpm': 120.0, 'startTime': [0, 0, 1]}],
                           key=lambda x: beat_of(x['startTime']))
        self.b = [beat_of(x['startTime']) for x in self.list]
        self.bpm = [float(x['bpm']) for x in self.list]

    def sec(self, b):
        t = 0.0
        for i in range(len(self.list)):
            b0 = self.b[i]
            b1 = self.b[i + 1] if i + 1 < len(self.list) else float('inf')
            if b <= b1 or i == len(self.list) - 1:
                return t + (b - b0) * 60.0 / self.bpm[i]
            t += (b1 - b0) * 60.0 / self.bpm[i]
        return t


def ev_list(layer, key, timing):
    out = []
    for e in (layer.get(key) or []):
        s = timing.sec(beat_of(e['startTime']))
        t = timing.sec(beat_of(e['endTime']))
        out.append((s, t, float(e.get('start', 0)), float(e.get('end', 0))))
    out.sort(key=lambda x: x[0])
    return out


def ev_at(evs, t, default=0.0):
    """RPE 语义：事件之间『保持』上一事件的结束值，不用插值。"""
    cur = default
    for s, e, v0, v1 in evs:
        if t < s:
            break
        if t <= e:
            if e - s <= 1e-9:
                return v1
            p = (t - s) / (e - s)
            return v0 + (v1 - v0) * p
        cur = v1
    return cur


class Line:
    def __init__(self, d, timing):
        self.i = 0
        self.name = d.get('Name') or 'line'
        layers = [x for x in (d.get('eventLayers') or []) if isinstance(x, dict)] or [{}]
        lay = layers[0]
        self.x = ev_list(lay, 'moveXEvents', timing)
        self.y = ev_list(lay, 'moveYEvents', timing)
        self.rot = ev_list(lay, 'rotateEvents', timing)
        self.alpha = ev_list(lay, 'alphaEvents', timing)
        self.speed = ev_list(lay, 'speedEvents', timing)
        self.speed_n = sum(len(l.get('speedEvents') or []) for l in layers if isinstance(l, dict))

    def pos(self, t):
        return ev_at(self.x, t), ev_at(self.y, t), math.radians(ev_at(self.rot, t))


def screen_x(line, t, x):
    """屏幕有效 x：线位移 + 音符局部 x 按线旋转投影（近似 prpr 的屏幕映射）"""
    lx, ly, r = line.pos(t)
    return lx + x * math.cos(r)


def load(target):
    info = {}
    if os.path.isdir(target):
        ip = os.path.join(target, 'info.yml')
        if os.path.exists(ip):
            try:
                import yaml
                info = yaml.safe_load(open(ip, encoding='utf-8')) or {}
            except Exception:
                pass
        cp = os.path.join(target, info.get('chart') or 'chart.json')
    else:
        cp = target
    chart = json.load(open(cp, encoding='utf-8'))
    return chart, info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('target')
    ap.add_argument('--bpm', type=float, default=None, help='无 BPMList 时使用')
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args()

    chart, info = load(args.target)
    timing = Timing(chart.get('BPMList') or
                    ([{'bpm': args.bpm or 120.0, 'startTime': [0, 0, 1]}] if args.bpm else None))
    diff = float(info.get('difficulty') or 0)
    max_fingers = 2 if diff < 15 else (3 if diff < 17 else 4)

    lines, notes = [], []
    for li, ld in enumerate(chart.get('judgeLineList') or []):
        ln = Line(ld, timing)
        ln.i = li
        lines.append(ln)
        for nd in ld.get('notes') or []:
            if nd.get('isFake') and nd.get('isFake') != 0:
                continue
            s = timing.sec(beat_of(nd['startTime']))
            e = timing.sec(beat_of(nd.get('endTime') or nd['startTime'])) \
                if nd['type'] in (2, 4) else s
            notes.append({
                'li': li, 'line': ln, 's': s, 'e': e, 'x': float(nd.get('positionX', 0)),
                'type': nd['type'], 'speed': float(nd.get('speed', 1.0)),
                'size': float(nd.get('size', 1.0)), 'vt': float(nd.get('visibleTime', 999999)),
            })
    notes.sort(key=lambda n: (n['s'], n['x']))

    E, W, H = [], [], []      # error / warn / hint
    Wpct = NOTE_WIDTH

    # 1,2 出界 / 贴边
    for n in notes:
        ex = screen_x(n['line'], n['s'], n['x'])
        lx, ly, r = n['line'].pos(n['s'])
        vertical = abs((math.degrees(r) % 180) - 90) < 15
        if abs(ex) > 675:
            E.append(f'[出界] t={n["s"]:.2f}s line[{n["li"]}] x={n["x"]:.0f} → 屏幕 x={ex:.0f}')
        elif abs(ex) > 600 and not vertical:
            W.append(f'[贴边] t={n["s"]:.2f}s line[{n["li"]}] 屏幕 x={ex:.0f}')
    # 3 按键碰撞（同刻点击类，不含 Drag）
    groups = collections.defaultdict(list)
    for n in notes:
        if n['type'] in (1, 2, 3):
            groups[round(n['s'], 3)].append(n)
    for t, g in groups.items():
        g.sort(key=lambda n: screen_x(n['line'], n['s'], n['x']))
        for a, b in zip(g, g[1:]):
            d = abs(screen_x(a['line'], a['s'], a['x']) - screen_x(b['line'], b['s'], b['x']))
            if d < Wpct * 0.8:
                W.append(f'[碰撞] t={t:.2f}s 两个点击音符横向间距 {d:.0f}px < 0.8×宽（判定会互相抢）')
            elif d < Wpct * 1.2:
                H.append(f'[紧凑] t={t:.2f}s 间距 {d:.0f}px < 1.2×宽')
    # 4 开局无准备
    if notes and notes[0]['s'] < 2.0:
        W.append(f'[开局] 首个音符在 {notes[0]["s"]:.2f}s（< 2s，没有准备时间）')
    # 5 多指超规格 & 11 跨音符手指
    press = [(n['s'], n['e'] if n['type'] == 2 else n['s']) for n in notes if n['type'] in (1, 2, 3)]
    ev_pts = []
    for s, e in press:
        ev_pts.append((s, 1))
        ev_pts.append((e if e > s else s, -1))
    ev_pts.sort(key=lambda x: (x[0], x[1]))
    cur = 0
    peak = 0
    peak_t = 0.0
    for t, d in ev_pts:
        cur += d
        if cur > peak:
            peak, peak_t = cur, t
    if peak > max_fingers:
        W.append(f'[多指] 最大同刻按下 {peak} 指 @ {peak_t:.2f}s（难度 {diff:g} 上限 {max_fingers}）')
    # 6 判定线瞬移（只看承载音符的线，纯演出线跳过）
    playing = set(n['li'] for n in notes)
    for ln in lines:
        if ln.i not in playing:
            continue
        for key in ('x', 'y'):
            evs = getattr(ln, key)
            for s, e, v0, v1 in evs:
                dt = e - s
                if dt <= 0:
                    continue
                d = abs(v1 - v0)
                if d > 675 and dt < 0.1:
                    W.append(f'[瞬移] line[{ln.i}] {key} 在 {s:.2f}s 位移 {d:.0f} 用时 {dt:.2f}s')
                elif d / dt > 3000:
                    W.append(f'[极速] line[{ln.i}] {key} 速度 {d/dt:.0f}px/s @ {s:.2f}s')
    # 7 可读性：可见时间 < 下落时间 * 0.5
    for n in notes:
        sp = ev_at(n['line'].speed, n['s'], 10.0) * n['speed']
        if sp <= 0:
            continue
        fall_time = FALL_H / (SPEED_RATIO * sp)     # 从屏幕顶落到判定线的时间
        if n['vt'] < fall_time * 0.5:
            W.append(f'[可读] t={n["s"]:.2f}s visibleTime={n["vt"]:.2f}s < 下落时间×0.5（{fall_time*0.5:.2f}s）')
    # 8 长条异常
    for n in notes:
        if n['type'] == 2:
            d = n['e'] - n['s']
            if d < 0.1:
                H.append(f'[短条] t={n["s"]:.2f}s 时长 {d:.2f}s（<0.1s）')
            elif d > 4.0:
                H.append(f'[长条] t={n["s"]:.2f}s 时长 {d:.1f}s（>4s）')
    # 9 双押间距
    for t, g in groups.items():
        if len(g) >= 2:
            xs = [screen_x(n['line'], n['s'], n['x']) for n in g]
            if max(xs) - min(xs) > 900:
                H.append(f'[双押过宽] t={t:.2f}s 间距 {max(xs)-min(xs):.0f}px（>900 单手不可及）')
    # 10 长条内嵌
    holds = [n for n in notes if n['type'] == 2]
    for h in holds:
        for n in notes:
            if n['li'] != h['li'] or n is h:
                continue
            if h['s'] + 1e-3 < n['s'] < h['e'] - 1e-3:
                if abs(n['x'] - h['x']) < Wpct * 1.2:
                    if n['type'] in (1, 3):
                        W.append(f'[长条内嵌] t={n["s"]:.2f}s Hold({h["s"]:.2f}–{h["e"]:.2f}) 同轨有 Tap/Flick')
                    elif n['type'] == 4:
                        H.append(f'[长条内嵌] t={n["s"]:.2f}s Hold 同轨有 Drag')
    # 12 撞键 / 连打 / 大跳（同线相邻）
    by_line = collections.defaultdict(list)
    for n in notes:
        by_line[n['li']].append(n)
    for li, arr in by_line.items():
        arr = [n for n in arr if n['type'] in (1, 2, 3)]
        arr.sort(key=lambda n: n['s'])
        for a, b in zip(arr, arr[1:]):
            dt = b['s'] - a['s']
            dx = abs(screen_x(b['line'], b['s'], b['x']) - screen_x(a['line'], a['s'], a['x']))
            if dt < 0.14 and dx < 170:
                W.append(f'[撞键] line[{li}] {a["s"]:.2f}→{b["s"]:.2f}s Δt={dt*1000:.0f}ms Δx={dx:.0f}px')
            elif dt < 0.6 and dx < 70:
                W.append(f'[连打] line[{li}] {a["s"]:.2f}→{b["s"]:.2f}s Δt={dt*1000:.0f}ms Δx={dx:.0f}px')
            elif 0.02 < dt < 0.3 and dx > 400:
                W.append(f'[大跳] line[{li}] {a["s"]:.2f}→{b["s"]:.2f}s Δt={dt*1000:.0f}ms Δx={dx:.0f}px')

    res = {'errors': E, 'warns': W, 'hints': H, 'max_fingers': peak, 'notes': len(notes)}
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print(f'音符 {len(notes)}  难度 {diff:g}  最大同刻手指 {peak}')
        for x in E:
            print('  [ERROR]', x)
        for x in W:
            print('  [WARN ]', x)
        for x in H[:20]:
            print('  [hint ]', x)
        if len(H) > 20:
            print(f'  ...另有 {len(H)-20} 条建议')
        print(f'\n结果：{len(E)} error, {len(W)} warn, {len(H)} hint')
    return 1 if E else 0


if __name__ == '__main__':
    sys.exit(main())
