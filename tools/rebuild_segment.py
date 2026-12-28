#!/usr/bin/env python3
"""rebuild_segment.py —— 把一段社区谱"从零重搭"成一份可渲染的 chart.json。

不是复制原谱：判定线、事件、音符都按"人在编辑器里会怎么填"重写一遍，
只从原谱里读**参数值**（位姿、透明度、拍点、positionX）。

用法：
  python3 tools/rebuild_segment.py samples/80637 out/Build-Seg2 \
      --bpm 130 --beats 96 120 --lines 7,8,9,14,15 --carrier 4 --text-line 21
"""
import json, argparse, pathlib, yaml


def bt(v):
    return v[0] + v[1] / v[2]


def beat(v):
    """把浮点拍写成整数三元组（RPE 结构自检要求）。"""
    i = int(v)
    return [i, round((v - i) * 1000), 1000]


def sample(events, t, default=0.0):
    """按拍取原谱事件值（连续插值）。"""
    last = default
    for e in (events or []):
        st = bt(e["startTime"])
        if st > t:
            return last
        dur = bt(e["endTime"]) - st
        if t <= st + dur + 1e-9:
            k = (t - st) / max(1e-6, dur)
            return e["start"] + (e["end"] - e["start"]) * k
        last = e["end"]
    return last


def ev(start, end, b0, b1, easing=1):
    return {"startTime": beat(b0), "endTime": beat(b1), "start": start, "end": end,
            "easingType": easing, "easingLeft": 0.0, "easingRight": 1.0,
            "bezier": 0, "bezierPoints": [0.0, 0.0, 0.0, 0.0], "linkgroup": 0}


