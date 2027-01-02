"""Curiously Desi reel renderer: spec.json + timing.json -> silent 1080x1920 video.

Satellite-map explainer style (NASA Blue Marble + glowing overlays + motion graphics), generalised
from the hand-made UTC +5:30 reel so any topic Claude plans can be animated.

  python pipeline/render.py WORKDIR frames 0,3.5,10      -> WORKDIR/qa/*.jpg
  python pipeline/render.py WORKDIR sheet                -> WORKDIR/qa/sheet.jpg (contact sheet)
  python pipeline/render.py WORKDIR video [workers]      -> WORKDIR/video_noaudio.mp4
  python pipeline/render.py WORKDIR cues                 -> WORKDIR/cues.json (sound cues for mix.py)
"""
import json, math, os, re, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

Image.MAX_IMAGE_PIXELS = None
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
W, H, FPS = 1080, 1920, 30
K = 1.0 / math.cos(math.radians(22))  # vertical stretch so India looks right at its latitude

COLORS = {
    "saffron": (255, 153, 51), "teal": (64, 214, 200), "white": (255, 255, 255), "gold": (255, 214, 120),
    "chili": (240, 84, 70), "leaf": (130, 225, 120), "sky": (120, 190, 255),
}
SAFFRON, TEAL, WHITE, GOLD, CHILI = (COLORS[k] for k in ("saffron", "teal", "white", "gold", "chili"))


def col(name, default=SAFFRON):
    if isinstance(name, (list, tuple)):
        return tuple(name[:3])
    return COLORS.get(str(name or "").lower(), default)


F_BLACK = os.path.join(ASSETS, "fonts", "Montserrat-Black.ttf")
F_XBOLD = os.path.join(ASSETS, "fonts", "Montserrat-ExtraBold.ttf")
F_BOLD = os.path.join(ASSETS, "fonts", "Montserrat-Bold.ttf")
F_EMOJI = os.path.join(ASSETS, "fonts", "NotoColorEmoji.ttf")
_fonts = {}


def font(path, size):
    k = (path, int(size))
    if k not in _fonts:
        _fonts[k] = ImageFont.truetype(path, max(8, int(size)))
    return _fonts[k]


_meas = ImageDraw.Draw(Image.new("L", (8, 8)))


def fit(s, path, size, maxw, minsize=28):
    size = int(size)
    while size > minsize and _meas.textlength(s, font=font(path, size)) > maxw:
        size -= 4
    return size


# ---------------------------------------------------------------- easing
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def prog(t, a, b):
    return clamp((t - a) / max(1e-6, b - a))


def ease(x):
    return x * x * (3 - 2 * x)


def ease_out(x):
    return 1 - (1 - x) ** 3


def env(t, a, b, fi=0.35, fo=0.35):
    return min(prog(t, a, a + fi) if a > -0.5 else 1.0, 1 - prog(t, b - fo, b))


def pop(t, at, d=0.35):
    x = prog(t, at, at + d)
    return x, 1 + 0.12 * math.sin(math.pi * x) * (1 - x)


# ---------------------------------------------------------------- plan (timing)
def norm(w):
    return re.sub(r"[^a-z0-9]", "", str(w).lower())


class Plan:
    def __init__(self, work):
        self.spec = json.load(open(os.path.join(work, "spec.json"), encoding="utf-8"))
        tm = json.load(open(os.path.join(work, "timing.json"), encoding="utf-8"))
        self.lines = tm["lines"]
        self.T = round(tm["duration"] + 1.0, 2)  # voice + loop tail
        self.N = int(round(self.T * FPS))
        sc = sorted(self.spec["scenes"], key=lambda s: s.get("from_line", 0))
        if not sc or sc[0].get("from_line", 0) != 0:
            sc.insert(0, {"from_line": 0, "camera": (sc[0] if sc else {}).get("camera", {"lon": 80, "lat": 22, "width": 40})})
        self.hook_end = self.lines[1]["start"] - 0.05 if len(self.lines) > 1 else 3.0
        self.loop_start = self.T - 0.9
        self.scenes = []
        for i, s in enumerate(sc):
            li = min(int(s.get("from_line", 0)), len(self.lines) - 1)
            t0 = 0.0 if i == 0 else self.lines[li]["start"] - 0.12
            nxt = sc[i + 1].get("from_line", 0) if i + 1 < len(sc) else None
            t1 = (self.lines[min(int(nxt), len(self.lines) - 1)]["start"] - 0.12) if nxt is not None else self.loop_start
            last_line = (min(int(nxt), len(self.lines)) - 1) if nxt is not None else len(self.lines) - 1
            words = [w for l in self.lines[li:last_line + 1] for w in l["words"]]
            self.scenes.append({"s": s, "t0": t0, "t1": max(t1, t0 + 0.6), "words": words, "i": i})
        self.all_words = [w for l in self.lines for w in l["words"]]
        cams = [self._cam(x["s"]) for x in self.scenes]
        c0 = cams[0]
        # Frame 0 / loop end: a wide view; the camera dives into scene 0 while the hook is spoken.
        self.hook_cam = self._cam({"camera": {"lon": c0[0], "lat": c0[1], "width": min(70.0, max(50.0, c0[2] * 3))}})
        k = [(0.0, *self.hook_cam), (max(1.2, self.hook_end), *c0)]
        for x, c in zip(self.scenes[1:], cams[1:]):
            prev = k[-1][1:]
            if x["t0"] <= k[-1][0]:
                k.append((k[-1][0] + 0.01, *prev)); k.append((k[-1][0] + 1.2, *c)); continue
            t0, t1 = x["t0"], x["t1"]
            k.append((t0, prev[0], prev[1], prev[2] * (0.97 if t0 - k[-1][0] > 1.5 else 1.0)))
            k.append((t0 + min(1.8, 0.55 * (t1 - t0)), *c))
        k.append((self.loop_start, k[-1][1], k[-1][2], k[-1][3] * 0.97))
        k.append((self.T - 0.25, *self.hook_cam))
        k.append((self.T + 99, *self.hook_cam))
        self.cam_keys = sorted(k, key=lambda r: r[0])
        self.chunks = self._chunks()

    @staticmethod
    def _cam(s):
        c = s.get("camera") or {}
        lon = float(c.get("lon", 80)); lat = float(c.get("lat", 22)); w = float(c.get("width", 34))
        w = max(MIN_WIDTH, min(330.0, w))
        lat = max(-80 + w * 0.95, min(80 - w * 0.95, lat)) if w < 80 else max(-30.0, min(30.0, lat))
        return lon, lat, w

    def at(self, scene, word, default=None):
        """Time a word (display form) is spoken within the scene, else default."""
        if word is None or word == "":
            return scene["t0"] + 0.35 if default is None else default
        key = norm(str(word).split()[0]) if str(word).split() else ""
        if key:
            for pool in (scene["words"], [w for w in self.all_words if scene["t0"] - 0.5 <= w["start"] < scene["t1"]]):
                for w in pool:
                    n = norm(w["w"])
                    if n == key or (len(key) >= 3 and n.startswith(key)):
                        return max(scene["t0"] + 0.05, w["start"] - 0.03)
        return scene["t0"] + 0.35 if default is None else default

    def camera(self, t):
        for (t0, *a), (t1, *b) in zip(self.cam_keys, self.cam_keys[1:]):
            if t0 <= t <= t1:
                p = ease(prog(t, t0, t1))
                return (a[0] + (b[0] - a[0]) * p, a[1] + (b[1] - a[1]) * p,
                        math.exp(math.log(a[2]) + (math.log(b[2]) - math.log(a[2])) * p))
        return self.hook_cam

    def _chunks(self):
        chunks = []
        for line in self.lines:
            ws, cur = line["words"], []
            for j, w in enumerate(ws):
                cur.append(w)
                nxt = ws[j + 1]["w"] if j + 1 < len(ws) else ""
                if w["w"][-1:] in ".,?!:;" or (len(cur) >= 3 and not (nxt and nxt[-1:] in ".,?!" and len(cur) < 4)):
                    chunks.append(cur); cur = []
            if cur:
                chunks.append(cur)
        out = []
        for i, c in enumerate(chunks):
            nxt = chunks[i + 1][0]["start"] if i + 1 < len(chunks) else 1e9
            out.append({"words": c, "start": c[0]["start"] - 0.05, "hold": min(nxt - 0.05, c[-1]["end"] + 0.5)})
        return out

    def cues(self):
        """Sound cues: whoosh on scene changes, pops on reveals, riser+impact on the hero word."""
        cues = []
        for x in self.scenes[1:]:
            cues.append((x["t0"] + 0.05, "whoosh-soft", -9))
        for x in self.scenes:
            s = x["s"]
            for it in s.get("map", []) or []:
                cues.append((self.at(x, it.get("at")), "pop-reveal", -9))
            g = s.get("graphic")
            if g:
                kind = g.get("type")
                t = self.at(x, g.get("at") if not isinstance(g.get("at"), list) else g["at"][0])
                cues.append((t, {"stamp": "stamp-hit", "strike": "stamp-hit", "clock": "clock-tick-soft",
                                 "number": "ui-click-soft"}.get(kind, "pop-reveal"), -6 if kind == "stamp" else -8))
                if kind == "equation" and isinstance(g.get("at"), list):
                    for w in g["at"][1:]:
                        cues.append((self.at(x, w), "ui-click-soft", -6))
            if s.get("hero"):
                cues.append((self.at(x, s["hero"]), "HERO", 0))
            if (s.get("headline") or {}).get("at"):
                cues.append((self.at(x, s["headline"]["at"]), "pop-reveal", -10))
        cues.append((self.T - 0.6, "chime-magic", -10))
        cues.sort()
        out, last = [], -9.0
        for t, name, g in cues:  # no machine-gun pops
            if name == "pop-reveal" and t - last < 0.3:
                continue
            out.append({"t": round(t, 3), "clip": name, "gain": g})
            if name == "pop-reveal":
                last = t
        return out


