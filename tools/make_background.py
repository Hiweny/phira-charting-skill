#!/usr/bin/env python3
"""生成一张"不抢戏"的暗底背景（渐变 + 暗角 + 细颗粒 + 可选雨丝）。

精品谱面里，背景很少直接拿曲绘铺——曲绘是卡面，背景要退到后面去。
画面靠判定线和特效撑，背景只提供层次和暗部。

用法：
  python tools/make_background.py --out ../assets/textures/bg-love-faces.png \
      --top "#0b0c12" --bottom "#171523" --rain 120 --seed 7
"""

from __future__ import annotations

import argparse
import math
import random

from PIL import Image, ImageDraw, ImageFilter


def hex_to_rgb(text: str) -> tuple[int, int, int]:
    text = text.lstrip("#")
    return tuple(int(text[i:i + 2], 16) for i in (0, 2, 4))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--height", type=int, default=1080)
    ap.add_argument("--top", default="#0b0c12")
    ap.add_argument("--bottom", default="#171523")
    ap.add_argument("--rain", type=int, default=0, help="雨丝条数，0 = 不要")
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()

    random.seed(args.seed)
    width, height = args.width, args.height
    top, bottom = hex_to_rgb(args.top), hex_to_rgb(args.bottom)

    image = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(image)
    for y in range(height):
        ratio = y / max(height - 1, 1)
        color = tuple(int(top[i] + (bottom[i] - top[i]) * ratio) for i in range(3))
        draw.line([(0, y), (width, y)], fill=color)

    # 暗角：四周压暗，中间留一点亮（用 numpy 算距离，稳）
    import numpy as np

    ys, xs = np.mgrid[0:height, 0:width]
    cx, cy = width / 2, height / 2
    dist = np.sqrt(((xs - cx) / (width / 2)) ** 2 + ((ys - cy) / (height / 2)) ** 2)
    mask = np.clip(dist * 0.62, 0.0, 1.0) ** 1.6          # 0 中心 → 1 边缘
    array = np.asarray(image, dtype=np.float32)
    array *= (1.0 - 0.78 * mask)[..., None]
    image = Image.fromarray(array.clip(0, 255).astype("uint8"))

    # 雨丝：细长、低对比，斜着落
    if args.rain > 0:
        rain = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        rdraw = ImageDraw.Draw(rain)
        for _ in range(args.rain):
            x = random.uniform(-0.1 * width, 1.1 * width)
            y = random.uniform(-0.1 * height, height)
            length = random.uniform(40, 150)
            alpha = random.randint(8, 34)
            rdraw.line([(x, y), (x + length * 0.12, y + length)], fill=(210, 225, 255, alpha), width=1)
        rain = rain.filter(ImageFilter.GaussianBlur(0.6))
        image = Image.alpha_composite(image.convert("RGBA"), rain).convert("RGB")

    # 细颗粒，避免大面积纯色出现色带
    noise = Image.effect_noise((width, height), 9).convert("L")
    image = Image.blend(image, Image.merge("RGB", (noise, noise, noise)), 0.035)

    image.save(args.out)
    print(f"✓ {args.out}  {width}x{height}  渐变 {args.top}→{args.bottom}  雨丝 {args.rain}")


if __name__ == "__main__":
    main()