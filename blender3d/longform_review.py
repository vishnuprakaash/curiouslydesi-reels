"""Per-4s-chunk numbers for a finished long-form episode: motion (camera/subject really moves), emptiness (share of near-uniform pixels),
and 5 contact sheets. python longform_review.py episode.mp4 outdir"""
import glob, json, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw

ep, out = sys.argv[1], sys.argv[2]
fr = sorted(glob.glob(os.path.join(out, "frames", "f_*.jpg")))
# raw 160x90 gray frames at 6 fps for motion
raw = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", ep, "-vf", "fps=6,scale=160:90,format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
a = np.frombuffer(raw, np.uint8).reshape(-1, 90, 160).astype(np.float32)
res = []
for c in range(len(a) // 24):
    seg = a[c * 24:(c + 1) * 24]
    motion = float(np.abs(np.diff(seg, axis=0)).mean())
    mid = seg[12]
    gy, gx = np.gradient(mid)
    busy = float((np.hypot(gx, gy) > 6).mean())  # share of pixels with real detail
    res.append({"t": c * 4, "motion": round(motion, 2), "detail": round(busy, 3)})
json.dump(res, open(os.path.join(out, "metrics.json"), "w"), indent=0)
per = 30
for k in range(0, len(fr), per):
    sub = fr[k:k + per]
    sh = Image.new("RGB", (640 * 5 // 2 * 1, 0))
    W, H = 384, 216
    sheet = Image.new("RGB", (W * 5, H * ((len(sub) + 4) // 5)))
    for i, f in enumerate(sub):
        im = Image.open(f).convert("RGB").resize((W, H))
        d = ImageDraw.Draw(im)
        m = res[k + i] if k + i < len(res) else {"motion": 0, "detail": 0}
        d.rectangle((0, 0, 150, 14), fill=(0, 0, 0))
        d.text((3, 1), f"{(k + i) * 4}s m{m['motion']} d{m['detail']}", fill=(255, 255, 0))
        sheet.paste(im, ((i % 5) * W, (i // 5) * H))
    sheet.save(os.path.join(out, f"sheet_{k // per}.jpg"), quality=80)
print(len(res), "chunks")
