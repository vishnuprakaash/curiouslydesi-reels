"""Props for the fast-cut 3D explainer test (Dec 31 2026, bullet-train topic): viaduct (piers, deck, noise barriers, rails,
overhead wire), bullet (tapered-nose high-speed train), cow (recurring cast), tunnel (portal in a hill), fields (crop patches).
register(globals()) adds them to engine.KINDS. Procedural only (boxes, rods, one lofted nose), no downloads, no licences.
Units are metres; the viaduct runs along local x, the bullet and the cow face +x."""
import math, random


def register(G):
    bpy, S, M, MM, glow, box, cyl, cone, bar, empty, pop, F, when, END, KINDS = (
        G[k] for k in ("bpy", "S", "M", "MM", "glow", "box", "cyl", "cone", "bar", "empty", "pop", "F", "when", "END", "KINDS"))

    def mesh_obj(name, verts, faces, mat, parent):
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], faces)
        me.update()
        o = bpy.data.objects.new(name, me)
        S.collection.objects.link(o)
        me.materials.append(MM(mat))
        for p in me.polygons:
            p.use_smooth = False
        o.parent = parent
        return o

    def p_viaduct(P, parent):
        L, h = float(P.get("length", 300)), float(P.get("height", 9))
        box((0, 0, h), (L, 11.0, 2.0), "concrete", parent=parent)                       # box girder
        box((0, 0, h - 0.9), (L, 7.0, 0.5), (0.50, 0.49, 0.46), parent=parent)            # darker underside
        n = int(L // 25)
        for i in range(n + 1):
            x = -L / 2 + i * L / max(1, n)
            box((x, 0, (h - 1.0) / 2), (2.6, 4.6, h - 1.0), "concrete", parent=parent)    # pier
            box((x, 0, h - 1.6), (3.2, 8.0, 0.9), "concrete", parent=parent)              # pier cap
        if P.get("barriers", True):                                                       # noise barriers, both sides
            for s in (-1, 1):
                box((0, s * 5.35, h + 1.95), (L, 0.25, 1.6), (0.45, 0.58, 0.70), parent=parent)
                box((0, s * 5.35, h + 1.0), (L, 0.45, 0.4), "concrete", parent=parent)
        box((0, 0, h + 1.15), (L, 9.4, 0.3), (0.55, 0.55, 0.53), parent=parent)           # track slab
        for y in (-2.4, 2.4):
            for s in (-0.72, 0.72):
                box((0, y + s, h + 1.42), (L, 0.14, 0.22), "steel", parent=parent)
        for i in range(int(L // 50) + 1):                                                 # overhead-wire masts
            x = -L / 2 + i * 50
            bar((x, 0, h + 1.3), (x, 0, h + 8.2), 0.14, "steel", parent)
            box((x, 0, h + 7.6), (0.2, 7.2, 0.18), "steel", parent=parent)
        for y in (-2.4, 2.4):
            box((0, y, h + 6.6), (L, 0.05, 0.05), "dark", parent=parent)

    def p_bullet(P, parent):
        cars = int(P.get("cars", 4))
        cl = P.get("color", "saffron")
        for i in range(cars):
            x = -i * 25.5
            box((x, 0, 2.3), (25, 3.3, 3.2), "white", parent=parent)
            box((x, 0, 1.2), (25.1, 3.34, 0.7), cl, parent=parent)                         # colour band
            box((x, 0, 2.9), (23, 3.36, 0.9), "glass", parent=parent)                       # windows
            box((x, 0, 4.0), (24, 2.6, 0.25), "grey", parent=parent)                        # roof
            box((x, 0, 0.55), (22, 2.8, 0.7), "dark", parent=parent)                        # bogies
        # tapered nose: rectangle section at x=12.5 (the car front) lofted to a smaller section 10 m ahead
        a = [(12.5, -1.65, 0.7), (12.5, 1.65, 0.7), (12.5, 1.65, 3.9), (12.5, -1.65, 3.9)]
        b = [(22.5, -0.7, 0.9), (22.5, 0.7, 0.9), (22.5, 0.6, 2.2), (22.5, -0.6, 2.2)]
        v = a + b
        f = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)]
        mesh_obj("nose", v, f, "white", parent)
        mesh_obj("nose_band", [(12.5, -1.66, 0.7), (12.5, 1.66, 0.7), (22.5, 0.71, 0.9), (22.5, -0.71, 0.9),
                               (12.5, -1.66, 1.5), (12.5, 1.66, 1.5), (22.5, 0.71, 1.25), (22.5, -0.71, 1.25)],
                 [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], cl, parent)
        box((17.0, 0, 3.55), (4.2, 2.2, 0.9), "glass", rot=(0, math.radians(-12), 0), parent=parent)  # cab window
        glow_m = glow("white", 6.0)
        for s in (-0.5, 0.5):
            box((22.55, s, 1.2), (0.12, 0.3, 0.2), glow_m, parent=parent)                    # headlights

    def p_cow(P, parent):
        brown, white = P.get("coat", (0.45, 0.24, 0.11)), (0.92, 0.9, 0.84)
        box((0, 0, 1.1), (2.1, 0.95, 0.95), brown, parent=parent)
        for (x, y, z, sx, sy, sz) in ((0.2, 0, 1.12, 0.7, 0.97, 0.7), (-0.6, 0.0, 1.0, 0.5, 0.97, 0.8), (0.9, 0.0, 0.9, 0.4, 0.96, 0.5)):
            box((x, y, z), (sx, sy, sz), white, parent=parent)                               # patches
        box((0.5, 0, 1.7), (0.5, 0.45, 0.3), brown, parent=parent)                          # zebu hump
        head = box((1.4, 0, 1.45), (0.6, 0.42, 0.46), brown, rot=(0, math.radians(18), 0), parent=parent)
        box((1.72, 0, 1.28), (0.22, 0.32, 0.26), (0.85, 0.62, 0.55), parent=parent)          # muzzle
        for s in (-1, 1):
            box((1.2, s * 0.3, 1.78), (0.07, 0.07, 0.3), white, rot=(math.radians(s * 25), 0, 0), parent=parent)  # horns
            box((1.2, s * 0.32, 1.55), (0.22, 0.05, 0.12), brown, parent=parent)             # ears
            box((1.58, s * 0.14, 1.52), (0.06, 0.06, 0.06), "dark", parent=parent)           # eyes
        for x in (-0.75, 0.75):
            for y in (-0.3, 0.3):
                box((x, y, 0.4), (0.18, 0.18, 0.8), brown, parent=parent)
                box((x, y, 0.06), (0.2, 0.2, 0.12), "dark", parent=parent)
        bar((-1.05, 0, 1.4), (-1.25, 0, 0.45), 0.04, "dark", parent)                          # tail
        if P.get("garland"):
            for k in range(14):
                a = k / 14 * 2 * math.pi
                box((1.05 + math.cos(a) * 0.12, math.sin(a) * 0.5, 1.28 + math.cos(a) * 0.12), (0.12, 0.12, 0.12),
                    glow("saffron", 1.5) if k % 2 else "red", parent=parent)
        if P.get("graze"):  # nods the head up and down, loops
            for k in range(0, 9):
                head.rotation_euler = (0, math.radians(18 + 22 * (k % 2)), 0)
                head.keyframe_insert("rotation_euler", frame=1 + k * 18)

    def p_tunnel(P, parent):
        cone((40, 0, 0), 48, 8, 24, "grass", parent=parent, verts=24)
        for s in (-1, 1):
            box((0, s * 4.0, 3.2), (1.6, 1.2, 6.4), "concrete", parent=parent)
        box((0, 0, 6.6), (1.6, 9.6, 1.2), "concrete", parent=parent)
        box((0.9, 0, 3.2), (0.5, 7.0, 6.4), "dark", parent=parent)
        for y in (-2.4, 2.4):
            for s in (-0.72, 0.72):
                box((-14, y + s, 0.35), (30, 0.14, 0.22), "steel", parent=parent)
        box((-14, 0, 0.12), (30, 9, 0.25), (0.45, 0.43, 0.40), parent=parent)

    def p_fields(P, parent):
        random.seed(int(P.get("seed", 3)))
        w, d, n = float(P.get("w", 160)), float(P.get("d", 120)), int(P.get("n", 6))
        cols = [(0.28, 0.46, 0.14), (0.60, 0.55, 0.20), (0.20, 0.38, 0.12), (0.72, 0.62, 0.28), (0.33, 0.50, 0.16)]
        for i in range(n):
            for j in range(n):
                cw, cd = w / n, d / n
                box((-w / 2 + (i + 0.5) * cw, -d / 2 + (j + 0.5) * cd, 0.14), (cw - 1.2, cd - 1.2, 0.1), random.choice(cols), parent=parent)

    KINDS.update({"viaduct": p_viaduct, "bullet": p_bullet, "cow": p_cow, "tunnel": p_tunnel, "fields": p_fields})
