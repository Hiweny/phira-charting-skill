"""按"结构分析 + 几何积木"批量产谱：给定音频分析结果，生成一张多线演出谱。

用法：
    python3 tools/build_from_song.py --analysis analysis.json --song "x.mp3" \
        --name "曲子名" --level "IN 13" --out ../charts/xxx --style starburst

风格预设：
    starburst  副歌星芒 + 边框 + 主线密集
    orbit      主歌公转 + 副歌扫线
    rose       尾声玫瑰线
"""

import argparse
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "phira-charting-skill", "tools"))

from chart_builder import Chart, event  # noqa: E402
from patterns import motif_x, section_motif, dedupe_and_limit_jumps  # noqa: E402
from phrase_engine import plan_phrases, summary as phrase_summary  # noqa: E402
from formations import create_cast, place_note  # noqa: E402
import geometry as geo  # noqa: E402


def beat_at(seconds, bpm):
    return seconds * bpm / 60.0


def sections_from(analysis, bpm):
    bounds = analysis["structure"]["boundaries"]
    out = []
    for index, (start, end) in enumerate(bounds):
        out.append((f"S{index}", beat_at(start, bpm), beat_at(end, bpm)))
    return out


def build(args):
    analysis = json.load(open(args.analysis, encoding="utf-8"))
    bpm = round(analysis["bpm"].get("static") or analysis["bpm"]["detected"], 2)
    duration = analysis["duration_seconds"]
    sections = sections_from(analysis, bpm)
    total = beat_at(duration, bpm)
    planner = getattr(args, "planner", "fixed")
    phrase_plans = plan_phrases(analysis, bpm) if planner == "onset" else []
    phrases_by_section = {}
    for phrase in phrase_plans:
        phrases_by_section.setdefault(phrase["section"], []).append(phrase)

    chart = Chart(bpm=bpm, song=args.song, name=args.name, charter="雨檐",
                  level=args.level, difficulty=float(args.level.split()[-1]), duration=duration)
    chart.meta["background"] = "bg.png"
    chart.meta["illustration"] = "illustration.jpg"

    main = chart.add_line("Main", group=0)
    # speed 用社区默认值 10（屏高/拍），实测在编辑器里能正常下坠。
    main.speed([event(0, 1.0, 10.0, 10.0)])
    main.movey([event(0, 1.0, 0, 0)])
    main.rotate([event(0, 1.0, 0, 0)])
    main.alpha([event(0, 1.0, 255, 255)])
    # 三条"有音符"的演奏线：主线自上而下，左线偏左，右线自下而上。
    # 社区谱的空间感来自音符也属于不同线，而不只是后台装饰线多。
    left = chart.add_line("PlayLeft", group=0)
    right = chart.add_line("PlayRight", group=0)
    for line, y, deg in ((left, 60, -8), (right, -60, 8)):
        line.speed([event(0, 1.0, 10.0, 10.0)])
        line.movey([event(0, 1.0, y, y)])
        line.rotate([event(0, 1.0, deg, deg)])
        line.alpha([event(0, 1.0, 255, 255)])
    play_lines = [main, left, right]
    rays = [chart.add_line(f"Ray{i:02d}", group=chart.add_group("Rays")) for i in range(12)]
    frame = [chart.add_line(f"Frame{i}", group=chart.add_group("Frame")) for i in range(4)]
    orbits = [chart.add_line(f"Orbit{i}", group=chart.add_group("Orbit")) for i in range(2)]
    curve = chart.add_line("Curve", group=chart.add_group("Curve"))
    for line in rays + frame + orbits + [curve]:
        geo.spawn(line, 0)
        line.alpha([event(0, 0.01, 0, 0)])

    geo.build_frame(frame, center=(-300, 60), size=280, beat=0)
    for line in frame:
        geo.pulse(line, 0, total, period=8, peak=90)

    labels = analysis.get("structure", {}).get("energy_labels", [])
    last_emitted_b = None
    # 每个段落按能量选演出和键型母题；每隔 8 拍镜像一次，避免整段复读。
    for index, (name, start, end) in enumerate(sections):
        span = max(1.0, end - start)
        energy = labels[index] if index < len(labels) else ("high" if span > 20 and index % 2 else "mid")
        high = energy == "high"
        motif = section_motif(index, energy)
        # onset 路线的主角是真实载音符 Cast；不再用 12 条星芒和长期公转线盖住几何顶点。
        # fixed 旧路线完整保留原有背景，供历史对照。
        if planner != "onset":
            if high:
                if args.style == "starburst":
                    beats = [b for b in range(int(start), int(end), 4)]
                    geo.starburst(rays, start, beats, duration=0.45, alpha=80)
                    geo.sweep(orbits[0], start, start + 4, -60, 60)
                else:
                    geo.orbit(orbits[0], start, end, cx=0, cy=0, radius=300, samples=48, turns=4)
                    geo.spin(orbits[1], start, min(end, start + 8), turns=2)
            else:
                geo.orbit(orbits[0], start, end, cx=-120, cy=40, radius=280, samples=32, turns=2)
        if planner == "onset":
            # v2：每个 8 拍先有计划，再物化成 note；每颗都可在 phrase-plan 中审计真实声音来源。
            for phrase in phrases_by_section.get(index, []):
                mirror = phrase["index"] % 2 == 1
                primary = play_lines[phrase["primary_line"]]
                cast_lines, cast_kind = create_cast(chart, phrase)
                for j, item in enumerate(phrase["notes"]):
                    # 网格只组织乐句；真实落音保留 onset 微小时值，grid-fill 没有 raw_beat 时才用网格。
                    b = item.get("raw_beat", item["beat"])
                    x = motif_x(phrase["motif"], j, phrase["index"], mirror)
                    # 一句 mainly 留在一条载线，句尾 1/4 才交接，避免无引导地每键换线。
                    line = primary if j < max(1, len(phrase["notes"]) * 3 // 4) else play_lines[(phrase["primary_line"] + 1) % 3]
                    above = -1 if line is right else 1
                    cast_line, cast_x, cast_above, cast_screen_x = place_note(cast_lines, cast_kind, j, x)
                    screen_x = x
                    if cast_line is not None:
                        line, x, above, screen_x = cast_line, cast_x, cast_above, cast_screen_x
                    kind = item["kind"]
                    if kind == "hold":
                        line.hold(b, b + item.get("duration", 1.0), x, above=above)
                    elif kind == "flick":
                        line.flick(b, x, above=above)
                    elif kind == "drag":
                        line.add_note(4, b, None, x, above=above)
                    elif (high and item["accent"] and j > 0 and j % (2 if cast_kind == "anchor" else 8) == 0
                          and (last_emitted_b is None or (b - last_emitted_b) * 60.0 / bpm >= 0.25)):
                        # 静态重音吸到计划正拍形成双押；运动线组保留 raw onset，用 Flick 强调。
                        if cast_kind == "anchor":
                            b = item["beat"]
                            if line is main:
                                main.tap(b, -184 if not mirror else 184)
                                main.tap(b, 184 if not mirror else -184)
                            else:
                                line.tap(b, x, above=above)
                                main.tap(b, -184 if screen_x >= 0 else 184)
                        else:
                            # 几何线组本身已在跑动；重音用 Flick 强调，不再塞入第三只手。
                            line.flick(b, x, above=above)
                    else:
                        line.tap(b, x, above=above)
                    last_emitted_b = b
            continue

        step = 0.25 if high else (0.5 if energy == "mid" else 1.0)
        i = 0
        b = math.ceil(start)  # 对齐整拍网格，否则小数段起点会让"每 4 拍双押"永远不触发
        while b < end - 1e-6:
            phrase = int((b - start) // 8)
            mirror = phrase % 2 == 1
            # 每个 8 拍乐句换母题；同一母题也不连续复读两遍。
            phrase_motif = section_motif(index + phrase, energy)
            x = motif_x(phrase_motif, i, phrase, mirror)
            if phrase % 3 == 0:
                line = main
            elif phrase % 3 == 1:
                # 不按 x 把左右手"锁死"在某条线上；让每条演奏线都经历跨侧与回位。
                line = play_lines[(i // 2) % 3]
            else:
                line = play_lines[i % 3]
            above = -1 if line is right else 1
            if high and abs(b - round(b)) < 1e-6 and int(round(b)) % 4 == 0:
                main.tap(b, -184 if not mirror else 184)
                main.tap(b, 184 if not mirror else -184)
            elif (i % 24 == 20 and energy == "low") or (i % 32 == 20 and energy == "mid"):
                line.hold(b, min(b + 1.0, end), x, above=above)
                b += 1.0
                i += 1
                continue
            elif i % 16 == 15:
                line.flick(b, x, above=above)
            elif (high and i % 8 in (3, 6)) or (energy == "mid" and i % 4 == 2) or (energy == "low" and i % 4 == 2):
                line.add_note(4, b, None, x, above=above)
            else:
                line.tap(b, x, above=above)
            i += 1
            b += step

    if planner != "onset":
        if args.style == "rose":
            geo.rose(curve, max(0, total - 40), total, radius=300, petals=5, samples=96)
        else:
            geo.lissajous(curve, total * 0.55, total * 0.55 + 8, ax=320, ay=220, fx=3, fy=2, samples=64)

    dedupe_and_limit_jumps(chart)
    # RPE 默认可见时间是 0.0；0 会按"0 秒可见"渲染成一片方块/白点，统一补 999999
    for line in chart.lines:
        for note in line.notes:
            note["visibleTime"] = 999999
            note["size"] = 0.9 if line.name.startswith("Cast-") else 1.0
            note["alpha"] = 255
            note["speed"] = 1
    chart.phrase_plans = phrase_plans
    return chart


def fix_info(path, song):
    text = open(path, encoding="utf-8").read()
    text = text.replace("format: null", "format: rpe").replace("aspectRatio: 1.0", "aspectRatio: 1.7777778")
    text = text.replace("illustration: illustration.png", "illustration: illustration.jpg")
    open(path, "w", encoding="utf-8").write(text)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--analysis", required=True)
    parser.add_argument("--song", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--level", default="IN 13")
    parser.add_argument("--out", required=True)
    parser.add_argument("--style", default="starburst")
    parser.add_argument("--planner", choices=("fixed", "onset"), default="fixed",
                        help="fixed=保留旧网格路线；onset=8拍乐句计划+真实 onset 微小时值，不自动补 grid-fill")
    args = parser.parse_args()

    chart = build(args)
    os.makedirs(args.out, exist_ok=True)
    chart.save(os.path.join(args.out, "chart.json"))
    info = os.path.join(args.out, "info.yml")
    chart.save_info(info)
    fix_info(info, args.song)
    if args.planner == "onset":
        from phrase_engine import markdown
        with open(os.path.join(args.out, "phrase-plan.json"), "w", encoding="utf-8") as f:
            json.dump({"summary": phrase_summary(chart.phrase_plans), "phrases": chart.phrase_plans}, f, ensure_ascii=False, indent=2)
        with open(os.path.join(args.out, "phrase-plan.md"), "w", encoding="utf-8") as f:
            f.write(markdown(chart.phrase_plans))
        print("planner", phrase_summary(chart.phrase_plans))
    print("lines", len(chart.lines), "notes", sum(len(line.notes) for line in chart.lines), "out", args.out)


if __name__ == "__main__":
    main()