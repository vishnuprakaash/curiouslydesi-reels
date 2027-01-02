"""Blender frames + voice + cards + captions -> reel.mp4 (1080x1920), cover.jpg.

  python compose.py WORK [--n N]        WORK holds spec.json, timing.json, voice.wav and bl/00000.png ...
Captions follow the voice word by word in the same style as the other reels (white, spoken word in saffron).
"""
import json, math, os, re, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pipeline"))
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = os.path.join(ROOT, "assets", "fonts")
BLACK, XBOLD, BOLD = (os.path.join(FONTS, f"Montserrat-{n}.ttf") for n in ("Black", "ExtraBold", "Bold"))
W, H, FPS = 1080, 1920, 24
COL = {"saffron": (255, 153, 51), "white": (255, 255, 255), "teal": (64, 214, 200), "green": (19, 136, 8)}
_f = {}
FC = {"gold": (255, 204, 40), "green": (120, 232, 60), "cyan": (70, 214, 255), "orange": (255, 146, 36), "red": (255, 82, 82), "white": (255, 255, 255)}


def font(p, s):
    return _f.setdefault((p, s), ImageFont.truetype(p, s))


def zoom(im, z):
    """Centre zoom by factor z (>=1)."""
    if z <= 1.001:
        return im
    w, h = im.size
    cw, ch = w / z, h / z
    return im.crop((int((w - cw) / 2), int((h - ch) / 2), int((w + cw) / 2), int((h + ch) / 2))).resize((w, h), Image.BILINEAR)


def ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def pop(t, at, d=0.35):
    x = (t - at) / d
    return 0.0 if x <= 0 else min(1.0, x) * (1 + 0.12 * math.sin(min(1, x) * math.pi))


