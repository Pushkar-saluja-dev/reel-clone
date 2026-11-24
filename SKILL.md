---
name: reel-clone
description: Recreate a short-form reel 1:1 from a reference video. User gives raw footage (Google Drive link, folder, or local files), a reference reel (file or URL), and assets (fonts, SFX, music, logos, overlays). Claude breaks down the reference (cuts, pacing, captions, text animation, zooms, grade, SFX, music) and rebuilds the same edit on the user's footage with ffmpeg + Python. Always starts by asking the intake questions (footage, reference, assets, brand/CTA, changes, output) before any editing. Use when user says "edit like this reference", "copy this reel style", "1:1 edit", "match this edit", "make my footage look like this video".
---

# Reel Clone

Goal: final MP4 whose structure, timing, captions, motion graphics, grade, and sound design match the reference shot-for-shot, using the user's footage and assets.

Runtime: `ffmpeg`/`ffprobe` on PATH, Python via `uv run` (each script declares its own deps inline). `S=~/.claude/skills/reel-clone/scripts`.
On Windows, write paths in JSON configs as `C:/...` (never Git Bash `/c/...`; Python misreads it as `C:\c\...`). Whisper runs on CPU: a 60s reference takes several minutes, so run Step 2 and Step 3 in background.

## Step 0 - Intake (MANDATORY, before any fetch, analysis, or edit)

On load, first collect the inputs below. Do not run any script, download, or edit until items 1 and 2 are answered.

Send ONE message listing every item still unanswered (skip items the user already gave in the invoking message):

1. **Raw footage** - Google Drive link (file or folder, shared "Anyone with the link"), other URL, or local path.
2. **Reference reel** - local file, Drive link, or IG/YT/TikTok URL.
3. **Assets** - Drive link or path to fonts, SFX, music, logo, stickers, B-roll. Or "none" (substitutes are picked and listed in the final report).
4. **Brand / CTA** - brand name, handle, and CTA line to use where the reference shows its own branding (e.g. "Follow X for ...").
5. **Changes vs reference** - anything to do differently (length, music, caption language, skip a section). Default: none, pure 1:1.
6. **Output path** - default `~/Downloads/<project>_final.mp4`.

Then wait for the reply. If item 1 or 2 is still missing after the reply, ask again for only that item. Items 3-6 fall back to their defaults if the user skips them; state the defaults used in one line, then start Step 1.

Once inputs are in, run Steps 1-7 without further questions unless a blocker appears (failed download, reference needs a shot the footage lacks).

Work dir `W`: `D:/reel_clone/<project>/` if `D:` exists, else `~/reel_clone/<project>/`. Subdirs: `raw/ ref/ assets/ an/ build/`.

## Step 1 - Fetch

```
uv run $S/fetch.py "<footage link/path>" $W/raw
uv run $S/fetch.py "<reference link/path>" $W/ref
uv run $S/fetch.py "<assets link/path>"   $W/assets
```
Drive items must be shared "Anyone with the link". If fetch fails, tell user exactly that and stop. Zips get extracted.

## Step 2 - Break down the reference (never skip: this is what makes it 1:1)

```
uv run $S/analyze_ref.py $W/ref/<file> $W/an
```
Writes to `an/`: `ref.json` (size, fps, duration, shot cut times, loudness per 0.1s, audio onset times), `ref_words.json` (word timings), `sheet_NN.jpg` (contact sheets, 4 frames/sec, timestamp on each tile), `cut_NNN_<t>.jpg` (frame just after every cut).

**Read every contact sheet and cut frame.** Then write `an/blueprint.md`, one row per beat:

| t0-t1 | shot (A-roll/B-roll/graphic) | framing, zoom/punch-in | caption text, font guess, size, color, position, animation | overlays/stickers/emoji | transition | SFX | music |

Also record globally: caption style (words per chunk, highlight color, stroke/shadow, y position), grade (contrast/warmth/saturation), music energy curve (from loudness), hook and outro/CTA layout. Onsets in `ref.json` that match no voice word are usually SFX hits; note them.

For detail (animation curves, exact text): `ffmpeg -ss <t> -i ref -frames:v 1 an/k_<t>.jpg`, then Read.

