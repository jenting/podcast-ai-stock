"""產生 podcast 預設封面圖(1400×1400 PNG)。

用法:python scripts/make_cover.py [輸出路徑]
預設輸出 assets/cover.png。
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SIZE = 1400
BG_TOP = (11, 31, 58)      # 深藍
BG_BOTTOM = (16, 64, 64)   # 墨綠
ACCENT = (46, 204, 113)    # 漲(綠)
TEXT = (240, 244, 248)
SUBTEXT = (150, 170, 190)

_FONT_CANDIDATES = [
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
]


def _font(size: int) -> ImageFont.FreeTypeFont:
    for path in _FONT_CANDIDATES:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _gradient(w: int, h: int) -> Image.Image:
    base = Image.new("RGB", (w, h), BG_TOP)
    top, bottom = BG_TOP, BG_BOTTOM
    px = base.load()
    for y in range(h):
        t = y / (h - 1)
        row = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        for x in range(w):
            px[x, y] = row
    return base


def _centered(draw: ImageDraw.ImageDraw, text: str, font, y: int, fill):
    box = draw.textbbox((0, 0), text, font=font)
    w = box[2] - box[0]
    draw.text(((SIZE - w) / 2, y), text, font=font, fill=fill)


def make_cover(out: Path) -> None:
    img = _gradient(SIZE, SIZE)
    draw = ImageDraw.Draw(img)

    # 上升折線(示意股市上揚)
    pts = [(180, 900), (430, 1010), (650, 760), (900, 880), (1130, 560), (1240, 640)]
    draw.line(pts, fill=ACCENT, width=18, joint="curve")
    for x, y in pts:
        draw.ellipse((x - 14, y - 14, x + 14, y + 14), fill=ACCENT)

    _centered(draw, "美股", _font(300), 300, TEXT)
    _centered(draw, "晨間重點", _font(220), 600, TEXT)
    _centered(draw, "DAILY US STOCK BRIEFING", _font(58), 1230, SUBTEXT)

    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "PNG")
    print(f"已輸出 {out} ({SIZE}x{SIZE})")


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("assets/cover.png")
    make_cover(target)
