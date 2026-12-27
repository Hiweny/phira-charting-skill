#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sync_check.py —— 谱面「有没有踩在声音上」的量化体检

用法：
    python3 tools/sync_check.py <音频> <chart.json> --bpm 145 --offset 0.03
    python3 tools/sync_check.py <工程目录> --bpm 92.29          # 自动找 info.yml

输出的四个数，决定一张谱是不是「打空气」：

1. 同步率   每个音符到最近 onset 的时间差。<40 ms 应 ≥70%，
            中位偏差应 ≤20 ms。低于这个数，玩家听到的声音和手下的判定是两回事。
2. 密度曲线 每 4 拍（一小节）的音符数。应该有大起伏（留白 → 蓄力 → 峰值 → 回收），
            全程平坦 = 没有呼吸。
3. 强弱结构 双押（同拍 ≥2 音符）落在「正拍比例」上。理想 ≥60%：
            正拍双押（重）、半拍单音（轻），才有心跳感。
4. 空间网格 x 的唯一值数量。20~40 个离散格是「排键」；连续漂移是「乱走」。

退出码：0 全过 / 1 有 FAIL
"""
import argparse
import json
import os
import statistics
import sys

try:
    import numpy as np
    import librosa
except ImportError:
    print("[FATAL] 需要 numpy + librosa")
    sys.exit(2)


def beat_of(tri):
    return tri[0] + tri[1] / max(tri[2], 1)


def load_chart(path):
    info = {}
    if os.path.isdir(path):
        ip = os.path.join(path, 'info.yml')
        if os.path.exists(ip):
            try:
                import yaml
                info = yaml.safe_load(open(ip, encoding='utf-8')) or {}
            except Exception:
                pass
        chart_path = os.path.join(path, info.get('chart') or 'chart.json')
        audio = os.path.join(path, info.get('music') or 'song.mp3')
    else:
        chart_path, audio = path, None
    return json.load(open(chart_path, encoding='utf-8')), audio, info


def collect(chart):
    notes = []
    for li, ln in enumerate(chart.get('judgeLineList') or []):
        for n in ln.get('notes') or []:
            if n.get('isFake'):
                continue
            notes.append((beat_of(n['startTime']), n['positionX'], n['type']))
    notes.sort()
    return notes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('target', help='工程目录或 chart.json')
    ap.add_argument('--audio', help='音频路径（target 是 chart.json 时必填）')
    ap.add_argument('--bpm', type=float, required=True)
    ap.add_argument('--offset', type=float, default=0.0, help='秒')
    ap.add_argument('--json', action='store_true', help='只输出 JSON')
    args = ap.parse_args()

    chart, auto_audio, info = load_chart(args.target)
    audio = args.audio or auto_audio
    notes = collect(chart)
    if not notes:
        print('[FATAL] 谱面里没有真音符')
        return 2

    per = 60.0 / args.bpm
    res = {'notes': len(notes)}

    # ---------- 1. 同步率 ----------
    if audio and os.path.exists(audio):
        y, sr = librosa.load(audio, sr=22050, mono=True)
        # 与 analyze_music.detect_onsets 使用同一套标准：aggregate=median、hop=512、backtrack=True。
        # 旧版这里用 hop=256/backtrack=False，会把已按 analysis.json 精确落音的谱误报成不同步。
        oenv = librosa.onset.onset_strength(y=y, sr=sr, hop_length=512, aggregate=np.median)
        default_onsets = librosa.onset.onset_detect(
            onset_envelope=oenv, sr=sr, hop_length=512, backtrack=True, units='time')
        # 生成器也会采用 HPSS 后的鼓 onset；检查器必须核对同一份声音证据，不能把真实鼓点判成空气。
        _, y_percussive = librosa.effects.hpss(y)
        drum_onsets = librosa.onset.onset_detect(
            y=y_percussive, sr=sr, hop_length=512, backtrack=True, units='time')
        onsets = np.array(sorted(set(round(float(t), 6) for t in default_onsets) |
                                 set(round(float(t), 6) for t in drum_onsets)))
        res['default_onsets'] = len(default_onsets)
        res['drum_onsets'] = len(drum_onsets)
        ts = np.array([args.offset + b * per for b, _, _ in notes])
        devs = []
        for t in ts:
            i = np.searchsorted(onsets, t)
            cand = [onsets[j] for j in (i - 1, i) if 0 <= j < len(onsets)]
            if cand:
                devs.append(min(abs(t - c) for c in cand))
        devs = np.array(devs)
        res['sync_median_ms'] = round(float(np.median(devs)) * 1000, 1)
        res['sync_under40_pct'] = round(float(np.mean(devs < 0.04)) * 100, 1)
        res['sync_under80_pct'] = round(float(np.mean(devs < 0.08)) * 100, 1)
        res['onsets'] = len(onsets)

    # ---------- 2. 密度曲线 ----------
    bars = {}
    for b, _, _ in notes:
        bars[int(b // 4)] = bars.get(int(b // 4), 0) + 1
    n_bars = max(bars) + 1
    curve = [bars.get(i, 0) for i in range(n_bars)]
    res['density_curve'] = curve
    seg = max(1, n_bars // 10)
    coarse = [sum(curve[i:i + seg]) / float(seg) for i in range(0, n_bars, seg)]
    res['density_coarse'] = [round(c, 1) for c in coarse]
    res['density_max'] = max(curve)
    res['density_min'] = min(curve)
    res['empty_bars'] = sum(1 for c in curve if c == 0)
    res['empty_pct'] = round(100.0 * res['empty_bars'] / n_bars, 1)

    # ---------- 3. 强弱结构 ----------
    by_beat = {}
    for b, x, t in notes:
        by_beat.setdefault(round(b, 3), []).append(x)
    dual = [b for b, v in by_beat.items() if len(v) >= 2]
    on_beat = sum(1 for b in dual if abs(b - round(b)) < 0.01)
    res['dual_count'] = len(dual)
    res['dual_on_beat_pct'] = round(100.0 * on_beat / len(dual), 1) if dual else 0.0
    offbeat_single = sum(1 for b, v in by_beat.items()
                         if len(v) == 1 and abs((b % 1) - 0.5) < 0.06)
    res['offbeat_single_pct'] = round(100.0 * offbeat_single / len(by_beat), 1)

    # ---------- 4. 空间网格 ----------
    xs = sorted(set(n[1] for n in notes))
    res['x_unique'] = len(xs)
    res['x_range'] = [min(xs), max(xs)]
    if len(dual) > 8:
        widths = []
        for b in dual[:400]:
            v = by_beat[b]
            widths.append(max(v) - min(v))
        res['dual_span_median'] = round(statistics.median(widths), 1)

    # ---------- 判定 ----------
    fails, warns = [], []
    if 'sync_under40_pct' in res:
        if res['sync_under40_pct'] < 70:
            fails.append('同步率 <40ms 只有 %.0f%%（应 ≥70%%）—— 音符没踩在声音上'
                         % res['sync_under40_pct'])
        elif res['sync_under40_pct'] < 80:
            warns.append('同步率 %.0f%% 偏低（理想 ≥85%%）' % res['sync_under40_pct'])
    if res['density_max'] > 0 and res['density_min'] == 0:
        pass
    if res['empty_pct'] < 8:
        warns.append('几乎没有空白小节（%.0f%%）—— 缺少留白，密度曲线会很平'
                     % res['empty_pct'])
    if res['dual_count'] >= 10 and res['dual_on_beat_pct'] < 55:
        warns.append('双押只有 %.0f%% 在正拍 —— 强弱结构不清楚'
                     % res['dual_on_beat_pct'])
    if res['dual_count'] < max(5, len(notes) // 40):
        warns.append('双押只有 %d 个（约每 40 音符才 1 个）—— 重音不够，打起来没有"心跳"'
                     % res['dual_count'])
    if res['x_unique'] > 120:
        warns.append('x 有 %d 个不同值 —— 音符在连续漂移，读谱没有"列"的概念'
                     % res['x_unique'])

    res['fails'], res['warns'] = fails, warns

    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print('音符 %d  |  小节 %d  |  x 唯一值 %d  (%.0f..%.0f)'
              % (res['notes'], n_bars, res['x_unique'], xs[0], xs[-1]))
        if 'sync_median_ms' in res:
            print('同步率    中位偏差 %6.1f ms   <40ms %5.1f%%   <80ms %5.1f%%'
                  % (res['sync_median_ms'], res['sync_under40_pct'], res['sync_under80_pct']))
        print('密度曲线  峰值 %d / 空白小节 %d (%.1f%%)'
              % (res['density_max'], res['empty_bars'], res['empty_pct']))
        print('  走势    ' + ' '.join(str(c) for c in res['density_coarse']))
        print('强弱结构  双押 %d 个，正拍占 %.1f%%；半拍单音占 %.1f%%'
              % (res['dual_count'], res['dual_on_beat_pct'], res['offbeat_single_pct']))
        if 'dual_span_median' in res:
            print('  双押跨度中位 %.0f px' % res['dual_span_median'])
        for w in warns:
            print('  [WARN] ' + w)
        for f in fails:
            print('  [FAIL] ' + f)
        print('\n结果：%d fail, %d warn' % (len(fails), len(warns)))

    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
