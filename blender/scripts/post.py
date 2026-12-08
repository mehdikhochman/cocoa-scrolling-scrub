"""Grade raw transparent renders into final WebP frames.

/opt/bvenv/bin/python scripts/post.py --src renders/raw --dst ../web/public/frames [--mobile ../web/public/frames-mobile]

- composites over an obsidian backdrop (#0A0806 at the edges, warm glow centre)
- soft bloom on highlights, gentle vignette, fine dither (prevents banding)
- frame edges are exactly #0A0806 so the canvas melts into the page
"""
import argparse
import glob
import os
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image, ImageFilter

ap = argparse.ArgumentParser()
ap.add_argument("--src", default="renders/raw")
ap.add_argument("--dst", default="renders/webp")
ap.add_argument("--mobile", default=None)
ap.add_argument("--q", type=int, default=84)
ap.add_argument("--mq", type=int, default=72)
ap.add_argument("--only", default=None, help="comma list of frame numbers")
ap.add_argument("--png", action="store_true", help="also write a png preview")
ap.add_argument("--jobs", type=int, default=4)
args = ap.parse_args()

# Light edition: warm ivory studio paper. Edges == page background (#F2EADB).
BG_EDGE = np.array([0xF2, 0xEA, 0xDB], np.float32) / 255.0
BG_CENTRE = np.array([0xFC, 0xF9, 0xF3], np.float32) / 255.0
SHADOW_WARM = np.array([0.62, 0.5, 0.4], np.float32)  # shadows keep more red: cacao-tinted
SHADOW_STRENGTH = 0.62
TOTAL = 280


def backdrop(h, w, frame):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = w * 0.5, h * 0.47
    d = np.sqrt(((x - cx) / (w * 0.5)) ** 2 + ((y - cy) / (h * 0.62)) ** 2)
    g = np.clip(1 - d / 1.05, 0, 1) ** 1.8
    # the glow breathes with the story: dim at the origin, warm for the signature
    t = frame / TOTAL
    k = 0.55 + 0.45 * min(1.0, t * 4.0)
    img = BG_EDGE[None, None, :] + (BG_CENTRE - BG_EDGE)[None, None, :] * (g * k)[..., None]
    return img


def process(path):
    frame = int(os.path.basename(path)[6:10])
    im = Image.open(path)
    arr = np.asarray(im).astype(np.float32)
    arr /= 65535.0 if arr.max() > 255 else 255.0
    rgb, a = arr[..., :3], arr[..., 3:4]
    h, w = a.shape[:2]
    bg = backdrop(h, w, frame)
    # Shadow-catcher pixels come out pure black with partial alpha. Separate
    # them from the (never pure black) objects, soften and warm them.
    lum_fg = rgb.max(axis=2, keepdims=True)
    # objects are opaque (alpha ~1); catcher shadows are near-black AND partial alpha
    s = a * np.clip(1 - lum_fg / 0.02, 0, 1) * np.clip((0.995 - a) / 0.05, 0, 1)
    ao = np.clip(a - s, 0, 1)
    bg_sh = bg * (1 - s * SHADOW_STRENGTH * (1 - SHADOW_WARM)[None, None, :])
    out = rgb * ao + bg_sh * (1 - ao)
    # bloom
    lum = out.max(axis=2, keepdims=True)
    hi = np.clip((lum - 0.97) / 0.03, 0, 1) * out * a
    hi_img = Image.fromarray((np.clip(hi, 0, 1) * 255).astype(np.uint8))
    b1 = np.asarray(hi_img.filter(ImageFilter.GaussianBlur(w * 0.006))).astype(np.float32) / 255
    b2 = np.asarray(hi_img.filter(ImageFilter.GaussianBlur(w * 0.025))).astype(np.float32) / 255
    out = out + b1 * 0.06 + b2 * 0.04
    # vignette towards exact edge colour
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    v = np.sqrt(((x - w / 2) / (w / 2)) ** 2 * 0.85 + ((y - h / 2) / (h / 2)) ** 2 * 0.6)
    vig = np.clip((v - 0.78) / 0.5, 0, 1) ** 1.5
    out = out * (1 - vig[..., None]) + BG_EDGE[None, None, :] * vig[..., None]
    rng = np.random.default_rng(frame)
    out = out + (rng.random(out.shape, dtype=np.float32) - 0.5) / 255.0 * 1.2
    out8 = (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)
    img = Image.fromarray(out8)
    name = f"frame_{frame:04d}"
    img.save(os.path.join(args.dst, name + ".webp"), "WEBP", quality=args.q, method=6)
    if args.png:
        img.save(os.path.join(args.dst, name + ".png"))
    if args.mobile:
        mw = 1024
        mh = round(h * mw / w)
        img.resize((mw, mh), Image.LANCZOS).save(os.path.join(args.mobile, name + ".webp"), "WEBP",
                                                  quality=args.mq, method=6)
    return frame


if __name__ == "__main__":
    os.makedirs(args.dst, exist_ok=True)
    if args.mobile:
        os.makedirs(args.mobile, exist_ok=True)
    files = sorted(glob.glob(os.path.join(args.src, "frame_*.png")))
    if args.only:
        keep = {int(x) for x in args.only.split(",")}
        files = [f for f in files if int(os.path.basename(f)[6:10]) in keep]
    with ProcessPoolExecutor(args.jobs) as ex:
        for fr in ex.map(process, files):
            pass
    print("graded", len(files))