def norm(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def text(dr, xy, s, size, fill, path=BLACK, anchor="mm", a=1.0, stroke=0):
    dr.text(xy, s, font=font(path, max(1, int(size))), fill=(*fill, int(255 * max(0, min(1, a)))), anchor=anchor,
            stroke_width=stroke, stroke_fill=(0, 0, 0, int(200 * max(0, min(1, a)))))


def panel(dr, box, a, fill=(10, 14, 24), alpha=170, edge=(255, 153, 51)):
    x0, y0, x1, y1 = box
    dr.rounded_rectangle(box, 30, fill=(*fill, int(alpha * a)))
    dr.rounded_rectangle(box, 30, outline=(*edge, int(255 * a)), width=4)


def map_windows(spec, L, T):
    """Satellite-map shots from the spec's blender.shots: [(t0, t1, cfg)]. Drawn by the old pipeline's map renderer."""
    shots = spec.get("blender", {}).get("shots", [])

    def at(s):
        a = s.get("at") or {"line": s.get("line", 0)}
        ln = L[max(0, min(len(L) - 1, int(a.get("line", 0))))]
        t = ln["start"]
        if a.get("word"):
            hit = [w for w in ln["words"] if norm(a["word"]) in norm(w["w"])]
            if hit:
                t = hit[0]["start"]
        return t + float(a.get("offset", 0))

    shots = sorted(shots, key=at)
    out = []
    for i, s in enumerate(shots):
        if s.get("cam") == "map":
            t0 = 0.0 if i == 0 else at(s) - 0.05
            t1 = (at(shots[i + 1]) - 0.05) if i + 1 < len(shots) else T
            # the map never sits still: zoom, a short slow push after landing (hold_s), then the dissolve into 3D
            loc = s["map"].get("locator") or {}
            loc_s = (float(loc.get("delay_s", 0.5)) + float(loc.get("out_s", 1.1)) + float(loc.get("hold_s", 1.7))) if loc else 0.0
            t1 = min(t1, t0 + float(s["map"].get("zoom_s", 2.4)) + float(s["map"].get("hold_s", 0.7)) + loc_s + XT)
            for pl in s["map"].get("places", []) or []:
                if pl.get("at"):
                    pl["_t"] = at({"at": pl["at"]})
            out.append((t0, t1, s["map"]))
    return out


XT = 0.8  # seconds of zoom transition between the map and the 3D shot


def map_cam(cfg, t0, t1, t):
    """(lon, lat, width) of a map shot at time t, and how far its locator pull-back has come (0..1)."""
    zs = float(cfg.get("zoom_s", 2.4))                   # the zoom is short and ends on the place (Vishnu, Dec 24)
    zs = min(zs, max(0.8, (t1 - t0) - XT - 0.3))
    f = ease((t - t0) / zs)
    tl = t0 + zs                                           # landing time
    w0, w1 = float(cfg.get("from_width", 30)), float(cfg.get("to_width", 0.06))
    width = math.exp(math.log(w0) + (math.log(w1) - math.log(w0)) * f)
    width *= math.exp(-0.45 * max(0.0, t - tl))            # after landing the camera keeps pushing in slowly
    lon0, lat0 = cfg.get("from_lon", cfg["lon"]), cfg.get("from_lat", cfg["lat"])
    lon = lon0 + (cfg["lon"] - lon0) * f
    lat = lat0 + (cfg["lat"] - lat0) * f
    # LOCATOR (Vishnu, Dec 26): once the place has landed, pull back until the neighbouring states are in view and
    # highlight their borders, so a border-area topic shows WHERE it sits. spec: map.locator = {"states": [...],
    # "colors": [...], "width": 7.5, "lon": .., "lat": .., "delay_s": .5, "out_s": 1.1, "hold_s": 1.7}
    loc = cfg.get("locator")
    a_loc = 0.0
    if loc:
        tL0 = tl + float(loc.get("delay_s", 0.5))
        out_s = float(loc.get("out_s", 1.1))
        a_loc = ease((t - tL0) / out_s) if t > tL0 else 0.0
        wA = w1 * math.exp(-0.45 * max(0.0, tL0 - tl))
        wL = float(loc.get("width", 7.5))
        if t > tL0:
            width = math.exp(math.log(wA) + (math.log(wL) - math.log(wA)) * a_loc) * math.exp(-0.03 * max(0.0, t - tL0 - out_s))
            lon = cfg["lon"] + (float(loc.get("lon", cfg["lon"])) - cfg["lon"]) * a_loc
            lat = cfg["lat"] + (float(loc.get("lat", cfg["lat"])) - cfg["lat"]) * a_loc
    return (lon, lat, width), a_loc


def map_frame(cfg, t0, t1, t):
    """The old pipeline's satellite map (NASA Blue Marble, Sentinel-2 close-up), zooming from a wide view to the place."""
    import render as R
    R.load_levels()
    (lon, lat, width), a_loc = map_cam(cfg, t0, t1, t)
    loc = cfg.get("locator")
    pr = R.Proj(R.sharp_cam((lon, lat, max(R.MIN_WIDTH, width))))
    img = R.base_map(pr)
    arr = (np.asarray(img, dtype=np.float32) * R.VIGNETTE).clip(0, 255).astype(np.uint8)
    im = Image.fromarray(arr).convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)
    if loc and a_loc > 0:  # translucent state fills, bright borders (the shared border reads as the double line), state names
        for k, nm in enumerate(loc.get("states", [])):
            polys = R.region_polys(nm)
            if not polys:
                continue
            sc = COL.get((loc.get("colors") or ["teal", "saffron"])[k % len(loc.get("colors") or ["teal", "saffron"])], COL["teal"])
            best, ba = None, -1
            for poly in polys:
                pts = [pr(lo, la) for lo, la in poly]
                xs, ys = [q[0] for q in pts], [q[1] for q in pts]
                if max(xs) < -50 or min(xs) > W + 50 or max(ys) < -50 or min(ys) > H + 50:
                    continue
                dr.polygon(pts, fill=(*sc, int(70 * a_loc)))
                dr.line(pts + [pts[0]], fill=(*sc, int(255 * a_loc)), width=9, joint="curve")
                dr.line(pts + [pts[0]], fill=(255, 255, 255, int(200 * a_loc)), width=2, joint="curve")
                area = (max(xs) - min(xs)) * (max(ys) - min(ys))
                if area > ba:
                    ba, best = area, (sum(xs) / len(xs), sum(ys) / len(ys))
            if best:
                text(dr, (min(max(best[0], 330), W - 330), min(max(best[1], 330), H - 200)), str(nm).upper(), 64, COL["white"], BLACK, "mm", a_loc, 8)
    x, y = pr(cfg["lon"], cfg["lat"])
    col = COL.get(cfg.get("color", "saffron"), COL["saffron"])
    pulse = 1 + 0.2 * math.sin((t - t0) * 7)
    # the target is marked from the first frame (a pin with a ring), so the viewer sees WHAT the zoom is heading to;
    # as it lands a lock-on ring closes in and the place name pops, then a pulse holds until the cut to 3D
    pa = ease((t - t0) / 0.5)
    r_in = 20 * pulse
    dr.ellipse((x - r_in * 2.2, y - r_in * 2.2, x + r_in * 2.2, y + r_in * 2.2), outline=(*col, int(230 * pa)), width=6)
    dr.ellipse((x - r_in, y - r_in, x + r_in, y + r_in), fill=(*col, int(255 * pa)), outline=(255, 255, 255, int(255 * pa)), width=4)
    la = ease((t - (tl - 0.35)) / 0.4)
    if la > 0:
        lock = 150 - 90 * ease((t - (tl - 0.35)) / 0.7)
        dr.ellipse((x - lock, y - lock, x + lock, y + lock), outline=(255, 255, 255, int(220 * la)), width=5)
    if cfg.get("label") and la > 0:
        dy = 125 + 12 * (1 - la)
        text(dr, (x, y - dy), str(cfg["label"]).upper(), 70, COL["white"], BLACK, "mm", la, 8)
    for pl in cfg.get("places", []) or []:  # extra markers that pop when their name is spoken
        pa = ease((t - pl["_t"]) / 0.4) if "_t" in pl else 1.0
        if pa <= 0:
            continue
        px, py = pr(pl["lon"], pl["lat"])
        pc = COL.get(pl.get("color", "saffron"), COL["saffron"])
        dr.ellipse((px - 22, py - 22, px + 22, py + 22), fill=(*pc, int(255 * pa)))
        text(dr, (px, py - 62), str(pl["label"]).upper(), 46, COL["white"], BLACK, "mm", pa, 6)
    routes = cfg.get("route", []) or []
    if routes and isinstance(routes[0][0], (int, float)):
        routes = [routes]  # a single route [[lon,lat],...] or a list of routes
    for r_ in routes:  # optional glowing route
        pts = [pr(p[0], p[1]) for p in r_]
        dr.line(pts, fill=(*col, 255), width=10, joint="curve")
    im.alpha_composite(ov)
    return im


