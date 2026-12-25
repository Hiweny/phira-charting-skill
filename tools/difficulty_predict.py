#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""difficulty_predict.py —— 定数预测（公式来自 dh-114/phira-chart-ai 的标定）

    difficulty = 7.53
               + 2.34 · ln(1 + 平均密度[音符/s])
               + 0.40 · ln(1 + min(60, 峰值密度[音符/s]))
               + 0.64 · √(最大同刻按指数)

标定样本 25 张（12.6–15 档误差 ≤ ±0.5，整体 MAE 0.86，剔除离群 0.40）。
已知局限：不区分 Drag 占比 / 长条内嵌 / 手位切换；15+ 略低估 ~0.7。

用法：
    python3 tools/difficulty_predict.py <工程目录或 chart.json> [--bpm 145]
"""
import argparse
import json
import math
import os
import sys
import bisect


def beat_of(t):
    return t[0] + t[1] / max(t[2], 1)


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
    return json.load(open(cp, encoding='utf-8')), info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('target')
    ap.add_argument('--bpm', type=float, default=None)
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    chart, info = load(a.target)

    bpm = a.bpm
    bl = chart.get('BPMList') or []
    if not bpm:
        bpm = float(bl[0]['bpm']) if bl else 120.0
    per = 60.0 / bpm

    ts, press = [], []
    for ld in chart.get('judgeLineList') or []:
        for n in ld.get('notes') or []:
            if n.get('isFake') and n.get('isFake') != 0:
                continue
            b = beat_of(n['startTime'])
            ts.append(b * per)
            if n['type'] in (1, 2, 3):
                press.append(round(b * per, 3))
    ts.sort()
    if not ts:
        print('没有真音符')
        return 1

    dur = float(info.get('length') or 0) or (ts[-1] + 1.0)
    avg = len(ts) / max(dur, 1e-6)

    peak = 0
    for t in ts:
        i = bisect.bisect_left(ts, t)
        j = bisect.bisect_left(ts, t + 1.0)
        peak = max(peak, j - i)

    from collections import Counter
    c = Counter(press)
    same = max(c.values()) if c else 1

    pred = 7.53 + 2.34 * math.log(1 + avg) + 0.40 * math.log(1 + min(60, peak)) + 0.64 * math.sqrt(same)
    out = {
        'notes': len(ts), 'duration': round(dur, 1),
        'avg_density': round(avg, 2), 'peak_density_1s': peak,
        'max_same_time': same, 'predicted': round(pred, 2),
        'declared': info.get('difficulty'),
    }
    if out['declared'] is not None:
        out['delta'] = round(out['predicted'] - float(out['declared']), 2)

    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
    else:
        print('音符 %d | 时长 %.1fs | 平均密度 %.2f/s | 峰值(1s) %d | 最大同刻 %d'
              % (out['notes'], out['duration'], out['avg_density'],
                 out['peak_density_1s'], out['max_same_time']))
        print('预测定数：%.2f' % out['predicted'])
        if out.get('delta') is not None:
            flag = '  ⚠ 偏差>0.8，建议复核' if abs(out['delta']) > 0.8 else ''
            print('标称定数：%g  偏差 %+.2f%s' % (out['declared'], out['delta'], flag))
    return 0


if __name__ == '__main__':
    sys.exit(main())
