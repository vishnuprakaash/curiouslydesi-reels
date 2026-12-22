"""Film style (Vishnu approved the Everest sample Dec 22 2026): illustrated paintings with camera moves,
mist and drawn additions, over the same satellite map, captions and voice as every reel.

  python pipeline/film.py WORK video            -> WORK/video_noaudio.mp4
  python pipeline/film.py WORK stills [t,t,..]  -> WORK/qa/sheet.jpg (contact sheet; default: middle of each segment)

Needs WORK/{spec.json,timing.json} and the paintings WORK/film_img/<id>.png (or $FILM_IMG/<id>.png).
Everything comes from spec["film"] (see spec_guide.md "Film style"); anything wrong raises, and
make_reel.py then falls back to the old studio style so a reel always ships.
"""
import sys, os, json, math, subprocess
import numpy as np
from PIL import Image, ImageFilter, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render as R

W, H, FPS = 1080, 1920, 30
WORK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else "."
IMG = os.environ.get("FILM_IMG") or os.path.join(WORK, "film_img")
SPEC = json.load(open(os.path.join(WORK, "spec.json"), encoding="utf-8"))
FILM = SPEC.get("film") or {}
TM = json.load(open(os.path.join(WORK, "timing.json")))
LN = TM["lines"]
S = [l["start"] - 0.12 for l in LN]
S[0] = 0.0
T = round(TM["duration"] + 1.0, 2)


def word(li, key):
    """Start time of the first word of line li that begins with key; the line start when it is not found."""
    for w in LN[li]["words"]:
        if R.norm(w["w"]).startswith(R.norm(str(key))):
            return w["start"]
    print(f"film: word {key!r} not found in line {li}; using the line start")
    return S[li]


def when(a):
    """int line | {"line": n, "word": w, "offset": s} | "end" -> seconds."""
    if a == "end":
        return T + 1
    if isinstance(a, (int, float)):
        return S[int(a)] if isinstance(a, int) else float(a)
    t = word(a["line"], a["word"]) if a.get("word") else S[a["line"]]
    return t + float(a.get("offset", 0))


# segments: (start, painting id or "map", move) ; move = (zoom0, zoom1, cx0, cy0, cx1, cy1) in image fractions
SEG = [(0.0, "map", None)]
for sg in FILM["segments"]:
    st = when(sg["at"])
    if st <= 0.05:
        continue
    SEG.append((max(st, SEG[-1][0] + 0.5), sg["image"], tuple(sg["move"]) if sg.get("move") else None))
PAINT = FILM.get("paintings", {})
BIG = {}


def big(n):
    if n not in BIG:
        im = Image.open(os.path.join(IMG, f"{n}.png")).convert("RGB")
        im = im.resize((1350, int(1350 * im.height / im.width)), Image.LANCZOS)
        BIG[n] = im.filter(ImageFilter.UnsharpMask(2, 60, 2))
    return BIG[n]


def sm(x):
    x = max(0, min(1, x))
    return x * x * (3 - 2 * x)


def camera(n, mv, p):
    im = big(n)
    iw, ih = im.size
    z0, z1, x0, y0, x1, y1 = mv
    z = z0 * (z1 / z0) ** p
    cx = (x0 + (x1 - x0) * p) * iw
    cy = (y0 + (y1 - y0) * p) * ih
    bh = min(ih / z, iw / z * H / W)
    bw = bh * W / H
    push = 0.035 * (p - 0.5)  # the near ground swells faster than the sky: a little depth
    nx, ny = 6, 10
    mesh = []

    def src(x, y):
        fy = y / H
        d = 1 - push * max(0, fy - 0.35) * 1.6
        px = cx + (x / W - 0.5) * bw * d
        py = cy + (fy - 0.5) * bh - push * max(0, fy - 0.35) * 40
        return min(max(px, 0), iw), min(max(py, 0), ih)

    for j in range(ny):
        for i in range(nx):
            a, b, c, d = i * W // nx, j * H // ny, (i + 1) * W // nx, (j + 1) * H // ny
            mesh.append(((a, b, c, d), (*src(a, b), *src(a, d), *src(c, d), *src(c, b))))
    return im.transform((W, H), Image.MESH, mesh, Image.BICUBIC)


rng = np.random.default_rng(3)