FAST_SP = 32
FAST_MARGIN = 150      # per side: outline (12 px) + the 1.1x pop + a phone's rounded corners; the text must never leave the frame


def fit_rows(d, items):
    """Split emphasis-caption words into 1-2 rows and shrink the fonts until the widest row fits inside the frame (Jan 1 2027: long words
    like 'kilometres' at 142 px ran out of the display). items: [(text, font, colour)] -> (rows, items used)."""
    limit = W - 2 * FAST_MARGIN
    scale = 1.0
    while True:
        its = items if scale == 1.0 else [(a, font(f.path, max(40, int(f.size * scale))), c) for a, f, c in items]
        tot = sum(d.textlength(a, font=f) for a, f, _ in its) + FAST_SP * (len(its) - 1)
        rows = [its] if tot <= limit else [its[: (len(its) + 1) // 2], its[(len(its) + 1) // 2:]]
        widest = max(sum(d.textlength(a, font=f) for a, f, _ in r) + FAST_SP * (len(r) - 1) for r in rows if r)
        if widest <= limit or scale < 0.45:
            return [r for r in rows if r], its
        scale *= 0.92


class Reel:
    def __init__(self, work):
        self.work = work
        sys.path.insert(0, os.path.join(ROOT, "pipeline"))
        import gate  # standing rules (pipeline/gate.py): a blocked spec is not composed
        gate.require(os.path.join(work, "spec.json"))
        self.spec = json.load(open(os.path.join(work, "spec.json"), encoding="utf-8"))
        self.tm = json.load(open(os.path.join(work, "timing.json"), encoding="utf-8"))
        self.L = self.tm["lines"]
        self.T = self.tm["duration"] + 1.0
        self.N = int(round(self.T * FPS))
        self.cards = self.spec.get("blender", {}).get("cards", [])
        for c in self.cards:
            ln = self.L[c["line"]]
            c["t0"] = ln["start"]
            if c.get("at"):
                hit = [w for w in ln["words"] if norm(c["at"]) in norm(w["w"])]
                if hit:
                    c["t0"] = hit[0]["start"]
            nxt = self.L[c["line"] + 1]["start"] if c["line"] + 1 < len(self.L) else self.T
            c["t1"] = (nxt - 0.1) if c.get("kind") != "stat" else min(nxt + 1.2, self.T - 1.0)
        self.chunks = self._chunks()
        self.maps = map_windows(self.spec, self.L, self.T)
        if self.maps:   # load the close-up tiles first; if they cannot be had, every map stops zooming before it blurs
            import render as R
            R.check_detail([map_cam(c, a, b, a + (b - a) * k / 24)[0] for a, b, c in self.maps for k in range(25)])
        B = self.spec.get("blender", {})
        self.fast = B.get("style") == "fastcut"
        if self.fast:
            self._fast_init(B)

    def zoom_blend(self, bl, t):
        """Blender frame `bl` (RGB 1080x1920) -> the frame for time t, replacing it with the satellite map inside a map window,
        zooming the map into the 3D scene (or the 3D scene out into the map) at the edges."""
        for (t0, t1, cfg) in self.maps:
            if not (t0 <= t < t1):
                continue
            m = map_frame(cfg, t0, t1, t)
            if t0 > 0 and t - t0 < XT:      # 3D -> map: the 3D frame zooms in and fades out over the map
                k = ease((t - t0) / XT)
                z = 1.0 + 0.6 * k
                a = k
                return Image.blend(zoom(bl, z).convert("RGBA"), m, a).convert("RGB")
            if t1 - t < XT:                  # map -> 3D: the map zooms in and fades out, the 3D frame settles in
                k = ease((t1 - t) / XT)      # 1 -> 0
                z = 1.0 + 0.6 * (1 - k)
                a = k
                return Image.blend(zoom(bl, 1.0 + 0.25 * k).convert("RGBA"), zoom(m, z), a).convert("RGB")
            return m.convert("RGB")
        return bl

    def _chunks(self):
        out = []
        for ln in self.L:
            cur = []
            for w in ln["words"]:
                cur.append(w)
                if len(cur) >= 4 or re.search(r"[.,!?:;]$", w["w"]):
                    out.append(cur)
                    cur = []
            if cur:
                out.append(cur)
        return out

    # ---------------------------------------------------------------- fast-cut style (Dec 31 2026 test): emphasis captions at the top,
    # pill labels pinned to 3D objects (engine.py writes their screen positions per frame), whip-blur cuts. blender.style = "fastcut"
    def _when(self, a, end=False):
        if a is None:
            return 0.0
        if isinstance(a, (int, float)):
            return float(a)
        ln = self.L[max(0, min(len(self.L) - 1, int(a.get("line", 0))))]
        t = ln["end"] if end else ln["start"]
        if a.get("word"):
            hit = [w for w in ln["words"] if norm(a["word"]) in norm(w["w"])]
            if hit:
                t = hit[0]["start"]
        return t + float(a.get("offset", 0))

    def _fast_init(self, B):
        import glob
        self.pins = {}
        for fp in sorted(glob.glob(os.path.join(self.work, "chunks", "pins_*.json")) + glob.glob(os.path.join(self.work, "pins_*.json"))):
            for k, v in json.load(open(fp)).items():
                self.pins[int(k)] = v
        self.pin_spec = []
        for pn in B.get("pins", []):
            t0 = self._when(pn.get("show"))
            h = pn.get("hide")
            t1 = self._when(h, end=("word" not in h)) if isinstance(h, dict) else t0 + 2.6
            self.pin_spec.append({**pn, "t0": t0, "t1": min(max(t1, t0 + 1.5), t0 + 3.2)})
        shots = sorted(B.get("shots", []), key=lambda x: self._when(x.get("at", {"line": x.get("line", 0)})))
        self.cuts = []
        for i, sh in enumerate(shots[1:], 1):
            if sh.get("cam") == "map" or shots[i - 1].get("cam") == "map":
                continue
            self.cuts.append(self._when(sh.get("at", {"line": sh.get("line", 0)})) - 0.05)
        self.emph = {k.lower(): v for k, v in (B.get("emph") or {}).items()}
        qh = [w for w in self.L[-1]["words"] if norm(w["w"]) == "quiz"]
        self.quiz_t = qh[0]["start"] if qh else 1e9

    def whip(self, im, t):
        """Horizontal (every 4th cut vertical) motion blur ramping up before a cut and down after it."""
        for k, tc in enumerate(self.cuts):
            d = (t - tc) * FPS
            if -4.5 <= d <= 4.5:
                x = 1 - abs(d) / 4.5
                n = int(88 * x * x)
                if n >= 3:
                    a = np.asarray(im).astype(np.float32)
                    acc = np.zeros_like(a)
                    for j in range(7):
                        acc += np.roll(a, int((j - 3) * n / 3.5), axis=0 if k % 4 == 3 else 1)
                    return Image.fromarray((acc / 7).astype(np.uint8))
        return im

    def captions_fast(self, im, t):
        if t > self.T - 0.8:
            return
        ch = None
        for i, c in enumerate(self.chunks3()):
            nxt = self._c3[i + 1][0]["start"] if i + 1 < len(self._c3) else self.T
            if c[0]["start"] - 0.02 <= t < min(max(c[-1]["end"] + 0.5, c[0]["start"] + 0.9), nxt):
                ch = c
                break
        if not ch:
            return
        age = t - ch[0]["start"]
        pop_ = 1.0 if age > 0.16 else (0.82 + 0.28 * (age / 0.1) if age < 0.1 else 1.1 - 0.1 * ((age - 0.1) / 0.06))
        items = []
        for w in ch:
            clean = re.sub(r"[^\w.]", "", w["w"].lower()).strip(".")
            if re.search(r"\d", w["w"]):
                items.append((w["w"], font(BLACK, 142), FC["gold"]))
            elif clean in self.emph:
                items.append((w["w"], font(BLACK, 128), FC[self.emph[clean]]))
            else:
                items.append((w["w"], font(XBOLD, 108), FC["white"]))
        layer = Image.new("RGBA", (W, 400), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        rows, items = fit_rows(d, items)
        y = 200 - (len(rows) - 1) * 78
        for row in rows:
            rw = sum(d.textlength(a, font=f) for a, f, _ in row) + FAST_SP * (len(row) - 1)
            x = (W - rw) / 2
            for a, f, c in row:
                d.text((x + 6, y + 9), a, font=f, fill=(0, 0, 0, 150), anchor="lm", stroke_width=13, stroke_fill=(0, 0, 0, 150))
                d.text((x, y), a, font=f, fill=c, anchor="lm", stroke_width=12, stroke_fill=(14, 20, 30, 255))
                x += d.textlength(a, font=f) + FAST_SP
            y += 156
        if pop_ != 1.0:
            layer = layer.resize((int(W * pop_), int(400 * pop_)), Image.BICUBIC)
        im.alpha_composite(layer, (int((W - layer.width) / 2), int(330 - layer.height / 2)))

    def chunks3(self):
        if not hasattr(self, "_c3"):
            out = []
            for ln in self.L:
                cur = []
                for w in ln["words"]:
                    if cur and (len(cur) >= 3 or sum(len(x["w"]) for x in cur) + len(w["w"]) > 17 or re.search(r"[.?,:]$", cur[-1]["w"])):
                        out.append(cur)
                        cur = []
                    cur.append(w)
                if cur:
                    out.append(cur)
            self._c3 = out
        return self._c3

    def pins_fast(self, im, t, f):
        fr = self.pins.get(f)
        if not fr:
            return
        for pn in self.pin_spec:
            if not (pn["t0"] <= t < pn["t1"]) or pn["id"] not in fr:
                continue
            u, v, front = fr[pn["id"]]
            if not front or not (0.06 < u < 0.94 and 0.22 < v < 0.84):
                continue
            tx, ty = u * W, v * H
            age = t - pn["t0"]
            e = ease(min(age / 0.25, (pn["t1"] - t) / 0.2))
            if e <= 0:
                continue
            ft = font(XBOLD, 54)
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            d = ImageDraw.Draw(layer)
            tsz = 54
            while d.textlength(pn["text"], font=ft) + 80 > W - 100 and tsz > 30:   # a pill is never wider than the frame
                tsz -= 3
                ft = font(XBOLD, tsz)
            tw = d.textlength(pn["text"], font=ft)
            pw, ph = tw + 80, 104
            px = min(max(tx - pw / 2, 30), W - pw - 30)
            below = ty < H * 0.5
            py = ty + 230 if below else ty - 230 - ph
            py = min(max(py, 480), H - 330 - ph)
            ay = py if below else py + ph
            d.line([(tx, ty), (px + pw / 2, ay)], fill=(255, 255, 255, int(235 * e)), width=5)
            d.ellipse([tx - 15, ty - 15, tx + 15, ty + 15], fill=(255, 255, 255, int(255 * e)), outline=(20, 20, 20, int(255 * e)), width=5)
            d.rounded_rectangle([px, py, px + pw, py + ph], radius=52, fill=(18, 22, 30, int(228 * e)), outline=(255, 255, 255, int(80 * e)), width=3)
            d.text((px + pw / 2, py + ph / 2 + 2), pn["text"], font=ft, fill=(255, 255, 255, int(255 * e)), anchor="mm")
            im.alpha_composite(layer)

    def overlay(self, t):
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dr = ImageDraw.Draw(im)
        text(dr, (60, 168), "@curiouslydesi", 32, COL["white"], XBOLD, "lm", 0.8, 2)
        for c in self.cards:
            if not (c["t0"] - 0.05 <= t <= c["t1"]):
                continue
            a = min(ease((t - c["t0"]) / 0.3), ease((c["t1"] - t) / 0.3))
            k = c.get("kind")
            col = COL.get(c.get("color", "saffron"), COL["saffron"])
            if k == "title":
                s = c["text"]
                lines = [s] if len(s) < 16 else [" ".join(s.split()[: len(s.split()) // 2 + 1]), " ".join(s.split()[len(s.split()) // 2 + 1:])]
                lines = [l for l in lines if l]
                y = 330
                panel(dr, (50, y - 70, W - 50, y + 60 + 100 * (len(lines) - 1)), a)
                for i, l in enumerate(lines):
                    sz = 84
                    while font(BLACK, sz).getlength(l) > W - 160 and sz > 40:
                        sz -= 4
                    text(dr, (W / 2, y + 50 * 0 + i * 100), l, sz, col if i == len(lines) - 1 else COL["white"], BLACK, "mm", a)
            elif k == "stat":
                p = pop(t, c["t0"])
                if p <= 0:
                    continue
                w_, h_ = 470, 230
                x0 = 60 if c.get("side") == "l" else W - 60 - w_
                y0 = c.get("y", 600) - h_ // 2
                cx, cy = x0 + w_ / 2, y0 + h_ / 2
                box = (cx - w_ / 2 * p, cy - h_ / 2 * p, cx + w_ / 2 * p, cy + h_ / 2 * p)
                panel(dr, box, min(1, a * 1.5), edge=col)
                sz = 96
                while font(BLACK, sz).getlength(c["text"]) > w_ - 50 and sz > 36:
                    sz -= 4
                text(dr, (cx, cy - 22), c["text"], int(sz * min(1, p)), col, BLACK, "mm", a)
                text(dr, (cx, cy + 62), c.get("sub", ""), int(30 * min(1, p)), COL["white"], XBOLD, "mm", a)
            elif k == "split":
                # a whole split into parts, to scale (Dec 26): e.g. an 800 m platform = 300 m | 500 m, filled in left to right
                y = c.get("y", 700)
                parts = c["parts"]
                tot = float(sum(p_["value"] for p_ in parts))
                panel(dr, (50, y - 190, W - 50, y + 200), a, edge=COL["white"])
                tsz = 64
                while font(BLACK, tsz).getlength(c.get("text", "")) > W - 200 and tsz > 30:
                    tsz -= 4
                text(dr, (W / 2, y - 130), c.get("text", ""), tsz, COL["white"], BLACK, "mm", a)
                bx0, bx1, bh = 100, W - 100, 90
                prog = ease((t - c["t0"] - 0.3) / 1.4)
                xa = bx0
                for p_ in parts:
                    wseg = (bx1 - bx0) * p_["value"] / tot
                    pc = COL.get(p_.get("color", "saffron"), COL["saffron"])
                    full = min(1.0, max(0.0, (prog * (bx1 - bx0) - (xa - bx0)) / wseg))
                    dr.rounded_rectangle((xa + 2, y - bh / 2, xa + wseg - 2, y + bh / 2), 14, outline=(*pc, int(255 * a)), width=4)
                    if full > 0:
                        dr.rounded_rectangle((xa + 2, y - bh / 2, xa + 2 + (wseg - 4) * full, y + bh / 2), 14, fill=(*pc, int(235 * a)))
                    if full >= 0.99:
                        text(dr, (xa + wseg / 2, y), f"{p_['value']:g} {p_.get('unit', '')}".strip(), 56, COL["white"], BLACK, "mm", a, 6)
                        text(dr, (xa + wseg / 2, y + 100), str(p_["label"]).upper(), 38, pc, XBOLD, "mm", a, 5)
                    xa += wseg
            elif k == "route":
                y = 620
                panel(dr, (80, y - 150, W - 80, y + 170), a, edge=COL["teal"])
                x0, x1 = 190, W - 190
                prog = ease((t - c["t0"] - 0.3) / 2.0)
                for i in range(0, 40):
                    xa = x0 + (x1 - x0) * i / 40
                    if (xa - x0) / (x1 - x0) <= prog and i % 2 == 0:
                        dr.rounded_rectangle((xa, y - 6, xa + 14, y + 6), 5, fill=(*COL["teal"], int(255 * a)))
                dr.ellipse((x0 - 22, y - 22, x0 + 22, y + 22), fill=(*COL["saffron"], int(255 * a)))
                xe = x0 + (x1 - x0) * prog
                dr.rounded_rectangle((xe - 30, y - 22, xe + 30, y + 22), 10, fill=(*COL["white"], int(255 * a)))
                dr.ellipse((x1 - 22, y - 22, x1 + 22, y + 22), fill=(*COL["green"], int(255 * a)))
                text(dr, (x0, y + 90), c["from"], 44, COL["white"], BLACK, "mm", a)
                text(dr, (x1, y + 90), c["to"], 44, COL["white"], BLACK, "mm", a)
                text(dr, (W / 2, y - 95), "THROUGH TRAIN", 38, COL["saffron"], XBOLD, "mm", a)
        self.quiz(dr, t)
        if self.fast and t < self.quiz_t - 0.05:
            self.captions_fast(im, t)
        else:
            self.captions(dr, t)
        return im

    def quiz(self, dr, t):
        q = self.spec.get("quiz")
        ln = self.L[-1]
        hit = [w for w in ln["words"] if norm(w["w"]) == "quiz"]
        if not q or not hit or t < hit[0]["start"]:
            return
        a = ease((t - hit[0]["start"]) / 0.4)
        y = 480
        panel(dr, (50, y - 170, W - 50, y + 400), a, edge=COL["saffron"])
        text(dr, (W / 2, y - 105), "QUICK QUIZ", 56, COL["saffron"], BLACK, "mm", a)
        words, line, rows = q["question"].split(), "", []
        for w in words:
            if font(XBOLD, 44).getlength((line + " " + w).strip()) > W - 200:
                rows.append(line)
                line = w
            else:
                line = (line + " " + w).strip()
        rows.append(line)
        for i, r in enumerate(rows):
            text(dr, (W / 2, y - 30 + i * 56), r, 44, COL["white"], XBOLD, "mm", a)
        for i, o in enumerate(q["options"]):
            yy = y + 130 + i * 90
            ox = ease((t - hit[0]["start"] - 0.5 - 0.15 * i) / 0.3)
            dr.rounded_rectangle((120, yy - 34, W - 120, yy + 34), 24, fill=(255, 255, 255, int(40 * ox)), outline=(255, 153, 51, int(255 * ox)), width=3)
            text(dr, (170, yy), "ABC"[i], 40, COL["saffron"], BLACK, "lm", ox)
            text(dr, (260, yy), o, 40, COL["white"], XBOLD, "lm", ox)

    def captions(self, dr, t):
        if t > self.T - 0.8:
            return
        ch = None
        for i, c in enumerate(self.chunks):
            nxt = self.chunks[i + 1][0]["start"] if i + 1 < len(self.chunks) else self.T
            if c[0]["start"] - 0.02 <= t < min(c[-1]["end"] + 0.35, nxt):
                ch = c
                break
        if not ch:
            return
        e = ease((t - ch[0]["start"]) / 0.12)
        f = font(BLACK, 84)
        rows, cur = [], []
        for w in ch:
            trial = " ".join(v["w"] for v in cur + [w]).upper()
            if cur and f.getlength(trial) > 920:
                rows.append(cur)
                cur = [w]
            else:
                cur.append(w)
        rows.append(cur)
        y = 1560 + (1 - e) * 16 - (len(rows) - 1) * 50
        for row in rows:
            s_row = " ".join(v["w"] for v in row).upper()
            x0 = W / 2 - f.getlength(s_row) / 2
            for v in row:
                wd = v["w"].upper()
                active = v["start"] - 0.03 <= t < v["end"] + 0.08
                text(dr, (x0, y), wd, 84, COL["saffron"] if active else COL["white"], BLACK, "lm", 0.3 + 0.7 * e, 6)
                x0 += f.getlength(wd + " ")
            y += 100


def frames(work):
    """Yield the Blender frames as RGB images: from chunks/*.mp4 (GitHub run) or bl/*.png (local test)."""
    import glob
    chunks = sorted(glob.glob(os.path.join(work, "chunks", "*.mp4")))
    if chunks:
        lst = os.path.join(work, "chunks.txt")
        open(lst, "w").write("".join(f"file '{os.path.abspath(c)}'\n" for c in chunks))
        probe = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                                         "-of", "csv=p=0", chunks[0]]).decode().strip().split(",")
        w, h = int(probe[0]), int(probe[1])
        pr = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
                               "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        while True:
            buf = pr.stdout.read(w * h * 3)
            if len(buf) < w * h * 3:
                break
            yield Image.frombytes("RGB", (w, h), buf)
        last = None
    else:
        f = 0
        while True:
            p = os.path.join(work, "bl", f"{f:05d}.png")
            if not os.path.exists(p):
                break
            yield Image.open(p).convert("RGB")
            f += 1
    while True:  # fewer frames than the voice needs: hold the last one
        print("out of frames: holding the last", flush=True)
        yield im_last[0]


im_last = [None]


def cover(im, work, spec=None):
    """Click-bait cover from a clean frame: the spec's hook (kicker / big / small) over the top of the frame."""
    h = (spec or {}).get("hook") or {}
    big = str(h.get("big") or (spec or {}).get("title", "")).upper()
    words, rows = big.split(), []
    cur = ""
    for w in words:
        if cur and font(BLACK, 120).getlength(cur + " " + w) > W - 120:
            rows.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    rows.append(cur)
    c = im.copy().convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)
    dr.rectangle((0, 0, W, 300 + 140 * len(rows)), fill=(0, 0, 0, 120))
    if h.get("kicker"):
        text(dr, (W / 2, 190), str(h["kicker"]).upper(), 64, COL["white"], BLACK, "mm", 1, 8)
    for i, r in enumerate(rows[:3]):
        sz = 120
        while font(BLACK, sz).getlength(r) > W - 100 and sz > 50:
            sz -= 4
        text(dr, (W / 2, 330 + i * 140), r, sz, COL["saffron"] if i % 2 == 0 else COL["white"], BLACK, "mm", 1, 8)
    if h.get("small"):
        text(dr, (W / 2, 330 + len(rows[:3]) * 140), str(h["small"]).upper(), 48, COL["white"], XBOLD, "mm", 1, 6)
    text(dr, (60, 1850), "@curiouslydesi", 36, COL["white"], XBOLD, "lm", 0.9, 3)
    c.alpha_composite(ov)
    c.convert("RGB").save(os.path.join(work, "cover.jpg"), quality=92)


def stills(work, ts):
    r = Reel(work)
    ims = []
    for t in ts:
        f = min(r.N - 1, int(t * FPS))
        im = Image.open(os.path.join(work, "bl", f"{f:05d}.png")).convert("RGB").resize((W, H), Image.LANCZOS)
        base = r.zoom_blend(im, t).convert("RGBA")
        base.alpha_composite(r.overlay(t))
        ims.append(base.convert("RGB").resize((360, 640)))
    sheet = Image.new("RGB", (360 * len(ims), 640))
    for i, im in enumerate(ims):
        sheet.paste(im, (i * 360, 0))
    sheet.save(os.path.join(work, "overlay_sheet.jpg"), quality=88)


def main(work, limit=None):
    r = Reel(work)
    N = limit or r.N
    grad = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    shade = 1 - 0.55 * np.clip((grad - 0.62) / 0.38, 0, 1)  # darker toward the bottom so captions read
    json.dump([], open(os.path.join(work, "cues.json"), "w"))
    subprocess.run([sys.executable, os.path.join(ROOT, "pipeline", "mix.py"), work], check=True)
    out = os.path.join(work, "reel.mp4")
    enc = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-i", os.path.join(work, "mix.wav"), "-c:v", "libx264", "-preset", "medium",
                            "-crf", "20", "-maxrate", "4500k", "-bufsize", "9000k", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                            "-movflags", "+faststart", "-shortest", out], stdin=subprocess.PIPE)
    src = frames(work)
    hero = int((r.L[min(len(r.L) - 1, 6)]["start"] + 3.5) * FPS)
    for f in range(N):
        raw = next(src)
        im_last[0] = raw
        im = raw.resize((W, H), Image.LANCZOS)
        if f == hero:
            cover(im, work, r.spec)
        im = r.zoom_blend(im, f / FPS)
        if r.fast:
            base = r.whip(im, f / FPS).convert("RGBA")
            r.pins_fast(base, f / FPS, f)
        else:
            arr = (np.asarray(im, dtype=np.float32) * shade).astype(np.uint8)
            base = Image.fromarray(arr).convert("RGBA")
        base.alpha_composite(r.overlay(f / FPS))
        enc.stdin.write(base.convert("RGB").tobytes())
    enc.stdin.close()
    if enc.wait():
        raise SystemExit("ffmpeg failed")
    print("reel.mp4", os.path.getsize(out) / 1e6, "MB")


if __name__ == "__main__":
    if len(sys.argv) > 3 and sys.argv[2] == "--stills":
        stills(os.path.abspath(sys.argv[1]), [float(x) for x in sys.argv[3].split(",")])
        sys.exit(0)
    main(os.path.abspath(sys.argv[1]), int(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[2] == "--n" else None)
