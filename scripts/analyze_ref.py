# /// script
# dependencies = ["faster-whisper", "pillow", "numpy"]
# ///
"""Break down a reference reel.
usage: uv run analyze_ref.py <ref_video> <out_dir>
Writes ref.json (meta, cuts, loudness, onsets), ref_words.json, sheet_NN.jpg, cut_NNN_<t>.jpg."""
import json, os, re, shutil, subprocess, sys
import numpy as np
from _util import audio, grab_frames, probe, run, sheets, words

SCENE_THRESH = 0.3      # ffmpeg scene score for a hard cut
MERGE = 0.25            # scene hits closer than this = one transition (flash, whip, glitch)
HOP = 0.1               # loudness window, seconds
SR = 16000

ref, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
meta = probe(ref)

# hard cuts (scene score on a small proxy); bursts closer than MERGE are one flash/whip transition
log = subprocess.run(["ffmpeg", "-i", ref, "-vf", f"scale=320:-2,select='gt(scene,{SCENE_THRESH})',showinfo",
                      "-an", "-f", "null", "-"], capture_output=True, text=True).stderr
cuts, transitions = [], []
for t in (round(float(x), 3) for x in re.findall(r"pts_time:([\d.]+)", log)):
    if cuts and t - transitions[-1][-1] < MERGE:
        transitions[-1].append(t)
    else:
        cuts.append(t)
        transitions.append([t])
transitions = [[x[0], x[-1]] for x in transitions if len(x) > 1]

# loudness curve + onsets (energy jumps = hits, word starts, SFX)
loud, onsets = [], []
if meta["audio"]:
    a = audio(ref, SR)
    n = int(SR * HOP)
    rms = np.sqrt(np.mean(a[: len(a) // n * n].reshape(-1, n) ** 2, axis=1) + 1e-10)
    db = 20 * np.log10(rms)
    loud = [round(float(x), 1) for x in db]
    jump = np.diff(db, prepend=db[0])
    onsets = [round(i * HOP, 2) for i in np.where((jump > 6) & (db > -35))[0]]

json.dump(dict(meta, cuts=cuts, transitions=transitions, shot_count=len(cuts) + 1, loudness_db_per_0_1s=loud, onsets=onsets),
          open(os.path.join(out, "ref.json"), "w"), indent=1)

# contact sheets (4 fps) + first frame after every cut
tmp = os.path.join(out, "_frames")
sh = sheets(grab_frames(ref, 4, 270, tmp), os.path.join(out, "sheet"))
shutil.rmtree(tmp)
for i, t in enumerate([0.0] + cuts):
    run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t + 0.04:.3f}", "-i", ref, "-frames:v", "1",
         "-vf", "scale=540:-2", os.path.join(out, f"cut_{i:03d}_{t:.2f}.jpg")])

ws = words(ref) if meta["audio"] else []
json.dump(ws, open(os.path.join(out, "ref_words.json"), "w"))

print(f"{meta['w']}x{meta['h']} {meta['fps']}fps {meta['dur']:.2f}s | {len(cuts) + 1} shots, "
      f"avg {meta['dur'] / (len(cuts) + 1):.2f}s/shot | {len(onsets)} onsets | {len(sh)} sheets")
print("cuts:", cuts)
print("words:", " ".join(f"{w['w']}@{w['s']}" for w in ws))
