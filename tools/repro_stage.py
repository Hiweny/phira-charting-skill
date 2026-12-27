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


def bt(v):
    return v[0] + v[1] / v[2]


def sample_at(evs, t, default=0.0):
    """取 t 时刻的原值（连续插值，间隙取上一条 end）。"""
    last = default
    for e in evs:
        s = bt(e["startTime"])
        if s > t:
            return last
        d = bt(e["endTime"]) - s
        if t <= s + d + 1e-9:
            k = (t - s) / max(1e-6, d)
            return e["start"] + (e["end"] - e["start"]) * k
        last = e["end"]
    return last


def make_track(evs, t0, t1, default=0.0):
    """把一条轨道裁成"窗口内"，并在窗口起点补一条常量锚点。

    没有这条锚点，窗口里第一条事件之前那一段会是默认值（0），
    表现为：原谱在这个时刻明明是横线，复现出来却变成另一条竖线。
    """
    if not evs:
        return []
    v0 = sample_at(evs, t0, default)
    keep = [e for e in evs if bt(e["endTime"]) > t0 and bt(e["startTime"]) < t1]
    first_t = bt(keep[0]["startTime"]) if keep else t1
    anchor = dict(evs[0])
    anchor.update({"startTime": frames(t0), "endTime": frames(max(t0, first_t)),
                   "start": v0, "end": v0, "easingType": 1})
    tail = dict(evs[0])
    v1 = sample_at(evs, t1, v0)
    tail.update({"startTime": frames(t1), "endTime": frames(t1 + 0.05),
                 "start": v1, "end": v1, "easingType": 1})
    return [anchor] + keep + [tail]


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
    # 注意：RPE 的 startTime 是**拍**（[拍,分子,分母]），不是秒。
    # 之前直接拿秒去切拍，切出来的是另一段时间，再叠上锚点就变成"整窗冻结"——
    # 表现为复现谱姿态看着合理，其实根本没在动。
    t0, t1 = a.start * a.bpm / 60.0, a.end * a.bpm / 60.0
    out_root = pathlib.Path(a.out)

    for stage in [int(x) for x in a.stages.split(",")]:
        c = json.loads(json.dumps(ch))   # 深拷贝
        lines = []
        for l in c["judgeLineList"]:
            # 一张谱可能有 1~5 个事件层（81912 里有 73 条线是 5 层）。
            # 只处理第 0 层会让旋转/位移整块丢失，S4 就和原谱对不上。
            for lay in (l.get("eventLayers") or []):
                if not lay:
                    continue
                keep = {"alphaEvents": make_track(lay.get("alphaEvents"), t0, t1)}
                if stage >= 2:
                    keep["rotateEvents"] = make_track(lay.get("rotateEvents"), t0, t1)
                if stage >= 3:
                    keep["moveXEvents"] = make_track(lay.get("moveXEvents"), t0, t1)
                    keep["moveYEvents"] = make_track(lay.get("moveYEvents"), t0, t1)
                if stage >= 4:
                    keep["speedEvents"] = make_track(lay.get("speedEvents"), t0, t1, 1.0)
                lay.update({k: [] for k in ("alphaEvents", "rotateEvents", "moveXEvents", "moveYEvents", "speedEvents")})
                lay.update(keep)
            if stage >= 4:
                l["notes"] = [n for n in (l.get("notes") or []) if t0 - 4.0 * a.bpm / 60.0 <= bt(n["startTime"]) <= t1]
                l["numOfNotes"] = len(l["notes"])
            else:
                l["notes"] = []
                l["numOfNotes"] = 0
            lines.append(l)
        c["judgeLineList"] = lines
        c["META"]["name"] = f"Vez-S{stage}"
        c["chartTime"] = (t1 + 4) * 60.0 / a.bpm

        d = out_root / f"S{stage}"
        d.mkdir(parents=True, exist_ok=True)
        json.dump(c, open(d / "chart.json", "w"), ensure_ascii=False)
        # info / 素材
        meta = dict(info)
        meta["name"] = f"Vez-S{stage}"
        meta["format"] = "rpe"
        meta["chart"] = "chart.json"
        meta["music"] = "song.mp3"
        meta["illustration"] = "illustration.png"
        yaml.safe_dump(meta, open(d / "info.yml", "w"), allow_unicode=True)
        # 先原样搬走样本里的全部素材（背景图/材质/视频等），再补标准名
        for f in src.iterdir():
            if f.is_file() and f.suffix.lower() in (".png", ".jpg", ".jpeg", ".mp4", ".webm", ".gif") :
                shutil.copy(f, d / f.name)
        # 素材按原名复制一份，再统一改名，避免 info 里写死随机文件名
        for f in src.iterdir():
            if f.suffix.lower() in (".mp3", ".ogg", ".wav") and not (d / "song.mp3").exists():
                shutil.copy(f, d / "song.mp3")
        for f in src.iterdir():
            if f.suffix.lower() in (".png", ".jpg", ".jpeg"):
                shutil.copy(f, d / "illustration.png")
                break
        for f in ("bg.png", "line-short.png", "line.png"):
            if (src / f).exists():
                shutil.copy(src / f, d / f)
        print(f"S{stage} -> {d}  lines={len(lines)} notes={sum(l['numOfNotes'] for l in lines)}")


if __name__ == "__main__":
    main()