def noise(h, w):
    out = 0
    for s, a in ((24, .6), (10, .3), (5, .1)):
        n = Image.fromarray((rng.random((h // s + 2, w // s + 2)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
        out = out + np.asarray(n, np.float32) * a
    return out / 255


MIST = noise(480, 1100)
PART = rng.random((90, 4))


def weather(img, n, t):
    cfg = PAINT.get(n, {})
    mist, fx = cfg.get("mist"), cfg.get("fx", "dust")
    if mist:  # (centre height, thickness, amount): drifting mist band
        yc, hh, amt = mist
        y = (np.arange(480) / 480 - yc) / hh
        off = int(t * 9) % 830
        a = np.clip((MIST[:, off:off + 270] - 0.35) * 2.2, 0, 1) * np.exp(-y * y)[:, None] * amt
        m = Image.fromarray((a * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR)
        img = Image.composite(Image.new("RGB", (W, H), (248, 232, 214)), img, m)
    if fx == "flicker":  # lamp or fire light
        k = 1 + 0.045 * math.sin(t * 11) + 0.03 * math.sin(t * 23)
        img = img.point([min(255, int(v * k)) for v in range(256)] * 3)
    if fx in ("none", None):
        return img
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for i, (x, y, r, v) in enumerate(PART):
        if fx == "stars":  # twinkling stars in the upper sky
            if i < 50:
                a = int(200 * max(0, math.sin(t * (2 + 3 * v) + i)) ** 3)
                px, py = x * W, y * H * .38
                d.ellipse([px - 3, py - 3, px + 3, py + 3], fill=(255, 255, 255, a))
        elif fx == "snow":  # blown snow
            px = (x * W + t * (180 + 200 * v)) % W
            py = (H * .55 + y * H * .45 + 18 * math.sin(t * 3 + i)) % H
            d.ellipse([px - 2 - 3 * r, py - 2, px + 2 + 3 * r, py + 2], fill=(255, 255, 255, int(90 + 110 * r)))
        elif fx in ("dust", "flicker") and i < 55:  # dust in the light
            px = (x * W + 26 * math.sin(t * .7 + i)) % W
            py = (y * H - t * (14 + 30 * v)) % H
            d.ellipse([px - 2 - 2 * r, py - 2 - 2 * r, px + 2 + 2 * r, py + 2 + 2 * r], fill=(255, 224, 170, int(50 + 90 * r)))
    img = img.convert("RGBA")
    img.alpha_composite(ov)
    return img.convert("RGB")


CUR = [0.0]
mapbase = R.base_map


def seg_at(t):
    i = 0
    for k, s in enumerate(SEG):
        if t >= s[0]:
            i = k
    return i


def bg(i, t, pr):
    s0, n, mv = SEG[i]
    if n == "map":
        return mapbase(pr)
    s1 = SEG[i + 1][0] if i + 1 < len(SEG) else T
    p = (t - s0 + 0.2) / (s1 - s0 + 0.4)
    mv = mv or (1.05, 1.2, .5, .5, .5, .45)
    return weather(camera(n, mv, sm(p) * 0.6 + max(0, min(1, p)) * 0.4), n, t)


def base(pr):
    t = CUR[0]
    i = seg_at(t)
    img = bg(i, t, pr)
    if i and t - SEG[i][0] < 0.3:
        img = Image.blend(bg(i - 1, t, pr), img, sm((t - SEG[i][0]) / 0.3))
    return img


R.base_map = base
TEXTS = [(when(x["at"]), when(x.get("until", "end")), x) for x in FILM.get("texts", [])]


def extra(L, t):
    for at, end, x in TEXTS:
        a = max(0, min((t - at) / 0.3, (end - t) / 0.3, 1))
        if a > 0:
            font = R.F_BOLD if x.get("font") == "bold" else R.F_XBOLD if x.get("font") == "xbold" else R.F_BLACK
            R.text(L, (W / 2, x.get("y", 340)), x["text"], x.get("size", 90), R.col(x.get("color", "saffron")), a, font)


ov = R.overlays


def overlays(plan, t, pr):
    L = ov(plan, t, pr)
    extra(L, t)
    return L


R.overlays = overlays
R.hook_overlay = lambda *a, **k: None
_dg = R.draw_graphic


def dg(L, plan, x, g, t, a):  # the old style's headline cards would collide with the paintings: keep only the quiz card
    if g.get("type") == "quiz":
        _dg(L, plan, x, g, t, a)


R.draw_graphic = dg
_dm = R.draw_map_item


def dm(L, plan, x, it, t, pr, a):  # map labels belong to map shots only
    if SEG[seg_at(t)][1] == "map":
        _dm(L, plan, x, it, t, pr, a)


R.draw_map_item = dm


def plan():
    R.load_levels()
    p = R.Plan(WORK)
    p.T = T
    p.N = int(round(T * FPS))
    return p


def frame(p, f):
    CUR[0] = f / FPS
    return R.render_frame(p, f)


def job(args):
    i, f0, f1 = args
    p = plan()
    pr = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                           f"{WORK}/seg{i}.mp4"], stdin=subprocess.PIPE)
    for f in range(f0, f1):
        pr.stdin.write(frame(p, f).tobytes())
    pr.stdin.close()
    if pr.wait():
        raise RuntimeError("ffmpeg failed")


if __name__ == "__main__":
    for s in SEG:
        if s[1] != "map" and not os.path.exists(os.path.join(IMG, f"{s[1]}.png")):
            raise SystemExit(f"film: painting {s[1]} is missing")
    if sys.argv[2] == "stills":
        p = plan()
        os.makedirs(f"{WORK}/qa", exist_ok=True)
        if len(sys.argv) > 3:
            ts = [float(x) for x in sys.argv[3].split(",")]
        else:
            ends = [s[0] for s in SEG[1:]] + [T]
            ts = [(s[0] + e) / 2 for s, e in zip(SEG, ends)]
        ims = [frame(p, min(int(t * FPS), p.N - 1)).resize((360, 640), Image.LANCZOS) for t in ts]
        sheet = Image.new("RGB", (360 * 6, 640 * ((len(ims) + 5) // 6)))
        for k, im in enumerate(ims):
            sheet.paste(im, ((k % 6) * 360, (k // 6) * 640))
        sheet.save(f"{WORK}/qa/sheet.jpg", quality=85)
    else:
        from multiprocessing import Pool
        N = int(round(T * FPS))
        n = 8
        jobs = [(i, i * N // n, (i + 1) * N // n) for i in range(n)]
        with Pool(max(2, min(4, os.cpu_count() or 2))) as pool:
            pool.map(job, jobs)
        open(f"{WORK}/list.txt", "w").write("".join(f"file 'seg{i}.mp4'\n" for i in range(n)))
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{WORK}/list.txt",
                        "-c", "copy", f"{WORK}/video_noaudio.mp4"], check=True)
        for i in range(n):
            os.remove(f"{WORK}/seg{i}.mp4")
