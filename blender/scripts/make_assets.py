"""Build the website's collection cards and Open Graph image from the final frames.

/opt/bvenv/bin/python scripts/make_assets.py --raw renders/raw --frames ../web/public/frames --web ../web/public

Each card is a 4:5 crop (720x900) centred on the product, found from the raw
render's alpha (opaque pixels = objects, shadows are partial alpha).
"""
import argparse
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ap = argparse.ArgumentParser()
ap.add_argument("--raw", default="renders/raw")
ap.add_argument("--frames", default="../web/public/frames")
ap.add_argument("--web", default="../web/public")
a = ap.parse_args()

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "..", "fonts", "Cinzel-Medium.ttf")
INK = (0x1D, 0x13, 0x0C)
GOLD = (0x85, 0x62, 0x2A)

# frame, horizontal focus across the product box (0 = left edge, 1 = right edge)
CARDS = {"cabosse": (40, 0.5), "feves": (150, 0.5), "tablette": (280, 0.74)}


def product_box(frame):
    raw = np.asarray(Image.open(os.path.join(a.raw, f"frame_{frame:04d}.png"))).astype(np.float32)
    alpha = raw[..., 3] / (65535.0 if raw.max() > 255 else 255.0)
    ys, xs = np.nonzero(alpha > 0.995)
    return xs.min(), ys.min(), xs.max(), ys.max()


def card(name, frame, focus):
    img = Image.open(os.path.join(a.frames, f"frame_{frame:04d}.webp")).convert("RGB")
    w, h = img.size
    x0, y0, x1, y1 = product_box(frame)
    cw = round(h * 4 / 5)
    cx = x0 + (x1 - x0) * focus
    left = int(min(max(cx - cw / 2, 0), w - cw))
    out = img.crop((left, 0, left + cw, h)).resize((720, 900), Image.LANCZOS)
    os.makedirs(os.path.join(a.web, "collection"), exist_ok=True)
    out.save(os.path.join(a.web, "collection", name + ".webp"), "WEBP", quality=86, method=6)
    print(name, frame, "crop x", left, "product", (x0, y0, x1, y1))


def og():
    img = Image.open(os.path.join(a.frames, "frame_0280.webp")).convert("RGB").resize((1200, 675), Image.LANCZOS)
    d = ImageDraw.Draw(img)
    big = ImageFont.truetype(FONT, 54)
    small = ImageFont.truetype(FONT, 17)
    x, y = 70, 250
    d.text((x, y), "OR", font=big, fill=INK)
    d.text((x + d.textlength("OR ", font=big), y), "IVOIRE", font=big, fill=GOLD)
    d.text((x + 2, y + 84), "DE NOTRE TERRE À L'EXCELLENCE", font=small, fill=INK)
    img.save(os.path.join(a.web, "og.jpg"), "JPEG", quality=88, optimize=True, progressive=True)
    print("og.jpg")


for n, (f, focus) in CARDS.items():
    card(n, f, focus)
og()
