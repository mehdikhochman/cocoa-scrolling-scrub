"""Generate packaging foil masks for OR IVOIRE.

White = gold hot-foil, black = soft-touch black board.
The geometric bands are inspired by Akan / Baoulé woven-strip motifs
(chevrons, lozenges, stepped triangles) - kept subtle and linear.

Run:  /opt/bvenv/bin/python scripts/gen_textures.py
"""
import math
import os

from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = os.path.join(ROOT, "fonts")
OUT = os.path.join(ROOT, "textures")

CINZEL = os.path.join(FONTS, "Cinzel-Medium.ttf")
CORM = os.path.join(FONTS, "CormorantGaramond-Medium.ttf")
CORM_I = os.path.join(FONTS, "CormorantGaramond-Italic.ttf")
INTER = os.path.join(FONTS, "Inter-Medium.ttf")


def font(path, size):
    return ImageFont.truetype(path, size)


def spaced_text(draw, cx, y, text, fnt, tracking, fill=255):
    """Draw centred text with letter-spacing (tracking in px)."""
    widths = [draw.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + tracking * (len(text) - 1)
    x = cx - total / 2
    for ch, w in zip(text, widths):
        draw.text((x, y), ch, font=fnt, fill=fill)
        x += w + tracking
    return total


def motif_band(draw, x0, y0, x1, h, lw):
    """A woven-strip band: framing rules, chevron row, lozenges with dots."""
    draw.line([(x0, y0), (x1, y0)], fill=255, width=lw)
    draw.line([(x0, y0 + h), (x1, y0 + h)], fill=255, width=lw)
    inner_top = y0 + h * 0.18
    inner_bot = y0 + h * 0.82
    draw.line([(x0, inner_top), (x1, inner_top)], fill=255, width=max(1, lw // 2))
    draw.line([(x0, inner_bot), (x1, inner_bot)], fill=255, width=max(1, lw // 2))
    cell = (inner_bot - inner_top) * 1.15
    n = int((x1 - x0) // cell)
    pad = ((x1 - x0) - n * cell) / 2
    my = (inner_top + inner_bot) / 2
    hh = (inner_bot - inner_top) / 2 * 0.78
    for i in range(n):
        cx = x0 + pad + cell * (i + 0.5)
        if i % 2 == 0:  # lozenge with centre dot
            pts = [(cx, my - hh), (cx + cell * 0.42, my), (cx, my + hh), (cx - cell * 0.42, my)]
            draw.polygon(pts, outline=255, width=lw)
            r = hh * 0.16
            draw.ellipse([cx - r, my - r, cx + r, my + r], fill=255)
        else:  # stacked chevrons
            for k in (-0.35, 0.0, 0.35):
                yy = my + k * hh * 1.6
                draw.line([(cx - cell * 0.3, yy - hh * 0.25), (cx, yy + hh * 0.18), (cx + cell * 0.3, yy - hh * 0.25)],
                          fill=255, width=max(1, lw // 1))
    # stepped triangles on the outer rules
    tri = h * 0.12
    m = int((x1 - x0) // (tri * 2))
    padt = ((x1 - x0) - m * tri * 2) / 2
    for i in range(m):
        tx = x0 + padt + i * tri * 2
        draw.polygon([(tx, y0), (tx + tri, y0 + tri * 0.9), (tx + 2 * tri, y0)], fill=255)
        draw.polygon([(tx, y0 + h), (tx + tri, y0 + h - tri * 0.9), (tx + 2 * tri, y0 + h)], fill=255)


def cocoa_emblem(draw, cx, cy, w, h, lw):
    """Stylised cocoa pod: vesica outline with ridge lines and a stem."""
    pts_l, pts_r = [], []
    steps = 80
    for i in range(steps + 1):
        t = i / steps
        y = cy - h / 2 + t * h
        prof = math.sin(math.pi * t) ** 0.85
        x = w / 2 * prof
        pts_l.append((cx - x, y))
        pts_r.append((cx + x, y))
    draw.line(pts_l, fill=255, width=lw, joint="curve")
    draw.line(pts_r, fill=255, width=lw, joint="curve")
    for k in (-0.5, 0.0, 0.5):
        rid = []
        for i in range(8, steps - 7):
            t = i / steps
            y = cy - h / 2 + t * h
            prof = math.sin(math.pi * t) ** 0.85
            rid.append((cx + k * w / 2 * prof, y))
        draw.line(rid, fill=255, width=max(1, int(lw * 0.6)), joint="curve")
    draw.line([(cx, cy - h / 2), (cx, cy - h / 2 - h * 0.1)], fill=255, width=lw)


def top_panel(W=1400, H=2120):
    """Top of the sleeve. Panel is 1.07 (x, image width) by 1.62 (y, image height)."""
    img = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(img)
    m = 46
    d.rectangle([m, m, W - m, H - m], outline=255, width=5)
    d.rectangle([m + 18, m + 18, W - m - 18, H - m - 18], outline=255, width=2)
    band_h = 150
    motif_band(d, m + 60, m + 70, W - m - 60, band_h, 4)
    motif_band(d, m + 60, H - m - 70 - band_h, W - m - 60, band_h, 4)

    cy = H * 0.5
    cocoa_emblem(d, W / 2, cy - 330, 130, 250, 5)
    spaced_text(d, W / 2, cy - 150, "OR IVOIRE", font(CINZEL, 168), 26)
    d.line([(W / 2 - 230, cy + 75), (W / 2 + 230, cy + 75)], fill=255, width=3)
    r = 9
    d.polygon([(W / 2, cy + 75 - r), (W / 2 + r, cy + 75), (W / 2, cy + 75 + r), (W / 2 - r, cy + 75)], fill=255)
    spaced_text(d, W / 2, cy + 110, "De notre terre à l'excellence.", font(CORM_I, 66), 2)
    spaced_text(d, W / 2, cy + 260, "CHOCOLAT NOIR", font(INTER, 44), 18)
    spaced_text(d, W / 2, cy + 330, "72 % CACAO  ·  GRAND CRU", font(INTER, 34), 10)
    spaced_text(d, W / 2, cy + 470, "CÔTE D'IVOIRE", font(CINZEL, 50), 20)
    return img


def side_panel(W=2400, H=600):
    """Long side of the sleeve: 1.07 x 0.26 aspect ~ 4.1:1."""
    img = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(img)
    d.line([(40, 60), (W - 40, 60)], fill=255, width=4)
    d.line([(40, H - 60), (W - 40, H - 60)], fill=255, width=4)
    spaced_text(d, W / 2, H / 2 - 70, "OR IVOIRE", font(CINZEL, 110), 30)
    spaced_text(d, W / 2, H / 2 + 75, "CHOCOLAT NOIR 72 %  ·  ORIGINE CÔTE D'IVOIRE", font(INTER, 40), 12)
    return img


def end_panel(W=1600, H=300):
    img = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(img)
    spaced_text(d, W / 2, H / 2 - 45, "OR IVOIRE", font(CINZEL, 72), 20)
    return img


def save(img, name):
    p = os.path.join(OUT, name)
    img.save(p)
    # soft version for foil emboss bump
    img.filter(ImageFilter.GaussianBlur(2.2)).save(p.replace(".png", "_bump.png"))
    print("wrote", p)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    save(top_panel(), "pack_top_mask.png")
    save(side_panel(), "pack_side_mask.png")
    save(end_panel(), "pack_end_mask.png")
