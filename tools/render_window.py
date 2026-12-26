#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""为编辑器真机渲染选代表窗口：同时考虑真实 note 与线事件，不盲目固定 30 秒。"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from playability_check import Timing, beat_of, load  # noqa: E402


def choose(target, length=6.0):
    chart, info = load(target)
    timing = Timing(chart.get('BPMList'))
    offset = float(info.get('offset') or chart.get('META', {}).get('offset') or 0) / 1000.0
    notes = []
    cast_notes = []
    activity = []
    for line in chart.get('judgeLineList') or []:
        for n in line.get('notes') or []:
            if n.get('isFake') and n.get('isFake') != 0:
                continue
            note_time = timing.sec(beat_of(n['startTime'])) + offset
            notes.append(note_time)
            if (line.get('Name') or '').startswith('Cast-'):
                cast_notes.append(note_time)
        layers = [x for x in (line.get('eventLayers') or []) if isinstance(x, dict)]
        if isinstance(line.get('extended'), dict):
            layers.append(line['extended'])
        for layer in layers:
            for key in ('moveXEvents', 'moveYEvents', 'rotateEvents'):
                for e in layer.get(key) or []:
                    activity.append(timing.sec(beat_of(e['startTime'])) + offset)
    if not notes:
        raise ValueError('没有真实 note，无法选渲染窗口')
    start_min = max(0.0, min(notes))
    start_max = max(start_min, max(notes) - length)
    best = None
    t = start_min
    while t <= start_max + 1e-6:
        nn = sum(t <= x < t + length for x in notes)
        ee = sum(t <= x < t + length for x in activity)
        cast_nn = sum(t <= x < t + length for x in cast_notes)
        # 自制谱优先展示真实载音符几何线组；背景事件只少量加分，不能再让星芒抢走验收窗口。
        score = nn + cast_nn * 1.5 + min(ee, 300) * 0.03
        row = {'start': round(t, 3), 'end': round(t + length, 3), 'notes': nn,
               'cast_notes': cast_nn, 'motion_events': ee, 'score': round(score, 2)}
        if nn >= 4 and (best is None or row['score'] > best['score']):
            best = row
        t += 0.5
    if best is None:
        best = {'start': round(start_min, 3), 'end': round(start_min + length, 3),
                'notes': 0, 'motion_events': 0, 'score': 0}
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('target')
    ap.add_argument('--length', type=float, default=6.0)
    ap.add_argument('--out')
    args = ap.parse_args()
    result = choose(args.target, args.length)
    if args.out:
        with open(args.out, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
