"""Hybrid look: painted (more realistic) keyframes + Blender's exact depth -> 2.5D camera moves -> chunks/000.mp4.

  python hybrid.py WORK       needs WORK/timing.json, WORK/keys/key_KK.png + depth_KK.png, WORK/painted/KK.png (optional)
One keyframe per scene. A missing painting falls back to the plain Blender frame, so a reel always comes out.
"""
import os, subprocess, sys, json
import cv2
import numpy as np
from PIL import Image

W, H, FPS, XF = 720, 1280, 24, 0.45


def load(work, k):
    p = os.path.join(work, "painted", f"{k:02d}.png")
    src = p if os.path.exists(p) else os.path.join(work, "keys", f"key_{k:02d}.png")
    if src != p:
        print(f"key {k}: painting missing, using the Blender frame", flush=True)
    img = np.asarray(Image.open(src).convert("RGB").resize((W, H), Image.LANCZOS))
    d = np.asarray(Image.open(os.path.join(work, "keys", f"depth_{k:02d}.png")).convert("L").resize((W, H)), dtype=np.float32) / 255.0
    d = cv2.GaussianBlur(d, (0, 0), 3)
    return img, d


def moved(img, d, s, k):
    """Dolly toward (or away from) the scene with depth-based sideways parallax. s runs 0..1 across the scene."""
    X, Y = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
    z = 1.0 + 0.13 * s if k % 2 == 0 else 1.13 - 0.13 * s
    sx = (s - 0.5) * (0.075 if k % 3 else -0.075) * W
    zz = 1.0 + (z - 1.0) * (0.6 + 0.8 * d)  # near things grow faster than far things
    mx = W / 2 + (X - W / 2) / zz - sx * (d - 0.3)
    my = H / 2 + (Y - H / 2) / zz
    return cv2.remap(img, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def main(work):
    tm = json.load(open(os.path.join(work, "timing.json")))
    TL = [l["start"] for l in tm["lines"]] + [tm["duration"] + 1.0]
    B = [0.0, TL[2], TL[3], TL[4], TL[5], TL[6], TL[7], TL[9], TL[10]]  # scene boundaries, same as scene.py
    n = len(B) - 1
    keys = [load(work, k) for k in range(n)]
    N = int(round(B[-1] * FPS))
    os.makedirs(os.path.join(work, "chunks"), exist_ok=True)
    out = os.path.join(work, "chunks", "000.mp4")
    enc = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-pix_fmt", "yuv420p", out],
                           stdin=subprocess.PIPE)
    for f in range(N):
        t = f / FPS
        i = max(0, min(n - 1, next((j for j in range(n) if B[j] <= t < B[j + 1]), n - 1)))
        s = (t - B[i]) / (B[i + 1] - B[i])
        fr = moved(*keys[i], s, i)
        if i + 1 < n and B[i + 1] - t < XF:  # soft cross-fade into the next scene
            a = 1 - (B[i + 1] - t) / XF
            nx = moved(*keys[i + 1], 0.0, i + 1)
            fr = (fr.astype(np.float32) * (1 - a) + nx.astype(np.float32) * a).astype(np.uint8)
        enc.stdin.write(fr.tobytes())
    enc.stdin.close()
    if enc.wait():
        raise SystemExit("ffmpeg failed")
    print("hybrid video", N, "frames")


if __name__ == "__main__":
    main(os.path.abspath(sys.argv[1]))
