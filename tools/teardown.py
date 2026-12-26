"""谱面结构解剖：把一张谱面拆成"哪条线干什么、事件怎么分布、音符怎么走"。

用法：
    python3 tools/teardown.py samples/78646 -o frames/teardown-78646

输出：
    teardown.json  机器可读的完整结构
    teardown.md    人读版（线角色 / 事件密度 / 音符时段 / 几何手法）
"""

import argparse
import json
import os
from collections import Counter, defaultdict

EVENT_KEYS = ["moveXEvents", "moveYEvents", "rotateEvents", "alphaEvents", "speedEvents",
              "scaleXEvents", "scaleYEvents", "colorEvents", "paintEvents", "textEvents",
              "inclineEvents", "gifEvents"]
NOTE_TYPES = {1: "tap", 2: "hold", 3: "flick", 4: "drag"}


def beat(value):
    if isinstance(value, list) and len(value) == 3:
        return value[0] + value[1] / value[2]
    return float(value)


def layers(line):
    out = [layer for layer in (line.get('eventLayers') or []) if isinstance(layer, dict)]
    if isinstance(line.get('extended'), dict):
        out.append(line['extended'])
    return out


def collect_events(line):
    events = defaultdict(list)
    for layer in layers(line):
        for key in EVENT_KEYS:
            for event in layer.get(key) or []:
                events[key].append({
                    "start": round(beat(event["startTime"]), 3),
                    "end": round(beat(event["endTime"]), 3),
                    "from": event.get("start"),
                    "to": event.get("end"),
                    "easing": event.get("easingType"),
                })
    for key in events:
        events[key].sort(key=lambda item: item["start"])
    return events


def describe_line(index, line):
    notes = line.get("notes") or []
    events = collect_events(line)
    xs = [note.get("positionX", 0) for note in notes]
    types = Counter(NOTE_TYPES.get(note.get("type"), str(note.get("type"))) for note in notes)
    beats = sorted(beat(note["startTime"]) for note in notes)
    gaps = [round(b - a, 3) for a, b in zip(beats, beats[1:])]
    span = [round(beats[0], 2), round(beats[-1], 2)] if beats else None
    rotate_total = sum(abs(e["to"] - e["from"]) for e in events["rotateEvents"] if isinstance(e.get("to"), (int, float)))
    return {
        "index": index,
        "name": line.get("Name"),
        "texture": line.get("Texture"),
        "group": line.get("Group"),
        "father": line.get("father", -1),
        "noteCount": len(notes),
        "noteTypes": dict(types),
        "beatSpan": span,
        "xRange": [min(xs), max(xs)] if xs else None,
        "xUnique": len(set(xs)),
        "gapMedian": round(sorted(gaps)[len(gaps) // 2], 3) if gaps else None,
        "events": {key: len(value) for key, value in events.items() if value},
        "rotateAbsSum": round(rotate_total, 1),
        "alphaMin": min((e["to"] for e in events["alphaEvents"] if isinstance(e.get("to"), (int, float))), default=None),
        "role": role_of(line, notes, events),
        "eventDetail": {key: value[:40] for key, value in events.items()},
    }


def role_of(line, notes, events):
    texture = (line.get("Texture") or "").lower()
    if line.get("extended", {}).get("textEvents") or events.get("textEvents"):
        return "text"
    if texture and texture not in ("line.png", "line.jpg", "line"):
        return "image"
    if not notes:
        return "performance"
    if len(notes) < 40 and events.get("rotateEvents"):
        return "decoration+few-notes"
    return "playfield"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("chart", help="谱面工程目录或 chart.json")
    parser.add_argument("-o", "--out", default=None, help="输出前缀（不带扩展名）")
    args = parser.parse_args()

    path = args.chart
    if os.path.isdir(path):
        candidates = [name for name in os.listdir(path) if name.endswith(".json") and name not in ("extra.json", "analysis.json")]
        preferred = "chart.json" if "chart.json" in candidates else (candidates[0] if candidates else "chart.json")
        path = os.path.join(path, preferred)
    chart = json.load(open(path, encoding="utf-8"))
    chart['judgeLineList'] = [line for line in (chart.get('judgeLineList') or []) if isinstance(line, dict)]
    meta = chart.get("META", {})
    lines = chart.get("judgeLineList") or []
    described = [describe_line(i, line) for i, line in enumerate(lines)]

    roles = Counter(item["role"] for item in described)
    withNotes = [item for item in described if item["noteCount"]]
    total_notes = sum(item["noteCount"] for item in described)

    # 事件时间轴：每 8 拍一格，统计全谱事件密度（看"哪里最闹"）
    bucket = defaultdict(int)
    for item in described:
        for key, events in item["eventDetail"].items():
            for event in events:
                bucket[int(event["start"] // 8) * 8] += 1

    summary = {
        "meta": {k: meta.get(k) for k in ("name", "level", "charter", "composer", "offset", "background")},
        "bpm": [entry.get("bpm") for entry in chart.get("BPMList") or []],
        "lines": len(lines),
        "notes": total_notes,
        "roles": dict(roles),
        "linesWithNotes": len(withNotes),
        "avgNotesPerNoteLine": round(total_notes / max(1, len(withNotes)), 1),
        "eventBusiestBuckets": sorted(bucket.items(), key=lambda kv: -kv[1])[:8],
        "extraEffects": len((chart.get("extra") or {}).get("effects") or []),
    }

    out = args.out or os.path.splitext(path)[0] + "-teardown"
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    json.dump({"summary": summary, "lines": described}, open(out + ".json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    md = [f"# {summary['meta'].get('name')} · {summary['meta'].get('level')} 结构解剖", "",
          f"- 判定线 {summary['lines']} 条，音符 {summary['notes']} 个，有音符的线 {summary['linesWithNotes']} 条（均 {summary['avgNotesPerNoteLine']} 音符/线）",
          f"- 线角色分布：{summary['roles']}",
          f"- 事件最密的 8 拍区间（拍:事件数）：{summary['eventBusiestBuckets'][:6]}", "",
          "| 线 | 角色 | 贴图 | 音符 | 类型 | 拍范围 | X范围 | 唯一X | 事件 | 旋转总量 |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for item in described:
        md.append("| {} | {} | {} | {} | {} | {} | {} | {} | {} | {} |".format(
            item["index"], item["role"], (item["texture"] or "-")[:14], item["noteCount"],
            ",".join(f"{k}:{v}" for k, v in item["noteTypes"].items()) or "-",
            item["beatSpan"] or "-", item["xRange"] or "-", item["xUnique"],
            ",".join(f"{k.replace('Events','')}:{v}" for k, v in item["events"].items()) or "-",
            item["rotateAbsSum"]))
    open(out + ".md", "w", encoding="utf-8").write("\n".join(md) + "\n")
    print(out + ".md")
    print(json.dumps(summary, ensure_ascii=False)[:400])


if __name__ == "__main__":
    main()