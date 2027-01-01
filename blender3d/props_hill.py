"""Props for a mountain railway and a hill town (Jan 1 2027). They exist because the Ghum reel used the city kit: skyscrapers for
Darjeeling, a modern train for "steam engine", a straight track for "zigzag" and "loop".

  railpath     narrow-gauge line that follows a path (terrain.py): shape "zigzag" (switchback Z), "loop" (spiral crossing over itself), "line"
  steamtrain   small saddle-tank steam engine (boiler, chimney, dome, cab, rods, smoke) with coaches, each car placed on the path
  hilltown     1-4 storey houses with pitched tin roofs stepped down the slope, balconies, no towers
  hillstation  small station: pitched tin roof, wooden awning, low platform, yellow name boards with black letters
  teagarden    rows of clipped tea bushes along the contour
  cloudsea     a layer of cloud lying in the valleys, below the line
  gauge        a measuring bar across the rails with end stops and a label
All procedural, in metres, no downloads. Every material is a detail class (detail.py).
"""
import math
import random

import bmesh
from mathutils import Matrix, Vector

import terrain


def register(G):
    bpy, S, M, MM, glow, KINDS, F, when, BL = (G[k] for k in ("bpy", "S", "M", "MM", "glow", "KINDS", "F", "when", "BL"))
    TERR, END, text3d, FPS = G["TERR"], G["END"], G["text3d"], G["FPS"]

    class Mesh:
        """Collects solids per material, then makes one object per material."""
        def __init__(self):
            self.bm = {}

        def _b(self, mat):
            return self.bm.setdefault(mat.name, (mat, bmesh.new()))[1]

        def box(self, mat, c, size, rz=0.0, m=None):
            b = self._b(mat)
            v = bmesh.ops.create_cube(b, size=1.0)["verts"]
            t = Matrix.Translation(c) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Diagonal((*size, 1))
            bmesh.ops.transform(b, matrix=(m @ t) if m else t, verts=v)

        def cyl(self, mat, c, r, h, axis="Z", r2=None, seg=20, m=None):
            b = self._b(mat)
            v = bmesh.ops.create_cone(b, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h)["verts"]
            rot = {"Z": Matrix.Identity(4), "X": Matrix.Rotation(math.pi / 2, 4, "Y"), "Y": Matrix.Rotation(math.pi / 2, 4, "X")}[axis]
            t = Matrix.Translation(c) @ rot
            bmesh.ops.transform(b, matrix=(m @ t) if m else t, verts=v)

        def ball(self, mat, c, r, m=None):
            b = self._b(mat)
            v = bmesh.ops.create_icosphere(b, subdivisions=2, radius=1.0)["verts"]
            r = r if isinstance(r, tuple) else (r, r, r)
            t = Matrix.Translation(c) @ Matrix.Diagonal((*r, 1))
            bmesh.ops.transform(b, matrix=(m @ t) if m else t, verts=v)

        def bank(self, mat, L, top, bot, z1, z0, m):
            """Ballast: a bank with sloping shoulders."""
            b = self._b(mat)
            v = [b.verts.new(m @ Vector((x, y, z))) for x in (-L / 2, L / 2) for y, z in ((-bot / 2, z0), (-top / 2, z1), (top / 2, z1), (bot / 2, z0))]
            for f in ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6)):
                b.faces.new([v[i] for i in f])

        def roof(self, mat, c, w, d, h, over=0.5, rz=0.0, m=None):
            """Pitched roof, ridge along x, with a thin eave. c = centre of its base."""
            b = self._b(mat)
            w, d = w / 2 + over, d / 2 + over
            pts = [(-w, -d, 0), (w, -d, 0), (w, d, 0), (-w, d, 0), (-w * 0.96, 0, h), (w * 0.96, 0, h),
                   (-w, -d, -0.14), (w, -d, -0.14), (w, d, -0.14), (-w, d, -0.14)]
            t = Matrix.Translation(c) @ Matrix.Rotation(rz, 4, "Z")
            t = (m @ t) if m else t
            v = [b.verts.new(t @ Vector(p)) for p in pts]
            for f in ((0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4), (6, 7, 1, 0), (7, 8, 2, 1), (8, 9, 3, 2), (9, 6, 0, 3), (9, 8, 7, 6)):
                b.faces.new([v[i] for i in f])

        def build(self, parent, name="part", smooth=()):
            out = []
            for mat, b in self.bm.values():
                bmesh.ops.recalc_face_normals(b, faces=b.faces)
                me = bpy.data.meshes.new(name)
                b.to_mesh(me)
                b.free()
                me.materials.append(mat)
                o = bpy.data.objects.new(name, me)
                S.collection.objects.link(o)
                o.parent = parent
                out.append(o)
            self.bm = {}
            return out

    def local(parent, p):
        return (p[0] - parent.location.x, p[1] - parent.location.y, p[2] - parent.location.z)

    # ------------------------------------------------------------------ the line
    GAUGE = 0.8

    def p_railpath(P, parent):
        path = TERR.paths[P["id"]]
        steel = M((0.42, 0.40, 0.38), rough=0.35, metal=0.9)
        wood = M((0.20, 0.14, 0.09), rough=0.9, kind="timber")
        stone = M((0.17, 0.155, 0.14), rough=1.0, kind="soil")
        wall = M((0.46, 0.44, 0.40), rough=0.95, kind="masonry")
        girder = M((0.45, 0.13, 0.09), rough=0.5, kind="paint")
        K = Mesh()
        br = set(path["bridge"])
        for leg in path["legs"]:
            for a, b in zip(leg, leg[1:]):
                d = Vector(b) - Vector(a)
                L = d.length
                rot = d.to_track_quat("X", "Z").to_matrix().to_4x4()
                m = Matrix.Translation(local(parent, [(a[i] + b[i]) / 2 for i in range(3)])) @ rot
                if a in br and b in br:
                    K.box(girder, (0, 0, -0.35), (L + 0.1, 2.2, 0.5), m=m)
                    for s in (-1, 1):
                        K.box(girder, (0, s * 1.15, 0.25), (L + 0.1, 0.12, 0.9), m=m)
                else:
                    K.bank(stone, L + 0.15, 1.9, 3.3, -0.03, -0.62, m)
                for s in (-1, 1):
                    K.box(steel, (0, s * GAUGE / 2, 0.14), (L + 0.04, 0.075, 0.13), m=m)
                n = max(1, int(L / 0.65))
                for k in range(n):
                    K.box(wood, ((k + 0.5) / n * L - L / 2, 0, 0.03), (0.24, 1.55, 0.13), m=m)
        if br:      # abutments under both ends of the little bridge
            q = path["bridge"]
            for p, nx in ((q[0], q[1]), (q[-1], q[-2])):
                h = Vector(nx) - Vector(p)
                K.box(wall, local(parent, (p[0], p[1], p[2] - 4.3)), (1.6, 3.0, 7.4), rz=math.atan2(h.y, h.x))
        K.build(parent, "rail")

    # ------------------------------------------------------------------ steam train
    def loco(parent, blue):
        K = Mesh()
        black = M((0.035, 0.035, 0.04), rough=0.45, kind="vehicle")
        red = M((0.55, 0.06, 0.04), rough=0.45, kind="vehicle")
        brass = M((0.80, 0.55, 0.18), rough=0.25, metal=0.9)
        steel = M((0.55, 0.55, 0.56), rough=0.3, metal=0.9)
        cream = M((0.85, 0.78, 0.58), rough=0.5, kind="vehicle")
        dark = M((0.02, 0.02, 0.02), rough=0.9, kind="vehicle")
        # x forward, rail top at z = 0.2
        K.box(black, (0, 0, 0.82), (5.0, 1.25, 0.26))                                   # frames
        K.cyl(black, (0.75, 0, 1.5), 0.52, 2.9, "X")                                    # boiler
        K.cyl(blue, (0.55, 0, 1.58), 0.72, 1.9, "X", seg=28)                            # saddle tank wrapped over it
        K.box(blue, (0.55, 0, 1.28), (1.9, 1.44, 0.55))
        for x in (-0.38, 1.48):
            K.cyl(brass, (x, 0, 1.58), 0.735, 0.05, "X", seg=28)                        # tank bands
        K.cyl(black, (1.95, 0, 1.5), 0.58, 0.55, "X")                                   # smokebox
        K.cyl(steel, (2.24, 0, 1.5), 0.42, 0.06, "X")                                   # smokebox door
        K.cyl(black, (1.95, 0, 2.5), 0.17, 1.1)                                         # tall chimney
        K.cyl(brass, (1.95, 0, 3.08), 0.20, 0.14, r2=0.28)                              # its copper cap
        K.cyl(brass, (0.15, 0, 2.42), 0.24, 0.42)
        K.ball(brass, (0.15, 0, 2.64), 0.24)                                            # dome
        K.cyl(brass, (-0.45, 0.2, 2.5), 0.05, 0.5)                                      # whistle
        K.cyl(cream, (2.3, 0, 2.25), 0.2, 0.3, "X")                                     # headlamp
        for s in (-1, 1):                                                               # cab: open sided, cream edge, roof on posts
            K.box(blue, (-1.25, s * 0.86, 1.35), (1.5, 0.06, 0.9))
            K.box(cream, (-1.25, s * 0.9, 1.82), (1.52, 0.04, 0.08))
            for x in (-0.53, -1.97):
                K.box(blue, (x, s * 0.84, 2.2), (0.09, 0.09, 0.85))
        K.box(blue, (-0.53, 0, 1.9), (0.06, 1.7, 1.45))
        K.box(dark, (-0.49, 0.45, 2.2), (0.04, 0.4, 0.4))
        K.box(dark, (-0.49, -0.45, 2.2), (0.04, 0.4, 0.4))
        K.box(black, (-1.25, 0, 2.68), (1.9, 2.0, 0.1))
        K.box(blue, (-2.25, 0, 1.3), (0.5, 1.6, 0.8))                                   # coal bunker
        for k in range(14):
            K.ball(dark, (-2.25 + 0.16 * math.sin(k * 2.1), 0.65 * math.sin(k * 3.7), 1.75), 0.13)
        for x in (0.95, -0.75):                                                         # four wheels with spokes, rods outside
            for s in (-1, 1):
                K.cyl(black, (x, s * 0.52, 0.58), 0.42, 0.12, "Y", seg=24)
                K.cyl(steel, (x, s * 0.59, 0.58), 0.10, 0.06, "Y")
                for a in range(6):
                    t = Matrix.Translation((x, s * 0.595, 0.58)) @ Matrix.Rotation(a * math.pi / 6, 4, "Y")
                    K.box(red, (0, 0, 0), (0.05, 0.03, 0.66), m=t)
        for s in (-1, 1):
            K.box(steel, (0.1, s * 0.72, 0.46), (1.9, 0.05, 0.09))                      # coupling rod
            K.box(steel, (1.35, s * 0.76, 0.56), (1.0, 0.05, 0.07))                     # piston rod
            K.cyl(blue, (1.95, s * 0.72, 0.62), 0.24, 0.62, "X")                        # cylinder
            K.cyl(steel, (2.56, s * 0.45, 0.82), 0.12, 0.14, "X")                       # buffer
        K.box(red, (2.47, 0, 0.82), (0.1, 1.6, 0.34))                                   # red buffer beams
        K.box(red, (-2.55, 0, 0.82), (0.1, 1.6, 0.34))
        K.build(parent, "loco")

    def coach(parent, blue, cream):
        K = Mesh()
        black = M((0.05, 0.05, 0.055), rough=0.6, kind="vehicle")
        glass = M((0.10, 0.16, 0.20), rough=0.08, kind="pane")
        grey = M((0.55, 0.56, 0.55), rough=0.6, kind="vehicle")
        L = 6.6
        K.box(black, (0, 0, 0.62), (L, 1.2, 0.2))
        K.box(blue, (0, 0, 1.12), (L, 1.9, 0.85))
        K.box(cream, (0, 0, 2.02), (L, 1.86, 0.98))
        K.box(blue, (0, 0, 2.53), (L, 1.92, 0.1))
        for i in range(7):
            for s in (-1, 1):
                K.box(glass, (-L / 2 + 0.55 + i * 0.92, s * 0.935, 2.02), (0.66, 0.03, 0.68))
        for s in (-1, 1):
            K.box(glass, (s * L / 2, 0, 2.02), (0.03, 0.8, 0.6))
        K.cyl(grey, (0, 0, 2.05), 1.13, L + 0.3, "X", seg=32)
        K.build(parent, "coach")
        # keep only the top slice of the roof cylinder: a shallow arc roof
        for o in parent.children:
            if o.data.materials[0] is grey:
                b = bmesh.new()
                b.from_mesh(o.data)
                bmesh.ops.bisect_plane(b, geom=b.verts[:] + b.edges[:] + b.faces[:], plane_co=(0, 0, 2.58), plane_no=(0, 0, -1), clear_outer=True)
                b.to_mesh(o.data)
                b.free()
        K2 = Mesh()
        for x in (-2.1, 2.1):
            for dx in (-0.45, 0.45):
                for s in (-1, 1):
                    K2.cyl(black, (x + dx, s * 0.5, 0.45), 0.28, 0.1, "Y")
        K2.build(parent, "bogie")

    def smoke_mat():
        m = bpy.data.materials.get("steam_smoke")
        if m:
            return m
        m = bpy.data.materials.new("steam_smoke")
        m.use_nodes = True
        m["detailed"] = 1      # billowing noise and soft edges: its own tree, no Principled node for the audit to read
        nt = m.node_tree
        nt.nodes.clear()
        out, mix, tr, df = (nt.nodes.new(t) for t in ("ShaderNodeOutputMaterial", "ShaderNodeMixShader", "ShaderNodeBsdfTransparent", "ShaderNodeBsdfDiffuse"))
        df.inputs["Color"].default_value = (0.86, 0.86, 0.88, 1)
        lw, oi, tc, nz = (nt.nodes.new(t) for t in ("ShaderNodeLayerWeight", "ShaderNodeObjectInfo", "ShaderNodeTexCoord", "ShaderNodeTexNoise"))
        lw.inputs["Blend"].default_value = 0.5
        nz.inputs["Scale"].default_value = 2.2
        nz.inputs["Detail"].default_value = 4
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])

        def mth(op, a, b, clamp=False):
            n = nt.nodes.new("ShaderNodeMath")
            n.operation, n.use_clamp = op, clamp
            for i, v in enumerate((a, b)):
                if isinstance(v, (int, float)):
                    n.inputs[i].default_value = v
                else:
                    nt.links.new(v, n.inputs[i])
            return n.outputs[0]
        core = mth("POWER", mth("SUBTRACT", 1.0, lw.outputs["Facing"]), 1.6)
        a = mth("MULTIPLY", mth("MULTIPLY", core, mth("ADD", nz.outputs["Fac"], 0.35)), oi.outputs["Alpha"], True)
        nt.links.new(a, mix.inputs["Fac"])
        nt.links.new(tr.outputs[0], mix.inputs[1])
        nt.links.new(df.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])
        return m

    def key_linear(o):
        G["linear"](o)

    def p_steamtrain(P, parent):
        path = TERR.paths[P["path"]]
        col = P.get("color") or (0.05, 0.16, 0.42)
        blue, cream = M(tuple(col), rough=0.4, kind="vehicle"), M((0.85, 0.78, 0.60), rough=0.5, kind="vehicle")
        # the group stays at the world origin so cars can be keyed in world positions
        parent.location = (0, 0, 0)
        cars = []
        off = 0.0
        for k in range(int(P.get("cars", 3)) + 1):
            e = bpy.data.objects.new("car", None)
            S.collection.objects.link(e)
            e.parent = parent
            e.rotation_mode = "QUATERNION"
            if k == 0:
                loco(e, blue)
            else:
                coach(e, blue, cream)
            cars.append((e, off))
            off += 6.25 if k == 0 else 7.05
        R = P["run"]
        t0, t1 = when(R.get("from"), 0.0), when(R.get("until"), END, end=True)
        steps = max(2, int((t1 - t0) * 6))
        nose = []
        for j in range(steps + 1):
            f = j / steps
            t = t0 + (t1 - t0) * f
            li, d, rev = terrain.train_state(P, path, f)
            leg = path["legs"][li]
            for e, o in cars:
                # going up tail-first after a reverse: the engine stays at the lower end and pushes
                p, h = terrain.at(leg, d + o if rev else d - o)
                h = Vector(h) * (-1 if rev else 1)
                e.location = (p[0], p[1], p[2] + 0.02)
                q = h.to_track_quat("X", "Z")
                if j and e.rotation_quaternion.dot(q) < 0:
                    q = -q
                e.rotation_quaternion = q
                e.keyframe_insert("location", frame=F(t))
                e.keyframe_insert("rotation_quaternion", frame=F(t))
            e0 = cars[0][0]
            nose.append((t, e0.location.copy(), e0.rotation_quaternion.copy()))
        for e, _ in cars:
            key_linear(e)
        # smoke from the chimney: puffs are released along the way, rise, drift back and thin out
        sm = smoke_mat()
        rnd = random.Random(5)
        me = bpy.data.meshes.new("puff")
        b = bmesh.new()
        bmesh.ops.create_icosphere(b, subdivisions=3, radius=1.0)
        for v in b.verts:
            v.co *= 1.0 + 0.16 * math.sin(v.co.x * 5 + 1) * math.sin(v.co.y * 6) + 0.12 * math.sin(v.co.z * 7 + 2)
        b.to_mesh(me)
        b.free()
        me.materials.append(sm)
        for p in me.polygons:
            p.use_smooth = True
        life, every = 3.4, 0.14
        speed = (nose[1][1] - nose[0][1]).length / max(0.01, nose[1][0] - nose[0][0])
        t = t0 - life
        while t < t1:
            f = max(0.0, min(0.999, (t - t0) / max(0.01, t1 - t0)))
            i = min(len(nose) - 1, int(f * steps))
            _, loc, q = nose[i]
            src = loc + q @ Vector((1.95, 0, 3.2))
            back = q @ Vector((-1, 0, 0))
            o = bpy.data.objects.new("puff", me)
            S.collection.objects.link(o)
            o.parent = parent
            o.rotation_euler = (rnd.uniform(0, 6), rnd.uniform(0, 6), rnd.uniform(0, 6))
            jx, jy = rnd.uniform(-0.3, 0.3), rnd.uniform(-0.3, 0.3)
            pre = speed * max(0.0, t0 - t)      # smoke already trailing when the shot opens
            for a, sc, al in ((-0.05, 0.001, 0.0), (0.0, 0.28, 1.0), (0.5, 0.75, 0.95), (1.4, 1.35, 0.55), (life, 2.5, 0.0)):
                u = max(0.0, a)
                o.location = src + back * (1.1 * u + pre) + Vector((jx * u, jy * u, 1.5 * u ** 0.7))
                o.scale = (sc, sc, sc)
                o.color = (1, 1, 1, al)
                fr = F(t + a)
                o.keyframe_insert("location", frame=fr)
                o.keyframe_insert("scale", frame=fr)
                o.keyframe_insert("color", frame=fr)
            key_linear(o)
            t += every

    # ------------------------------------------------------------------ hill town
    WALLS = [(0.80, 0.74, 0.62), (0.72, 0.80, 0.80), (0.84, 0.66, 0.50), (0.78, 0.78, 0.74), (0.66, 0.74, 0.62), (0.86, 0.80, 0.56), (0.74, 0.60, 0.58)]
    ROOFS = [(0.42, 0.10, 0.07), (0.14, 0.30, 0.20), (0.36, 0.18, 0.11), (0.38, 0.40, 0.42), (0.16, 0.24, 0.38), (0.48, 0.16, 0.10)]

    def house_on(K, rnd, x, y, z, parent, w=None, fl=None, yaw=0.0, wall=None, roof=None):
        w, d = w or rnd.uniform(6, 10), rnd.uniform(5.5, 7.5)
        fl = fl or rnd.choice((1, 2, 2, 2, 3, 3))
        fh, h = 2.8, 0.0
        wall = M(wall or rnd.choice(WALLS), rough=0.9, kind="masonry")
        roof = M(roof or rnd.choice(ROOFS), rough=0.55, kind="roof")
        glass, frame = M((0.07, 0.10, 0.13), rough=0.08, kind="pane"), M((0.88, 0.87, 0.82), rough=0.6, kind="timber")
        wood, base = M((0.26, 0.15, 0.08), rough=0.8, kind="timber"), M((0.36, 0.34, 0.31), rough=0.95, kind="masonry")
        h = fl * fh
        m = Matrix.Translation(local(parent, (x, y, z))) @ Matrix.Rotation(yaw, 4, "Z")
        K.box(base, (0, 0, -2.4), (w + 0.3, d + 0.3, 5.2), m=m)                 # stone plinth down the slope
        K.box(wall, (0, 0, h / 2 + 0.2), (w, d, h), m=m)
        K.roof(roof, (0, 0, h + 0.2), w, d, d * 0.36, over=0.75, m=m)
        n = max(2, int(w / 2.3))
        for f in range(fl):
            zc = 0.2 + f * fh + 1.55
            for s in (-1, 1):
                for k in range(n):
                    cx = -w / 2 + w / n * (k + 0.5)
                    if f == 0 and s == -1 and k == n // 2:
                        K.box(wood, (cx, s * d / 2, 1.25), (1.0, 0.12, 2.1), m=m)
                        continue
                    K.box(frame, (cx, s * d / 2, zc), (1.25, 0.12, 1.35), m=m)
                    K.box(glass, (cx, s * (d / 2 + 0.04), zc), (1.02, 0.10, 1.12), m=m)
                    K.box(frame, (cx, s * (d / 2 + 0.08), zc), (0.06, 0.06, 1.12), m=m)
                K.box(frame, (s * w / 2, 0, zc), (0.12, 1.25, 1.35), m=m)
                K.box(glass, (s * (w / 2 + 0.04), 0, zc), (0.10, 1.02, 1.12), m=m)
            if f and rnd.random() < 0.6:                                        # wooden balcony on the valley side
                K.box(wood, (0, -d / 2 - 0.55, 0.2 + f * fh + 0.05), (w * 0.9, 1.1, 0.12), m=m)
                K.box(wood, (0, -d / 2 - 1.06, 0.2 + f * fh + 0.95), (w * 0.9, 0.07, 0.08), m=m)
                for k in range(int(w * 0.9 / 0.5)):
                    K.box(wood, (-w * 0.44 + k * 0.5, -d / 2 - 1.06, 0.2 + f * fh + 0.5), (0.05, 0.05, 0.85), m=m)
        if rnd.random() < 0.5:
            K.box(base, (w * 0.28, d * 0.12, h + 0.2 + d * 0.36), (0.6, 0.6, 1.6), m=m)     # chimney stack

    def p_hilltown(P, parent):
        rnd = random.Random(int(P.get("seed", 3)))
        w, d, n = float(P.get("w", 120)), float(P.get("d", 60)), int(P.get("n", 36))
        x0, y0 = P["pos"][:2]
        K, placed, tries = Mesh(), [], 0
        while len(placed) < n and tries < n * 40:
            tries += 1
            row = rnd.randrange(max(1, int(d / 11)))                            # houses sit in rows along the contour
            x, y = x0 + rnd.uniform(-w / 2, w / 2), y0 - d / 2 + 5 + row * 11 + rnd.uniform(-1, 1)
            if any(abs(x - a) < 10.5 and abs(y - b) < 9 for a, b in placed) or TERR.near_track(x, y, 9):
                continue
            placed.append((x, y))
            house_on(K, rnd, x, y, TERR.height(x, y - 3) + 0.6, parent, yaw=rnd.uniform(-0.18, 0.18))
        P["_houses"] = placed
        K.build(parent, "house")

    # ------------------------------------------------------------------ hill station
    def p_hillstation(P, parent):
        rnd = random.Random(2)
        name = str(P.get("name", "")).upper()
        K = Mesh()
        L = float(P.get("length", 46))
        stone = M((0.48, 0.46, 0.43), rough=0.95, kind="masonry")
        wood = M((0.28, 0.13, 0.07), rough=0.7, kind="timber")
        white = M((0.86, 0.84, 0.78), rough=0.9, kind="masonry")
        tin = M((0.40, 0.08, 0.06), rough=0.5, kind="roof")
        yellow = M((0.92, 0.68, 0.06), rough=0.6, kind="vehicle")
        cream = M((0.88, 0.84, 0.70), rough=0.6, kind="timber")
        x0, y0 = P["pos"][:2]
        z = parent.location.z
        # platform is low, on the uphill side of the line (the line runs along y = pos.y)
        K.box(stone, (0, 4.0, 0.05), (L, 5.0, 0.8))
        K.box(cream, (0, 1.62, 0.46), (L, 0.22, 0.05))
        house_on(K, rnd, x0 - 4, y0 + 10.4, z + 0.4, parent, w=20, fl=2, wall=(0.84, 0.80, 0.68), roof=(0.40, 0.08, 0.06))
        house_on(K, rnd, x0 + 13.5, y0 + 10.0, z + 0.4, parent, w=9, fl=1, wall=(0.84, 0.80, 0.68), roof=(0.40, 0.08, 0.06))
        # awning on carved posts
        m = Matrix.Translation((0, 4.7, 3.65)) @ Matrix.Rotation(0.16, 4, "X")
        K.box(tin, (0, 0, 0), (30, 4.8, 0.12), m=m)
        for i in range(9):
            x = -14 + i * 3.5
            K.box(wood, (x, 2.7, 1.9), (0.18, 0.18, 2.9))
            for s in (-1, 1):
                K.box(wood, (x + s * 0.35, 2.7, 3.0), (0.8, 0.09, 0.09), m=None)
        K.box(cream, (0, 2.45, 3.22), (30, 0.06, 0.36))                       # fretted valance
        for i in range(60):
            K.cyl(cream, (-14.75 + i * 0.5, 2.45, 3.04), 0.2, 0.06, "Y", seg=10)
        for x in (-9, 0, 9):                                                    # benches, lamps
            K.box(wood, (x, 5.6, 0.9), (2.0, 0.45, 0.07))
            K.box(wood, (x, 5.85, 1.25), (2.0, 0.06, 0.5))
            for s in (-0.8, 0.8):
                K.box(wood, (x + s, 5.6, 0.66), (0.08, 0.4, 0.45))
        for bx in (-L / 2 + 3.5, L / 2 - 3.5):                                  # yellow boards, black letters, as on Indian Railways
            for s in (-1, 1):
                K.box(stone, (bx + s * 1.9, 3.2, 1.3), (0.22, 0.22, 2.2))
            K.box(yellow, (bx, 3.2, 2.5), (4.6, 0.16, 1.7))
            K.box(stone, (bx, 3.2, 3.38), (4.8, 0.22, 0.1))
        K.build(parent, "station")
        for bx in (-L / 2 + 3.5, L / 2 - 3.5):
            if name:
                text3d(name, 0.95, M((0.02, 0.02, 0.02), rough=0.6, kind="vehicle"), loc=(bx, 3.1, 2.75), parent=parent, extrude=0.02)
            if P.get("sub"):
                text3d(str(P["sub"]), 0.42, M((0.02, 0.02, 0.02), rough=0.6, kind="vehicle"), loc=(bx, 3.1, 2.0), parent=parent, extrude=0.02)

    # ------------------------------------------------------------------ tea
    def p_teagarden(P, parent):
        rnd = random.Random(int(P.get("seed", 6)))
        w, d = float(P.get("w", 90)), float(P.get("d", 50))
        x0, y0 = P["pos"][:2]
        mats = [M(c, rough=0.9, kind="needles") for c in ((0.10, 0.24, 0.05), (0.14, 0.29, 0.06))]
        bush = []
        for mt in mats:                                   # two clipped-bush meshes, placed many times (linked, so cheap)
            b = bmesh.new()
            bmesh.ops.create_icosphere(b, subdivisions=2, radius=1.0)
            for v in b.verts:
                v.co *= 1 + 0.12 * math.sin(v.co.x * 9) * math.sin(v.co.y * 8 + 1)
                v.co.z = min(v.co.z, 0.62)                # flat plucking table
            me = bpy.data.meshes.new("teabush")
            b.to_mesh(me)
            b.free()
            me.materials.append(mt)
            bush.append(me)
        y = y0 - d / 2
        while y < y0 + d / 2:
            x = x0 - w / 2 + rnd.uniform(0, 1)
            while x < x0 + w / 2:
                if not TERR.near_track(x, y, 5) and (int(x / 14) * 14 + 14 - x) > 1.2:
                    yy = y + 1.2 * math.sin(x * 0.07)
                    o = bpy.data.objects.new("tea", bush[rnd.randrange(2)])
                    o.location = local(parent, (x, yy, TERR.height(x, yy) + 0.25))
                    o.scale = (rnd.uniform(0.8, 1.0), rnd.uniform(0.62, 0.78), rnd.uniform(0.75, 0.95))
                    o.rotation_euler[2] = rnd.uniform(-0.3, 0.3)
                    o.parent = parent
                    S.collection.objects.link(o)
                x += 1.35
            y += 2.5

    # ------------------------------------------------------------------ cloud layer in the valleys
    def p_cloudsea(P, parent):
        """Billowing cloud top as a height field; it sinks under the hillside, so the hill rises out of it."""
        from mathutils import noise as mn
        w, d, h = float(P.get("w", 1600)), float(P.get("d", 900)), float(P.get("h", 26))
        nx, ny = 150, 100
        vs, fs = [], []
        for j in range(ny + 1):
            for i in range(nx + 1):
                x, y = -w / 2 + w * i / nx, -d / 2 + d * j / ny
                p = Vector((x / 105.0, y / 105.0, 1.7))
                b = sum(a * (1 - abs(mn.noise(p * k))) ** 2 for a, k in ((1.0, 1), (0.5, 2.3), (0.25, 5.1)))
                edge = min(1.0, min(i, nx - i, j, ny - j) / 9.0)
                vs.append((x, y, h * (b - 1.0) - (1 - edge) * 50))
        for j in range(ny):
            for i in range(nx):
                a = j * (nx + 1) + i
                fs.append((a, a + 1, a + nx + 2, a + nx + 1))
        me = bpy.data.meshes.new("cloudsea")
        me.from_pydata(vs, [], fs)
        for p in me.polygons:
            p.use_smooth = True
        me.materials.append(M((0.92, 0.93, 0.95), rough=1.0, kind="cloud"))
        o = bpy.data.objects.new("cloudsea", me)
        S.collection.objects.link(o)
        o.parent = parent
        o.modifiers.new("s", "SUBSURF").render_levels = 1

    # ------------------------------------------------------------------ gauge bar
    def p_gauge(P, parent):
        path = TERR.paths[P["path"]]
        p, h = terrain.at(path["legs"][int(P.get("leg", 0))], float(P.get("d", 40)))
        parent.location = p
        parent.rotation_euler = (0, 0, math.atan2(h[1], h[0]))
        K = Mesh()
        y = M((0.95, 0.62, 0.04), rough=0.4, kind="vehicle")
        K.box(y, (0, 0, 0.30), (0.10, GAUGE - 0.07, 0.06))
        for s in (-1, 1):
            K.box(y, (0, s * (GAUGE / 2 - 0.04), 0.42), (0.10, 0.05, 0.34))
        K.build(parent, "gauge")

    KINDS.update({"railpath": p_railpath, "steamtrain": p_steamtrain, "hilltown": p_hilltown, "hillstation": p_hillstation,
                  "teagarden": p_teagarden, "cloudsea": p_cloudsea, "gauge": p_gauge})


