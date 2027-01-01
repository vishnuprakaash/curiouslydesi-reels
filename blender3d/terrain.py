"""Mountain terrain and track paths as plain maths (no bpy), shared by engine.py (builds them) and check.py / pipeline/claims.py (check what
the camera really sees). Jan 1 2027: the Ghum reel said "Himalayan", "zigzag" and "loop" over a flat plain with straight track.

  ground {"kind": "mountains", "size": 3600, "crest": 150, "snow": true}
      a hillside climbing away from the camera (+y) to a ridge, a deep valley in front and behind, and (snow) a wall of snow peaks beyond.
  prop  {"kind": "railpath", "shape": "zigzag|loop|line", "pos": [x, y], ...}   the line itself; the terrain is benched to carry it
      zigzag: legs joined at switchback tails, each leg climbing (what a Z-reverse is)
      loop:   a full circle that climbs and crosses over itself on a small bridge (what a spiral is)
  prop  {"kind": "steamtrain"|"hilltrain", "path": "<railpath id>", "run": {"from": when, "until": when, "s": [0.1, 0.8], "leg": 0}}
"""
import math

KINDS_PATH = ("railpath",)


def sm(x, a, b):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def _n(x, y):
    return (math.sin(x * 0.021 + 1.3 * math.sin(y * 0.013)) * math.cos(y * 0.019 - x * 0.007)
            + 0.5 * math.sin(x * 0.047 + y * 0.031 + 2.0) + 0.25 * math.sin(x * 0.11 - y * 0.083))


def _hash(i, j):
    v = math.sin(i * 127.1 + j * 311.7) * 43758.5453
    return v - math.floor(v)


def _vn(x, y):
    i, j = math.floor(x), math.floor(y)
    u, v = x - i, y - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    a = _hash(i, j) + (_hash(i + 1, j) - _hash(i, j)) * u
    b = _hash(i, j + 1) + (_hash(i + 1, j + 1) - _hash(i, j + 1)) * u
    return a + (b - a) * v


def ridged(x, y, octaves=6):
    """Sharp-crested mountain noise, 0..1."""
    s, amp, tot, w = 0.0, 0.5, 0.0, 1.0
    for k in range(octaves):
        r = 1.0 - abs(2.0 * _vn(x + 17.3 * k, y - 9.1 * k) - 1.0)
        r *= r
        s += r * amp * w
        tot += amp
        w = max(0.0, min(1.0, r * 1.6))
        x, y, amp = x * 2.03, y * 2.03, amp * 0.5
    return s / tot


RANGE_Y = (1250.0, 2900.0)     # the snow range stands between these


def snow_range(x, y):
    """Height of the far snow peaks: one dominant massif, lower shoulders, sharp ridges."""
    u = (y - RANGE_Y[0]) / (RANGE_Y[1] - RANGE_Y[0])
    if u <= 0 or u >= 1:
        return 0.0
    wall = math.sin(math.pi * min(1.0, u * 1.05)) ** 0.8
    massif = 0.55 + 0.45 * math.exp(-((x + 120) / 420.0) ** 2) + 0.18 * math.exp(-((x - 820) / 260.0) ** 2) + 0.15 * math.exp(-((x + 1000) / 260.0) ** 2)
    return 980.0 * wall * massif * (0.28 + 0.95 * ridged(x / 520.0 + 3.1, y / 520.0))


