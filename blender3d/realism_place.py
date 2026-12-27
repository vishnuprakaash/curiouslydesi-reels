"""Make a Blender scene of a REAL place look like that place (Dec 27 2026). Free data only; pack made by placeref.py.

Used from scene.py / engine.py when a pack exists (env PLACE_DIR, or `blender.place.dir` in an engine spec):

  import realism_place
  P = realism_place.load(dir, unit_m=10)       # None when there is no pack: the scene is then untouched
  ground = P.wrap_ground(ground)                # real elevation (rotated so the river runs along y) away from the hero object
  ... build the terrain ...
  P.recolor(terrain_obj)                        # per-face colours from Sentinel-2, or from the photo palette when no satellite
  ... realism.apply(...) with look = P.look()   # haze colour from the photos
  P.backdrop(S, bpy, ...)                       # a real photograph as the far horizon

What each step uses: elevation = AWS Terrain Tiles (public), colour = Sentinel-2 cloudless (CC BY 4.0), sky/haze/rock colours and the
far horizon = Wikimedia Commons photographs (CC0 / PD / CC BY / CC BY-SA, credits in credits.txt).
"""
import json
import math
import os

import numpy as np
from PIL import Image


def _smooth(x, a, b):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def _lin(c):
    c = np.asarray(c, dtype=np.float64)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


