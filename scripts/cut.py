# /// script
# dependencies = []
# ///
"""Cut EDL clips into a frame-exact base video + voice track.
usage: uv run cut.py <work>/build/edl.json
edl: {"w","h","fps","grade"?, "clips":[{"src","a","b","zoom"?,"mute"?}]}  (src relative to work dir)
Writes base.mp4, voice.wav, segs.json next to edl.json."""
import json, os, sys
from _util import probe, run

edl_path = os.path.abspath(sys.argv[1])
build = os.path.dirname(edl_path)
work = os.path.dirname(build)
edl = json.load(open(edl_path))
W, H, FPS = edl["w"], edl["h"], edl["fps"]
grade = ("," + edl["grade"]) if edl.get("grade") else ""
os.chdir(build)

segs, frame, parts = [], 0, []
for i, c in enumerate(edl["clips"]):
    src = os.path.join(work, c["src"])
    a, b, z = c["a"], c["b"], c.get("zoom", 1.0)
    n = round((b - a) * FPS)            # exact frame count keeps video and audio locked
    d = n / FPS
    v, w = f"seg{i:03d}.mp4", f"seg{i:03d}.wav"
    zw, zh = round(W * z / 2) * 2, round(H * z / 2) * 2
    run(["ffmpeg", "-v", "error", "-y", "-ss", f"{a}", "-i", src, "-frames:v", str(n),
         "-vf", f"fps={FPS},scale={zw}:{zh}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},setsar=1{grade}",
         "-an", "-c:v", "libx264", "-crf", "12", "-preset", "fast", "-pix_fmt", "yuv420p", v])
    if c.get("mute") or not probe(src)["audio"]:
        run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", f"{d:.4f}", w])
    else:
        run(["ffmpeg", "-v", "error", "-y", "-ss", f"{a}", "-i", src, "-vn",
             "-af", f"atrim=0:{d:.4f},afade=t=in:d=0.015,afade=t=out:st={max(d - 0.02, 0):.3f}:d=0.02,apad=whole_dur={d:.4f}",
             "-ar", "48000", "-ac", "2", w])
    segs.append(dict(src=c["src"], a=a, b=round(a + d, 4), out_a=round(frame / FPS, 4), frames=n))
    frame += n
    parts.append((v, w))

open("list_v.txt", "w").write("".join(f"file '{v}'\n" for v, _ in parts))
open("list_a.txt", "w").write("".join(f"file '{w}'\n" for _, w in parts))
run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", "list_v.txt", "-c", "copy", "base.mp4"])
run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", "list_a.txt", "voice.wav"])
json.dump(segs, open("segs.json", "w"), indent=1)
print(f"base.mp4 {frame} frames = {frame / FPS:.2f}s, {len(segs)} clips")