Show user a 3-5 line blueprint summary. Continue without waiting unless something is truly ambiguous (e.g. reference needs a shot the footage lacks).

## Step 3 - Analyze raw footage

```
uv run $S/transcribe.py $W/raw $W/an/raw
```
Writes `an/raw/index.json` (duration, size, fps, rotation per clip), `an/raw/<clip>.json` (word timings), `an/raw/thumb_<clip>.jpg` (contact sheet per clip). Read transcripts and thumbs.

Map every blueprint beat to source clip + in/out. Pick best takes (complete sentences, no stumbles). Match reference pacing: trim silences to the same cut density (`ffmpeg -i clip -af silencedetect=noise=-28dB:d=0.18 -f null -`), pad cuts ~60ms into silence.

Write `$W/build/edl.json` (paths relative to `W`):
```json
{"w":1080,"h":1920,"fps":30,"grade":"eq=contrast=1.08:saturation=1.06",
 "clips":[{"src":"raw/IMG_01.MOV","a":1.89,"b":4.29,"zoom":1.0}]}
```
`zoom` > 1 = static punch-in (center crop). Omit audio for B-roll with `"mute":true`.

## Step 4 - Cut base

```
uv run $S/cut.py $W/build/edl.json
```
Writes `build/base.mp4` (scaled/cropped, graded, frame-exact), `build/voice.wav`, `build/segs.json` (`out_a` = clip start on output timeline). Remap word times: `t_out = t_src - a + out_a`, only words inside `[a, b]`.

## Step 5 - Graphics + motion: write `$W/build/render.py`

Per project, since every reference differs. Pattern (proven):

- `cv2.VideoCapture("base.mp4")` reads frames; PIL composites; frames piped as raw RGB to `ffmpeg -f rawvideo ... -c:v libx264 -crf 14 render_v.mp4`.
- Frame clock: integer `i`, `t = i / fps`. Never accumulate floats.
- `cues = [(t0, t1, layer, fn(canvas, local_t, dur))]`; draw active cues by layer each frame.
- Captions from remapped words, styled per blueprint (font, size, stroke, active-word highlight, pop-in scale 0.8 -> 1.05 -> 1.0 over ~4 frames).
- Punch-in zooms, shakes, flashes, whip/zoom transitions as numpy/PIL ops timed to blueprint.
- Stickers/logo/emoji from assets; `functools.lru_cache` on text sprite rendering.
- Each cue with a sound in the reference appends `(t, name)` to `sfx`; dump to `build/sfx.json`.
- `uv run --with opencv-python --with pillow --with numpy render.py 3.0 12.5` = preview-stills mode (`prev_<t>.jpg`). Preview + Read before full render.

## Step 6 - Mix

```
uv run $S/mix.py $W/build/mix.json
```
```json
{"video":"build/render_v.mp4","voice":"build/voice.wav","music":"assets/bg.mp3",
 "music_gain":0.10,"music_outro_gain":0.32,"outro_start":28.5,
 "sfx_events":"build/sfx.json","out":"C:/Users/<you>/Downloads/x_final.mp4",
 "sfx_lib":{"whoosh":["assets/whoosh.mp3",0.9,0.55,0.35,0.05]}}
```
`sfx_lib` entry = `[file, start_in_file, length, gain, lead_s]` (lead = start early so a riser peaks on the hit). `music`/`outro_start` optional.

## Step 7 - Verify against reference (mandatory)

```
uv run $S/compare.py $W/ref/<file> <final.mp4> $W/an/compare
```
Side-by-side sheets (reference left, ours right) at matched timestamps. Read all sheets. Fix any beat where timing, caption style, framing, or graphic differs, re-render. Max 3 fix passes; then report remaining gaps honestly.

## Final report

Output path, duration vs reference, beats matched, and substitutions (missing font/SFX/footage) with what was used instead.

## Rules

- Copy the reference's structure and style only. Never put the reference's own footage, music, or brand logos into the output. Replace reference branding/CTA with the user's brand from Step 0.
- Missing asset: nearest substitute, keep going, list in report.
- Long renders: run in background and keep user posted.
