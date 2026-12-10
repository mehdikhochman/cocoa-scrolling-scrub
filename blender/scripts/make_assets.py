"""Build the website's collection cards and Open Graph image.

python scripts/make_assets.py --raw renders/raw --frames ../web/public/frames --web ../web/public

Each card (720x900) is the raw transparent render of one film frame, laid on
flat paper (the page colour), so the product floats on the page with its own
soft shadow and no visible image edge. The 4:5 box fits the whole product,
found from the render's alpha (opaque pixels = objects, shadows are partial).
"""
import argparse
import glob
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ap = argparse.ArgumentParser()
ap.add_argument("--raw", default="renders/raw")
ap.add_argument("--frames", default="../web/public/frames")
ap.add_argument("--web", default="../web/public")
a = ap.parse_args()

HERE = os.path.dirname(os.path.abspath(__file__))
MARK = os.path.join(HERE, "..", "fonts", "Cinzel-Medium.ttf")
SANS = os.path.join(HERE, "..", "..", "web", "src", "app", "fonts", "InstrumentSans-Variable.woff2")
PAPER = (0xF2, 0xEA, 0xDB)
INK = (0x1D, 0x13, 0x0C)
BARK = (0x6B, 0x58, 0x47)

# film frame, margin around the product (fraction of its size)
CARDS = {"cabosse": (40, 0.42), "feves": (150, 0.22), "tablette": (280, 0.12)}

# the web sequence holds 559 images at 60 fps (film frame f = image 2f-1),
# or the 280 film frames at 30 fps
SEQ60 = len(glob.glob(os.path.join(a.frames, "frame_*.webp"))) > 280


def web_frame(f):
    n = 2 * f - 1 if SEQ60 else f
    return Image.open(os.path.join(a.frames, f"frame_{n:04d}.webp")).convert("RGB")


def on_paper(raw, box):
    """Objects over flat paper, with the warm, softened shadows of post.py;
    the shadows fade out towards the frame and card edges, so the card has none."""
    arr = raw.astype(np.float32) / 255.0
    rgb, a = arr[..., :3], arr[..., 3:4]
    h, w = a.shape[:2]
    paper = np.array(PAPER, np.float32) / 255.0
    lum = rgb.max(axis=2, keepdims=True)
    sh = a * np.clip(1 - lum / 0.02, 0, 1) * np.clip((0.995 - a) / 0.05, 0, 1)
    ao = np.clip(a - sh, 0, 1)
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    edge = np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y))
    edge = np.minimum(edge, np.minimum(np.minimum(x - box[0], box[2] - x), np.minimum(y - box[1], box[3] - y)))
    edge = edge / (h * 0.22)
    sh = sh * (np.clip(edge, 0, 1) ** 2)[..., None]
    bg = paper[None, None, :] * (1 - sh * 0.62 * (1 - np.array([0.62, 0.5, 0.4], np.float32)))
    out = rgb * ao + bg * (1 - ao)
    return (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)


def card(name, frame, margin):
    raw = Image.open(os.path.join(a.raw, f"frame_{frame:04d}.png")).convert("RGBA")
    alpha = np.asarray(raw)[..., 3]
    ys, xs = np.nonzero(alpha > 250)
    x0, y0, x1, y1 = xs.min(), ys.min(), xs.max(), ys.max()
    # 4:5 box around the product plus its margin
    pw, ph = (x1 - x0) * (1 + 2 * margin), (y1 - y0) * (1 + 2 * margin)
    bh = max(ph, pw * 5 / 4)
    bw = bh * 4 / 5
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2 + (y1 - y0) * 0.04
    box = tuple(round(v) for v in (cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2))
    flat = Image.fromarray(on_paper(np.asarray(raw), box))
    # the box may reach past the frame: pad with paper
    big = Image.new("RGB", (box[2] - box[0], box[3] - box[1]), PAPER)
    big.paste(flat, (-box[0], -box[1]))
    out = big.resize((720, 900), Image.LANCZOS)
    os.makedirs(os.path.join(a.web, "collection"), exist_ok=True)
    out.save(os.path.join(a.web, "collection", name + ".webp"), "WEBP", quality=86, method=6)
    print(name, frame, "box", box)


def og():
    img = web_frame(280).resize((1200, 675), Image.LANCZOS)
    d = ImageDraw.Draw(img)
    mark = ImageFont.truetype(MARK, 50)
    sans = ImageFont.truetype(SANS, 22)
    x, y = 72, 286
    # Cinzel opened up, as on the site
    for ch in "OR IVOIRE":
        d.text((x, y), ch, font=mark, fill=INK)
        x += d.textlength(ch, font=mark) + 50 * 0.16
    d.text((74, y + 82), "De notre terre à l\u2019excellence.", font=sans, fill=BARK)
    img.save(os.path.join(a.web, "og.jpg"), "JPEG", quality=88, optimize=True, progressive=True)
    print("og.jpg")


for n, (f, focus) in CARDS.items():
    card(n, f, focus)
og()
