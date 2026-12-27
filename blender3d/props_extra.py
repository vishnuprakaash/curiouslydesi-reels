"""Extra prop kinds for engine.py (Dec 27 2026, built for the matka reel): matka (clay or glazed pot, optional cut-away with seeping
water), vapour (rising wisps), rain, jug, spoon, sun. Same units as the other props (about 10 units per metre of a small object, so a
pot is ~5.5 units tall and the camera's 1.5 unit minimum height works). register(globals()) adds them to engine.KINDS.
Everything is procedural (no downloads)."""
import math, random


def register(G):
    bpy, S, M, MM, glow, box, cyl, empty, pop, F, when, END, KINDS = (G[k] for k in ("bpy", "S", "M", "MM", "glow", "box", "cyl", "empty", "pop", "F", "when", "END", "KINDS"))

    def cycle(o):
        """Make every F-curve of o repeat forever."""
        if not o.animation_data or not o.animation_data.action:
            return
        for st in o.animation_data.action.layers[0].strips:
            for cb in st.channelbags:
                for fc in cb.fcurves:
                    fc.modifiers.new("CYCLES")
                    for kp in fc.keyframe_points:
                        kp.interpolation = "LINEAR"

    def mesh_obj(name, verts, faces, mat, parent, smooth=True):
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], faces)
        me.update()
        o = bpy.data.objects.new(name, me)
        S.collection.objects.link(o)
        me.materials.append(MM(mat))
        for p in me.polygons:
            p.use_smooth = smooth
        o.parent = parent
        if smooth and name.startswith("pot_"):
            o.modifiers.new("sub", "SUBSURF").levels = 1
        return o

    def ball(loc, r, mat, parent, segs=10):
        bpy.ops.mesh.primitive_uv_sphere_add(location=loc, radius=r, segments=segs, ring_count=max(4, segs // 2))
        o = bpy.context.object
        o.data.materials.append(MM(mat))
        o.parent = parent
        for p in o.data.polygons:
            p.use_smooth = True
        return o

    OUT = [(0.0, 0.0), (1.7, 0.0), (2.5, 0.7), (2.95, 1.9), (2.85, 3.1), (2.15, 4.2), (1.45, 4.85), (1.4, 5.3), (1.7, 5.5)]
    INN = [(0.0, 0.25), (1.45, 0.3), (2.2, 0.9), (2.65, 1.9), (2.55, 3.0), (1.9, 4.0), (1.2, 4.7), (1.1, 5.3), (1.45, 5.5)]

    def revolve(prof, a0, a1, segs, flip=False):
        v, f = [], []
        n = len(prof)
        for s in range(segs + 1):
            a = a0 + (a1 - a0) * s / segs
            for r, z in prof:
                v.append((r * math.cos(a), r * math.sin(a), z))
        for s in range(segs):
            for i in range(n - 1):
                q = [s * n + i, (s + 1) * n + i, (s + 1) * n + i + 1, s * n + i + 1]
                f.append(q[::-1] if flip else q)
        return v, f

    def p_matka(P, parent):
        glazed = bool(P.get("glazed"))
        cut = bool(P.get("cut"))
        clay = M((0.62, 0.27, 0.13), rough=0.92) if not glazed else M((0.10, 0.28, 0.55), rough=0.10)
        inner_m = M((0.50, 0.22, 0.11), rough=0.95) if not glazed else M((0.85, 0.85, 0.82), rough=0.2)
        z0 = 0.9 if P.get("stand", True) else 0.0
        body = empty((0, 0, z0))
        body.parent = parent
        a0, a1 = (0.0, math.pi) if cut else (0.0, 2 * math.pi)
        segs = 24 if cut else 40
        v, f = revolve(OUT, a0, a1, segs)
        mesh_obj("pot_out", v, f, clay, body)
        v, f = revolve(INN, a0, a1, segs, flip=True)
        mesh_obj("pot_in", v, f, inner_m, body)
        # rim connects outer and inner
        v, f = revolve([OUT[-1], INN[-1]], a0, a1, segs)
        mesh_obj("pot_rim", v, f, clay, body)
        if P.get("stand", True):
            cyl((0, 0, 0.45), 1.5, 0.9, M((0.30, 0.19, 0.10), rough=0.8), parent=parent, verts=24)
            cyl((0, 0, 0.88), 2.1, 0.16, M((0.30, 0.19, 0.10), rough=0.8), parent=parent, verts=24)
        if cut:
            # flat cut faces (wall cross-section) at both ends, water inside, pores in the wall, droplets seeping outwards
            wall = OUT + INN[::-1]
            for ang in (0.0, math.pi):
                c, s_ = math.cos(ang), math.sin(ang)
                verts = [(r * c, r * s_, z) for r, z in wall]
                mesh_obj("cutface", verts, [list(range(len(verts)))], inner_m, body, smooth=False)
            lvl = 3.6
            wp = [(r, z) for r, z in INN if z <= lvl] + [(1.9, lvl), (0.0, lvl)]
            v, f = revolve([(0.0, 0.3)] + [p for p in wp[1:]], a0, a1, segs)
            mesh_obj("water", v, f, M((0.10, 0.30, 0.55), rough=0.03), body)
            dark = M((0.18, 0.08, 0.04), rough=1.0)
            rng = random.Random(5)
            for i in range(26):
                z = 0.9 + 3.1 * rng.random()
                k = min(range(len(OUT)), key=lambda j: abs(OUT[j][1] - z))
                ri, ro = INN[k][0], OUT[k][0]
                r = ri + (ro - ri) * rng.random()
                ball((r, -0.02, z + 0.0), 0.05, dark, body, 6)
            t_on = when(P.get("seep"), 0.0) if P.get("seep") else 0.0
            for i in range(9):
                z = 1.2 + 0.32 * i
                k = min(range(len(OUT)), key=lambda j: abs(OUT[j][1] - z))
                ri, ro = INN[k][0] + 0.03, OUT[k][0] - 0.03
                d = ball((ri, -0.08, z), 0.11, M((0.25, 0.55, 0.95), rough=0.02, emit=0.6), body, 8)
                per = 1.6 + 0.15 * (i % 3)
                off = per * (i / 9.0)
                d.location = (ri, -0.08, z)
                d.keyframe_insert("location", frame=F(0))
                d.scale = (1, 1, 1)
                d.keyframe_insert("scale", frame=F(0))
                d.location = (ro, -0.08, z)
                d.keyframe_insert("location", frame=F(per))
                d.scale = (0.2, 0.2, 0.2)
                d.keyframe_insert("scale", frame=F(per))
                for fc in d.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
                    fc.modifiers.new("CYCLES")
                    for kp in fc.keyframe_points:
                        kp.interpolation = "LINEAR"
                    for kp in fc.keyframe_points:
                        kp.co.x += int(off * 24)  # stagger the droplets
                        kp.handle_left.x += int(off * 24)
                        kp.handle_right.x += int(off * 24)
        elif P.get("sweat") is not None and not glazed:
            drops = empty((0, 0, 0))
            drops.parent = body
            rng = random.Random(11)
            wet = M((0.35, 0.60, 0.95), rough=0.02, emit=0.15)
            for i in range(70):
                z = 0.8 + 3.9 * rng.random()
                k = min(range(len(OUT) - 1), key=lambda j: abs(OUT[j][1] - z))
                r = OUT[k][0] + 0.05
                a = rng.random() * 2 * math.pi
                ball((r * math.cos(a), r * math.sin(a), z), 0.07 + 0.05 * rng.random(), wet, drops, 6)
            pop(drops, when(P["sweat"]), dur=float(P.get("pop", 1.2)))
        if glazed:
            pass
        P["look_h"] = 3.0

    def p_vapour(P, parent):
        """Wisps rising from a ring of radius `rad` (a pot wall), drifting by `dx` per cycle (wind) or standing still (humid air)."""
        n = int(P.get("n", 16))
        rad = float(P.get("rad", 3.0))
        h = float(P.get("rise", 5.0))
        per = float(P.get("period", 3.0))
        dx, dy = (float(P.get("drift", [0, 0])[0]), float(P.get("drift", [0, 0])[1]))
        mat = bpy.data.materials.new("vapour")
        mat.use_nodes = True
        b = mat.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (0.95, 0.97, 1.0, 1)
        b.inputs["Alpha"].default_value = float(P.get("alpha", 0.28))
        b.inputs["Roughness"].default_value = 1.0
        rng = random.Random(3)
        for i in range(n):
            a = rng.random() * 2 * math.pi
            r0 = rad * (0.85 + 0.3 * rng.random())
            x0, y0, z0 = r0 * math.cos(a), r0 * math.sin(a), 0.3 + 3.8 * rng.random() * float(P.get("band", 1.0))
            w = ball((x0, y0, z0), float(P.get("size", 0.28)) * (0.8 + 0.5 * rng.random()), mat, parent, 8)
            w.scale = (1, 1, 1.4)
            off = int(per * 24 * (i / n))
            for fr, k in ((0, 0.0), (int(per * 24), 1.0)):
                w.location = (x0 + dx * k + 0.25 * math.sin(i + k * 6), y0 + dy * k, z0 + h * k)
                s = 0.5 + 1.8 * k
                w.scale = (s, s, s * 1.4)
                w.keyframe_insert("location", frame=fr + 1 + off)
                w.keyframe_insert("scale", frame=fr + 1 + off)
            cycle(w)
        # alpha-blend and keep it cheap
        mat.blend_method = "BLEND" if hasattr(mat, "blend_method") else None

    def p_rain(P, parent):
        n = int(P.get("n", 120))
        area = float(P.get("area", 40))
        top = float(P.get("top", 28))
        rng = random.Random(9)
        mat = M((0.75, 0.85, 1.0), rough=0.1, emit=0.8)
        for i in range(n):
            x, y = (rng.random() - 0.5) * area, (rng.random() - 0.5) * area
            d = cyl((x, y, top), 0.035, 1.6, mat, verts=5, parent=parent)
            per = 0.55 + 0.2 * rng.random()
            off = int(rng.random() * per * 24)
            for fr, z in ((0, top), (int(per * 24), 0.0)):
                d.location = (x, y, z)
                d.keyframe_insert("location", frame=fr + 1 + off)
            cycle(d)

    def p_jug(P, parent):
        h = float(P.get("h", 8.0))
        gl = bpy.data.materials.new("jugglass")
        gl.use_nodes = True
        b = gl.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (0.8, 0.9, 0.95, 1)
        b.inputs["Alpha"].default_value = 0.18
        b.inputs["Roughness"].default_value = 0.05
        cyl((0, 0, h / 2), 2.4, h, gl, verts=32, parent=parent)
        cyl((0, 0, h * 0.42), 2.3, h * 0.84, M((0.20, 0.45, 0.80), rough=0.03), verts=32, parent=parent)
        cyl((2.4, 0, h * 0.6), 0.25, h * 0.7, "glass", verts=8, parent=parent)

    def p_spoon(P, parent):
        s = M((0.78, 0.80, 0.84), rough=0.25, metal=0.9)
        bowl = ball((0, 0, 0.4), 1.0, s, parent, 16)
        bowl.scale = (1.0, 0.7, 0.35)
        bar = box((0, 0, 0.35), (0.25, 4.6, 0.15), s, parent=parent)
        bar.location = (0, 2.6, 0.35)
        ball((0, 0, 0.62), 0.9, M((0.20, 0.45, 0.80), rough=0.02), parent, 12).scale = (0.9, 0.6, 0.12)

    def p_sun(P, parent):
        ball((0, 0, 0), float(P.get("r", 3.0)), glow((1.0, 0.85, 0.5), 25.0), parent, 20)

    KINDS.update({"matka": p_matka, "vapour": p_vapour, "rain": p_rain, "jug": p_jug, "spoon": p_spoon, "sun": p_sun})