# ---------------------------------------------------------------- base map
LEVELS = []


def load_levels():
    if LEVELS:
        return
    for name, ppd, lon0, lon1, lat0, lat1 in [("lvl15_world", 15, -180, 180, -90, 90),
                                              ("lvl30_asia", 30, 20, 140, -45, 75),
                                              ("lvl60_india", 60, 50, 115, -5, 50)]:
        im = Image.open(os.path.join(ASSETS, "map", name + ".jpg")).convert("RGB")
        im.load()
        LEVELS.append((ppd, lon0, lat1, lon1, lat0, im))


class Proj:
    def __init__(self, cam):
        self.lon, self.lat, self.w = cam
        self.ppd = W / self.w

    def __call__(self, lon, lat):
        return (W / 2 + (lon - self.lon) * self.ppd, H / 2 - (lat - self.lat) * self.ppd * K)

    def lat_at(self, y):
        return self.lat - (y - H / 2) / (self.ppd * K)


# ---------------------------------------------------------------- close-up imagery (city / district zoom)
# The built-in mosaics stop at 60 px per degree over India and 15 elsewhere, so a close view of them is a smear. For close shots (a city,
# a wetland, a river mouth: so movement is clearly visible, Vishnu Dec 18) we stream Sentinel-2 cloudless 2016 tiles by EOX (s2maps.eu,
# CC BY 4.0, 10 m) at render time, cached on disk.
# RULE (Vishnu, Jan 2 2027: the Peru map was fully blurred because one dropped connection switched the tiles off for the whole reel): a map
# is never shown sharper than its picture. A tile is retried, then taken from a coarser zoom; if the service is really down the camera stops
# zooming where the built-in picture is still sharp (sharp_cam), instead of zooming into a blur.
MIN_WIDTH = 0.1  # Sentinel-2 is ~10 m/px; tiles capped at zoom 13 and upscaled below that
MAX_UPSCALE = 4.5  # how far a built-in mosaic may be enlarged
DETAIL_URL = os.environ.get("DETAIL_TILES", "https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg")
DETAIL_CREDIT = "Sentinel-2 cloudless 2016 by EOX (CC BY 4.0)"
TILE_WAITS = (1, 3, 8)
_TILES, _DETAIL_OFF, _MISSED = {}, [False], [0]
USED_DETAIL = [False]


def _tile(z, x, y):
    k = (z, x, y)
    if k in _TILES:
        return _TILES[k]
    if _DETAIL_OFF[0]:
        return None
    import time, urllib.request
    cache = os.path.join(os.path.expanduser("~"), ".cache", "reel-tiles", str(z), str(x))
    path = os.path.join(cache, f"{y}.jpg")
    im = None
    for wait in TILE_WAITS + (None,):
        try:
            if not os.path.exists(path):
                os.makedirs(cache, exist_ok=True)
                req = urllib.request.Request(DETAIL_URL.format(z=z, x=x, y=y), headers={"User-Agent": "reel-renderer"})
                part = f"{path}.{os.getpid()}.part"
                with urllib.request.urlopen(req, timeout=20) as r, open(part, "wb") as f:
                    f.write(r.read())
                Image.open(part).convert("RGB")   # a cut-off download must not be cached
                os.replace(part, path)
            im = np.asarray(Image.open(path).convert("RGB").resize((256, 256)), dtype=np.uint8)
            _MISSED[0] = 0
            break
        except Exception as e:
            print(f"map tile {z}/{x}/{y}: {e}" + (f"; again in {wait} s" if wait is not None else "; given up"), flush=True)
            if wait is not None:
                time.sleep(wait)
    if im is None:
        _MISSED[0] += 1
        if _MISSED[0] >= 3:
            print("map tiles off: the service is not answering; maps stop zooming where the built-in picture is still sharp", flush=True)
            _DETAIL_OFF[0] = True
    _TILES[k] = im
    return im


def _tile_or_parent(z, x, y):
    """The tile, or the matching part of a coarser one (up to 2 levels) when it cannot be had."""
    for up in range(3):
        t = _tile(z - up, x >> up, y >> up)
        if t is not None:
            if not up:
                return t
            n = 256 >> up
            ox, oy = (x & ((1 << up) - 1)) * n, (y & ((1 << up) - 1)) * n
            return np.asarray(Image.fromarray(t[oy:oy + n, ox:ox + n]).resize((256, 256), Image.BICUBIC), dtype=np.uint8)
    return None


