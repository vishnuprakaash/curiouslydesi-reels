"""Chunk videos -> one full-length Blender base video for pipeline/render.py.   python blender3d/assemble.py WORK
Reads WORK/chunks.json and WORK/chunks/*.mp4 (chunk i = frames s..e at 24 fps), writes WORK/bl_base.mp4 (24 fps, black where no frame was rendered).
If a chunk is missing the gap stays black and its scenes would show black, so the workflow only calls this when every chunk arrived."""
import json, os, subprocess, sys

work = os.path.abspath(sys.argv[1])
meta = json.load(open(os.path.join(work, "chunks.json")))
total, chunks = meta["total"], meta["chunks"]
W, H = 720, 1280
enc = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "24", "-i", "-",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p", os.path.join(work, "bl_base.mp4")], stdin=subprocess.PIPE)
black = bytes(W * H * 3)
pos = 0
for c in sorted(chunks, key=lambda c: c["s"]):
    while pos < c["s"]:
        enc.stdin.write(black)
        pos += 1
    path = os.path.join(work, "chunks", f"{c['i']:03d}.mp4")
    rd = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-"], stdout=subprocess.PIPE)
    n = 0
    while n < c["e"] - c["s"]:
        raw = rd.stdout.read(W * H * 3)
        if len(raw) < W * H * 3:
            break
        enc.stdin.write(raw)
        n += 1
        pos += 1
    rd.wait()
    while n < c["e"] - c["s"]:
        enc.stdin.write(black)
        n += 1
        pos += 1
while pos < total:
    enc.stdin.write(black)
    pos += 1
enc.stdin.close()
enc.wait()
print("bl_base.mp4", total, "frames")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pipeline"))
import avsync  # Dec 28: exactly `total` frames, or the pictures drift against the voice
_p = avsync.frame_problem(avsync.frame_count(os.path.join(work, "bl_base.mp4")), total, "bl_base.mp4")
if _p:
    raise SystemExit("AV SYNC: " + _p)
