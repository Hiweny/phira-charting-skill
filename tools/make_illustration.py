"""把方形专辑封面做成 16:9 的谱面曲绘：暗底场景 + 封面卡面，而不是把封面拉满全屏。

用法:
    python tools/make_illustration.py ^
        --cover "assets/illustrations/Trey Songz - Love Faces.jpg" ^
        --title "Love Faces" --artist "Trey Songz" ^
        --out "charts/Love-Faces-IN13/illustration.jpg"
"""
import argparse
import math
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\arialbd.ttf",
]


def load_font(size):
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def vignette(size, strength=0.85):
    w, h = size
    small = Image.new("L", (w // 4, h // 4), 0)
    draw = ImageDraw.Draw(small)
    cx, cy = small.size[0] / 2, small.size[1] / 2
    maxd = math.hypot(cx, cy)
    for y in range(small.size[1]):
        for x in range(small.size[0]):
            d = math.hypot(x - cx, y - cy) / maxd
            draw.point((x, y), int(255 * min(1.0, (d ** 2.2) * strength * 1.6)))
    return small.resize(size, Image.LANCZOS).filter(ImageFilter.GaussianBlur(w / 90))


def build(cover_path, title, artist, out_path, width=1600, height=900):
    cover = Image.open(cover_path).convert("RGB")
    side = min(cover.size)
    cover = cover.crop(((cover.width - side) // 2, (cover.height - side) // 2,
                        (cover.width + side) // 2, (cover.height + side) // 2))

    # 背景：深紫黑渐变（从封面取色，压得极暗），带一点光斑
    base = cover.resize((width, height), Image.LANCZOS).filter(ImageFilter.GaussianBlur(90))
    dark = Image.new("RGB", (width, height), (8, 6, 12))
    bg = Image.blend(base, dark, 0.88)
    glow = Image.new("RGB", (width, height), (0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    gdraw.ellipse([width * 0.05, -height * 0.45, width * 0.72, height * 0.85], fill=(72, 34, 86))
    glow = glow.filter(ImageFilter.GaussianBlur(180))
    bg = Image.blend(bg, Image.blend(bg, glow, 0.5), 0.55)

    # 卡面：贴在右侧，带投影
    card_side = int(height * 0.68)
    card = cover.resize((card_side, card_side), Image.LANCZOS)
    card_x = int(width * 0.52)
    card_y = (height - card_side) // 2

    shadow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow)
    pad = 26
    sdraw.rectangle([card_x - pad, card_y - pad, card_x + card_side + pad, card_y + card_side + pad],
                    fill=(0, 0, 0, 215))
    shadow = shadow.filter(ImageFilter.GaussianBlur(38))
    bg = Image.alpha_composite(bg.convert("RGBA"), shadow).convert("RGB")

    mask = Image.new("L", (card_side, card_side), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, card_side - 1, card_side - 1], radius=10, fill=255)
    bg.paste(card, (card_x, card_y), mask)

    bg = Image.composite(Image.new("RGB", (width, height), (5, 4, 8)), bg, vignette((width, height), 0.9))

    draw = ImageDraw.Draw(bg)
    title_font = load_font(int(height * 0.088))
    artist_font = load_font(int(height * 0.036))
    small_font = load_font(int(height * 0.024))
    left = int(width * 0.075)
    draw.text((left, int(height * 0.40)), title, font=title_font, fill=(240, 236, 246))
    draw.line([left, int(height * 0.545), left + int(width * 0.115), int(height * 0.545)],
              fill=(150, 122, 178), width=max(2, height // 360))
    draw.text((left, int(height * 0.565)), artist.upper(), font=artist_font, fill=(196, 178, 214))
    draw.text((left, int(height * 0.635)), "PHIRA  ·  RPE NEXT", font=small_font, fill=(120, 104, 140))

    bg.save(out_path, quality=88, subsampling=1, optimize=True)
    return out_path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cover", required=True)
    parser.add_argument("--title", default="")
    parser.add_argument("--artist", default="")
    parser.add_argument("--out", required=True)
    parser.add_argument("--width", type=int, default=1600)
    parser.add_argument("--height", type=int, default=900)
    args = parser.parse_args()
    path = build(args.cover, args.title, args.artist, args.out, args.width, args.height)
    print(path, os.path.getsize(path))


if __name__ == "__main__":
    main()