class Terrain:
    def __init__(self, ground, props=()):
        self.g = ground or {}
        self.on = self.g.get("kind") == "mountains"
        self.crest = float(self.g.get("crest", 150))
        self.paths = {}
        self.pads, self.cell = [], {}
        if not self.on:
            for i, P in enumerate(props):
                if P.get("kind") in KINDS_PATH:
                    self.paths[P.get("id", f"railpath{i}")] = build_path(P, lambda x, y: 0.0)
            return
        for i, P in enumerate(props):
            if P.get("kind") in KINDS_PATH:
                self.paths[P.get("id", f"railpath{i}")] = build_path(P, self.raw)
            r = P.get("pad")
            if r:
                x, y = P["pos"][:2]
                self.pads.append((x, y, float(r), self.raw(x, y)))
        for p in self.paths.values():
            if p["pad"]:
                self.pads.append(p["pad"])
        self.segs = [s for p in self.paths.values() for s in p["segs"]]
        # coarse buckets so a height lookup only tests nearby track
        self.cell = {}
        for s in self.segs:
            (x0, y0, _), (x1, y1, _) = s
            for cx in range(int(min(x0, x1) - 22) // 40, int(max(x0, x1) + 22) // 40 + 1):
                for cy in range(int(min(y0, y1) - 22) // 40, int(max(y0, y1) + 22) // 40 + 1):
                    self.cell.setdefault((cx, cy), []).append(s)

    def raw(self, x, y):
        """The natural hillside, before tracks and building pads are cut into it."""
        spur = _n(x, y)
        c = self.crest * (1.0 + 0.16 * math.sin(x * 0.006 + 1.0) + 0.05 * spur)
        up = sm(y, -300, 150)
        down = 1.0 - 0.95 * sm(y, 185, 560)
        return c * up * down + 5.0 * spur * up

    def height(self, x, y):
        h = self.raw(x, y)
        for px, py, r, z in self.pads:
            d = math.hypot(x - px, y - py)
            if d < r * 1.7:
                h += (z - h) * (1.0 - sm(d, r, r * 1.7))
        best = None
        for (x0, y0, z0), (x1, y1, z1) in self.cell.get((int(x // 40), int(y // 40)), ()):
            dx, dy = x1 - x0, y1 - y0
            L2 = dx * dx + dy * dy or 1.0
            t = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / L2))
            d = math.hypot(x - x0 - dx * t, y - y0 - dy * t)
            if best is None or d < best[0] - 0.05:
                best = (d, z0 + (z1 - z0) * t)
        if best and best[0] < 17.0:
            h += (best[1] - 0.25 - h) * (1.0 - sm(best[0], 3.6, 17.0))
        return h

    def near_track(self, x, y, d=6.0):
        for (x0, y0, _), (x1, y1, _) in (self.cell.get((int(x // 40), int(y // 40)), ()) if self.on else ()):
            dx, dy = x1 - x0, y1 - y0
            t = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / (dx * dx + dy * dy or 1.0)))
            if math.hypot(x - x0 - dx * t, y - y0 - dy * t) < d:
                return True
        return False

    def hidden(self, cam, p, skip=3.0):
        """True when the hillside stands between the camera and p."""
        if not self.on:
            return False
        d = math.dist(cam, p)
        n = max(8, int(d / 3))
        for k in range(1, n):
            f = k / n
            if d * (1 - f) < skip:
                break
            x, y, z = (cam[i] + (p[i] - cam[i]) * f for i in range(3))
            if self.height(x, y) > z + 0.3:
                return True
        return False


# ------------------------------------------------------------------------------ paths
def _densify(pts, step=2.0):
    out = [tuple(pts[0])]
    for a, b in zip(pts, pts[1:]):
        n = max(1, int(math.dist(a[:2], b[:2]) / step))
        out += [tuple(a[i] + (b[i] - a[i]) * k / n for i in range(3)) for k in range(1, n + 1)]
    return out


def _round(pts, n=3):
    for _ in range(n):
        q = [pts[0]]
        for a, b in zip(pts, pts[1:]):
            q += [tuple(a[i] * 0.75 + b[i] * 0.25 for i in range(3)), tuple(a[i] * 0.25 + b[i] * 0.75 for i in range(3))]
        pts = q + [pts[-1]]
    return pts


def build_path(P, ground):
    """-> {"legs": [[(x,y,z)...]], "segs": benched segments, "bridge": [...], "pad": (x,y,r,z)|None, "centre": (x,y,z), "r": radius}"""
    x0, y0 = P["pos"][:2]
    shape = P.get("shape", "line")
    pad, bridge = None, []
    if shape == "zigzag":
        # a Z on the hillside: each leg climbs and runs on into a dead-end tail, where the train reverses into the next leg
        W, D, n, tail = float(P.get("w", 90)), float(P.get("rise_y", 22)), int(P.get("legs", 3)), 26.0
        base = ground(x0, y0 - D * n / 2)
        top = ground(x0, y0 + D * n / 2)
        dz = (top - base) / n
        legs = []
        for k in range(n):
            s = 1 if k % 2 == 0 else -1
            ya, yb, za, zb = y0 - D * n / 2 + D * k, y0 - D * n / 2 + D * (k + 1), base + dz * k, base + dz * (k + 1)
            A, T = (x0 - s * W / 2, ya, za), (x0 + s * W / 2, yb, zb)
            E0, E1 = (A[0] - s * tail, ya, za), (T[0] + s * tail, yb, zb)
            legs.append(_densify(_round([E0, A, T, E1])))
    elif shape == "loop":
        R, rise = float(P.get("r", 24)), float(P.get("rise", 7.5))
        a0, sweep = math.radians(-130), math.radians(280)
        z0 = ground(x0, y0)
        pad = (x0, y0, R + 10, z0)
        ring = [(x0 + R * math.cos(a0 + sweep * k / 60), y0 + R * math.sin(a0 + sweep * k / 60), z0 + rise * (0.12 + 0.88 * k / 60)) for k in range(61)]
        ta = (-math.sin(a0), math.cos(a0))
        a1 = a0 + sweep
        tb = (-math.sin(a1), math.cos(a1))
        lead = [(ring[0][0] - ta[0] * d, ring[0][1] - ta[1] * d, z0 + rise * 0.12 * (1 - d / 70)) for d in (70, 40, 15)]
        out = [(ring[-1][0] + tb[0] * d, ring[-1][1] + tb[1] * d, z0 + rise) for d in (10, 30, 60)]
        pts = _densify(lead + ring + out)
        legs = [pts]
        # where the upper track passes over the lower one
        lo, hi = pts[:len(pts) // 3], pts[len(pts) * 2 // 3:]
        cross = min(((math.dist(a[:2], b[:2]), a, b) for a in lo for b in hi), key=lambda q: q[0])
        bridge = [p for p in hi if math.dist(p[:2], cross[2][:2]) < 9.0]
    else:
        pts = [(x0 + a, y0 + b) for a, b in P.get("points") or [(-float(P.get("length", 120)) / 2, 0), (float(P.get("length", 120)) / 2, 0)]]
        zs = [ground(x0, y0)] * len(pts) if P.get("level", True) else [ground(x, y) for x, y in pts]
        legs = [_densify(_round([(x, y, z) for (x, y), z in zip(pts, zs)]))]
    br = set(bridge)
    segs = [(a, b) for leg in legs for a, b in zip(leg[::4], leg[4::4] + ([leg[-1]] if (len(leg) - 1) % 4 else [])) if a not in br and b not in br]
    allp = [p for leg in legs for p in leg]
    if shape == "loop":
        centre = (x0, y0, z0 + rise / 2)
        rad = R
    else:
        centre = tuple((min(p[i] for p in allp) + max(p[i] for p in allp)) / 2 for i in range(3))
        rad = max(math.dist(centre[:2], p[:2]) for p in allp)
    return {"shape": shape, "legs": legs, "segs": segs, "bridge": bridge, "pad": pad, "centre": centre, "r": rad}


def length(leg):
    return sum(math.dist(a, b) for a, b in zip(leg, leg[1:]))


def at(leg, d):
    """Point and unit heading `d` along a leg (clamped to its ends)."""
    d = max(0.0, d)
    for a, b in zip(leg, leg[1:]):
        L = math.dist(a, b) or 1e-6
        if d <= L or b is leg[-1]:
            f = min(1.0, d / L)
            return tuple(a[i] + (b[i] - a[i]) * f for i in range(3)), tuple((b[i] - a[i]) / L for i in range(3))
        d -= L
    return leg[-1], (1.0, 0.0, 0.0)


def train_state(P, path, f):
    """Distance of the locomotive along its leg at run progress f (0..1): (leg index, metres, reversed?)."""
    runs = P["run"].get("legs") or [{"leg": P["run"].get("leg", 0), "s": P["run"].get("s", [0.2, 0.8])}]
    f = max(0.0, min(0.99999, f)) * len(runs)
    r = runs[int(f)]
    leg = path["legs"][r["leg"]]
    s = r["s"][0] + (r["s"][1] - r["s"][0]) * (f - int(f))
    return r["leg"], s * length(leg), bool(r.get("reverse"))


def train_pos(P, path, f):
    k, d, _ = train_state(P, path, f)
    return at(path["legs"][k], d)[0]
