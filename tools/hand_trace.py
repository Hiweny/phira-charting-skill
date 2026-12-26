#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把整张谱铺成全局双手时间轴，而不是逐条 judge line 看局部。

这是启发式推演：用于发现大跳、撞手、Hold 占手和左右负载，不能替代真人游玩。

用法：
    python3 tools/hand_trace.py <工程目录或 chart.json> --json
    python3 tools/hand_trace.py <工程目录或 chart.json> --out hand-report.md
"""
import argparse
import collections
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from playability_check import Line, Timing, beat_of, load  # noqa: E402


def screen_xy(line, t, x):
    lx, ly, rot = line.pos(t)
    return lx + x * math.cos(rot), ly + x * math.sin(rot)


def trace(chart, info):
    timing = Timing(chart.get('BPMList'))
    notes = []
    for li, ld in enumerate(chart.get('judgeLineList') or []):
        line = Line(ld, timing)
        for nd in ld.get('notes') or []:
            if nd.get('isFake') and nd.get('isFake') != 0:
                continue
            s = timing.sec(beat_of(nd['startTime']))
            e = timing.sec(beat_of(nd.get('endTime') or nd['startTime']))
            x = float(nd.get('positionX', 0))
            sx, sy = screen_xy(line, s, x)
            notes.append({
                'line': li, 'line_name': line.name, 'type': nd['type'],
                'beat': round(beat_of(nd['startTime']), 4),
                's': s, 'e': max(s, e), 'x': x, 'sx': sx, 'sy': sy,
            })
    notes.sort(key=lambda n: (n['s'], n['sx'], n['line']))
    groups = []
    for n in notes:
        if not groups or abs(groups[-1][0]['s'] - n['s']) > 1e-4:
            groups.append([n])
        else:
            groups[-1].append(n)

    last = {'L': None, 'R': None}
    holds = []
    warnings = []
    for group in groups:
        t = group[0]['s']
        holds = [h for h in holds if h['e'] > t + 1e-4]
        locked = set(h['hand'] for h in holds)
        ordered = sorted(group, key=lambda n: n['sx'])
        assignments = {}

        # 同刻双押优先按屏幕左右分配；如果一手被 Hold 锁住，只使用另一只手。
        if len(ordered) >= 2 and not locked:
            assignments[id(ordered[0])] = 'L'
            assignments[id(ordered[-1])] = 'R'
            for n in ordered[1:-1]:
                assignments[id(n)] = 'L' if abs(n['sx'] - ordered[0]['sx']) < abs(n['sx'] - ordered[-1]['sx']) else 'R'
        elif len(locked) >= 2 and ordered:
            warnings.append(f't={t:.3f}s 两只手的 Hold 尚未结束又出现 {len(ordered)} 个 note')
            for n in ordered:
                assignments[id(n)] = min(('L', 'R'), key=lambda h: _cost(n, last[h], t))

        for n in ordered:
            if id(n) in assignments:
                continue
            free = [h for h in ('L', 'R') if h not in locked]
            if not free:
                free = ['L', 'R']
            if len(free) == 1:
                hand = free[0]
            else:
                # 距离优先，中央区保留左右分工；成本同时考虑时间，避免慢段无意义交叉。
                hand = min(free, key=lambda h: _cost(n, last[h], t) + (18 if n['sx'] < 0 and h == 'R' else 18 if n['sx'] > 0 and h == 'L' else 0))
            assignments[id(n)] = hand

        for n in ordered:
            hand = assignments[id(n)]
            n['hand'] = hand
            prev = last[hand]
            if prev is not None:
                dt = t - prev['s']
                dist = math.hypot(n['sx'] - prev['sx'], n['sy'] - prev['sy'])
                n['from_prev_px'] = round(dist, 1)
                if 0.005 < dt < 0.25 and dist > 400:
                    warnings.append(f't={t:.3f}s {hand} 手 {dt*1000:.0f}ms 内移动 {dist:.0f}px（line {prev["line"]}→{n["line"]}）')
            last[hand] = n
            if n['type'] == 2 and n['e'] > n['s'] + 0.03:
                holds.append({'hand': hand, 'e': n['e'], 'note': n})

    # 检查不同线之间 Flick 后同位 Tap/Hold。阈值是风险提示，不是官方规则。
    clicks = [n for n in notes if n['type'] in (1, 2, 3)]
    for a, b in zip(clicks, clicks[1:]):
        dt = b['s'] - a['s']
        if dt <= 0.005:
            continue
        if a['type'] == 3 and b['type'] in (1, 2) and dt < 0.18:
            dist = math.hypot(a['sx'] - b['sx'], a['sy'] - b['sy'])
            if dist < 90:
                warnings.append(f't={b["s"]:.3f}s Flick 后 {dt*1000:.0f}ms 同位接 Tap/Hold（跨线也检查）')

    phrases = collections.defaultdict(list)
    for n in notes:
        phrases[int(n['beat'] // 8)].append(n)
    phrase_rows = []
    for p, arr in sorted(phrases.items()):
        row = {'phrase': p, 'beat_start': p * 8, 'notes': len(arr),
               'L': sum(n['hand'] == 'L' for n in arr), 'R': sum(n['hand'] == 'R' for n in arr),
               'holds': sum(n['type'] == 2 for n in arr),
               'max_step_px': round(max((n.get('from_prev_px', 0) for n in arr), default=0), 1)}
        phrase_rows.append(row)
    return {'notes': notes, 'phrases': phrase_rows, 'warnings': warnings,
            'difficulty': info.get('difficulty'), 'method': 'heuristic-two-hand-v1'}


def _cost(n, prev, t):
    if prev is None:
        return abs(n['sx']) * 0.1
    dt = max(0.03, t - prev['s'])
    dist = math.hypot(n['sx'] - prev['sx'], n['sy'] - prev['sy'])
    return dist / (1 + min(dt, 1.0))


def markdown(result):
    notes = result['notes']
    out = ['# 全局双手推演', '',
           '> 启发式报告，不是真人游玩证明。L/R 根据屏幕实际位置、上一位置与 Hold 占用分配。', '',
           f'- 真实音符：{len(notes)}',
           f'- 左手：{sum(n["hand"] == "L" for n in notes)}；右手：{sum(n["hand"] == "R" for n in notes)}',
           f'- 风险：{len(result["warnings"])} 条', '',
           '| 8拍起点 | notes | L | R | Hold | 单手最大步距 px |', '|---:|---:|---:|---:|---:|---:|']
    for p in result['phrases']:
        out.append(f'| {p["beat_start"]} | {p["notes"]} | {p["L"]} | {p["R"]} | {p["holds"]} | {p["max_step_px"]} |')
    out += ['', '## 风险', '']
    out += [f'- {w}' for w in result['warnings'][:120]] or ['- 无']
    if len(result['warnings']) > 120:
        out.append(f'- ……另有 {len(result["warnings"]) - 120} 条，请用 --json 查看完整结果')
    return '\n'.join(out) + '\n'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('target')
    ap.add_argument('--out')
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args()
    chart, info = load(args.target)
    result = trace(chart, info)
    if args.out:
        with open(args.out, 'w', encoding='utf-8') as f:
            f.write(markdown(result))
        with open(os.path.splitext(args.out)[0] + '.json', 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(markdown(result))
    return 0


if __name__ == '__main__':
    sys.exit(main())
