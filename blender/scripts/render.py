"""Render frames from or_ivoire.blend.

blender -b or_ivoire.blend -P scripts/render.py -- --frames 1-280 --pct 100 --samples 96 --out renders/raw
Frames may be a list: 40,95,150 . Existing files are skipped (resumable).
"""
import argparse
import os
import sys
import time

import bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--frames", default="1-280")
ap.add_argument("--pct", type=int, default=100)
ap.add_argument("--samples", type=int, default=96)
ap.add_argument("--out", default="renders/raw")
ap.add_argument("--force", action="store_true")
a = ap.parse_args(argv)

root = os.path.dirname(bpy.data.filepath)
out = a.out if os.path.isabs(a.out) else os.path.join(root, a.out)
os.makedirs(out, exist_ok=True)

frames = []
for part in a.frames.split(","):
    if "-" in part:
        s, e = part.split("-")
        frames += list(range(int(s), int(e) + 1))
    else:
        frames.append(int(part))

sc = bpy.context.scene
sc.render.resolution_percentage = a.pct
sc.cycles.samples = a.samples
for f in frames:
    path = os.path.join(out, f"frame_{f:04d}.png")
    if os.path.exists(path) and not a.force:
        continue
    t = time.time()
    sc.frame_set(f)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED {f} {time.time() - t:.1f}s", flush=True)
