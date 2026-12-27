#!/usr/bin/env python3
"""repro_stage.py —— 1:1 复现的分阶段构建器。

把一张社区谱按"信息层"拆成 4 个阶段，逐阶段写出一份可渲染的 chart.json：

  S1 只有判定线（静止，取窗口起点姿态）
  S2 + 旋转事件
  S3 + X/Y 移动事件
  S4 + 音符（完整 1:1）

每阶段渲染同一时间窗，就能看出"哪一层贡献了什么视觉"。

用法：
  python3 tools/repro_stage.py samples/80383 out/charts/Vez --start 103.5 --end 109.5 --bpm 174
"""
import json, argparse, pathlib, shutil
import yaml


def bt(v):
    return v[0] + v[1] / v[2]


def frames(sec):
    return [int(sec), int(round((sec - int(sec)) * 1000)), 1000]


def slice_events(evs, t0, t1):
    """保留窗口内的事件，并在窗口前后各补一条锚点，保证插值曲线一致。"""
    inside = [e for e in evs if bt(e["endTime"]) >= t0 and bt(e["startTime"]) <= t1]
    if not inside:
        return []
    before = [e for e in evs if bt(e["endTime"]) < t0]
    if before and inside[0]["startTime"] != before[-1]["endTime"]:
        anchor = dict(before[-1])
        anchor["startTime"] = list(inside[0]["startTime"])
        anchor["endTime"] = list(inside[0]["startTime"])
        anchor["start"] = anchor["end"] = before[-1]["end"]
        inside.insert(0, anchor)
    return inside


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sample"); ap.add_argument("out")
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--end", type=float, default=10.0)
    ap.add_argument("--bpm", type=float, required=True)
    ap.add_argument("--stages", default="1,2,3,4")
    a = ap.parse_args()

    src = pathlib.Path(a.sample)
    info = yaml.safe_load(open(src / "info.yml", encoding="utf-8"))
    ch = json.load(open(src / info["chart"], encoding="utf-8"))
    t0, t1 = a.start, a.end
    out_root = pathlib.Path(a.out)

    for stage in [int(x) for x in a.stages.split(",")]:
        c = json.loads(json.dumps(ch))   # 深拷贝
        lines = []
        for l in c["judgeLineList"]:
            lay = l["eventLayers"][0]
            keep = {"alphaEvents": slice_events(lay["alphaEvents"], t0, t1)}
            if stage >= 2:
                keep["rotateEvents"] = slice_events(lay["rotateEvents"], t0, t1)
            if stage >= 3:
                keep["moveXEvents"] = slice_events(lay["moveXEvents"], t0, t1)
                keep["moveYEvents"] = slice_events(lay["moveYEvents"], t0, t1)
            if stage >= 4:
                keep["speedEvents"] = slice_events(lay["speedEvents"], t0, t1)
            lay.update({k: [] for k in ("alphaEvents", "rotateEvents", "moveXEvents", "moveYEvents", "speedEvents")})
            lay.update(keep)
            if stage >= 4:
                l["notes"] = [n for n in (l.get("notes") or []) if t0 - 2.5 <= bt(n["startTime"]) <= t1]
                l["numOfNotes"] = len(l["notes"])
            else:
                l["notes"] = []
                l["numOfNotes"] = 0
            lines.append(l)
        c["judgeLineList"] = lines
        c["META"]["name"] = f"Vez-S{stage}"
        c["chartTime"] = t1 + 1

        d = out_root / f"S{stage}"
        d.mkdir(parents=True, exist_ok=True)
        json.dump(c, open(d / "chart.json", "w"), ensure_ascii=False)
        # info / 素材
        meta = dict(info)
        meta["name"] = f"Vez-S{stage}"
        meta["chart"] = ""
        meta["illustration"] = info.get("illustration") or info.get("Illustration") or "illustration.png"
        yaml.safe_dump(meta, open(d / "info.yml", "w"), allow_unicode=True)
        for f in ("song.mp3", "bg.png", "illustration.png", "illustration.jpg", "line-short.png", "line.png"):
            if (src / f).exists():
                shutil.copy(src / f, d / f)
        print(f"S{stage} -> {d}  lines={len(lines)} notes={sum(l['numOfNotes'] for l in lines)}")


if __name__ == "__main__":
    main()
