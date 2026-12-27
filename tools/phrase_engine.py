#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""8 拍乐句计划：先按网格组织候选，再保留原始 onset 微小时值。

网格 beat 负责乐句、重音和手型；raw_beat 负责最终落音，避免“来源是 onset”
却因为全部吸到 1/4 拍而仍然不同步。没有分轨证据时只使用 pulse/accent/mixed。
每个 note 都保留 origin：onset / drum+onset / grid-fill，便于审计生成器是否只铺网格。
"""
import json
import math


def _sections(analysis, bpm):
    bounds = analysis.get('structure', {}).get('boundaries') or [(0, analysis['duration_seconds'])]
    labels = analysis.get('structure', {}).get('energy_labels') or []
    return [(i, s * bpm / 60.0, e * bpm / 60.0,
             labels[i] if i < len(labels) else 'mid')
            for i, (s, e) in enumerate(bounds)]


def _onset_slots(analysis, bpm, start, end):
    ons = analysis.get('onsets') or {}
    default = ons.get('default_times') or []
    drums = ons.get('drum_times') or []
    slots = {}
    for source, times, weight in (('onset', default, 1.0), ('drum', drums, 1.25)):
        for sec in times:
            raw = float(sec) * bpm / 60.0
            if raw < start or raw >= end:
                continue
            b = round(raw * 4) / 4
            # BPM 网格只负责组织乐句，不能拿它审查真实 onset 是否“够准”。
            # 网格偏掉时仍然保留真实声音；quantize_error_beats 负责记录网格误差。
            if b < start or b >= end:
                continue
            row = slots.setdefault(b, {'beat': b, 'score': 0.0, 'sources': set(), 'raw_error': [], 'raw_by_source': {}})
            row['score'] += weight
            row['sources'].add(source)
            row['raw_error'].append(abs(raw - b))
            row['raw_by_source'].setdefault(source, []).append(raw)
    out = []
    for b, row in slots.items():
        # 正拍只加很小的优先级，防止网格压过真正的 onset 强度。
        downbeat = abs(b - round(b)) < 1e-6
        score = row['score'] + (0.12 if downbeat else 0)
        # 同一个网格槽可能有两个不同真实 onset，不能取平均造出“都不在声音上”的第三时刻。
        # 有默认 onset 时优先它（sync_check 也以此核对），否则使用鼓 onset 中最靠网格的一颗。
        candidates_raw = row['raw_by_source'].get('onset') or row['raw_by_source'].get('drum')
        raw_beat = min(candidates_raw, key=lambda raw: abs(raw - b))
        out.append({'beat': b, 'raw_beat': raw_beat,
                    'micro_offset_beats': raw_beat - b,
                    'score': score, 'sources': sorted(row['sources']),
                    'origin': '+'.join(sorted(row['sources'])),
                    'accent': bool(downbeat or score >= 2.4),
                    'quantize_error_beats': round(max(row['raw_error']), 4)})
    return sorted(out, key=lambda n: n['beat'])


def _fill_grid(start, end, energy, selected):
    existing = set(n['beat'] for n in selected)
    step = 0.5 if energy == 'high' else 1.0 if energy == 'mid' else 2.0
    b = math.ceil(start / step) * step
    out = list(selected)
    while b < end - 1e-6:
        if b not in existing and not any(abs(b - x) < 0.25 for x in existing):
            out.append({'beat': b, 'score': 0.0, 'sources': [], 'origin': 'grid-fill',
                        'accent': abs(b - round(b)) < 1e-6, 'quantize_error_beats': None})
            existing.add(b)
        b += step
    return sorted(out, key=lambda n: n['beat'])


def plan_phrases(analysis, bpm):
    ons = analysis.get('onsets') or {}
    if not ons.get('default_times') or not ons.get('drum_times'):
        raise ValueError('analysis.json 缺少完整 default_times/drum_times；请用当前 analyze_music.py 重新分析，不能用前 20 个 sample 假装全曲 onset')
    phrases = []
    phrase_index = 0
    low_run_pos = 0
    for section_index, sec_start, sec_end, energy in _sections(analysis, bpm):
        start = math.ceil(sec_start)
        while start < sec_end - 0.5:
            end = min(start + 8, math.floor(sec_end))
            if end - start < 1:
                break
            candidates = _onset_slots(analysis, bpm, start, end)
            cap = {'high': 34, 'mid': 22, 'low': 9}.get(energy, 18)
            if len(candidates) > cap:
                chosen = sorted(candidates, key=lambda n: (-n['score'], n['beat']))[:cap]
                candidates = sorted(chosen, key=lambda n: n['beat'])
            # 稀疏段宁可留白，也不为凑 NPS 发明没有声音依据的 grid-fill。
            # 真正需要网格补点时应在人工乐句计划里显式写出，而不是默认自动填满。

            notes = []
            hold_used = False
            for i, n in enumerate(candidates):
                n = dict(n)
                gap = n['beat'] - candidates[i - 1]['beat'] if i else 99
                # Drag 用于弱细分连接；Flick 只给句尾重音；Hold 只给句尾留白。
                n['kind'] = 'tap'
                if (i == len(candidates) - 1 and end - n['beat'] >= 2.0
                        and (energy in ('low', 'mid') and (energy == 'low' or phrase_index % 2 == 0)
                             or energy == 'high' and phrase_index % 3 == 0)):
                    n['kind'] = 'hold'
                    n['duration'] = min(2.0, end - n['beat'])
                    hold_used = True
                elif (i == len(candidates) - 1 and len(candidates) >= 3
                      and (n['accent'] or energy == 'high') and energy != 'low'):
                    n['kind'] = 'flick'
                elif (not hold_used and energy != 'low' and i < len(candidates) - 1
                      and (candidates[i + 1]['beat'] - n['beat']) >= 3.0
                      and end - n['beat'] >= 3.0):
                    # 句中有 >=3 拍的长音空隙：给一个 Hold，画面多一块空间色块
                    n['kind'] = 'hold'
                    n['duration'] = min(2.0, (candidates[i + 1]['beat'] - n['beat']) - 0.5)
                    hold_used = True
                elif i and gap <= 0.5 and not n['accent'] and i % 4 in (1, 2):
                    n['kind'] = 'drag'
                notes.append(n)

            # 低能连续句采用“写一句、留一句”：完整 8 拍留白，而不是把每句都填满后再降 NPS。
            # rest 保留被抑制的候选数，便于审计音乐选择，不会静默丢 onset。
            if energy == 'low':
                rest = low_run_pos % 2 == 0
                low_run_pos += 1
            else:
                rest = False
                low_run_pos = 0
            suppressed = len(notes) if rest else 0

            phrases.append({
                'index': phrase_index, 'section': section_index,
                'start': start, 'end': end, 'energy': energy,
                'motif': ('pingpong' if energy == 'high' else 'breathe' if energy == 'low' else
                          ('stair', 'zigzag', 'anchor', 'stream')[phrase_index % 4]),
                'primary_line': phrase_index % 3,
                'focus': ('expand' if energy == 'high' else 'hold-and-release' if energy == 'low' else 'travel'),
                'rhythm_source': 'mixed' if any(len(n['sources']) > 1 for n in notes) else 'pulse',
                'rest': rest, 'rest_notes_suppressed': suppressed,
                'notes': [] if rest else notes,
            })
            phrase_index += 1
            start = end
    # 句尾 Flick 后若很快还有下一颗，手腕尚未回位就容易撞同位 Tap/Hold。
    # 这种边界重音保留为 Tap；Flick 只留在确有回位时间的句尾。
    ordered = [n for p in phrases for n in p['notes']]
    for current, following in zip(ordered, ordered[1:]):
        if current['kind'] != 'flick':
            continue
        current_b = current.get('raw_beat', current['beat'])
        following_b = following.get('raw_beat', following['beat'])
        if 0 < (following_b - current_b) * 60.0 / bpm < 0.24:
            current['kind'] = 'tap'
    return phrases


def summary(phrases):
    notes = [n for p in phrases for n in p['notes']]
    origins = {}
    kinds = {}
    for n in notes:
        origins[n['origin']] = origins.get(n['origin'], 0) + 1
        kinds[n['kind']] = kinds.get(n['kind'], 0) + 1
    return {'phrases': len(phrases), 'notes': len(notes), 'origins': origins, 'kinds': kinds,
            'rest_phrases': sum(bool(p.get('rest')) for p in phrases),
            'rest_notes_suppressed': sum(p.get('rest_notes_suppressed', 0) for p in phrases),
            'onset_ratio': round(sum(v for k, v in origins.items() if k != 'grid-fill') / max(1, len(notes)), 4)}


def markdown(phrases):
    s = summary(phrases)
    out = ['# 8 拍乐句计划', '',
           f'- 乐句 {s["phrases"]}；计划音符 {s["notes"]}；onset 来源占比 {s["onset_ratio"]:.1%}',
           f'- 完整留白乐句 {s["rest_phrases"]}；为留白抑制候选 {s["rest_notes_suppressed"]}',
           f'- 类型：{s["kinds"]}', f'- 来源：{s["origins"]}', '',
           '| # | 拍区间 | 能量 | 母题 | 主线 | notes | onset | grid-fill | 焦点 |',
           '|---:|---:|---|---|---:|---:|---:|---:|---|']
    for p in phrases:
        onset = sum(n['origin'] != 'grid-fill' for n in p['notes'])
        fill = len(p['notes']) - onset
        out.append(f'| {p["index"]} | {p["start"]:g}–{p["end"]:g} | {p["energy"]} | {p["motif"]} | {p["primary_line"]} | {len(p["notes"])} | {onset} | {fill} | {p["focus"]} |')
    return '\n'.join(out) + '\n'


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('analysis')
    ap.add_argument('--bpm', type=float)
    ap.add_argument('--out')
    args = ap.parse_args()
    analysis = json.load(open(args.analysis, encoding='utf-8'))
    bpm = args.bpm or analysis['bpm']['detected']
    phrases = plan_phrases(analysis, bpm)
    text = markdown(phrases)
    if args.out:
        open(args.out, 'w', encoding='utf-8').write(text)
        open(args.out.rsplit('.', 1)[0] + '.json', 'w', encoding='utf-8').write(json.dumps({'summary': summary(phrases), 'phrases': phrases}, ensure_ascii=False, indent=2))
    print(text)