def shell():
    return {"Group": 0, "Name": "", "Texture": "line.png", "alphaControl": [
        {"easing": 1, "alpha": 1.0, "x": 0.0}, {"easing": 1, "alpha": 1.0, "x": 9999999.0}],
        "anchor": [0.5, 0.5], "bpmfactor": 1.0,
        "eventLayers": [{"alphaEvents": [], "moveXEvents": [], "moveYEvents": [],
                         "rotateEvents": [], "speedEvents": []}],
        "extended": {}, "father": -1, "isCover": 1, "isGif": False, "notes": [],
        "numOfNotes": 0, "posControl": [{"easing": 1, "pos": 1.0, "x": 0.0}, {"easing": 1, "pos": 1.0, "x": 9999999.0}],
        "sizeControl": [{"easing": 1, "size": 1.0, "x": 0.0}, {"easing": 1, "size": 1.0, "x": 9999999.0}],
        "skewControl": [{"easing": 1, "skew": 0.0, "x": 0.0}, {"easing": 1, "skew": 0.0, "x": 9999999.0}],
        "yControl": [{"easing": 1, "x": 0.0, "y": 1.0}, {"easing": 1, "x": 9999999.0, "y": 1.0}],
        "zOrder": 0}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sample"); ap.add_argument("out")
    ap.add_argument("--bpm", type=float, required=True)
    ap.add_argument("--beats", nargs=2, type=float, required=True)
    ap.add_argument("--lines", default="")
    ap.add_argument("--carrier", type=int, default=-1)
    ap.add_argument("--text-line", type=int, default=-1)
    a = ap.parse_args()

    src = pathlib.Path(a.sample)
    info = yaml.safe_load(open(src / "info.yml", encoding="utf-8"))
    orig = json.load(open(src / info["chart"], encoding="utf-8"))
    b0, b1 = a.beats
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)

    built = []
    # 1) 几何线：只为"这一段的可见段"写 alpha/x/y/rot
    for idx in [int(x) for x in a.lines.split(",") if x != ""]:
        l = shell(); l["Name"] = f"L{idx}"
        lay = l["eventLayers"][0]
        # 从原谱读这一段起点的位姿，写成常量事件（人肉重搭也是先抄位姿）
        src_lay = (orig["judgeLineList"][idx].get("eventLayers") or [{}])[0] or {}
        a0 = sample(src_lay.get("alphaEvents"), b0, 200)
        x0 = sample(src_lay.get("moveXEvents"), b0, 0)
        y0 = sample(src_lay.get("moveYEvents"), b0, 0)
        r0 = sample(src_lay.get("rotateEvents"), b0, 0)
        l["Texture"] = orig["judgeLineList"][idx].get("Texture") or "line.png"
        lay["alphaEvents"] = [ev(a0, a0, b0, b1)]
        lay["moveXEvents"] = [ev(x0, x0, b0, b1)]
        lay["moveYEvents"] = [ev(y0, y0, b0, b1)]
        lay["rotateEvents"] = [ev(r0, r0, b0, b1)]
        lay["speedEvents"] = [ev(10, 10, b0, b1)]
        built.append(l)

    # 2) 载线 + 音符（音符从原谱搬 positionX / 类型 / 拍点）
    if 0 <= a.carrier < len(orig["judgeLineList"]):
        src_line = orig["judgeLineList"][a.carrier]
        l = shell(); l["Name"] = f"C{a.carrier}"
        lay = l["eventLayers"][0]
        lay["alphaEvents"] = [ev(200, 200, b0, b1)]
        lay["moveXEvents"] = [ev(0, 0, b0, b1)]
        lay["moveYEvents"] = [ev(0, 0, b0, b1)]
        lay["rotateEvents"] = [ev(90, 90, b0, b1)]
        lay["speedEvents"] = [ev(10, 10, b0, b1)]
        for n in (src_line.get("notes") or []):
            if not (b0 <= bt(n["startTime"]) <= b1):
                continue
            l["notes"].append({"type": n["type"], "startTime": n["startTime"], "endTime": n["endTime"],
                               "positionX": n["positionX"], "above": n.get("above", 1),
                               "isFake": n.get("isFake", 0), "speed": 1, "size": 1,
                               "yOffset": 0, "visibleTime": 999999, "alpha": 255})
        l["numOfNotes"] = len(l["notes"])
        built.append(l)

    # 3) 文字线：完整线壳 + 原谱文字 + 线性漂移
    if 0 <= a.text_line < len(orig["judgeLineList"]):
        src_line = orig["judgeLineList"][a.text_line]
        l = json.loads(json.dumps(src_line))       # 用原谱的完整壳（缺字段会导致文字竖排）
        l["Name"] = f"Txt{a.text_line}"
        l["eventLayers"] = [{"alphaEvents": [], "moveXEvents": [], "moveYEvents": [],
                             "rotateEvents": [], "speedEvents": []}]
        l["notes"] = []; l["numOfNotes"] = 0
        lay = l["eventLayers"][0]
        lay["alphaEvents"] = [ev(255, 255, b0, b1)]
        lay["moveXEvents"] = [ev(800, -800, b0, b1, 1)]
        lay["moveYEvents"] = [ev(300, 300, b0, b1)]
        lay["rotateEvents"] = [ev(0, 0, b0, b1)]
        lay["speedEvents"] = [ev(10, 10, b0, b1)]
        ext = l.setdefault("extended", {})
        keep = [t for t in (ext.get("textEvents") or []) if b0 <= bt(t["startTime"]) <= b1]
        ext["textEvents"] = keep
        built.append(l)

    chart = {"BPMList": orig["BPMList"], "META": dict(orig["META"], name=out.name),
             "chartTime": b1 * 60.0 / a.bpm, "judgeLineGroup": ["Default"],
             "judgeLineList": built, "multiLineString": "", "multiScale": 1.0, "xybind": None}
    with open(out / "chart.json", "w", encoding="utf-8") as fh:
        json.dump(chart, fh, ensure_ascii=False)
    meta = dict(info); meta.update({"format": "rpe", "chart": "chart.json", "name": out.name})
    with open(out / "info.yml", "w", encoding="utf-8") as fh:
        yaml.safe_dump(meta, fh, allow_unicode=True)
    import shutil
    for f in src.iterdir():
        if f.suffix.lower() in (".png", ".jpg", ".jpeg", ".mp3", ".ogg", ".wav", ".mp4"):
            shutil.copy(f, out / f.name)
    print(f"built {out}  lines={len(built)}  notes={sum(len(l['notes']) for l in built)}")


if __name__ == "__main__":
    main()
