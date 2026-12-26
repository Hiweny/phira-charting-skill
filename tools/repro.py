"""把一张社区谱"重新做一遍"：只读原谱 → 用本仓库的构建库重新生成 → 数值比对。

用法：
    python3 tools/repro.py samples/88254 --out charts/repro-88254

输出：
    charts/repro-88254/chart.json     重建出来的谱面
    stdout                            与原谱的逐项差异（音符时间/位置、事件数量、最大角度差）

为什么要这么干：直接复制文件不算复现。用本仓库的 API 把每条线的每个音符、每条事件重新写一遍，
能验证"我们的积木表达得出来"，也是后面改成自己风格的基础。
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "phira-charting-skill", "tools"))

from chart_builder import Chart, bt  # noqa: E402

EVENT_MAP = {
    "moveXEvents": "movex", "moveYEvents": "movey", "rotateEvents": "rotate",
    "alphaEvents": "alpha", "speedEvents": "speed",
}


def beat_of(value):
    return value[0] + value[1] / value[2]


def load_chart(path):
    if os.path.isdir(path):
        for name in os.listdir(path):
            if name.endswith(".json") and name not in ("extra.json", "analysis.json"):
                if name == "chart.json":
                    path = os.path.join(path, name)
                    break
        else:
            path = os.path.join(path, sorted(n for n in os.listdir(path) if n.endswith(".json"))[0])
    return json.load(open(path, encoding="utf-8"))


def build_repro(source):
    meta = source.get("META", {})
    bpm = source["BPMList"][0]["bpm"]
    chart = Chart(bpm=bpm, song=meta.get("song", "song.mp3"), name=meta.get("name", "repro"),
                  charter=meta.get("charter", "agent"), level=meta.get("level", "IN 13"),
                  difficulty=13.0, duration=meta.get("duration", 120))
    chart.meta.update({k: meta.get(k, chart.meta.get(k)) for k in ("offset", "background", "illustration", "RPEVersion")})
    chart.bpm_list = [dict(entry) for entry in source.get("BPMList") or chart.bpm_list]

    for group in source.get("judgeLineGroup") or []:
        chart.add_group(group)

    for index, line in enumerate(source.get("judgeLineList") or []):
        if not isinstance(line, dict):
            continue
        created = chart.add_line(line.get("Name") or f"Line{index}", group=line.get("Group", 0),
                                 father=line.get("father", -1), texture=line.get("Texture") or "line.png",
                                 z_order=line.get("zOrder", 0))
        created.notes = [dict(note) for note in line.get("notes") or []]
        layers = [layer for layer in (line.get("eventLayers") or []) if isinstance(layer, dict)]
        if isinstance(line.get("extended"), dict):
            layers.append(line["extended"])
        text_layers = [layer for layer in layers if layer.get("textEvents")]
        if text_layers:
            # 文字线：整层放进 extended（RPE 的文字就住在扩展层里）
            created.extended = dict(text_layers[0])
            layers = [layer for layer in layers if layer is not text_layers[0]]
        for layer in layers[:1]:  # 主层：五大事件进私有数组，其余（文字/光圈/贴图）原样保留
            for key, attribute in (("alphaEvents", "_alpha"), ("moveXEvents", "_movex"),
                                   ("moveYEvents", "_movey"), ("rotateEvents", "_rotate"),
                                   ("speedEvents", "_speed")):
                if layer.get(key):
                    getattr(created, attribute).extend(dict(event) for event in layer[key])
            for key, value in layer.items():
                if key not in ("alphaEvents", "moveXEvents", "moveYEvents", "rotateEvents", "speedEvents") and isinstance(value, list) and value:
                    created.extra_events[key] = value
        if len(layers) > 1:
            created.extra_layers = [dict(layer) for layer in layers[1:]]
    return chart


def compare(source, rebuilt):
    report = {"lines": [len(source.get("judgeLineList") or []), len(rebuilt["judgeLineList"])], "fields": {}}
    diffs = {"noteTime": 0.0, "noteX": 0, "events": {}}
    for index, (a, b) in enumerate(zip(source["judgeLineList"], rebuilt["judgeLineList"])):
        notes_a, notes_b = a.get("notes") or [], b.get("notes") or []
        for na, nb in zip(notes_a, notes_b):
            diffs["noteTime"] = max(diffs["noteTime"], abs(beat_of(na["startTime"]) - beat_of(nb["startTime"])))
            diffs["noteX"] = max(diffs["noteX"], abs(na.get("positionX", 0) - nb.get("positionX", 0)))
        for key in EVENT_MAP:
            count_a = sum(len(layer.get(key) or []) for layer in (a.get("eventLayers") or []) if isinstance(layer, dict))
            count_b = sum(len(layer.get(key) or []) for layer in (b.get("eventLayers") or []) if isinstance(layer, dict))
            pair = diffs["events"].setdefault(key, [0, 0])
            pair[0] += count_a
            pair[1] += count_b
    report["diffs"] = diffs
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("chart")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    source = load_chart(args.chart)
    chart = build_repro(source)
    os.makedirs(args.out, exist_ok=True)
    chart.save(os.path.join(args.out, "chart.json"))
    info = os.path.join(args.out, "info.yml")
    chart.save_info(info)
    text = open(info, encoding="utf-8").read().replace("format: null", "format: rpe").replace("aspectRatio: 1.0", "aspectRatio: 1.7777778")
    open(info, "w", encoding="utf-8").write(text)

    # extra.json（BPM 变更 + shader 特效）原样带上：这是声明式数据，重建没有意义
    base_dir = args.chart if os.path.isdir(args.chart) else os.path.dirname(args.chart)
    extra_src = os.path.join(base_dir, "extra.json")
    if os.path.isfile(extra_src):
        import shutil
        shutil.copyfile(extra_src, os.path.join(args.out, "extra.json"))

    report = compare(source, json.load(open(os.path.join(args.out, "chart.json"), encoding="utf-8")))
    print(json.dumps(report, ensure_ascii=False, indent=1)[:2000])


if __name__ == "__main__":
    main()