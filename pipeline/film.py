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
try:
    import cv2
except ImportError:  # no OpenCV: the old flat camera is used
    cv2 = None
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


# segments: (start, painting id or "map", move, cut) ; move = (zoom0, zoom1, cx0, cy0, cx1, cy1) in image fractions;
# cut = True for a sub-shot of the same painting (a quick punch-in cut instead of a slow dissolve)
RAW = [(0.0, "map", None)]
for sg in FILM["segments"]:
    st = when(sg["at"])
    if st <= 0.05:
        continue
    RAW.append((max(st, RAW[-1][0] + 0.5), sg["image"], tuple(sg["move"]) if sg.get("move") else None))
SHOT = float(FILM.get("shot", 3.0))  # longest a painting stays on one camera move; longer ones are cut into several (0 = off)
# camera set-ups for the sub-shots: (zoom0, zoom1, cx0, cy0, cx1, cy1); alternately push in on a detail and drift wide
SUB = [(1.18, 1.55, .38, .52, .45, .55), (1.45, 1.12, .64, .48, .56, .50), (1.12, 1.50, .52, .62, .50, .55), (1.40, 1.15, .36, .42, .42, .48)]
SEG = []
for i, (st, n, mv) in enumerate(RAW):
    end = RAW[i + 1][0] if i + 1 < len(RAW) else None
    if n == "map" or not SHOT or end is None:
        SEG.append((st, n, mv, False))
        continue
    k = max(1, int(round((end - st) / SHOT)))
    for j in range(k):
        SEG.append((st + (end - st) * j / k, n, mv if j == 0 else SUB[(i + j) % len(SUB)], j > 0))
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


ONNX = os.environ.get("FILM_DEPTH_MODEL") or os.path.expanduser("~/film-models/depth.onnx")
DEPTH = {}
_sess = []


def depth(n):
    """Depth of painting n, 0 far .. 1 near, at the size of big(n). Depth Anything V2 small (CPU, ~2 s) when the model file is
    there; otherwise a ground-plane guess (lower in the picture = nearer), which still parallaxes sensibly."""
    if n in DEPTH:
        return DEPTH[n]
    im = big(n)
    w, h = im.size
    d = None
    cache = os.path.join(IMG, f"{n}.depth.npy")
    if os.path.exists(cache):
        d = np.load(cache)
    elif cv2 is not None and os.path.exists(ONNX):
        try:
            import onnxruntime as ort
            if not _sess:
                _sess.append(ort.InferenceSession(ONNX, providers=["CPUExecutionProvider"]))
            x = cv2.resize(np.asarray(im), (518, 518)).astype(np.float32) / 255
            x = ((x - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]).transpose(2, 0, 1)[None].astype(np.float32)
            d = _sess[0].run(None, {_sess[0].get_inputs()[0].name: x})[0][0]
            d = cv2.resize(d, (w, h))
            lo, hi = np.percentile(d, (1, 99))
            d = np.clip((d - lo) / (hi - lo + 1e-6), 0, 1).astype(np.float32)
            d = cv2.GaussianBlur(d, (0, 0), 3)
            np.save(cache, d)
        except Exception as e:
            print(f"film: depth model failed ({e}); using the ground-plane guess")
            d = None
    if d is None:
        d = np.tile(np.linspace(0.15, 0.85, h, dtype=np.float32)[:, None], (1, w))
    DEPTH[n] = d
    return d


