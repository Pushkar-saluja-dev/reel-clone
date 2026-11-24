# /// script
# dependencies = []
# ///
"""Mix voice + music bed + timed SFX and mux onto the rendered video.
usage: uv run mix.py <work>/build/mix.json   (paths in mix.json relative to work dir, or absolute)
keys: video, voice, out, music?, music_gain?, music_outro_gain?, outro_start?, sfx_events?, sfx_lib?
sfx_lib: {name: [file, start_in_file, length, gain, lead_s]}; sfx_events: [[t, name], ...]"""
import json, os, subprocess, sys

cfg_path = os.path.abspath(sys.argv[1])
os.chdir(os.path.dirname(os.path.dirname(cfg_path)))
cfg = json.load(open(cfg_path))
dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", cfg["video"]]))

args = ["ffmpeg", "-v", "error", "-y", "-i", cfg["video"], "-i", cfg["voice"]]
chains = ["[1:a]highpass=f=80,acompressor=threshold=-20dB:ratio=3:attack=5:release=80,loudnorm=I=-16:TP=-1.5:LRA=9,apad[v]"]
labels = ["[v]"]
k = 2
if cfg.get("music"):
    g = cfg.get("music_gain", 0.10)
    g_out = cfg.get("music_outro_gain", g)
    t_out = cfg.get("outro_start", dur)
    args += ["-stream_loop", "-1", "-i", cfg["music"]]
    chains.append(f"[{k}:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=0:{dur:.2f},"
                  f"volume='if(lt(t,{t_out:.2f}),{g},{g_out})':eval=frame,afade=t=out:st={max(dur - 1.2, 0):.2f}:d=1.2[m]")
    labels.append("[m]")
    k += 1
lib = cfg.get("sfx_lib", {})
events = json.load(open(cfg["sfx_events"])) if cfg.get("sfx_events") else []
for t, name in events:
    if name not in lib:
        print(f"skip sfx '{name}' at {t}: not in sfx_lib")
        continue
    f, ss, ln, gain, lead = lib[name]
    args += ["-ss", str(ss), "-t", str(ln), "-i", f]
    ms = max(0, int((t - lead) * 1000))
    chains.append(f"[{k}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={gain},"
                  f"afade=t=out:st={max(ln - 0.08, 0):.2f}:d=0.08,adelay={ms}|{ms}[s{k}]")
    labels.append(f"[s{k}]")
    k += 1
chains.append(f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0:duration=first,atrim=0:{dur:.2f},alimiter=limit=0.89[a]")
os.makedirs(os.path.dirname(os.path.abspath(cfg["out"])), exist_ok=True)
args += ["-filter_complex", ";".join(chains), "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k",
         "-movflags", "+faststart", cfg["out"]]
subprocess.run(args, check=True)
print(cfg["out"])
