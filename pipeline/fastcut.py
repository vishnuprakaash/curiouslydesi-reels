"""Fast-cut explainer style TEST (Dec 31 2026): word-by-word emphasis captions, pill labels with leader
lines, a new shot about every 1.7 s with whip-blur transitions.

Style reference: Vishnu's bullet-train reel (3D, ~28 shots / 57 s). This module is only the *presentation layer*
(captions + labels + cut rhythm + transitions) on top of any list of still/painted sources with word timings.
It is not wired into the daily pipeline. Usage:
    python3 fastcut.py SRC_DIR OUT.mp4 [--frames-dir D]
SRC_DIR holds A.png C.png ... (sources), voice.wav, timing.json (Gemini timing format, per-word start/end).
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 720, 1280, 30
FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
CAP_Y = 215            # caption centre (reference puts captions in the top fifth)
MIN_SHOT = 1.3        # seconds; shots cut on a caption-group boundary
TRANS = 6              # frames of whip blur each side of a cut

COLORS = {"gold": (255, 204, 40), "green": (120, 232, 60), "cyan": (70, 214, 255),
          "orange": (255, 146, 36), "red": (255, 82, 82), "white": (255, 255, 255)}

# keyword -> colour (lowercase, punctuation stripped). Numbers are always gold and bigger.
KEYWORDS = {"everest": "white", "telescope": "orange", "brass": "orange", "peak": "green", "satellites": "cyan",
            "highest": "red", "kolkata": "orange", "computers": "cyan", "quiz": "green", "dailyquiz.in": "gold",
            "different": "cyan", "average": "green", "school": "orange", "plains": "green"}

# Pill labels: (trigger word, source letter, target point in the source (fx, fy), text). Only shown while the
# target is inside the crop. The label sits on the shot whose time range holds the trigger word.
LABELS = [
    ("school.", "A", (0.55, 0.30), "textbook height"),
    ("telescope", "C", (0.54, 0.40), "brass telescope"),
    ("170 km", "E", (0.50, 0.17), "Peak XV"),
    ("away,", "E", (0.50, 0.80), "survey tower"),
    ("29,002", "E", (0.50, 0.20), "avg of 6 spots"),
    ("computers.", "F", (0.50, 0.66), "hand calculations"),
    ("satellites,", "G", (0.56, 0.28), "satellite"),
    ("30", "G", (0.50, 0.60), "+30 ft today"),
]
LINE_SRC = {0: "H", 1: "A", 2: "CD", 3: "ED", 4: "EF", 5: "F", 6: "G", 7: "HA"}
FOCI = [(0.5, 0.35), (0.3, 0.7), (0.7, 0.55), (0.5, 0.15), (0.4, 0.85), (0.65, 0.3)]


def font(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


def load_words(tj):
    out = []
    for li, ln in enumerate(tj["lines"]):
        for w in ln["words"]:
            out.append({"w": w["w"], "s": w["start"], "e": w["end"], "line": li})
    return out


def make_groups(words):
    groups, cur = [], []
    for w in words:
        if cur and (w["line"] != cur[-1]["line"] or len(cur) >= 3 or
                    sum(len(x["w"]) for x in cur) + len(w["w"]) > 17 or re.search(r"[.?,:]$", cur[-1]["w"])):
            groups.append(cur)
            cur = []
        cur.append(w)
    if cur:
        groups.append(cur)
    return groups


def make_shots(groups, total):
    shots, start_i = [], 0
    for i, g in enumerate(groups):
        nxt = groups[i + 1][0]["s"] if i + 1 < len(groups) else total
        line_end = i + 1 == len(groups) or groups[i + 1][0]["line"] != g[0]["line"]
        t0 = groups[start_i][0]["s"] if shots else 0.0
        if nxt - t0 >= MIN_SHOT or line_end and nxt - t0 >= 0.9:
            shots.append({"t0": t0, "t1": nxt, "line": g[0]["line"]})
            start_i = i + 1
    shots[-1]["t1"] = total
    return shots


def assign_sources(shots, words):
    per_line = {}
    for k, s in enumerate(shots):
        n = per_line.get(s["line"], 0)
        per_line[s["line"]] = n + 1
        letters = LINE_SRC[s["line"]]
        s["src"] = letters[n % len(letters)]
        s["foc"] = FOCI[(k * 2 + n) % len(FOCI)]
        s["zoom0"], s["zoom1"] = (1.25, 1.5) if k % 2 == 0 else (1.6, 1.3)
        s["labels"] = []
    for trig, src, tgt, text in LABELS:
        w = next((x for x in words if x["w"] == trig), None)
        if not w:
            continue
        for s in shots:
            if s["t0"] <= w["s"] < s["t1"] + 1e-6:
                s["src"], s["foc"], s["zoom0"], s["zoom1"] = src, tgt, 1.35, 1.5
                s["labels"].append({"tgt": tgt, "text": text, "t": w["s"]})
                break


def crop_frame(img, s, p):
    z = s["zoom0"] + (s["zoom1"] - s["zoom0"]) * p
    iw, ih = img.size
    cw, ch = iw / z, ih / z
    cx = s["foc"][0] * iw + (0.5 - s["foc"][0]) * iw * 0.0
    cy = s["foc"][1] * ih
    cx = min(max(cx, cw / 2), iw - cw / 2)
    cy = min(max(cy, ch / 2), ih - ch / 2)
    box = (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)
    fr = img.resize((W, H), Image.LANCZOS, box=box)
    return fr, box


def motion_blur(arr, n, vertical=False):
    if n < 2:
        return arr
    a = arr.astype(np.float32)
    acc = np.zeros_like(a)
    steps = 7
    for k in range(steps):
        d = int((k - steps // 2) * n / steps * 2)
        acc += np.roll(a, d, axis=0 if vertical else 1)
    return (acc / steps).astype(np.uint8)


def text_w(draw, t, f):
    return draw.textlength(t, font=f)


def draw_caption(im, group, t):
    """Whole group at once with a quick pop; key words coloured, numbers gold and larger."""
    age = t - group[0]["s"]
    pop = 1.0 if age > 0.16 else 0.82 + 0.28 * (age / 0.16) if age < 0.1 else 1.1 - 0.1 * ((age - 0.1) / 0.06)
    layer = Image.new("RGBA", (W, 260), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    items = []
    for w in group:
        clean = re.sub(r"[^\w.]", "", w["w"].lower()).strip(".")
        if re.search(r"\d", w["w"]):
            items.append((w["w"], font("Montserrat-Black.ttf", 98), COLORS["gold"]))
        elif clean in KEYWORDS:
            items.append((w["w"], font("Montserrat-Black.ttf", 88), COLORS[KEYWORDS[clean]]))
        else:
            items.append((w["w"], font("Montserrat-ExtraBold.ttf", 74), COLORS["white"]))
    space = 22
    widths = [text_w(d, t_, f) for t_, f, _ in items]
    total = sum(widths) + space * (len(items) - 1)
    if total > W - 60:                       # too wide: stack on two rows instead of shrinking
        rows = [items[: len(items) // 2 + len(items) % 2], items[len(items) // 2 + len(items) % 2:]]
    else:
        rows = [items]
    y = 130 - (len(rows) - 1) * 52
    for row in rows:
        rw = sum(text_w(d, t_, f) for t_, f, _ in row) + space * (len(row) - 1)
        x = (W - rw) / 2
        for t_, f, c in row:
            d.text((x + 4, y + 6), t_, font=f, fill=(0, 0, 0, 150), anchor="lm", stroke_width=9, stroke_fill=(0, 0, 0, 150))
            d.text((x, y), t_, font=f, fill=c, anchor="lm", stroke_width=8, stroke_fill=(14, 20, 30, 255))
            x += text_w(d, t_, f) + space
        y += 104
    if pop != 1.0:
        layer = layer.resize((int(W * pop), int(260 * pop)), Image.BICUBIC)
    im.alpha_composite(layer, (int((W - layer.width) / 2), int(CAP_Y - layer.height / 2)))


def draw_label(im, text, tx, ty, age):
    """Dark pill with white text, a dot on the target and a thin leader line; ease-in over 0.25 s."""
    a = min(1.0, age / 0.25)
    e = 1 - (1 - a) ** 3
    f = font("Montserrat-ExtraBold.ttf", 40)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    tw = d.textlength(text, font=f)
    pw, ph = tw + 56, 74
    px = min(max(tx - pw / 2, 24), W - pw - 24)
    py = ty + 150 if ty < H * 0.55 else ty - 150
    py = min(max(py, 330), H - 160)
    ex = tx + (px + pw / 2 - tx) * (1 - e)
    ey = ty + (py + (0 if py > ty else ph) - ty) * e
    d.line([(tx, ty), (px + pw / 2, py if py > ty else py + ph)], fill=(255, 255, 255, int(235 * e)), width=3)
    d.ellipse([tx - 9, ty - 9, tx + 9, ty + 9], fill=(255, 255, 255, int(255 * e)), outline=(20, 20, 20, int(255 * e)), width=3)
    d.rounded_rectangle([px, py, px + pw, py + ph], radius=37, fill=(18, 22, 30, int(225 * e)), outline=(255, 255, 255, int(70 * e)), width=2)
    d.text((px + pw / 2, py + ph / 2 + 1), text, font=f, fill=(255, 255, 255, int(255 * e)), anchor="mm")
    im.alpha_composite(layer)


def render(src_dir, out, frames_dir=None):
    src_dir = Path(src_dir)
    tj = json.load(open(src_dir / "timing.json"))
    words = load_words(tj)
    total = tj["duration"] + 0.4
    groups = make_groups(words)
    shots = make_shots(groups, total)
    assign_sources(shots, words)
    imgs = {c: Image.open(src_dir / f"{c}.png").convert("RGB") for c in "ACDEFGH"}
    print(f"{len(shots)} shots, {len(groups)} caption groups, {total:.1f}s", file=sys.stderr)
    n_frames = int(total * FPS)
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", str(src_dir / "voice.wav"), "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "160k", "-af", "apad", "-t", f"{total:.2f}", "-movflags", "+faststart", str(out)]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    gi = 0
    for f in range(n_frames):
        t = f / FPS
        si = next(i for i, s in enumerate(shots) if t < s["t1"] or i == len(shots) - 1)
        s = shots[si]
        p = (t - s["t0"]) / max(0.01, s["t1"] - s["t0"])
        fr, box = crop_frame(imgs[s["src"]], s, p)
        arr = np.asarray(fr)
        # whip blur: ramp up in the last TRANS frames of a shot, ramp down in the first TRANS of the next
        left = (s["t1"] - t) * FPS
        since = (t - s["t0"]) * FPS
        n = 0
        if left <= TRANS and si < len(shots) - 1:
            n = int(46 * (1 - left / TRANS) ** 2)
        elif since < TRANS and si > 0:
            n = int(46 * (1 - since / TRANS) ** 2)
        arr = motion_blur(arr, n, vertical=(si % 4 == 3))
        im = Image.fromarray(arr).convert("RGBA")
        for lb in s["labels"]:
            fx, fy = lb["tgt"]
            bx0, by0, bx1, by1 = box
            iw, ih = imgs[s["src"]].size
            ix, iy = fx * iw, fy * ih
            if bx0 < ix < bx1 and by0 < iy < by1 and t >= lb["t"] - 0.05 and n == 0:
                draw_label(im, lb["text"], (ix - bx0) / (bx1 - bx0) * W, (iy - by0) / (by1 - by0) * H, t - lb["t"])
        while gi + 1 < len(groups) and t >= groups[gi + 1][0]["s"]:
            gi += 1
        g = groups[gi]
        if g[0]["s"] - 0.02 <= t <= max(g[-1]["e"] + 0.7, g[0]["s"] + 0.9):
            draw_caption(im, g, t)
        rgb = im.convert("RGB")
        if frames_dir and f % 15 == 0:
            Path(frames_dir).mkdir(parents=True, exist_ok=True)
            rgb.save(Path(frames_dir) / f"f{f:04d}.jpg", quality=88)
        pr.stdin.write(rgb.tobytes())
    pr.stdin.close()
    pr.wait()
    json.dump([{"t0": round(s["t0"], 2), "t1": round(s["t1"], 2), "src": s["src"],
                "labels": [l["text"] for l in s["labels"]]} for s in shots], open(str(out) + ".shots.json", "w"), indent=1)


if __name__ == "__main__":
    a = sys.argv[1:]
    fd = a[a.index("--frames-dir") + 1] if "--frames-dir" in a else None
    render(a[0], a[1], fd)
