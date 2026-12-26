"""生成一张最小可用谱面骨架（1 条判定线、0 音符），给新曲子开工用。

用法：
  python tools/make_skeleton.py --name "Love Faces" --level "IN 13" --charter "雨檐" \
      --composer "Trey Songz" --illustrator "Trey Songz" \
      --song "Trey Songz - Love Faces.flac" --illustration "Trey Songz - Love Faces.jpg" \
      --duration 243.8 --bpm 120 --out ../charts/Love-Faces-IN13
"""

from __future__ import annotations

import argparse
import json
import os

LINE = {
    "Group": 0,
    "Name": "Main",
    "Texture": "line.png",
    "anchor": [0.5, 0.5],
    "bpmfactor": 1.0,
    "eventLayers": [{
        "alphaEvents": [], "moveXEvents": [], "moveYEvents": [], "rotateEvents": [],
        "speedEvents": [], "scaleXEvents": [], "scaleYEvents": [],
    }],
    "extended": {
        "inclineEvents": [], "colorEvents": [], "textEvents": [], "scaleXEvents": [],
        "scaleYEvents": [], "paintEvents": [],
    },
    "notes": [],
    "IsCover": 1,
    "father": -1,
    "isFake": 0,
    "zOrder": 0,
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--level", default="IN 12")
    ap.add_argument("--charter", default="")
    ap.add_argument("--composer", default="")
    ap.add_argument("--illustrator", default="")
    ap.add_argument("--song", required=True)
    ap.add_argument("--illustration", required=True)
    ap.add_argument("--duration", type=float, required=True, help="曲子秒数")
    ap.add_argument("--bpm", type=float, default=120.0)
    ap.add_argument("--offset", type=int, default=0, help="毫秒")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    chart = {
        "BPMList": [{"bpm": args.bpm, "startTime": [0, 0, 1]}],
        "META": {
            "RPEVersion": 170,
            "background": args.illustration,
            "charter": args.charter,
            "composer": args.composer,
            "duration": args.duration,
            "id": "chart",
            "level": args.level,
            "name": args.name,
            "offset": args.offset,
            "song": args.song,
            "illustration": args.illustration,
        },
        "chartTime": args.duration,
        "judgeLineGroup": ["Default"],
        "judgeLineList": [dict(LINE)],
    }

    os.makedirs(args.out, exist_ok=True)
    path = os.path.join(args.out, "chart.json")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(chart, handle, ensure_ascii=False, separators=(",", ":"))
    print(f"✓ {path}  1 条判定线 / 0 音符 / {args.duration}s / {args.bpm} BPM")


if __name__ == "__main__":
    main()