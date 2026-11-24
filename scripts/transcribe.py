# /// script
# dependencies = ["faster-whisper", "pillow"]
# ///
"""Index + transcribe raw footage.
usage: uv run transcribe.py <raw_dir> <out_dir>
Writes index.json (meta per clip), <clip>.json (words), thumb_<clip>_NN.jpg (1 frame / 2s). Skips clips already done."""
import json, os, shutil, sys
from _util import grab_frames, probe, sheets, videos, words

raw, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
idx_path = os.path.join(out, "index.json")
index = json.load(open(idx_path)) if os.path.exists(idx_path) else {}
work = os.path.dirname(os.path.abspath(raw))

for v in videos(raw):
    name = os.path.splitext(os.path.basename(v))[0]
    tr = os.path.join(out, name + ".json")
    if name in index and os.path.exists(tr):
        continue
    meta = probe(v)
    ws = words(v) if meta["audio"] else []
    json.dump(ws, open(tr, "w"))
    tmp = os.path.join(out, "_f_" + name)
    sheets(grab_frames(v, 0.5, 200, tmp), os.path.join(out, "thumb_" + name), cols=8, rows=5)
    shutil.rmtree(tmp)
    index[name] = dict(meta, path=os.path.relpath(os.path.abspath(v), work).replace("\\", "/"))
    json.dump(index, open(idx_path, "w"), indent=1)
    print(f"{name}: {meta['dur']:.1f}s {meta.get('w')}x{meta.get('h')} | {' '.join(w['w'] for w in ws)[:300]}", flush=True)

print(f"{len(index)} clips indexed -> {idx_path}")