def conifer(G, seed):
    """Tall hill conifer (the cryptomeria and fir of the eastern Himalaya): a spire of drooping, ragged branch tiers down to the ground."""
    bpy, M = G["bpy"], G["M"]
    rnd = random.Random(seed)
    b = bmesh.new()
    H = rnd.uniform(7.0, 9.0)
    bmesh.ops.create_cone(b, cap_ends=False, segments=7, radius1=0.20, radius2=0.03, depth=H, matrix=Matrix.Translation((0, 0, H / 2)))
    nt = len(b.faces)
    tiers = 15
    for k in range(tiers):
        u = k / (tiers - 1)
        z, r = 0.9 + (H - 1.2) * u, (1.75 * (1 - u) ** 0.85 + 0.16) * rnd.uniform(0.88, 1.12)
        n = 15
        ph = rnd.uniform(0, 6.28)
        top = b.verts.new((0, 0, z + 0.55 + 0.25 * (1 - u)))
        ring = []
        for i in range(n * 2):
            a = ph + math.pi * i / n
            q = r * (rnd.uniform(0.86, 1.1) if i % 2 == 0 else rnd.uniform(0.42, 0.58))
            ring.append(b.verts.new((q * math.cos(a), q * math.sin(a), z - (0.42 if i % 2 == 0 else 0.05) * (1.1 - 0.6 * u) + rnd.uniform(-0.06, 0.06))))
        for i in range(n * 2):
            b.faces.new((top, ring[i], ring[(i + 1) % (n * 2)]))
    b.faces.ensure_lookup_table()
    for i, f in enumerate(b.faces):
        f.material_index = 0 if i < nt else 1
    me = bpy.data.meshes.new(f"conifer{seed}")
    b.to_mesh(me)
    b.free()
    me.materials.append(M((0.17, 0.11, 0.07), rough=0.95, kind="timber"))
    me.materials.append(M((0.045, 0.11, 0.045) if seed % 2 else (0.06, 0.13, 0.04), rough=0.9, kind="needles"))
    return me


def snow_wall(G):
    """The far range of a `mountains` ground: sharp peaks with snow above a broken line, rock on the steep faces."""
    bpy, S, M = G["bpy"], G["S"], G["M"]
    y0, y1 = terrain.RANGE_Y
    nx, ny = 420, 130
    vs, fs = [], []
    for j in range(ny + 1):
        for i in range(nx + 1):
            x, y = -2600 + 5200 * i / nx, y0 + (y1 - y0) * j / ny
            vs.append((x, y, terrain.snow_range(x, y) - 20))
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i
            fs.append((a, a + 1, a + nx + 2, a + nx + 1))
    me = bpy.data.meshes.new("snow_range")
    me.from_pydata(vs, [], fs)
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(M((0.20, 0.20, 0.23), rough=0.95, kind="snowpeak"))
    o = bpy.data.objects.new("snow_range", me)
    S.collection.objects.link(o)
