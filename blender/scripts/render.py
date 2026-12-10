"""Render frames from or_ivoire.blend.

blender -b or_ivoire.blend -P scripts/render.py -- --frames 1-280 --pct 100 --samples 96 --out renders/raw
Frames may be a list: 40,95,150 . Existing files are skipped (resumable).
Add --half to render the in-between frames (f + 0.5) of the 60 fps sequence.
Add --gpu to render on an NVIDIA (OptiX/CUDA), AMD (HIP), Apple (Metal) or Intel (oneAPI) GPU.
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
ap.add_argument("--gpu", action="store_true", help="use the first available GPU backend")
ap.add_argument("--half", action="store_true",
                help="render the in-between frames f+0.5 (frame_NNNNh.png) for a 60 fps sequence")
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


def enable_gpu():
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = backend
        except TypeError:
            continue  # backend not compiled into this build
        prefs.refresh_devices()
        gpus = [d for d in prefs.devices if d.type == backend]
        if gpus:
            for d in prefs.devices:
                d.use = d.type == backend
            sc.cycles.device = "GPU"
            print("GPU:", backend, ", ".join(d.name for d in gpus), flush=True)
            return
    print("No supported GPU found, rendering on CPU", flush=True)


if a.gpu:
    enable_gpu()
for f in frames:
    if a.half and f >= 280:
        continue  # no in-between after the last frame
    path = os.path.join(out, f"frame_{f:04d}{'h' if a.half else ''}.png")
    if os.path.exists(path) and not a.force:
        continue
    t = time.time()
    sc.frame_set(f, subframe=0.5 if a.half else 0.0)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED {f} {time.time() - t:.1f}s", flush=True)
