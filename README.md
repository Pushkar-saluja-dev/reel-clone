# reel-clone

A Claude Code skill that recreates a short-form reel 1:1 from a reference video.

Give Claude:
1. Raw footage (Google Drive link, URL, or local path)
2. A reference reel (file, Drive link, or IG/YT/TikTok URL)
3. Assets (fonts, SFX, music, logo, stickers) - optional

Claude first asks for anything missing, then breaks the reference down beat by beat (cuts, captions, text animation, zooms, grade, SFX, music), rebuilds the same edit on your footage, and compares both side by side to fix mismatches.

## Install

```
git clone https://github.com/Pushkar-saluja-dev/reel-clone ~/.claude/skills/reel-clone
```

Requirements: `ffmpeg`/`ffprobe` and [`uv`](https://docs.astral.sh/uv/) on PATH; `yt-dlp` for social links. Python deps (faster-whisper, gdown, pillow, numpy) install automatically via `uv run`.

## Use

In Claude Code: "edit my footage like this reference" (or `/reel-clone`). Claude asks the intake questions, then edits.

## Pipeline

| Script | Job |
|---|---|
| `fetch.py` | Download Drive / social / local inputs, unzip |
| `analyze_ref.py` | Shot cuts, transitions, loudness, onsets, transcript, contact sheets |
| `transcribe.py` | Index + transcribe raw clips, thumbnails |
| `cut.py` | EDL to frame-exact base video + voice |
| `render.py` | Written per project by Claude: captions, graphics, motion |
| `mix.py` | Voice cleanup, music bed, timed SFX, final mux |
| `compare.py` | Reference vs output side-by-side sheets |

Notes: whisper runs on CPU (about 4 min per minute of video, ~2 GB RAM). Uses the reference's structure and style only, never its footage, music, or logos.