def camera(n, mv, p, par=1.0):
    """Returns (frame, depth under the frame). With depth: near things slide further than far ones as the camera pans, so
    the painting reads as layers in a room instead of a flat card."""
    im = big(n)
    iw, ih = im.size
    z0, z1, x0, y0, x1, y1 = mv
    z = z0 * (z1 / z0) ** p
    cx = (x0 + (x1 - x0) * p) * iw
    cy = (y0 + (y1 - y0) * p) * ih
    bh = min(ih / z, iw / z * H / W)
    bw = bh * W / H
    if cv2 is None:
        push = 0.035 * (p - 0.5)
        nx, ny = 6, 10
        mesh = []

        def src(x, y):
            fy = y / H
            d = 1 - push * max(0, fy - 0.35) * 1.6
            return min(max(cx + (x / W - 0.5) * bw * d, 0), iw), min(max(cy + (fy - 0.5) * bh - push * max(0, fy - 0.35) * 40, 0), ih)

        for j in range(ny):
            for i in range(nx):
                a, b, c, d = i * W // nx, j * H // ny, (i + 1) * W // nx, (j + 1) * H // ny
                mesh.append(((a, b, c, d), (*src(a, b), *src(a, d), *src(c, d), *src(c, b))))
        return im.transform((W, H), Image.MESH, mesh, Image.BICUBIC), None
    d = depth(n)
    gx = (cx + (np.arange(W, dtype=np.float32) / W - 0.5) * bw)[None, :].repeat(H, 0)
    gy = (cy + (np.arange(H, dtype=np.float32) / H - 0.5) * bh)[:, None].repeat(W, 1)
    dd = cv2.remap(d, gx, gy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    sw = (p - 0.5) * 2 * PDIR[0]
    amp = 0.045 * bw * par  # near/far offset, as a share of the visible width
    gx2 = gx - (dd - 0.45) * amp * sw
    gy2 = gy - (dd - 0.45) * amp * 0.25 * sw
    out = cv2.remap(np.asarray(im), gx2.astype(np.float32), gy2.astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
    return Image.fromarray(out), dd


PDIR = [1]


rng = np.random.default_rng(3)


def noise(h, w):
    out = 0
    for s, a in ((24, .6), (10, .3), (5, .1)):
        n = Image.fromarray((rng.random((h // s + 2, w // s + 2)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
        out = out + np.asarray(n, np.float32) * a
    return out / 255


MIST = noise(480, 1100)
PART = rng.random((90, 4))


def weather(img, n, t, dd=None):
    cfg = PAINT.get(n, {})
    mist, fx = cfg.get("mist"), cfg.get("fx", "dust")
    if mist:  # (centre height, thickness, amount): drifting mist band
        yc, hh, amt = mist
        y = (np.arange(480) / 480 - yc) / hh
        off = int(t * 9) % 830
        a = np.clip((MIST[:, off:off + 270] - 0.35) * 2.2, 0, 1) * np.exp(-y * y)[:, None] * amt
        m = Image.fromarray((a * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR)
        img = Image.composite(Image.new("RGB", (W, H), (248, 232, 214)), img, m)
    if dd is not None and cfg.get("haze", 1) and fx != "none":  # slow haze that drifts between the layers (far = hazier)
        f = MIST[:, int(t * 22) % 830:int(t * 22) % 830 + 270]
        f = cv2.resize(f.astype(np.float32), (W, H), interpolation=cv2.INTER_LINEAR)
        a = (0.34 * np.clip((f - 0.3) * 2.0, 0, 1) * (1 - dd) ** 0.8)[..., None]
        img = Image.fromarray((np.asarray(img, np.float32) * (1 - a) + np.array([240, 228, 212], np.float32) * a).astype(np.uint8))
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
    s0, n, mv, _ = SEG[i]
    if n == "map":
        return mapbase(pr)
    s1 = SEG[i + 1][0] if i + 1 < len(SEG) else T
    p = (t - s0 + 0.2) / (s1 - s0 + 0.4)
    mv = mv or (1.1, 1.3, .5, .5, .5, .45)
    PDIR[0] = 1 if i % 2 else -1  # alternate the sideways drift shot to shot
    img, dd = camera(n, mv, sm(p) * 0.6 + max(0, min(1, p)) * 0.4)
    return weather(img, n, t, dd)


def base(pr):
    t = CUR[0]
    i = seg_at(t)
    img = bg(i, t, pr)
    if i and t - SEG[i][0] < (0.12 if SEG[i][3] else 0.3):
        img = Image.blend(bg(i - 1, t, pr), img, sm((t - SEG[i][0]) / (0.12 if SEG[i][3] else 0.3)))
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
        R.load_levels()
        _p = R.Plan(WORK)
        if any(s[1] == "map" for s in SEG):   # close-up map tiles are settled before the workers start
            R.check_detail([_p.camera(k / 4) for k in range(int(T * 4)) if SEG[seg_at(k / 4)][1] == "map"])
        with Pool(max(2, min(4, os.cpu_count() or 2))) as pool:
            pool.map(job, jobs)
        open(f"{WORK}/list.txt", "w").write("".join(f"file 'seg{i}.mp4'\n" for i in range(n)))
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{WORK}/list.txt",
                        "-c", "copy", f"{WORK}/video_noaudio.mp4"], check=True)
        for i in range(n):
            os.remove(f"{WORK}/seg{i}.mp4")
