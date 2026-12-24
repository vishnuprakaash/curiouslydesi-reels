"""Hybrid look: painted (more realistic) keyframes + Blender's exact depth -> 2.5D camera moves -> chunks/000.mp4.

  python hybrid.py WORK       needs WORK/timing.json, WORK/keys/key_KK.png + depth_KK.png, WORK/painted/KK.png (optional)
One keyframe per scene. A missing painting falls back to the plain Blender frame, so a reel always comes out.
"""
import os, subprocess, sys, json
import cv2
import numpy as np
from PIL import Image

W, H, FPS, XF = 720, 1280, 24, 0.6


def lab_match(img, ref, w=0.75):
    """Pull the colours of img toward the reference painting (mean and spread in LAB), so scenes share one look."""
    a = cv2.cvtColor(img, cv2.COLOR_RGB2LAB).astype(np.float32)
    r = cv2.cvtColor(ref, cv2.COLOR_RGB2LAB).astype(np.float32)
    ma, sa = a.reshape(-1, 3).mean(0), a.reshape(-1, 3).std(0) + 1e-3
    mr, sr = r.reshape(-1, 3).mean(0), r.reshape(-1, 3).std(0) + 1e-3
    o = (a - ma) / sa * sr + mr
    o = a * (1 - w) + o * w
    return cv2.cvtColor(np.clip(o, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB)


def load(work, k):
    p = os.path.join(work, "painted", f"{k:02d}.png")
    src = p if os.path.exists(p) else os.path.join(work, "keys", f"key_{k:02d}.png")
    if src != p:
        print(f"key {k}: painting missing, using the Blender frame", flush=True)
    img = np.asarray(Image.open(src).convert("RGB").resize((W, H), Image.LANCZOS))
    d = np.asarray(Image.open(os.path.join(work, "keys", f"depth_{k:02d}.png")).convert("L").resize((W, H)), dtype=np.float32) / 255.0
    d = cv2.GaussianBlur(d, (0, 0), 3)
    return img, d, src == p


def moved(img, d, s, k):
    """Dolly toward (or away from) the scene with depth-based sideways parallax. s runs 0..1 across the scene."""
    X, Y = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
    z = 1.0 + 0.10 * s if k % 2 == 0 else 1.10 - 0.10 * s
    sx = (s - 0.5) * 0.06 * W
    zz = 1.0 + (z - 1.0) * (0.6 + 0.8 * d)  # near things grow faster than far things
    mx = W / 2 + (X - W / 2) / zz - sx * (d - 0.3)
    my = H / 2 + (Y - H / 2) / zz
    return cv2.remap(img, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def main(work):
    tm = json.load(open(os.path.join(work, "timing.json")))
    END = tm["duration"] + 1.0
    kt = json.load(open(os.path.join(work, "keys", "keys_times.json")))["times"]
    n = len(kt)
    keys = [load(work, k) for k in range(n)]
    painted = [k for k in range(n) if keys[k][2]]
    if painted:  # one reference look for the whole reel: the painted frame nearest the middle of the reel
        ref = keys[min(painted, key=lambda k: abs(kt[k] - 0.6 * END))][0]
        keys = [(lab_match(im, ref) if ok else im, d, ok) for im, d, ok in keys]
    B = [0.0] + [(kt[i] + kt[i + 1]) / 2 for i in range(n - 1)] + [END]  # key i covers B[i]..B[i+1]
    N = int(round(END * FPS))
    os.makedirs(os.path.join(work, "chunks"), exist_ok=True)
    out = os.path.join(work, "chunks", "000.mp4")
    enc = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-pix_fmt", "yuv420p", out],
                           stdin=subprocess.PIPE)
    for f in range(N):
        t = f / FPS
        i = max(0, min(n - 1, next((j for j in range(n) if B[j] <= t < B[j + 1]), n - 1)))
        # each keyframe's camera move is centred on its own moment, so neighbours keep moving the same way
        s_ = (t - (kt[i] - 0.85)) / 1.7
        fr = moved(keys[i][0], keys[i][1], max(-0.2, min(1.2, s_)), i)
        for j in (i - 1, i + 1):  # soft dissolve across each boundary
            if 0 <= j < n:
                edge = B[i] if j < i else B[i + 1]
                dist = abs(t - edge)
                if dist < XF / 2:
                    a = 0.5 - dist / XF
                    nx = moved(keys[j][0], keys[j][1], max(-0.2, min(1.2, (t - (kt[j] - 0.85)) / 1.7)), j)
                    fr = (fr.astype(np.float32) * (1 - a) + nx.astype(np.float32) * a).astype(np.uint8)
        enc.stdin.write(fr.tobytes())
    enc.stdin.close()
    if enc.wait():
        raise SystemExit("ffmpeg failed")
    print("hybrid video", N, "frames,", n, "keyframes")


if __name__ == "__main__":
    main(os.path.abspath(sys.argv[1]))
