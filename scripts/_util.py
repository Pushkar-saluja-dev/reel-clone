# Shared helpers for reel-clone scripts (ffprobe, frame grabs, contact sheets, whisper).
import glob, json, os, subprocess

VIDEO_EXT = {".mp4", ".mov", ".mkv", ".m4v", ".avi", ".webm", ".mts", ".mxf"}


def run(args):
    subprocess.run(args, check=True)


def probe(path):
    """Return dict(dur, audio, w, h, fps, rot) for a media file."""
    j = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_format", "-show_streams",
                                            "-of", "json", path]))
    v = next((s for s in j["streams"] if s["codec_type"] == "video"), None)
    info = dict(dur=float(j["format"]["duration"]), audio=any(s["codec_type"] == "audio" for s in j["streams"]))
    if v:
        n, d = v.get("avg_frame_rate", "30/1").split("/")
        rot = int(v.get("tags", {}).get("rotate", 0))
        for sd in v.get("side_data_list", []):
            rot = int(sd.get("rotation", rot))
        w, h = v["width"], v["height"]
        if abs(rot) in (90, 270):
            w, h = h, w
        info.update(w=w, h=h, fps=round(int(n) / max(int(d), 1), 3), rot=rot)
    return info


def videos(folder):
    return sorted(p for p in glob.glob(os.path.join(folder, "**", "*"), recursive=True)
                  if os.path.splitext(p)[1].lower() in VIDEO_EXT)


def grab_frames(path, fps, width, outdir):
    """Extract frames at `fps` scaled to `width`; return sorted list of (t, file)."""
    os.makedirs(outdir, exist_ok=True)
    run(["ffmpeg", "-v", "error", "-y", "-i", path, "-vf", f"fps={fps},scale={width}:-2",
         "-q:v", "3", os.path.join(outdir, "f_%05d.jpg")])
    files = sorted(glob.glob(os.path.join(outdir, "f_*.jpg")))
    return [(i / fps, f) for i, f in enumerate(files)]


def sheets(frames, out_prefix, cols=6, rows=5, label=True):
    """Tile (t, file) frames into contact sheets with timestamps. Returns sheet paths."""
    from PIL import Image, ImageDraw
    out, per = [], cols * rows
    for k in range(0, len(frames), per):
        chunk = frames[k:k + per]
        tw, th = Image.open(chunk[0][1]).size
        sheet = Image.new("RGB", (cols * tw, rows * th), "black")
        d = ImageDraw.Draw(sheet)
        for i, (t, f) in enumerate(chunk):
            x, y = (i % cols) * tw, (i // cols) * th
            sheet.paste(Image.open(f), (x, y))
            if label:
                d.rectangle([x, y, x + 60, y + 18], fill="black")
                d.text((x + 4, y + 3), f"{t:.2f}s", fill="yellow")
        p = f"{out_prefix}_{k // per + 1:02d}.jpg"
        sheet.save(p, quality=85)
        out.append(p)
    return out


_model = None


def words(path):
    """Word-level transcript [{w, s, e}] via faster-whisper (CPU int8)."""
    global _model
    from faster_whisper import WhisperModel
    if _model is None:
        root = "D:/whisper" if os.path.isdir("D:/") else None
        _model = WhisperModel("large-v3-turbo", device="cpu", compute_type="int8", download_root=root)
    segs, _ = _model.transcribe(audio(path), word_timestamps=True, vad_filter=True)
    return [dict(w=x.word.strip(), s=round(x.start, 2), e=round(x.end, 2)) for s in segs for x in s.words]


def audio(path, sr=16000):
    """Mono float32 samples via ffmpeg (avoids PyAV version breakage in faster-whisper)."""
    import numpy as np
    pcm = subprocess.check_output(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"])
    return np.frombuffer(pcm, np.int16).astype(np.float32) / 32768
