# /// script
# dependencies = ["pillow"]
# ///
"""Side-by-side sheets: reference (left) vs our edit (right) at the same timestamps.
usage: uv run compare.py <ref_video> <our_video> <out_dir> [fps=2]"""
import os, shutil, sys
from PIL import Image, ImageDraw
from _util import grab_frames, probe, sheets

ref, ours, out = sys.argv[1], sys.argv[2], sys.argv[3]
fps = float(sys.argv[4]) if len(sys.argv) > 4 else 2
os.makedirs(out, exist_ok=True)
a = grab_frames(ref, fps, 240, os.path.join(out, "_ref"))
b = grab_frames(ours, fps, 240, os.path.join(out, "_ours"))
pairs = os.path.join(out, "_pairs")
os.makedirs(pairs, exist_ok=True)
frames = []
for (t, fa), (_, fb) in zip(a, b):
    ia, ib = Image.open(fa), Image.open(fb).resize(Image.open(fa).size)
    p = Image.new("RGB", (ia.width * 2 + 6, ia.height), "red")
    p.paste(ia, (0, 0))
    p.paste(ib, (ia.width + 6, 0))
    f = os.path.join(pairs, f"p_{len(frames):05d}.jpg")
    p.save(f, quality=85)
    frames.append((t, f))
sh = sheets(frames, os.path.join(out, "compare"), cols=4, rows=3)
for d in ("_ref", "_ours", "_pairs"):
    shutil.rmtree(os.path.join(out, d))
dr, do = probe(ref)["dur"], probe(ours)["dur"]
print(f"ref {dr:.2f}s vs ours {do:.2f}s (diff {do - dr:+.2f}s) | {len(sh)} sheets in {out}")