def detail_map(pr):
    """Web-mercator tiles resampled to this frame's lon/lat grid, or None."""
    if _DETAIL_OFF[0]:
        return None
    lon = pr.lon + (np.arange(W, dtype=np.float64) - W / 2) / pr.ppd
    lat = pr.lat - (np.arange(H, dtype=np.float64) - H / 2) / (pr.ppd * K)
    lr = np.radians(np.clip(lat, -85, 85))
    z = int(min(13, max(4, math.ceil(math.log2(pr.ppd * 360 / 256)))))
    while True:
        n = 2 ** z
        gx = (lon + 180) / 360 * n * 256
        gy = (1 - np.log(np.tan(lr) + 1 / np.cos(lr)) / math.pi) / 2 * n * 256
        tx0, tx1 = int(gx.min() // 256), int(gx.max() // 256)
        ty0, ty1 = int(gy.min() // 256), int(gy.max() // 256)
        if (tx1 - tx0 + 1) * (ty1 - ty0 + 1) <= 120 or z <= 4:
            break
        z -= 1
    mos = np.zeros(((ty1 - ty0 + 1) * 256, (tx1 - tx0 + 1) * 256, 3), np.uint8)
    for ty in range(ty0, ty1 + 1):
        for tx in range(tx0, tx1 + 1):
            t = _tile_or_parent(z, tx % n, ty)
            if t is None:
                return None
            mos[(ty - ty0) * 256:(ty - ty0 + 1) * 256, (tx - tx0) * 256:(tx - tx0 + 1) * 256] = t
    xi = np.clip((gx - tx0 * 256).astype(np.int32), 0, mos.shape[1] - 1)
    yi = np.clip((gy - ty0 * 256).astype(np.int32), 0, mos.shape[0] - 1)
    USED_DETAIL[0] = True
    return Image.fromarray(mos[yi[:, None], xi[None, :]], "RGB")


def _level(pr):
    """The built-in mosaic to draw this view from: the coarsest that is sharp enough, else the finest that covers it."""
    lonL, lonR = pr.lon - pr.w / 2, pr.lon + pr.w / 2
    latT, latB = pr.lat_at(0), pr.lat_at(H)
    pick = LEVELS[0]
    for lv in LEVELS:
        ppd, lon0, ltop, lon1, lbot, im = lv
        if lonL >= lon0 and lonR <= lon1 and latT <= ltop and latB >= lbot:
            pick = lv
            if ppd >= pr.ppd:
                break
    return pick


def check_detail(cams):
    """Before the first frame: load the closest views of this reel, so the camera's reach is settled once for every frame and process."""
    load_levels()
    for lon, lat, w in sorted({(round(a, 4), round(b, 4), round(c, 4)) for a, b, c in cams}, key=lambda c: c[2]):   # closest view first
        pr = Proj((lon, lat, max(MIN_WIDTH, w)))
        if pr.ppd / _level(pr)[0] > MAX_UPSCALE and detail_map(pr) is None:
            _DETAIL_OFF[0] = True
            return False
    return True


def sharp_cam(cam):
    """The camera, held back to where its picture is still sharp when the close-up tiles are not available."""
    lon, lat, w = cam
    if not _DETAIL_OFF[0]:
        return lon, lat, w
    load_levels()
    floor = W / (LEVELS[0][0] * MAX_UPSCALE)
    for lv in LEVELS:
        pr = Proj((lon, lat, W / (lv[0] * MAX_UPSCALE)))
        if _level(pr)[0] == lv[0]:
            floor = min(floor, pr.w)
    return lon, lat, max(w, floor)


def base_map(pr):
    ppd, lon0, ltop, lon1, lbot, im = _level(pr)
    lonL, lonR = pr.lon - pr.w / 2, pr.lon + pr.w / 2
    latT, latB = pr.lat_at(0), pr.lat_at(H)
    a = clamp(pr.ppd / ppd - (MAX_UPSCALE - 1))   # the close-up picture fades in before the built-in one goes soft
    d = detail_map(pr) if a > 0 else None
    if d is not None and a >= 1:
        return d
    box = ((lonL - lon0) * ppd, (ltop - latT) * ppd, (lonR - lon0) * ppd, (ltop - latB) * ppd)
    base = im.transform((W, H), Image.EXTENT, box, resample=Image.BILINEAR)
    return Image.blend(base, d, a) if d is not None else base


_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
TOPSHADE = (1 - 0.5 * np.clip(1 - (_yy - 180) / 560, 0, 1) * np.clip(_yy / 180, 0, 1) ** 0.5)[..., None]
VIGNETTE = TOPSHADE * (1 - 0.42 * (((_xx - W / 2) / (W * 0.75)) ** 2 + ((_yy - H / 2) / (H * 0.62)) ** 2)).clip(0.45, 1)[..., None]
# Jan 2 2027: the satellite basemap is full-frame and bright terrain in the gutter above the captions (y 1190-1230) failed the video QA
# (qa overlap) and made the captions harder to read. Map scenes get a dark band behind the caption zone: fade in 1090-1180, hold to 1440.
_g = np.arange(H, dtype=np.float32)
CAPSHADE = (1 - 0.72 * np.clip((_g - 1090) / 90, 0, 1) * np.clip((1560 - _g) / 120, 0, 1))[:, None, None]
CAPFADE = (1 - 0.97 * np.clip((_g - 1150) / 40, 0, 1) * np.clip((1560 - _g) / 120, 0, 1))[:, None]   # region fills/outlines must not run into the captions either
del _g
XCOL = np.arange(W, dtype=np.float32)[None, :, None]
del _yy, _xx

# ---------------------------------------------------------------- geo shapes
GEO = None
_alias = {"orissa": "odisha", "pondicherry": "puducherry", "andaman": "andaman and nicobar", "j&k": "jammu and kashmir",
          "jammu & kashmir": "jammu and kashmir", "nct of delhi": "delhi", "usa": "united states of america",
          "united states": "united states of america", "uk": "united kingdom", "burma": "myanmar",
          "andaman and nicobar islands": "andaman and nicobar", "uttaranchal": "uttarakhand"}


def region_polys(name):
    global GEO
    if GEO is None:
        g = json.load(open(os.path.join(ASSETS, "geo", "geo.json"), encoding="utf-8"))
        GEO = {}
        for d in (g["countries"], g["india_states"]):  # states win on clashes (e.g. Punjab)
            for k, v in d.items():
                GEO[k.lower()] = v
    n = _alias.get(str(name).lower().strip(), str(name).lower().strip())
    if n in GEO:
        return GEO[n]
    for k in GEO:
        if k.startswith(n) or n.startswith(k):
            return GEO[k]
    return None


# ---------------------------------------------------------------- overlay layers
class Layers:
    def __init__(self):
        self.glow = Image.new("RGBA", (W // 2, H // 2), (0, 0, 0, 0))
        self.sharp = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.shadow = Image.new("L", (W // 2, H // 2), 0)
        self.g = ImageDraw.Draw(self.glow)
        self.s = ImageDraw.Draw(self.sharp)
        self.sh = ImageDraw.Draw(self.shadow)
        self.dim = 0.0
        self.terminator = None
        self.boxes = []  # occupied text boxes this frame (Dec 12: stop labels overlapping)

    def free(self, box, pad=10):
        x0, y0, x1, y1 = box
        if x0 < 30 or x1 > W - 30 or y0 < 200 or y1 > H - 60:
            return False
        return all(x1 + pad <= b[0] or x0 - pad >= b[2] or y1 + pad <= b[1] or y0 - pad >= b[3] for b in self.boxes)

    def place(self, cands):
        """cands: list of (box, payload). Take the first free one (else the first), reserve it."""
        for box, pl in cands:
            if self.free(box):
                self.boxes.append(box)
                return pl
        self.boxes.append(cands[0][0])
        return cands[0][1]


def rgba(c, a):
    return (int(c[0]), int(c[1]), int(c[2]), int(255 * clamp(a)))


def glow_line(L, pts, color, a, width=5, glow_w=26):
    if a <= 0.01 or len(pts) < 2:
        return
    L.g.line([(x / 2, y / 2) for x, y in pts], fill=rgba(color, a * 0.9), width=max(1, glow_w // 2), joint="curve")
    L.s.line(pts, fill=rgba(color, a), width=width, joint="curve")
    L.s.line(pts, fill=rgba(WHITE, a * 0.7), width=max(1, width // 3), joint="curve")


def glow_dot(L, p, color, a, r=12, halo=70):
    if a <= 0.01:
        return
    x, y = p
    L.g.ellipse([(x - halo) / 2, (y - halo) / 2, (x + halo) / 2, (y + halo) / 2], fill=rgba(color, a * 0.85))
    L.s.ellipse([x - r, y - r, x + r, y + r], fill=rgba(WHITE, a), outline=rgba(color, a), width=4)


def glow_blob(L, p, rx, ry, color, a):
    if a <= 0.01:
        return
    x, y = p
    L.g.ellipse([(x - rx) / 2, (y - ry) / 2, (x + rx) / 2, (y + ry) / 2], fill=rgba(color, a * 0.75))


def text(L, xy, s, size, color=WHITE, a=1.0, path=F_BLACK, anchor="mm", shadow=True):
    if a <= 0.01 or not s:
        return
    f = font(path, size)
    if shadow:
        L.sh.text((xy[0] / 2, xy[1] / 2 + size * 0.02), s, font=font(path, max(8, size // 2)), fill=int(230 * a), anchor=anchor)
    L.s.text(xy, s, font=f, fill=rgba(color, a), anchor=anchor)


def text_fit(L, xy, s, size, maxw, color=WHITE, a=1.0, path=F_BLACK, anchor="mm", scale=1.0):
    sz = fit(s, path, size, maxw)
    text(L, xy, s, int(sz * scale), color, a, path, anchor)
    return sz


def wrap(s, path, size, maxw):
    words, lines, cur = str(s).split(), [], ""
    for wd in words:
        trial = (cur + " " + wd).strip()
        if cur and _meas.textlength(trial, font=font(path, size)) > maxw:
            lines.append(cur); cur = wd
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines


def _box(x, y, tw, th, anchor):
    ax = {"l": 0, "m": 0.5, "r": 1}[anchor[0]]
    ay = {"t": 0, "m": 0.5, "b": 1, "s": 0.8}[anchor[1]]
    return (x - ax * tw, y - ay * th, x - ax * tw + tw, y - ay * th + th)


def _shifts(x, y, step):
    yield x, y
    for k in (1, -1, 2, -2, 3, -3):
        yield x, y + k * step


def place_text(L, xy, s, size, maxw, color=WHITE, a=1.0, path=F_BLACK, anchor="mm", scale=1.0):
    """text_fit that moves up or down to avoid other labels, the headline and the captions."""
    sz = fit(s, path, size, maxw)
    tw, th = _meas.textlength(s, font=font(path, sz)), sz * 1.05
    cands = [(_box(x, y, tw, th, anchor), (x, y)) for x, y in _shifts(xy[0], xy[1], th * 0.9)]
    x, y = L.place(cands) if a > 0.01 else xy
    text(L, (x, y), s, int(sz * scale), color, a, path, anchor)
    return sz


def label(L, p, s, a, side="r", color=WHITE, size=42):
    off = 26
    anchor = {"r": "lm", "l": "rm", "t": "mb", "b": "mt"}.get(side, "lm")
    dx, dy = {"r": (off, 0), "l": (-off, 0), "t": (0, -off), "b": (0, off)}.get(side, (off, 0))
    x, y = p[0] + dx, p[1] + dy
    f = font(F_XBOLD, size)
    tw = _meas.textlength(s, font=f)
    if anchor == "lm" and x + tw > W - 40:  # keep labels on screen
        anchor, x = "rm", p[0] - off
    elif anchor == "rm" and x - tw < 40:
        anchor, x = "lm", p[0] + off
    elif anchor in ("mb", "mt"):
        x = min(max(x, 40 + tw / 2), W - 40 - tw / 2)
    if a > 0.01:  # avoid other labels: try the other side, then nudge up/down
        th = size * 1.1
        flip = {"lm": ("rm", p[0] - off), "rm": ("lm", p[0] + off)}.get(anchor)
        opts = [(anchor, x)] + ([flip] if flip and (flip[0] == "lm" and flip[1] + tw < W - 40 or flip[0] == "rm" and flip[1] - tw > 40) else [])
        cands = [(_box(xx, yy, tw, th, an), (an, xx, yy)) for an, x0 in opts for xx, yy in _shifts(x0, y, th * 0.9)]
        cands.sort(key=lambda c: abs(c[1][2] - y))  # prefer staying level, any side
        anchor, x, y = L.place(cands)
    text(L, (x, y), s, size, color, a, path=F_XBOLD, anchor=anchor)
    return x, y, anchor


_emoji = {}


def emoji(ch, size):
    ch = str(ch).strip()
    k = (ch, int(size))
    if k not in _emoji:
        f = ImageFont.truetype(F_EMOJI, 109)
        im = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
        try:
            ImageDraw.Draw(im).text((80, 80), ch, font=f, embedded_color=True, anchor="mm")
        except Exception:
            ImageDraw.Draw(im).text((80, 80), ch.replace("️", ""), font=f, embedded_color=True, anchor="mm")
        bb = im.getbbox()
        if bb:
            im = im.crop(bb)
        s = size / max(im.size)
        _emoji[k] = im.resize((max(1, int(im.size[0] * s)), max(1, int(im.size[1] * s))), Image.LANCZOS)
    return _emoji[k]


def paste_emoji(L, ch, c, size, a):
    if a <= 0.01 or not ch:
        return
    im = emoji(ch, size)
    if a < 0.99:
        im = im.copy()
        im.putalpha(im.getchannel("A").point(lambda v: int(v * a)))
    x, y = int(c[0] - im.size[0] / 2), int(c[1] - im.size[1] / 2)
    L.sh.ellipse([(c[0] - size * 0.55) / 2, (c[1] - size * 0.5) / 2, (c[0] + size * 0.55) / 2, (c[1] + size * 0.6) / 2], fill=int(120 * a))
    L.sharp.alpha_composite(im, (max(0, x), max(0, y)))


def card(L, box, color, a, r=28):
    if a <= 0.01:
        return
    L.sh.rounded_rectangle([v / 2 for v in box], radius=r // 2, fill=int(150 * a))
    L.s.rounded_rectangle(box, radius=r, fill=rgba((14, 22, 32), a * 0.72), outline=rgba(color, a), width=4)


def clock_icon(L, c, r, hh, mm, a, color=WHITE):
    if a <= 0.01:
        return
    x, y = c
    L.sh.ellipse([(x - r) / 2, (y - r) / 2, (x + r) / 2, (y + r) / 2], fill=int(160 * a))
    L.s.ellipse([x - r, y - r, x + r, y + r], fill=rgba((20, 30, 40), a * 0.55), outline=rgba(color, a), width=6)
    for i in range(12):
        ang = math.radians(i * 30)
        r0 = r * (0.78 if i % 3 == 0 else 0.86)
        L.s.line([(x + r0 * math.sin(ang), y - r0 * math.cos(ang)), (x + r * 0.93 * math.sin(ang), y - r * 0.93 * math.cos(ang))],
                 fill=rgba(color, a), width=4)
    ma = math.radians(mm / 60 * 360)
    ha = math.radians(((hh % 12) + mm / 60) / 12 * 360)
    L.s.line([(x, y), (x + r * 0.5 * math.sin(ha), y - r * 0.5 * math.cos(ha))], fill=rgba(color, a), width=9)
    L.s.line([(x, y), (x + r * 0.76 * math.sin(ma), y - r * 0.76 * math.cos(ma))], fill=rgba(SAFFRON, a), width=6)
    L.s.ellipse([x - 8, y - 8, x + 8, y + 8], fill=rgba(color, a))


def partial(pts, p):
    """Polyline cut at fraction p of its length; returns (pts, head)."""
    if p >= 1:
        return pts, pts[-1]
    seg = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
    tot, goal, acc = sum(seg) or 1, sum(seg) * p, 0.0
    out = [pts[0]]
    for (a, b), d in zip(zip(pts, pts[1:]), seg):
        if acc + d >= goal:
            f = (goal - acc) / d if d else 0
            head = (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
            return out + [head], head
        out.append(b); acc += d
    return out, out[-1]


def curve(p0, p1, n=48, bend=0.22):
    mx, my = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    cx, cy = mx - dy * bend, my + dx * bend
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * cx + t * t * p1[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * cy + t * t * p1[1]) for t in (i / n for i in range(n + 1))]


# ---------------------------------------------------------------- hook (frame 0 and loop end)
def hook_overlay(L, plan, pr, a):
    if a <= 0.01:
        return
    h = plan.spec.get("hook", {})
    L.dim = max(L.dim, 0.25 * a)
    glow_blob(L, (W / 2, 560), 700, 420, (0, 0, 0), 0)
    if h.get("kicker"):
        text_fit(L, (W / 2, 330), h["kicker"].upper(), 50, 900, WHITE, a * 0.92, F_XBOLD)
    big = str(h.get("big", "")).upper()
    sz = fit(big, F_BLACK, 250, 960)
    glow_blob(L, (W / 2, 480), min(980, _meas.textlength(big, font=font(F_BLACK, sz)) + 120), sz * 1.1, SAFFRON, a * 0.25)
    text(L, (W / 2, 480), big, sz, SAFFRON, a)
    text_fit(L, (W / 2, 660), str(h.get("small", "")).upper(), 92, 960, WHITE, a)


# ---------------------------------------------------------------- map items
def draw_map_item(L, plan, x, it, t, pr, a):
    kind = it.get("type")
    t_on = plan.at(x, it.get("at"))
    p, s = pop(t, t_on)
    c = col(it.get("color"), TEAL if kind == "place" else SAFFRON)
    A = a * p
    if A <= 0.01 and kind not in ("sweep",):
        return
    lbl = str(it.get("label") or "").upper()
    if kind == "place":
        q = pr(float(it["lon"]), float(it["lat"]))
        if it.get("pulse"):
            ph = ((t - t_on) % 1.4) / 1.4
            rr = 20 + 90 * ph
            L.s.ellipse([q[0] - rr, q[1] - rr, q[0] + rr, q[1] + rr], outline=rgba(c, A * (1 - ph)), width=4)
        glow_dot(L, q, c, A)
        name = str(it.get("name") or lbl).upper()
        lx, ly, anc = label(L, q, name, A, it.get("side", "r"), size=int(it.get("size", 44)))
        if it.get("sub"):
            p2, s2 = pop(t, plan.at(x, it.get("sub_at"), t_on + 0.6))
            text_fit(L, (lx, ly + 56), str(it["sub"]).upper(), 50 * s2, 520, c, a * p2, F_BLACK, anchor=anc.replace("m", "m") if anc != "mt" else "mt")
    elif kind == "region":
        polys = region_polys(it.get("name", ""))
        if not polys:
            return
        best, ba = None, -1
        for poly in polys:
            pts = [pr(lo, la) for lo, la in poly]
            xs, ys = [q[0] for q in pts], [q[1] for q in pts]
            if max(xs) < -50 or min(xs) > W + 50 or max(ys) < -50 or min(ys) > H + 50:
                continue
            L.g.polygon([(q[0] / 2, q[1] / 2) for q in pts], fill=rgba(c, A * 0.55))
            L.s.polygon(pts, fill=rgba(c, A * 0.16))
            L.s.line(pts + [pts[0]], fill=rgba(c, A), width=4, joint="curve")
            L.s.line(pts + [pts[0]], fill=rgba(WHITE, A * 0.55), width=1)
            area = (max(xs) - min(xs)) * (max(ys) - min(ys))
            if area > ba:
                ba, best = area, (sum(xs) / len(xs), sum(ys) / len(ys))
        if lbl and best:
            place_text(L, (min(max(best[0], 200), W - 200), best[1]), lbl, int(46 * s), 600, WHITE, A, F_XBOLD)
    elif kind == "route":
        pts = [pr(float(lo), float(la)) for lo, la in it.get("points", [])]
        if len(pts) < 2:
            return
        if it.get("curved") and len(pts) == 2:
            pts = curve(pts[0], pts[1])
        dp = ease_out(prog(t, t_on, t_on + float(it.get("draw_s", 1.3))))
        seg, head = partial(pts, dp)
        glow_line(L, seg, c, a * (1 if dp > 0 else 0), 6, 22)
        if 0 < dp:
            glow_dot(L, head, c, a, r=9, halo=50)
            glow_dot(L, pts[0], c, a * 0.9, r=8, halo=40)
        if lbl and dp >= 1:
            mid = pts[len(pts) // 2]
            pl, sl = pop(t, t_on + float(it.get("draw_s", 1.3)))
            place_text(L, (min(max(mid[0], 220), W - 220), mid[1] - 60), lbl, int(56 * sl), 600, WHITE, a * pl)
    elif kind == "meridian":
        xq, _ = pr(float(it["lon"]), 0)
        dp = ease_out(prog(t, t_on, t_on + 0.9))
        glow_line(L, [(xq, 0), (xq, H * dp)], c, a * (1 if dp > 0 else 0))
        if lbl:
            text(L, (xq - 24, 560), lbl, int(70 * s), c, A, anchor="rm" if xq > W / 2 else "lm") if xq > W / 2 else \
                text(L, (xq + 24, 560), lbl, int(70 * s), c, A, anchor="lm")
    elif kind == "parallel":
        _, yq = pr(0, float(it["lat"]))
        dp = ease_out(prog(t, t_on, t_on + 0.9))
        glow_line(L, [(0, yq), (W * dp, yq)], c, a * (1 if dp > 0 else 0))
        if lbl:
            place_text(L, (W / 2, yq - 46), lbl, int(52 * s), 900, c, A)
    elif kind == "span":
        p0, p1 = pr(*it["from"]), pr(*it["to"])
        dp = ease_out(prog(t, t_on, t_on + 0.8))
        pm = (p0[0] + (p1[0] - p0[0]) * dp, p0[1] + (p1[1] - p0[1]) * dp)
        glow_line(L, [p0, pm], WHITE, A, 5, 14)
        ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0]) + math.pi / 2
        for q in ([p0, p1] if dp >= 1 else [p0]):
            L.s.line([(q[0] - 22 * math.cos(ang), q[1] - 22 * math.sin(ang)), (q[0] + 22 * math.cos(ang), q[1] + 22 * math.sin(ang))],
                     fill=rgba(WHITE, A), width=5)
        if lbl:
            pc, sc = pop(t, t_on + 0.8)
            mx, my = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
            place_text(L, (min(max(mx, 200), W - 200), my - 70), lbl, int(90 * sc), 800, c if it.get("color") else WHITE, a * pc)
    elif kind == "sweep":
        if t < t_on:
            return
        f0, f1 = float(it.get("from_lon", 99)), float(it.get("to_lon", 66))
        lon_t = f0 + (f1 - f0) * ease(prog(t, t_on, max(t_on + 1.5, x["t1"] - 0.6)))
        L.terminator = (lon_t, a, f1 < f0)
        xt, _ = pr(lon_t, 0)
        cc = col(it.get("color"), GOLD)
        glow_line(L, [(xt, 0), (xt, H)], cc, a * 0.9, 4, 40)
        if lbl:
            text(L, (xt + (24 if xt < W - 300 else -24), 560), lbl, 54, cc, a, anchor="lm" if xt < W - 300 else "rm")
    elif kind == "zone":
        q = pr(float(it["lon"]), float(it["lat"]))
        r = float(it.get("radius_km", 50)) / 111.0 * pr.ppd
        r = max(18, r) * (0.6 + 0.4 * ease_out(p))
        L.g.ellipse([(q[0] - r) / 2, (q[1] - r * K) / 2, (q[0] + r) / 2, (q[1] + r * K) / 2], fill=rgba(c, A * 0.7))
        L.s.ellipse([q[0] - r, q[1] - r * K, q[0] + r, q[1] + r * K], outline=rgba(c, A), width=4)
        if lbl:
            label(L, (q[0] + r * 0.7, q[1]), lbl, A, it.get("side", "r"))


# ---------------------------------------------------------------- graphics
GY = 800  # centre of the graphic zone (headline above, captions below)


def draw_graphic(L, plan, x, g, t, a):
    kind = g.get("type")
    ats = g.get("at")
    t_on = plan.at(x, ats[0] if isinstance(ats, list) and ats else ats)
    p, s = pop(t, t_on)
    A = a * p
    c = col(g.get("color"), SAFFRON)
    span = max(0.8, x["t1"] - t_on - 0.4)
    if kind == "number":
        v = float(g.get("value", 0))
        d = int(g.get("decimals", 0) or 0)
        cur = v * ease_out(prog(t, t_on, t_on + 1.1)) if g.get("count", True) else v
        num = f"{cur:,.{d}f}" if g.get("commas", abs(v) >= 10000) else f"{cur:.{d}f}"
        sfull = f"{g.get('prefix', '')}{v:,.{d}f}{g.get('suffix', '')}"
        sz = fit(sfull, F_BLACK, 240, 960)
        glow_blob(L, (W / 2, GY - 40), 700, 300, c, A * 0.3)
        text(L, (W / 2, GY - 40), f"{g.get('prefix', '')}{num}{g.get('suffix', '')}", int(sz * s), c, A)
        if g.get("label"):
            for i, ln in enumerate(wrap(str(g["label"]).upper(), F_XBOLD, 50, 920)[:2]):
                text(L, (W / 2, GY + 110 + i * 62), ln, 50, WHITE, A, F_XBOLD)
    elif kind == "compare":
        tr = plan.at(x, g.get("at_right"), t_on + 0.7) if g.get("at_right") else t_on + 0.6
        for side, cx, tt in (("left", 278, t_on), ("right", 802, tr)):
            d = g.get(side) or {}
            pp, ss = pop(t, tt)
            aa = a * pp
            cc = col(d.get("color"), TEAL if side == "left" else SAFFRON)
            w2, h2 = 236 * ss, 250 * ss
            card(L, [cx - w2, GY - h2, cx + w2, GY + h2], cc, aa)
            paste_emoji(L, d.get("icon"), (cx, GY - 110), 150, aa)
            text_fit(L, (cx, GY + 30), str(d.get("title", "")).upper(), 46, 420, WHITE, aa, F_XBOLD)
            text_fit(L, (cx, GY + 130), str(d.get("value", "")).upper(), 96, 420, cc, aa)
        if g.get("vs", "VS"):
            text(L, (W / 2, GY), str(g.get("vs", "VS")), 44, WHITE, a * pop(t, tr)[0], F_XBOLD)
    elif kind == "bars":
        data = (g.get("data") or [])[:5]
        if not data:
            return
        mx = max(float(d.get("value", 0)) for d in data) or 1
        if g.get("title"):
            text_fit(L, (W / 2, 520), str(g["title"]).upper(), 54, 940, WHITE, A, F_XBOLD)
        n = len(data)
        rowh = min(150, 560 / n)
        y0 = GY - rowh * (n - 1) / 2 + 30
        unit = g.get("unit", "")
        step = min(0.55, span / (n + 1))
        for i, d in enumerate(data):
            ti = plan.at(x, d.get("at"), t_on + i * step) if d.get("at") else t_on + i * step
            pi = ease_out(prog(t, ti, ti + 0.7))
            ai = a * prog(t, ti, ti + 0.2)
            y = y0 + i * rowh
            cc = col(d.get("color"), SAFFRON if i == int(np.argmax([float(e.get("value", 0)) for e in data])) else TEAL)
            xl = 90
            if d.get("icon"):
                paste_emoji(L, d["icon"], (xl + 30, y - 6), 62, ai)
                xl += 80
            text(L, (xl, y - 34), str(d.get("label", "")).upper(), 36, WHITE, ai, F_XBOLD, anchor="lm")
            bw = (W - 90 - xl - 190) * float(d.get("value", 0)) / mx * pi
            if bw > 2:
                L.g.rounded_rectangle([xl / 2, (y - 2) / 2, (xl + bw) / 2, (y + 34) / 2], radius=8, fill=rgba(cc, ai * 0.6))
                L.s.rounded_rectangle([xl, y, xl + bw, y + 32], radius=16, fill=rgba(cc, ai))
            vd = int(g.get("decimals", 0) or 0)
            text(L, (xl + bw + 20, y + 16), f"{float(d.get('value', 0)) * pi:,.{vd}f}{unit}", 44, cc, ai, F_BLACK, anchor="lm")
    elif kind == "timeline":
        ev = (g.get("events") or [])[:4]
        n = len(ev)
        if not n:
            return
        top, bot = 540, 1120
        ys = [top + (bot - top) * (i + 0.5) / n for i in range(n)]
        step = min(1.0, span / (n + 0.3))
        times = [plan.at(x, e.get("at"), t_on + i * step) if e.get("at") else t_on + i * step for i, e in enumerate(ev)]
        lx = 190
        prog_y = top
        for i, y in enumerate(ys):
            if t >= times[i]:
                prog_y = top + (y - top) + (ys[i + 1] - y) * ease_out(prog(t, times[i] + 0.3, times[i + 1])) if i + 1 < n else bot
        glow_line(L, [(lx, top), (lx, max(top + 1, prog_y))], SAFFRON, A, 6, 20)
        for i, (e, y) in enumerate(zip(ev, ys)):
            pi, si = pop(t, times[i])
            ai = a * pi
            glow_dot(L, (lx, y), GOLD if i == n - 1 else SAFFRON, ai, r=14, halo=60)
            text(L, (lx + 50, y - 34), str(e.get("year", "")), int(76 * si), GOLD if i == n - 1 else SAFFRON, ai, F_BLACK, anchor="lm")
            for j, ln in enumerate(wrap(str(e.get("text", "")).upper(), F_XBOLD, 38, 760)[:2]):
                text(L, (lx + 52, y + 30 + j * 46), ln, 38, WHITE, ai, F_XBOLD, anchor="lm")
    elif kind == "equation":
        rows = (g.get("rows") or [])[:4]
        n = len(rows)
        ats_l = ats if isinstance(ats, list) else []
        step = min(1.0, span / (n + 0.5))
        y0 = GY - 190 * (n - 1) / 2
        for i, r in enumerate(rows):
            ti = plan.at(x, ats_l[i]) if i < len(ats_l) else t_on + i * step
            pi, si = pop(t, ti, 0.45 if i == n - 1 else 0.35)
            last = i == n - 1
            sz = fit(r, F_BLACK, 210 if last else 170, 980)
            if last:
                glow_blob(L, (W / 2, y0 + i * 190), 640, 200, SAFFRON, a * pi * 0.35)
            text(L, (W / 2, y0 + i * 190), r, int(sz * si), SAFFRON if last else WHITE, a * pi)
    elif kind == "icons":
        items = (g.get("items") or [])[:4]
        n = len(items)
        if not n:
            return
        xs = [W * (i + 0.5) / n for i in range(n)]
        size = {1: 260, 2: 220, 3: 180, 4: 150}[n]
        step = min(0.8, span / (n + 0.5))
        times = [plan.at(x, it.get("at"), t_on + i * step) if it.get("at") else t_on + i * step for i, it in enumerate(items)]
        for i, (it, cx) in enumerate(zip(items, xs)):
            pi, si = pop(t, times[i], 0.4)
            ai = a * pi
            glow_blob(L, (cx, GY - 20), size * 1.3, size * 1.3, col(it.get("color"), TEAL), ai * 0.35)
            paste_emoji(L, it.get("icon"), (cx, GY - 30 - (1 - pi) * 30), size * si, ai)
            for j, ln in enumerate(wrap(str(it.get("label", "")).upper(), F_XBOLD, 40 if n > 2 else 48, W / n - 30)[:2]):
                text(L, (cx, GY + size * 0.55 + 20 + j * 50), ln, 40 if n > 2 else 48, WHITE, ai, F_XBOLD)
            if g.get("flow") and i + 1 < n:
                fa = prog(t, times[i + 1] - 0.3, times[i + 1])
                if fa > 0:
                    xa, xb = cx + size * 0.5 + 8, xs[i + 1] - size * 0.5 - 8
                    xm = xa + (xb - xa) * ease_out(fa)
                    glow_line(L, [(xa, GY - 30), (xm, GY - 30)], SAFFRON, a, 6, 16)
                    if fa >= 1:
                        L.s.polygon([(xb + 6, GY - 30), (xb - 18, GY - 46), (xb - 18, GY - 14)], fill=rgba(SAFFRON, a))
                        ph = ((t - times[i + 1]) % 1.0)
                        glow_dot(L, (xa + (xb - xa) * ph, GY - 30), GOLD, a * 0.9, r=6, halo=30)
    elif kind == "clock":
        cl = (g.get("clocks") or [])[:2]
        n = len(cl)
        xs = [W / 2] if n == 1 else [300, 780]
        for i, (cd, cx) in enumerate(zip(cl, xs)):
            ti = plan.at(x, cd.get("at"), t_on + i * 0.5) if cd.get("at") else t_on + i * 0.5
            pi, si = pop(t, ti)
            cc = col(cd.get("color"), WHITE)
            mm = float(cd.get("mm", 0)) + (60 * (1 - ease_out(prog(t, ti, ti + 0.8))) if cd.get("spin", True) else 0)
            clock_icon(L, (cx, GY - 40), int((170 if n == 1 else 135) * si), int(cd.get("hh", 12)), mm, a * pi, cc)
            text_fit(L, (cx, GY + (190 if n == 1 else 155)), str(cd.get("label", "")).upper(), 50, 460, cc, a * pi, F_XBOLD)
    elif kind == "gauge":
        v, m = float(g.get("value", 0)), float(g.get("max", 100) or 100)
        f = clamp(v / m) * ease_out(prog(t, t_on, t_on + 1.2))
        r = 210
        bb = [W / 2 - r, GY - 60 - r, W / 2 + r, GY - 60 + r]
        L.s.arc(bb, 0, 360, fill=rgba((255, 255, 255), A * 0.18), width=46)
        if f > 0:
            L.g.arc([v2 / 2 for v2 in bb], -90, -90 + 360 * f, fill=rgba(c, A * 0.8), width=26)
            L.s.arc(bb, -90, -90 + 360 * f, fill=rgba(c, A), width=46)
        d = int(g.get("decimals", 0) or 0)
        text(L, (W / 2, GY - 60), f"{g.get('prefix', '')}{v * f / max(1e-6, clamp(v / m)):.{d}f}{g.get('suffix', '')}" if v else "0",
             fit(f"{v:.{d}f}{g.get('suffix', '')}", F_BLACK, 130, 330), c, A)
        if g.get("label"):
            for i, ln in enumerate(wrap(str(g["label"]).upper(), F_XBOLD, 48, 920)[:2]):
                text(L, (W / 2, GY + 220 + i * 60), ln, 48, WHITE, A, F_XBOLD)
    elif kind == "stamp":
        s_txt = str(g.get("text", "")).upper()
        cc = col(g.get("color"), CHILI)
        sz = fit(s_txt, F_BLACK, 150, 760)
        f = font(F_BLACK, sz)
        tw = int(_meas.textlength(s_txt, font=f)) + 90
        th = int(sz * 1.35)
        im = Image.new("RGBA", (tw + 20, th + 20), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([10, 10, tw + 10, th + 10], radius=22, outline=rgba(cc, 1), width=12)
        d.text(((tw + 20) / 2, (th + 20) / 2), s_txt, font=f, fill=rgba(cc, 1), anchor="mm")
        x2 = prog(t, t_on, t_on + 0.22)
        sc = 1.7 - 0.7 * ease_out(x2)
        im = im.rotate(8, expand=True, resample=Image.BICUBIC)
        im = im.resize((max(1, int(im.size[0] * sc)), max(1, int(im.size[1] * sc))), Image.BILINEAR)
        im.putalpha(im.getchannel("A").point(lambda v: int(v * clamp(a * x2))))
        L.sharp.alpha_composite(im, (int(W / 2 - im.size[0] / 2), int(GY - im.size[1] / 2)))
    elif kind == "quiz":
        q = plan.spec.get("quiz") or {}
        opts = (g.get("options") or q.get("options") or [])[:3]
        qtext = str(g.get("question") or q.get("question") or "").upper()
        text(L, (W / 2, 330), "QUICK QUIZ", int(92 * s), SAFFRON, A)
        rows = wrap(qtext, F_XBOLD, 52, 940)[:3]
        for j, ln in enumerate(rows):
            text(L, (W / 2, 470 + j * 64), ln, 52, WHITE, A, F_XBOLD)
        y0 = 470 + len(rows) * 64 + 90
        step = min(0.45, span / 4)
        for i, o in enumerate(opts):
            pi, si = pop(t, t_on + 0.4 + i * step)
            ai = a * pi
            y = y0 + i * 140
            cc = [TEAL, SAFFRON, GOLD][i % 3]
            card(L, [140, y - 52, W - 140, y + 52], cc, ai, r=52)
            L.s.ellipse([170, y - 36, 242, y + 36], fill=rgba(cc, ai))
            text(L, (206, y), "ABC"[i], 46, (14, 22, 32), ai, F_BLACK, shadow=False)
            text_fit(L, (280, y), str(o).upper(), 52, W - 460, WHITE, ai, F_XBOLD, anchor="lm")
        if opts:
            pc = prog(t, t_on + 0.6 + len(opts) * step, t_on + 0.9 + len(opts) * step)
            text(L, (W / 2, y0 + len(opts) * 140 + 10), "COMMENT YOUR ANSWER 👇".replace(" 👇", ""), 40, WHITE, a * pc, F_XBOLD)
    elif kind == "strike":
        s_txt = str(g.get("text", "")).upper()
        lines = wrap(s_txt, F_XBOLD, 66, 900)[:2]
        for j, ln in enumerate(lines):
            y = GY - 40 * (len(lines) - 1) + j * 84
            text(L, (W / 2, y), ln, 66, WHITE, A, F_XBOLD)
            st = ease_out(prog(t, t_on + 0.6 + j * 0.15, t_on + 1.0 + j * 0.15))
            if st > 0:
                wl = _meas.textlength(ln, font=font(F_XBOLD, 66)) + 30
                L.s.line([(W / 2 - wl / 2, y + 4), (W / 2 - wl / 2 + wl * st, y + 4)], fill=rgba(CHILI, a), width=12)


# ---------------------------------------------------------------- one frame
def overlays(plan, t, pr):
    L = Layers()
    hook_overlay(L, plan, pr, env(t, -1, plan.hook_end, fo=0.4))
    hook_overlay(L, plan, pr, prog(t, plan.T - 0.75, plan.T - 0.3))
    ch = next((c for c in plan.chunks if c["start"] <= t < c["hold"]), None)
    if ch and t < plan.T - 0.8:
        L.boxes.append((60, 1180, W - 60, 1420))  # caption zone
    for x in plan.scenes[1:]:
        if t < x["t0"] - 0.1 or t > x["t1"] + 0.1:
            continue
        s = x["s"]
        if (s.get("headline") or {}).get("text"):
            L.boxes.append((60, 270, W - 60, 450 if s["headline"].get("sub") else 390))
        last = x is plan.scenes[-1]
        a = env(t, x["t0"], x["t1"] + (0.0 if last else 0.25), fi=0.25, fo=0.4 if last else 0.3)
        if a <= 0:
            continue
        g = s.get("graphic")
        if g or s.get("dim"):
            L.dim = max(L.dim, 0.5 * a)
        for it in s.get("map", []) or []:
            try:
                draw_map_item(L, plan, x, it, t, pr, a)
            except Exception as e:  # one bad item must not kill the reel
                print("map item skipped:", it.get("type"), e, file=sys.stderr)
        if g:
            try:
                draw_graphic(L, plan, x, g, t, a)
            except Exception as e:
                print("graphic skipped:", g.get("type"), e, file=sys.stderr)
        hl = s.get("headline")
        if hl and hl.get("text"):
            ph, sh = pop(t, plan.at(x, hl.get("at"), x["t0"] + 0.15))
            text_fit(L, (W / 2, 330), str(hl["text"]).upper(), 92, 960, col(hl.get("color"), SAFFRON), a * ph, scale=sh)
            if hl.get("sub"):
                text_fit(L, (W / 2, 420), str(hl["sub"]).upper(), 42, 960, WHITE, a * ph, F_XBOLD)

    text(L, (60, 168), "@curiouslydesi", 32, WHITE, 0.75, path=F_XBOLD, anchor="lm")

    ch = next((c for c in plan.chunks if c["start"] <= t < c["hold"]), None)
    if ch and t < plan.T - 0.8:
        e = ease_out(prog(t, ch["start"], ch["start"] + 0.12))
        f = font(F_BLACK, 84)
        rows, cur = [], []
        for w in ch["words"]:
            trial = " ".join(v["w"] for v in cur + [w]).upper()
            if cur and _meas.textlength(trial, font=f) > 920:
                rows.append(cur); cur = [w]
            else:
                cur.append(w)
        rows.append(cur)
        y = 1300 + (1 - e) * 16 - (len(rows) - 1) * 50
        for row in rows:
            s_row = " ".join(v["w"] for v in row).upper()
            x0 = W / 2 - _meas.textlength(s_row, font=f) / 2
            for v in row:
                wd = v["w"].upper()
                active = v["start"] - 0.03 <= t < v["end"] + 0.08
                text(L, (x0, y), wd, 84, SAFFRON if active else WHITE, 0.3 + 0.7 * e, anchor="lm")
                x0 += _meas.textlength(wd + " ", font=f)
            y += 100
    return L


def blender_scene_at(plan, t):
    """True while the scene on screen is marked `"bg": "blender"` (Dec 27): its background is Blender footage, not the satellite map."""
    for x in plan.scenes:
        if x["t0"] <= t < x["t1"] and x["s"].get("bg") == "blender":
            return True
    return False


def render_frame(plan, f, bg=None):
    t = f / FPS
    pr = Proj(sharp_cam(plan.camera(t)))
    USED_DETAIL[0] = False
    if bg is not None and blender_scene_at(plan, t):
        img = Image.fromarray(bg, "RGB")  # Blender frame (bl_base.mp4, scaled to W x H), under the same captions and overlays
    else:
        img = base_map(pr)
    detail = USED_DETAIL[0]
    L = overlays(plan, t, pr)
    arr = np.asarray(img, dtype=np.float32)
    if L.terminator:
        lon_t, a, west_dark = L.terminator
        xt, _ = pr(lon_t, 0)
        soft = max(30.0, 0.9 * pr.ppd)
        night = np.clip(((xt - XCOL) if west_dark else (XCOL - xt)) / soft, 0, 1)
        arr = arr * (1 - 0.62 * a * night) + np.array([10, 20, 60], np.float32) * (0.25 * a * night)
    if L.dim > 0:
        arr = arr * (1 - L.dim)
    arr = arr * VIGNETTE
    gl = L.glow.filter(ImageFilter.GaussianBlur(14)).resize((W, H), Image.BILINEAR)
    g = np.asarray(gl, dtype=np.float32)
    arr = arr + g[..., :3] * (g[..., 3:4] / 255.0) * 0.95
    sh = np.asarray(L.shadow.filter(ImageFilter.GaussianBlur(7)).resize((W, H), Image.BILINEAR), dtype=np.float32)[..., None] / 255.0
    arr = arr * (1 - 0.75 * sh)
    if not (bg is not None and blender_scene_at(plan, t)):
        arr = arr * CAPSHADE
    base = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    sharp = L.sharp
    if not (bg is not None and blender_scene_at(plan, t)):
        sa = np.asarray(sharp, dtype=np.float32).copy()
        sa[..., 3] *= CAPFADE
        sharp = Image.fromarray(sa.astype(np.uint8), "RGBA")
    base.alpha_composite(sharp)
    if detail:  # licence credit for the close-up imagery
        ImageDraw.Draw(base).text((W - 24, H - 40), DETAIL_CREDIT, font=font(F_BOLD, 18), fill=(255, 255, 255, 150), anchor="rs")
    return base.convert("RGB")


_PLAN = None


def run_segment(args):
    global _PLAN
    work, i, f0, f1, out = args
    load_levels()
    _PLAN = _PLAN or Plan(work)
    p = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
                          "-crf", "18", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    bgp = os.path.join(work, "bl_base.mp4")
    rd = None
    if os.path.exists(bgp) and any(x["s"].get("bg") == "blender" for x in _PLAN.scenes):
        rd = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", f"{f0 / FPS:.3f}", "-i", bgp, "-vf", f"scale={W}:{H}:flags=lanczos",
                               "-r", str(FPS), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    for f in range(f0, f1):
        bg = None
        if rd is not None:
            raw = rd.stdout.read(W * H * 3)
            if len(raw) == W * H * 3:
                bg = np.frombuffer(raw, np.uint8).reshape(H, W, 3)
        p.stdin.write(render_frame(_PLAN, f, bg).tobytes())
        if (f - f0) % 150 == 0:
            print(f"seg{i}: {f - f0}/{f1 - f0}", flush=True)
    p.stdin.close()
    p.wait()
    if rd is not None:
        rd.kill()
    return out


if __name__ == "__main__":
    work, mode = os.path.abspath(sys.argv[1]), sys.argv[2]
    plan = Plan(work)
    if mode == "cues":
        json.dump(plan.cues(), open(os.path.join(work, "cues.json"), "w"), indent=1)
        print(len(plan.cues()), "cues; duration", plan.T)
    elif mode in ("frames", "sheet"):
        load_levels()
        os.makedirs(os.path.join(work, "qa"), exist_ok=True)
        if mode == "sheet":
            ts = [0.0] + [min(plan.T - 0.1, x["t0"] + min(2.2, (x["t1"] - x["t0"]) * 0.75)) for x in plan.scenes[1:]] + [plan.T - 0.05]
        else:
            ts = [float(v) for v in sys.argv[3].split(",")]
        ims = []
        for tt in ts:
            f = min(plan.N - 1, int(round(tt * FPS)))
            im = render_frame(plan, f)
            im.save(os.path.join(work, "qa", f"f{f:04d}.jpg"), quality=85)
            ims.append(im.resize((270, 480)))
        if mode == "sheet":
            cols = min(8, len(ims))
            rows = math.ceil(len(ims) / cols)
            sheet = Image.new("RGB", (270 * cols, 480 * rows))
            for i, im in enumerate(ims):
                sheet.paste(im, ((i % cols) * 270, (i // cols) * 480))
            sheet.save(os.path.join(work, "qa", "sheet.jpg"), quality=85)
        print("qa frames:", len(ims))
    elif mode == "video":
        from multiprocessing import Pool
        n = int(sys.argv[3]) if len(sys.argv) > 3 else (os.cpu_count() or 2)
        step = math.ceil(plan.N / n)
        jobs = [(work, i, i * step, min(plan.N, (i + 1) * step), os.path.join(work, f"seg{i}.mp4")) for i in range(n)]
        check_detail([plan.camera(k / 4) for k in range(int(plan.T * 4))])   # the workers inherit the answer
        with Pool(n) as pool:
            outs = pool.map(run_segment, jobs)
        with open(os.path.join(work, "segs.txt"), "w") as fh:
            for o in outs:
                fh.write(f"file '{os.path.basename(o)}'\n")
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
                        "-i", os.path.join(work, "segs.txt"), "-c", "copy", os.path.join(work, "video_noaudio.mp4")], check=True)
        for o in outs:
            os.remove(o)
        print("video:", plan.N, "frames,", plan.T, "s")
