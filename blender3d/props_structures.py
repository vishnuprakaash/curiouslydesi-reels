"""Buildings and stations that read as buildings and stations (Jan 1 2027, Vishnu: the Mumbai towers and railway stations were plain
blocks). Generic for any topic, not one city: every structure is built from the features real ones share.

Building ("building" and each tower of "skyline"):
  mass + setbacks and a crown, a slab/floor band every storey, a window in every bay on every storey (recessed dark glass with a frame,
  some warm-lit), balconies with railings and air-conditioner boxes on residential styles, a parapet and rooftop plant (tank, lift
  room, mast), a ground-floor plinth with an entrance. Style: "residential" | "office" | "tower" (glass curtain wall) | "heritage".
Station ("station"): platform with tactile edge strip and a painted line, station building with arched entrance, window bays, name
  board and a clock, a canopy on columns with roof beams, a footbridge with stair towers and a roof, benches, bins, lamp posts,
  name boards on posts, a shelter. `name` sets the boards; `tracks` are still their own prop.
All of it is batched into a few meshes per structure (one per material), so a 30-tower skyline costs seconds, not minutes.
Every material is a detail class (detail.py): facades have seams, streaks and stains; metal is brushed and rusty; glass reflects.
"""
import math
import random

import bmesh


def register(G):
    bpy, S, M, MM, glow, box, cyl, KINDS = (G[k] for k in ("bpy", "S", "M", "MM", "glow", "box", "cyl", "KINDS"))
    text3d = G["text3d"]

    class Batch:
        """Many cuboids in one mesh per material."""
        def __init__(self, parent):
            self.parent, self.parts = parent, {}

        def add(self, mat, cx, cy, cz, sx, sy, sz):
            key = mat if isinstance(mat, str) else tuple(mat)
            self.parts.setdefault(key, []).append((cx, cy, cz, sx, sy, sz))

        def build(self):
            for key, items in self.parts.items():
                bm = bmesh.new()
                for cx, cy, cz, sx, sy, sz in items:
                    r = bmesh.ops.create_cube(bm, size=1.0)
                    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=r["verts"])
                    bmesh.ops.translate(bm, vec=(cx, cy, cz), verts=r["verts"])
                me = bpy.data.meshes.new("batch")
                bm.to_mesh(me)
                bm.free()
                o = bpy.data.objects.new("batch", me)
                S.collection.objects.link(o)
                me.materials.append(MM(key))
                o.parent = self.parent
            self.parts = {}

    # ------------------------------------------------------------------ materials
    def win_mat(lit=False):
        return glow((1.0, 0.78, 0.45), 0.9) if lit else M((0.07, 0.11, 0.15), rough=0.05, kind="glass")

    TINTS = {
        "residential": [(0.80, 0.72, 0.58), (0.70, 0.58, 0.50), (0.85, 0.82, 0.74), (0.62, 0.66, 0.60), (0.78, 0.60, 0.48)],
        "office": [(0.62, 0.66, 0.70), (0.74, 0.74, 0.72), (0.55, 0.60, 0.66), (0.80, 0.80, 0.78)],
        "tower": [(0.35, 0.50, 0.60), (0.42, 0.56, 0.62), (0.50, 0.58, 0.64), (0.30, 0.42, 0.52)],
        "heritage": [(0.80, 0.66, 0.45), (0.72, 0.52, 0.40), (0.85, 0.78, 0.62)],
    }

    # ------------------------------------------------------------------ one building
    def building(parent, x, y, w, d, h, style, rnd, fh=3.4, lit=0.07, tint=None, z0=0.0):
        B = Batch(parent)
        tint = tint or rnd.choice(TINTS.get(style, TINTS["office"]))
        wall = M(tint, rough=0.85, kind="masonry")
        band = M(tuple(c * 0.86 for c in tint), rough=0.9, kind="masonry")
        frame = M((0.22, 0.22, 0.24), rough=0.5, kind="metal")
        tiers = [(w, d, h)]
        if h > 50 and style != "heritage":                    # setbacks: the tower steps in as it rises
            tiers = [(w, d, h * 0.62), (w * 0.78, d * 0.8, h * 0.28), (w * 0.52, d * 0.55, h * 0.10)]
        z = z0
        plant_top = z0
        for ti, (tw, td, th) in enumerate(tiers):
            nfl = max(2, int(th / fh))
            th = nfl * fh
            B.add(wall_key(tint), x, y, z + th / 2, tw, td, th)
            bays = max(1, int(tw / (2.6 if style != "tower" else 1.9)))
            baysd = max(1, int(td / 2.6))
            bw = tw / bays
            bd = td / baysd
            for f in range(nfl):
                zf = z + f * fh
                B.add(band_key(tint), x, y, zf + 0.12, tw + 0.5, td + 0.5, 0.26)          # slab edge / floor band
                if f == 0 and ti == 0:
                    continue                                                                  # plinth: entrance instead of windows
                for side in (-1, 1):
                    for k in range(bays):
                        cx = x - tw / 2 + bw * (k + 0.5)
                        lit_ = rnd.random() < lit
                        gw, gh = (bw * 0.86, fh * 0.62) if style == "tower" else (bw * 0.52, fh * 0.5)
                        if style == "tower":
                            gh = fh * 0.58
                        cy = y + side * (td / 2 + 0.02)
                        B.add(("lit" if lit_ else "win"), cx, cy, zf + fh * 0.58, gw, 0.18, gh)
                        B.add("frame", cx, y + side * (td / 2 + 0.07), zf + fh * 0.58 - gh / 2 - 0.05, gw + 0.3, 0.16, 0.12)   # sill
                        if style == "residential" and f > 0 and rnd.random() < 0.34:
                            B.add("rail", cx, y + side * (td / 2 + 0.9), zf + 0.75, bw * 0.85, 0.08, 1.1)        # balcony railing
                            B.add(band_key(tint), cx, y + side * (td / 2 + 0.45), zf + 0.3, bw * 0.85, 1.0, 0.16)  # balcony slab
                        elif style in ("residential", "heritage") and rnd.random() < 0.18:
                            B.add("ac", cx + gw * 0.3, y + side * (td / 2 + 0.35), zf + 0.45, 0.8, 0.5, 0.55)     # AC box
                    for k in range(baysd):
                        cy = y - td / 2 + bd * (k + 0.5)
                        lit_ = rnd.random() < lit
                        B.add(("lit" if lit_ else "win"), x + side * (tw / 2 + 0.02), cy, zf + fh * 0.58, 0.18, bd * 0.5, fh * 0.5)
            z += th
            plant_top = z
        # ground plinth and entrance
        B.add("plinth", x, y, z0 + 0.5, w + 0.8, d + 0.8, 1.0)
        B.add("frame", x, y - d / 2 - 0.05, z0 + 1.7, min(4.0, w * 0.3), 0.25, 2.5)
        B.add("win", x, y - d / 2 - 0.0, z0 + 1.6, min(3.4, w * 0.26), 0.3, 2.2)
        # parapet and rooftop plant
        tw, td, _ = tiers[-1]
        B.add(band_key(tint), x, y, plant_top + 0.5, tw + 0.3, td + 0.3, 1.0)
        B.add("roof", x, y, plant_top + 0.25, tw - 0.6, td - 0.6, 0.6)
        for _ in range(rnd.randint(1, 3)):
            B.add("plant", x + rnd.uniform(-tw * 0.3, tw * 0.3), y + rnd.uniform(-td * 0.3, td * 0.3), plant_top + 1.6,
                  rnd.uniform(1.6, 3.4), rnd.uniform(1.6, 3.0), rnd.uniform(1.4, 2.4))
        B.build()
        if rnd.random() < 0.7:
            cyl((x + tw * 0.25, y + td * 0.2, plant_top + 2.6), 1.3, 2.4, M((0.55, 0.48, 0.4), rough=0.7, kind="paint"), parent=parent, verts=10)  # water tank
        if h > 70 and style != "heritage":
            cyl((x, y, plant_top + 7), 0.25, 13, "steel", parent=parent, verts=6)
        return plant_top

    # the batch keys are material names; map them to real materials once per structure
    KEYS = {}

    def wall_key(tint):
        k = ("wall",) + tuple(round(c, 3) for c in tint)
        KEYS[k] = M(tint, rough=0.85, kind="masonry")
        return k

    def band_key(tint):
        k = ("band",) + tuple(round(c, 3) for c in tint)
        KEYS[k] = M(tuple(c * 0.86 for c in tint), rough=0.9, kind="masonry")
        return k

    STATIC = {
        "win": lambda: win_mat(False), "lit": lambda: win_mat(True),
        "frame": lambda: M((0.22, 0.22, 0.24), rough=0.5, kind="metal"),
        "rail": lambda: M((0.18, 0.2, 0.22), rough=0.5, metal=0.6),
        "ac": lambda: M((0.82, 0.84, 0.86), rough=0.5, kind="paint"),
        "plinth": lambda: M((0.5, 0.48, 0.45), rough=0.9, kind="masonry"),
        "roof": lambda: M((0.4, 0.4, 0.42), rough=0.9, kind="masonry"),
        "plant": lambda: M((0.6, 0.6, 0.58), rough=0.8, kind="paint"),
        "steel": lambda: M("steel", metal=0.8, rough=0.35),
    }
    _mm_orig = MM

    def MM2(m):
        if isinstance(m, str) and m in STATIC:
            return STATIC[m]()
        if isinstance(m, tuple) and m and m[0] in ("wall", "band"):
            return KEYS[m]
        return _mm_orig(m)

    MM = MM2                                                    # Batch.build() resolves keys through this

    def p_building(P, parent):
        rnd = random.Random(int(P.get("seed", 11)))
        w, d, h = float(P.get("w", 14)), float(P.get("d", 12)), float(P.get("h", 20))
        col = P.get("color")
        tint = tuple(col) if isinstance(col, (list, tuple)) else None
        building(parent, 0, 0, w, d, h, P.get("style", "residential" if h < 45 else "office"), rnd, tint=tint)

    def p_skyline(P, parent):
        rnd = random.Random(int(P.get("seed", 5)))
        w, n = float(P.get("w", 260)), int(P.get("n", 26))
        for i in range(n):
            x = -w / 2 + w * (i + rnd.uniform(0.0, 0.8)) / n
            tall = i % 3 != 0
            h = (rnd.choice((45, 60, 80, 105, 130)) if tall else rnd.choice((14, 20, 26, 34))) * rnd.uniform(0.85, 1.15) * (1.3 - 0.5 * abs(x) / w)
            y = rnd.uniform(10, 40) if tall else rnd.uniform(-20, 0)
            bw, bd = (rnd.uniform(14, 22) if tall else rnd.uniform(14, 26)), rnd.uniform(12, 18)
            style = rnd.choice(("tower", "office")) if tall and h > 80 else rnd.choice(("residential", "residential", "office", "heritage")) if not tall else rnd.choice(("residential", "office"))
            building(parent, x, y, bw, bd, h, style, rnd)
        for k in range(24):                                       # street trees at the foot
            tm_ = G["tree_mesh"](rnd.randint(1, 6), "round", 500, 1.0)
            if True:
                o = bpy.data.objects.new("tree", tm_)
                S.collection.objects.link(o)
                o.parent = parent
                o.location = (rnd.uniform(-w / 2, w / 2), rnd.uniform(-34, -26), 0)
                o.scale = (1.2,) * 3
        box((0, -30, 0.2), (w * 1.05, 10, 0.4), "road", parent=parent)
        for k in range(int(w // 24)):                           # street lamps
            x = -w / 2 + k * 24 + 6
            cyl((x, -25.2, 3.0), 0.12, 6, "steel", parent=parent, verts=6)
            box((x, -25.7, 6.0), (0.3, 1.4, 0.15), "steel", parent=parent)

    # ------------------------------------------------------------------ station
    def p_station(P, parent):
        L = float(P.get("length", 100))
        name = str(P.get("name", "")).upper()
        rnd = random.Random(int(P.get("seed", 3)))
        B = Batch(parent)
        col = P.get("color", "white")
        ptop = 1.2
        # platform: slab, painted line and tactile strip at the edge, edge coping
        B.add("plinth", 0, 6.0, 0.6, L, 7.0, 1.2)
        B.add("yellowline", 0, 3.4, ptop + 0.02, L, 0.3, 0.05)
        B.add("tactile", 0, 3.1, ptop + 0.02, L, 0.6, 0.05)
        B.add("coping", 0, 2.45, ptop - 0.05, L, 0.2, 0.3)
        # station building behind the platform: mass, window bays, arched entrance, name band
        bx, bw, bd, bh = -L * 0.18, L * 0.36, 7.0, 6.4
        tint = (0.88, 0.85, 0.78) if col == "white" else (0.7, 0.6, 0.5)
        B.add(("wall",) + tuple(tint), bx, 12.0, bh / 2, bw, bd, bh)
        KEYS[("wall",) + tuple(tint)] = M(tint, rough=0.85, kind="masonry")
        B.add("roofred", bx, 12.0, bh + 0.35, bw + 1.2, bd + 1.6, 0.7)
        nb = max(4, int(bw / 4.2))
        for i in range(nb):
            cx = bx - bw / 2 + bw / nb * (i + 0.5)
            for zz in (1.7, 4.3):
                B.add("win", cx, 12.0 - bd / 2 - 0.02, zz + 1.2 * (zz > 3), 1.5, 0.2, 1.8)
                B.add("frame", cx, 12.0 - bd / 2 - 0.08, zz + 1.2 * (zz > 3) - 1.0, 1.9, 0.18, 0.14)
            B.add("frame", cx, 12.0 - bd / 2 - 0.12, 4.4, 0.16, 0.16, 5.8)             # pilaster between bays
        B.add("door", bx, 12.0 - bd / 2 - 0.03, 1.5, 3.2, 0.3, 3.0)                    # entrance
        B.add("frame", bx, 12.0 - bd / 2 - 0.2, 3.4, 4.2, 0.3, 0.3)                    # lintel/porch
        # canopy over the platform on columns with roof beams
        cz = 5.0
        cx0, cx1 = -L * 0.34, L * 0.46
        B.add("canopy", (cx0 + cx1) / 2, 6.0, cz + 0.25, cx1 - cx0, 6.4, 0.2)
        B.add("canopy", (cx0 + cx1) / 2, 2.6, cz + 0.05, cx1 - cx0, 0.3, 0.5)         # fascia
        ncol = int((cx1 - cx0) / 7.5)
        for i in range(ncol + 1):
            cx = cx0 + (cx1 - cx0) * i / ncol
            B.add("steelcol", cx, 3.6, (cz + ptop) / 2, 0.4, 0.4, cz - ptop)
            B.add("steelcol", cx, 6.0, cz - 0.35, 0.22, 6.2, 0.5)                     # cross beam
            B.add("steelcol", cx, 8.4, (cz + ptop) / 2, 0.3, 0.3, cz - ptop)
        # footbridge: two stair towers and a covered span across (over the tracks, y -8..3)
        fx = L * 0.12
        fz = 7.6
        B.add("steelcol", fx, -9.0, fz / 2, 2.6, 2.6, fz)
        B.add("steelcol", fx, 8.6, fz / 2, 2.6, 2.6, fz)
        B.add("steelcol", fx, -0.2, fz, 2.6, 19.0, 0.35)
        B.add("rail", fx - 1.3, -0.2, fz + 0.7, 0.08, 19.0, 1.1)
        B.add("rail", fx + 1.3, -0.2, fz + 0.7, 0.08, 19.0, 1.1)
        B.add("canopy", fx, -0.2, fz + 2.6, 3.4, 19.4, 0.18)
        for s in (-1, 1):
            for yy in (-9.6, 9.0):
                B.add("steelcol", fx + s * 1.3, yy, fz + 1.3, 0.14, 0.14, 2.6)
        # furniture: benches and bins along the platform, lamp posts, a shelter
        for i in range(int(L // 18)):
            bx_ = -L / 2 + 9 + i * 18
            B.add("bench", bx_, 7.4, ptop + 0.45, 2.2, 0.5, 0.08)
            B.add("bench", bx_, 7.65, ptop + 0.8, 2.2, 0.08, 0.5)
            for s in (-0.9, 0.9):
                B.add("steelcol", bx_ + s, 7.4, ptop + 0.22, 0.08, 0.4, 0.44)
            B.add("bin", bx_ + 3.4, 7.6, ptop + 0.4, 0.5, 0.5, 0.8)
        for i in range(int(L // 14) + 1):
            lx = -L / 2 + 4 + i * 14
            B.add("steelcol", lx, 8.8, ptop + 2.0, 0.14, 0.14, 4.0)
            B.add("lamp", lx, 8.8, ptop + 4.05, 0.7, 0.3, 0.1)
        B.build()
        # name boards on posts, station clock, big name on the building
        for i, px in enumerate((-L * 0.3, L * 0.32)):
            box((px, 3.9, ptop + 1.4), (0.12, 0.12, 2.8), "steel", parent=parent)
            box((px, 3.9, ptop + 3.0), (5.0, 0.16, 0.9), "blue", parent=parent)
            if name:
                text3d(name, 0.55, "white", loc=(px, 3.78, ptop + 3.0), parent=parent)
        if name:
            box((bx, 12.0 - bd / 2 - 0.25, bh - 0.6), (min(bw * 0.8, 1.0 * len(name) + 3), 0.25, 1.1), "blue", parent=parent)
            text3d(name, 0.8, "white", loc=(bx, 12.0 - bd / 2 - 0.4, bh - 0.6), parent=parent)
        cl = cyl((bx + bw * 0.34, 12.0 - bd / 2 - 0.3, bh - 2.4), 0.9, 0.2, "white", rot=(math.pi / 2, 0, 0), parent=parent, verts=24)
        for ang, ln in ((0.5, 0.6), (2.6, 0.8)):
            box((bx + bw * 0.34 + math.sin(ang) * ln / 2, 12.0 - bd / 2 - 0.45, bh - 2.4 + math.cos(ang) * ln / 2), (0.08, 0.08, ln), "dark", parent=parent)

    for key, mat in (("yellowline", lambda: M("yellow", rough=0.7, kind="paint")), ("tactile", lambda: M((0.85, 0.7, 0.15), rough=0.95, kind="masonry")),
                     ("coping", lambda: M((0.7, 0.68, 0.64), rough=0.85, kind="masonry")), ("roofred", lambda: M("red", rough=0.7, kind="paint")),
                     ("door", lambda: M("wood", rough=0.6)), ("canopy", lambda: M((0.78, 0.8, 0.82), rough=0.45, metal=0.5)),
                     ("steelcol", lambda: M((0.32, 0.34, 0.38), rough=0.45, metal=0.8)), ("bench", lambda: M("wood", rough=0.7)),
                     ("bin", lambda: M("green", rough=0.6, kind="paint")), ("lamp", lambda: glow((1.0, 0.95, 0.8), 3.0))):
        STATIC[key] = mat

    def p_lamp(P, parent):
        """A row of street lamps: pole, arm and a glowing head (the `lights` layer adds the light it gives). n, spacing (m), h (m), reach (m), color."""
        n, gap, h = int(P.get("n", 5)), float(P.get("spacing", 12.0)), float(P.get("h", 5.5))
        col = P.get("color", (1.0, 0.85, 0.55))
        for i in range(n):
            x = (i - (n - 1) / 2.0) * gap
            cyl((x, 0, h / 2), 0.09, h, M("dark", rough=0.5, metal=0.7, kind="metal"), parent=parent, verts=10)
            arm = float(P.get("reach", 2.2))       # the arm reaches out along local +y: turn the row (`rot`) so it points at the road
            box((x, arm / 2, h), (0.09, arm, 0.09), M("dark", rough=0.5, metal=0.7, kind="metal"), parent=parent)
            box((x, arm, h - 0.12), (0.3, 0.55, 0.12), M("dark", rough=0.5, kind="metal"), parent=parent)
            box((x, arm, h - 0.22), (0.22, 0.44, 0.08), glow(tuple(col), 7.0), parent=parent)

    KINDS.update({"building": p_building, "skyline": p_skyline, "station": p_station, "lamp": p_lamp})