class Place:
    def __init__(self, d, unit_m, datum="river"):
        self.dir, self.u, self.datum = d, float(unit_m), datum
        self.meta = json.load(open(os.path.join(d, "place.json")))
        self.pal = self.meta.get("palette")
        self.dem = np.load(os.path.join(d, "dem.npy")) if os.path.exists(os.path.join(d, "dem.npy")) else None
        self.sat = np.asarray(Image.open(os.path.join(d, "sat.jpg")).convert("RGB")) if os.path.exists(os.path.join(d, "sat.jpg")) else None
        if self.dem is not None:
            self._frame()

    # ---- frame: where the river is, which way it runs, how high it sits
    def _frame(self):
        n = self.dem.shape[0]
        self.mpp = self.meta["half_m"] * 2 / n
        c = n // 2
        if self.datum == "centre":    # a station, a town, a temple: heights relative to the spot itself, no river axis
            self.cx = self.cy = c
            self.river = float(self.dem[c, c])
            self.theta = math.pi / 2
            return
        r = int(600 / self.mpp)
        win = self.dem[c - r:c + r, c - r:c + r]
        iy, ix = np.unravel_index(np.argmin(win), win.shape)
        self.cx, self.cy = c - r + ix, c - r + iy            # the river's lowest point near the given coordinates = the hero object
        self.river = float(self.dem[self.cy, self.cx])
        R = int(1500 / self.mpp)
        y0, x0 = max(self.cy - R, 0), max(self.cx - R, 0)
        sub = self.dem[y0:self.cy + R, x0:self.cx + R]
        ys, xs = np.nonzero(sub < self.river + 45)
        xs, ys = xs + x0 - self.cx, ys + y0 - self.cy
        if len(xs) > 10:
            cov = np.cov(np.stack([xs, ys]))
            w, v = np.linalg.eigh(cov)
            ax = v[:, 1]                                   # river direction in pixel space (x east, y south)
            self.theta = math.atan2(ax[1], ax[0])
        else:
            self.theta = math.pi / 2
        print(f"place frame: river {self.river:.0f} m, direction {math.degrees(self.theta):.0f} deg, dem {self.dem.shape}", flush=True)

    def _px(self, x_u, y_u):
        """Scene point (x across the river, y along it, in scene units) -> pixel (col, row) in the north-up grids."""
        x, y = x_u * self.u / self.mpp, y_u * self.u / self.mpp
        ca, sa = math.cos(self.theta), math.sin(self.theta)
        # scene +y runs along the river axis, scene +x is its right-hand side
        px = self.cx + y * ca - x * sa
        py = self.cy + y * sa + x * ca
        return px, py

    def _bil(self, arr, px, py):
        h, w = arr.shape[:2]
        px = min(max(px, 0), w - 1.001)
        py = min(max(py, 0), h - 1.001)
        i, j = int(px), int(py)
        fx, fy = px - i, py - j
        a = arr[j, i] * (1 - fx) + arr[j, i + 1] * fx
        b = arr[j + 1, i] * (1 - fx) + arr[j + 1, i + 1] * fx
        return a * (1 - fy) + b * fy

    def elev_rel(self, x_u, y_u):
        """Real height above the river at the hero object, in scene units."""
        px, py = self._px(x_u, y_u)
        return (float(self._bil(self.dem, px, py)) - self.river) / self.u

    def wrap_ground(self, fn, near=25.0, far=60.0, detail=0.35):
        """Keep the hand-fitted ground near the hero object (the bridge sits in it), real elevation further out. `near`/`far` in scene units."""
        if self.dem is None:
            return fn
        s = 10.0 / self.u

        def g(x, y):
            base = fn(x, y)
            r = math.hypot(x, y)
            w = _smooth(r, near * s, far * s)
            if w <= 0:
                return base
            real = max(self.elev_rel(x, y), 0.0)
            d = detail * s * (math.sin(x * 0.9 + y * 0.35) * math.cos(y * 0.6 - x * 0.2) + 0.5 * math.sin(y * 1.7 + x * 0.5)) * min(1.0, real / 3)
            return base * (1 - w) + (real + d) * w
        return g

    # ---- colour
    def recolor(self, obj, mix=0.8, hero_r=22.0):
        """Per-face colours ("Col") from the satellite image (or the photo palette when there is none)."""
        me = obj.data
        ca = me.attributes["Col"].data
        n = 0
        for p in me.polygons:
            c = p.center
            old = np.array(ca[p.index].color[:3])
            if self.sat is not None:
                px, py = self._px(c.x, c.y)
                rgb = self._bil(self.sat.astype(np.float64) / 255.0, px, py)
                new = _lin(rgb)
                new = np.clip(new * 1.15, 0, 1)             # satellite albedo is flat-lit, a little lift for a sun-lit render
                w = mix * _smooth(math.hypot(c.x, c.y), hero_r * 10 / self.u, hero_r * 2 * 10 / self.u)
            elif self.pal:
                g = _lin(self.pal["ground"])
                rk = _lin(self.pal["rock"])
                k = 0.5 + 0.5 * math.tanh((c.z * self.u / 10 - 25) / 25)  # low = ground colour, high = rock
                new = g * (1 - k) + rk * k
                w = 0.5
            else:
                continue
            res = old * (1 - w) + new * w
            ca[p.index].color = (*res, 1.0)
            n += 1
        print(f"recolored {n} faces from {'satellite' if self.sat is not None else 'photo palette'}", flush=True)

    def look(self):
        """Extra keys for realism.apply(look=...)."""
        if not self.pal:
            return {}
        return {"haze_rgb": [float(x) for x in _lin(self.pal["haze"])]}

    # ---- the far horizon: a real photograph
    def backdrop(self, S, bpy, y_u=520.0, width_u=1300.0, strength=3.5, photo=None, flip=False, z0=-20.0):
        f = photo or os.path.join(self.dir, "backdrop.png")
        if not os.path.exists(f):
            return None
        im = Image.open(f).convert("RGB")
        top = im.crop((0, 0, im.width, int(im.height * 0.62)))  # the upper part: sky and mountains
        if flip:
            top = top.transpose(Image.FLIP_LEFT_RIGHT)
        # soft top edge so the photo's sky melts into the scene's own sky
        a = np.asarray(top).astype(np.float32)
        h = a.shape[0]
        wd = a.shape[1]
        fade = np.clip(np.arange(h) / (h * 0.22), 0, 1)[:, None, None]                       # soft top
        side = np.clip(np.minimum(np.arange(wd), wd - 1 - np.arange(wd)) / (wd * 0.14), 0, 1)[None, :, None]  # soft left and right
        rgba = np.concatenate([a, 255 * fade * side], axis=2).astype(np.uint8)
        tmp = os.path.join(self.dir, "backdrop_rgba.png")
        Image.fromarray(rgba, "RGBA").save(tmp)
        img = bpy.data.images.load(tmp)
        img.colorspace_settings.name = "sRGB"
        hh = width_u * top.height / top.width
        me = bpy.data.meshes.new("backdrop")
        me.from_pydata([(-width_u / 2, y_u, z0), (width_u / 2, y_u, z0), (width_u / 2, y_u, z0 + hh), (-width_u / 2, y_u, z0 + hh)], [], [(0, 1, 2, 3)])
        uv = me.uv_layers.new(name="uv")
        for loop, (u, v) in zip(me.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
            uv.data[loop.index].uv = (u, v)
        o = bpy.data.objects.new("backdrop", me)
        S.collection.objects.link(o)
        m = bpy.data.materials.new("backdrop_m")
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        tx = nt.nodes.new("ShaderNodeTexImage")
        tx.image = img
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Strength"].default_value = strength
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mx = nt.nodes.new("ShaderNodeMixShader")
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(tx.outputs["Color"], em.inputs["Color"])
        nt.links.new(tx.outputs["Alpha"], mx.inputs["Fac"])
        nt.links.new(tr.outputs[0], mx.inputs[1])
        nt.links.new(em.outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], out.inputs["Surface"])
        o.data.materials.append(m)
        o.visible_shadow = False
        for cam in [c for c in bpy.data.objects if c.type == "CAMERA"]:
            cam.data.clip_end = max(cam.data.clip_end, y_u * 3)
        print("backdrop placed:", os.path.basename(f), flush=True)
        return o


def load(d, unit_m=10, datum="river"):
    if not d or not os.path.exists(os.path.join(d, "place.json")):
        return None
    try:
        return Place(d, unit_m, datum)
    except Exception as e:
        print("place pack unusable:", e, flush=True)
        return None
