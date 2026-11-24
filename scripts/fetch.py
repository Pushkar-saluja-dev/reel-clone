# /// script
# dependencies = ["gdown>=5"]
# ///
"""Fetch footage/reference/assets into a folder.
usage: uv run fetch.py <drive-link | url | local file/folder> <dest_dir>
Drive file/folder -> gdown, other URLs (IG/YT/TikTok/...) -> yt-dlp, local -> copy. Zips are extracted."""
import glob, os, shutil, subprocess, sys, zipfile

src, dest = sys.argv[1], sys.argv[2]
os.makedirs(dest, exist_ok=True)

if os.path.exists(src):
    if os.path.isdir(src):
        shutil.copytree(src, dest, dirs_exist_ok=True)
    else:
        shutil.copy2(src, dest)
elif "drive.google.com" in src or "docs.google.com" in src:
    import gdown
    ok = (gdown.download_folder(src, output=dest, quiet=False, remaining_ok=True) if "/folders/" in src
          else gdown.download(src, output=dest + os.sep, quiet=False, fuzzy=True))
    if not ok:
        sys.exit("Drive download failed. Make sure the link is shared as 'Anyone with the link can view'.")
elif src.startswith("http"):
    subprocess.run(["yt-dlp", "-f", "bv*+ba/b", "--merge-output-format", "mp4",
                    "-o", os.path.join(dest, "%(title).60s.%(ext)s"), src], check=True)
else:
    sys.exit(f"Not a path or URL: {src}")

for z in glob.glob(os.path.join(dest, "**", "*.zip"), recursive=True):
    with zipfile.ZipFile(z) as f:
        f.extractall(os.path.splitext(z)[0])
    os.remove(z)

for p in sorted(glob.glob(os.path.join(dest, "**", "*"), recursive=True)):
    if os.path.isfile(p):
        print(f"{os.path.getsize(p) / 1e6:8.1f} MB  {os.path.relpath(p, dest)}")
