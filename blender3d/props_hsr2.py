"""Polish pass (Dec 31 2026) for the fast-cut 3D reel: organic walking cow (metaball body, procedural patches, horns, ears, tail,
marigold garland, 4-leg walk cycle), smooth person2 (turban, kurta, same bones as engine person so walk_person works), lofted
rounded bullet-train nose, trapezoid box girder + elliptical piers, bevelled boxes, leafy trees, lumpy hill. Overrides the box
versions of cow / bullet / viaduct / tunnel from props_hsr.py and adds person2 and tree2. Procedural only, no downloads."""
import math, random


def register(G):
    bpy, S, M, MM, glow, cyl, cone, bar, empty, F, when, END, KINDS = (
        G[k] for k in ("bpy", "S", "M", "MM", "glow", "cyl", "cone", "bar", "empty", "F", "when", "END", "KINDS"))
    import bmesh
    from mathutils import Matrix, Vector

    def smooth(o):
        for p in o.data.polygons:
            p.use_smooth = True
        return o

    def bx(loc, size, mat, parent, bev=0.08, rot=(0, 0, 0), seg=2):
        """A box with its scale baked into the mesh and a bevel modifier (rounded edges catch the light)."""
        bpy.ops.mesh.primitive_cube_add(location=loc, rotation=rot)
        o = bpy.context.object
        o.data.transform(Matrix.Diagonal((size[0] / 2, size[1] / 2, size[2] / 2, 1.0)))
        o.data.materials.append(MM(mat))
        o.parent = parent
        if bev > 0:
            md = o.modifiers.new("bev", "BEVEL")
            md.width = min(bev, min(size) * 0.45)
            md.segments = seg
            md.limit_method = "ANGLE"
            for p in o.data.polygons:
                p.use_smooth = False
        return o

    def ball(loc, scale, mat, parent, rot=(0, 0, 0), seg=20):
        bpy.ops.mesh.primitive_uv_sphere_add(location=loc, rotation=rot, segments=seg, ring_count=seg // 2)
        o = bpy.context.object
        o.data.transform(Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0)))
        o.data.materials.append(MM(mat))
        o.parent = parent
        return smooth(o)

    def tcone(loc, r1, r2, h, mat, parent, rot=(0, 0, 0), verts=16):
        bpy.ops.mesh.primitive_cone_add(location=loc, rotation=rot, radius1=r1, radius2=r2, depth=h, vertices=verts)
        o = bpy.context.object
        o.data.materials.append(MM(mat))
        o.parent = parent
        return smooth(o)

    def loft(name, rings, mat, parent, flat=False):
        """rings: list of point lists (same length each). Quads between rings, a fan cap on the last ring."""
        n = len(rings[0])
        v = [p for r in rings for p in r]
        f = []
        for i in range(len(rings) - 1):
            for j in range(n):
                a, b = i * n + j, i * n + (j + 1) % n
                f.append((a, b, b + n, a + n))
        c = len(v)
        v.append(tuple(sum(p[k] for p in rings[-1]) / n for k in range(3)))
        for j in range(n):
            f.append(((len(rings) - 1) * n + (j + 1) % n, (len(rings) - 1) * n + j, c))
        me = bpy.data.meshes.new(name)
        me.from_pydata(v, [], f)
        me.update()
        o = bpy.data.objects.new(name, me)
        S.collection.objects.link(o)
        me.materials.append(MM(mat))
        for p in me.polygons:
            p.use_smooth = not flat
        o.parent = parent
        return o

    # ------------------------------------------------------------ cow
    def coat_material():
        key = "cow_coat"
        if key in bpy.data.materials:
            return bpy.data.materials[key]
        m = bpy.data.materials.new(key)
        m.use_nodes = True
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        b.inputs["Roughness"].default_value = 0.7
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1.1, 1.1, 1.1)
        mp.inputs["Location"].default_value = (3.0, 1.0, 0.0)
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 1.7
        nz.inputs["Detail"].default_value = 3.0
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.interpolation = "CONSTANT"
        ramp.color_ramp.elements[0].position = 0.0
        ramp.color_ramp.elements[1].position = 0.52
        ramp.color_ramp.elements[0].color = (0.30, 0.15, 0.065, 1)   # brown
        ramp.color_ramp.elements[1].color = (0.86, 0.82, 0.72, 1)    # cream patches
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])
        nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
        return m

    def p_cow(P, parent):
        coat = coat_material()
        mb = bpy.data.metaballs.new("cowbody")
        mb.resolution = 0.07
        mb.render_resolution = 0.07
        mo = bpy.data.objects.new("cowbody", mb)
        S.collection.objects.link(mo)
        mo.parent = parent
        # (x, y, z, radius, sx, sy, sz): body, chest, rump, hump, neck x2, head, muzzle
        for (x, y, z, r, sx, sy, sz) in ((0.0, 0, 1.0, 0.58, 1.5, 0.95, 0.95), (0.62, 0, 1.0, 0.52, 1.0, 0.95, 1.0), (-0.62, 0, 1.04, 0.52, 1.0, 0.95, 1.02),
                                         (0.5, 0, 1.5, 0.27, 1.0, 0.7, 0.85), (1.0, 0, 1.26, 0.33, 1.2, 0.7, 0.75), (1.28, 0, 1.34, 0.28, 1.0, 0.8, 0.8),
                                         (1.5, 0, 1.28, 0.28, 1.05, 0.7, 0.75), (1.74, 0, 1.18, 0.18, 0.9, 0.85, 0.8)):
            e = mb.elements.new(type="ELLIPSOID")
            e.co = (x, y, z)
            e.radius = r
            e.size_x, e.size_y, e.size_z = sx, sy, sz
            e.stiffness = 2.0
        mo.data.materials.append(coat)
        skin = (0.82, 0.58, 0.52)
        ball((1.9, 0, 1.13), (0.13, 0.17, 0.12), skin, parent)                         # muzzle
        for s in (-1, 1):
            ball((1.38, s * 0.3, 1.46), (0.2, 0.06, 0.09), (0.32, 0.16, 0.07), parent, rot=(math.radians(s * 20), 0, math.radians(s * 10)))  # ears
            ball((1.68, s * 0.15, 1.4), (0.045, 0.045, 0.05), "dark", parent, seg=10)    # eyes
            h = tcone((1.34, s * 0.19, 1.62), 0.06, 0.018, 0.3, (0.93, 0.9, 0.82), parent, rot=(math.radians(-s * 35), 0, 0), verts=10)  # horns
            ball((1.98, s * 0.07, 1.17), (0.02, 0.02, 0.02), "dark", parent, seg=8)       # nostrils
        ball((-0.1, 0, 0.66), (0.2, 0.17, 0.12), skin, parent)                           # udder
        # tail: three tapering segments and a tuft
        px, pz = -1.05, 1.28
        for k in range(3):
            tcone((px - 0.03 * k, 0, pz - 0.15 - 0.26 * k), 0.04 - 0.008 * k, 0.034 - 0.008 * k, 0.28, (0.28, 0.14, 0.06), parent, verts=8)
        ball((px - 0.08, 0, pz - 0.92), (0.07, 0.07, 0.13), (0.1, 0.07, 0.05), parent, seg=10)
        if P.get("garland"):                                                             # marigold ring round the neck
            for k in range(22):
                a = k / 22 * 2 * math.pi
                col = (0.98, 0.52, 0.04) if k % 3 else (0.9, 0.12, 0.06)
                ball((1.02 + math.cos(a) * 0.06, math.sin(a) * 0.27, 1.16 + math.cos(a) * 0.3), (0.075, 0.075, 0.075), M(col, emit=0.6, rough=0.5), parent, seg=10)
        # four legs on hip/shoulder pivots, swung in a walk cycle (diagonal pairs)
        legs = []
        for (x, y, ph) in ((0.62, 0.27, 0.0), (0.62, -0.27, math.pi), (-0.62, 0.27, math.pi), (-0.62, -0.27, 0.0)):
            pv = empty((x, y, 0.85), 0.0)
            pv.parent = parent
            tcone((0, 0, -0.4), 0.15, 0.09, 0.8, coat, pv, verts=14)
            cyl((0, 0, -0.82), 0.1, 0.14, "dark", parent=pv, verts=12)
            legs.append((pv, ph))
        wk = P.get("walk")
        if wk:
            t0, t1 = when(wk.get("from"), 0.0), when(wk.get("until"), END, end=True)
            period, amp, n = 1.0, 0.45, 0
            t = t0
            while t <= t1 + 1e-6:
                for pv, ph in legs:
                    pv.rotation_euler = (0, amp * math.sin(2 * math.pi * (t - t0) / period + ph), 0)
                    pv.keyframe_insert("rotation_euler", frame=F(t))
                t += period / 8
            for pv, _ in legs:
                if pv.animation_data and pv.animation_data.action:
                    for lay in pv.animation_data.action.layers:
                        for st in lay.strips:
                            for cb in st.channelbags:
                                for fc in cb.fcurves:
                                    for kp in fc.keyframe_points:
                                        kp.interpolation = "LINEAR"

    # ------------------------------------------------------------ person2 (smooth, same bones as engine person)
    def p_person2(P, parent):
        bpy.ops.object.armature_add(location=(0, 0, 0))
        arm = bpy.context.object
        ad = arm.data
        bpy.ops.object.mode_set(mode="EDIT")
        for b in list(ad.edit_bones):
            ad.edit_bones.remove(b)
        bones = {"hips": ((0, 0, 0.95), (0, 0, 1.05), None), "spine": ((0, 0, 1.05), (0, 0, 1.45), "hips"),
                 "head": ((0, 0, 1.45), (0, 0, 1.75), "spine"), "arm.L": ((0.22, 0, 1.42), (0.22, 0, 1.12), "spine"),
                 "arm.R": ((-0.22, 0, 1.42), (-0.22, 0, 1.12), "spine"), "thigh.L": ((0.1, 0, 0.95), (0.1, 0, 0.5), "hips"),
                 "thigh.R": ((-0.1, 0, 0.95), (-0.1, 0, 0.5), "hips"), "shin.L": ((0.1, 0, 0.5), (0.1, 0, 0.06), "thigh.L"),
                 "shin.R": ((-0.1, 0, 0.5), (-0.1, 0, 0.06), "thigh.R")}
        for n, (h, t, p) in bones.items():
            eb = ad.edit_bones.new(n)
            eb.head, eb.tail = h, t
            eb.parent = ad.edit_bones[p] if p else None
        bpy.ops.object.mode_set(mode="OBJECT")
        col = {"kurta": P.get("shirt", "white"), "vest": P.get("vest", "blue"), "pants": P.get("pants", "white"), "skin": "skin",
               "turban": P.get("helmet", "saffron"), "dark": "dark"}
        names = list(col)
        # (bone, kind, centre, size xyz, material)
        parts = [("spine", "sphere", (0, 0, 1.22), (0.25, 0.17, 0.30), "kurta"), ("spine", "sphere", (0, 0, 1.28), (0.265, 0.185, 0.2), "vest"),
                 ("hips", "cone", (0, 0, 0.98), (0.27, 0.2, 0.5), "kurta"),
                 ("head", "sphere", (0, 0, 1.6), (0.125, 0.135, 0.15), "skin"), ("head", "sphere", (0, 0, 1.76), (0.17, 0.17, 0.1), "turban"),
                 ("head", "sphere", (0, 0, 1.69), (0.155, 0.155, 0.05), "turban"),
                 ("head", "sphere", (0, -0.13, 1.57), (0.07, 0.02, 0.02), "dark"), ("head", "sphere", (0, 0.13, 1.57), (0.07, 0.02, 0.02), "dark"),
                 ("arm.L", "cyl", (0.24, 0, 1.27), (0.055, 0.055, 0.17), "kurta"), ("arm.R", "cyl", (-0.24, 0, 1.27), (0.055, 0.055, 0.17), "kurta"),
                 ("arm.L", "sphere", (0.24, 0, 1.1), (0.05, 0.05, 0.05), "skin"), ("arm.R", "sphere", (-0.24, 0, 1.1), (0.05, 0.05, 0.05), "skin"),
                 ("thigh.L", "cyl", (0.1, 0, 0.73), (0.085, 0.085, 0.23), "pants"), ("thigh.R", "cyl", (-0.1, 0, 0.73), (0.085, 0.085, 0.23), "pants"),
                 ("shin.L", "cyl", (0.1, 0, 0.3), (0.065, 0.065, 0.23), "pants"), ("shin.R", "cyl", (-0.1, 0, 0.3), (0.065, 0.065, 0.23), "pants"),
                 ("shin.L", "sphere", (0.1, -0.03, 0.04), (0.07, 0.11, 0.045), "dark"), ("shin.R", "sphere", (-0.1, -0.03, 0.04), (0.07, 0.11, 0.045), "dark")]
        me = bpy.data.meshes.new("person2")
        o = bpy.data.objects.new("person2", me)
        S.collection.objects.link(o)
        bm = bmesh.new()
        groups = {}
        for bone, kind, c, sz, mn in parts:
            if kind == "sphere":
                r = bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=1.0)
            elif kind == "cone":
                r = bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=1.0, radius2=0.75, depth=1.0)
            else:
                r = bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=1.0, radius2=0.8, depth=1.0)
            vs = r["verts"]
            for v in vs:
                v.co = Vector((v.co.x * sz[0], v.co.y * sz[1], v.co.z * (sz[2] if kind != "cone" else sz[2]) * (2.0 if kind in ("cyl",) else 1.0 if kind == "sphere" else 1.0)))
            bmesh.ops.translate(bm, vec=c, verts=vs)
            groups.setdefault(bone, []).extend(v.index for v in vs)
            for f in {f for v in vs for f in v.link_faces}:
                f.material_index = names.index(mn)
        bm.verts.ensure_lookup_table()
        bm.to_mesh(me)
        bm.free()
        for n in names:
            me.materials.append(M(col[n]))
        for p in me.polygons:
            p.use_smooth = True
        for bone, idx in groups.items():
            o.vertex_groups.new(name=bone).add(idx, 1.0, "REPLACE")
        o.parent = arm
        md = o.modifiers.new("arm", "ARMATURE")
        md.object = arm
        for pb in arm.pose.bones:
            pb.rotation_mode = "XYZ"
        arm.parent = parent
        s = float(P.get("scale", 1.0))
        arm.scale = (s, s, s)
        P["_arm"] = arm
        return arm

    # ------------------------------------------------------------ bullet train
    def ring(x, zc, hz, hw, n=20, e=3.2):
        pts = []
        for k in range(n):
            a = 2 * math.pi * k / n
            c, s_ = math.cos(a), math.sin(a)
            pts.append((x, hw * math.copysign(abs(c) ** (2 / e), c), zc + hz * math.copysign(abs(s_) ** (2 / e), s_)))
        return pts

    def p_bullet(P, parent):
        cars = int(P.get("cars", 4))
        cl = P.get("color", "saffron")
        for i in range(cars):
            x = -i * 25.5
            bx((x, 0, 2.3), (25, 3.3, 3.2), "white", parent, bev=0.5, seg=4)
            bx((x, 0, 1.15), (25.1, 3.34, 0.62), cl, parent, bev=0.25, seg=3)
            bx((x, 0, 2.95), (23, 3.4, 0.8), "glass", parent, bev=0.3, seg=3)
            bx((x, 0, 4.0), (24, 2.4, 0.22), "grey", parent, bev=0.1)
            bx((x, 0, 0.62), (21, 2.7, 0.7), "dark", parent, bev=0.2)
        # nose: rounded superellipse sections, narrowing and dropping towards the tip
        rings, band = [], []
        N = 9
        for k in range(N + 1):
            u = k / N
            x = 12.5 + 11.0 * u
            top = 3.9 - 1.5 * u ** 1.6
            bot = 0.7 + 0.5 * u ** 1.3
            hw = max(0.12, 1.65 * (1 - u ** 2.3) ** 0.55)
            rings.append(ring(x, (top + bot) / 2, (top - bot) / 2, hw))
            btop = bot + 0.62 * (1 - 0.4 * u)
            band.append(ring(x, (btop + bot) / 2, (btop - bot) / 2, hw * 1.006, e=3.2))
        loft("nose", rings, "white", parent)
        loft("noseband", band, cl, parent)
        bx((16.6, 0, 3.52), (5.0, 2.3, 0.85), "glass", parent, bev=0.3, seg=3, rot=(0, math.radians(-14), 0))
        hl = glow("white", 8.0)
        for s in (-0.55, 0.55):
            ball((23.3, s, 1.45), (0.18, 0.28, 0.12), hl, parent, seg=10)

    # ------------------------------------------------------------ viaduct
    def p_viaduct(P, parent):
        L, h = float(P.get("length", 300)), float(P.get("height", 9))
        sec = [(-5.5, h + 1.0), (5.5, h + 1.0), (5.5, h + 0.45), (3.1, h - 1.15), (-3.1, h - 1.15), (-5.5, h + 0.45)]
        rings = [[(-L / 2, y, z) for (y, z) in sec], [(L / 2, y, z) for (y, z) in sec]]
        v = rings[0] + rings[1]
        n = len(sec)
        f = [(j, (j + 1) % n, (j + 1) % n + n, j + n) for j in range(n)] + [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
        me = bpy.data.meshes.new("girder")
        me.from_pydata(v, [], f)
        me.update()
        g = bpy.data.objects.new("girder", me)
        S.collection.objects.link(g)
        me.materials.append(MM("concrete"))
        g.parent = parent
        nP = int(L // 25)
        for i in range(nP + 1):
            x = -L / 2 + i * L / max(1, nP)
            bpy.ops.mesh.primitive_cylinder_add(location=(x, 0, (h - 1.0) / 2), radius=1.0, depth=h - 1.0, vertices=28)
            p = bpy.context.object
            p.data.transform(Matrix.Diagonal((1.25, 2.0, 1.0, 1.0)))
            p.data.materials.append(MM("concrete"))
            p.parent = parent
            smooth(p)
            bx((x, 0, h - 1.5), (3.0, 7.4, 0.9), "concrete", parent, bev=0.3, seg=3)
        if P.get("barriers", True):
            for s in (-1, 1):
                bx((0, s * 5.3, h + 1.75), (L, 0.22, 1.2), (0.45, 0.58, 0.70), parent, bev=0.08)
                bx((0, s * 5.3, h + 1.12), (L, 0.45, 0.35), "concrete", parent, bev=0.07)
        bx((0, 0, h + 1.12), (L, 9.4, 0.26), (0.55, 0.55, 0.53), parent, bev=0.05)
        for y in (-2.4, 2.4):
            for s in (-0.72, 0.72):
                bx((0, y + s, h + 1.4), (L, 0.14, 0.22), "steel", parent, bev=0.03, seg=1)
        for i in range(int(L // 50) + 1):
            x = -L / 2 + i * 50
            cyl((x, 0, h + 4.7), 0.15, 7.0, "steel", parent=parent, verts=10)
            bx((x, 0, h + 7.6), (0.2, 7.2, 0.18), "steel", parent, bev=0.04, seg=1)
        for y in (-2.4, 2.4):
            bx((0, y, h + 6.6), (L, 0.05, 0.05), "dark", parent, bev=0)

    # ------------------------------------------------------------ tunnel (lumpy hill + rounded portal)
    def p_tunnel(P, parent):
        bpy.ops.mesh.primitive_uv_sphere_add(location=(46, 0, 0), segments=48, ring_count=24)
        hill = bpy.context.object
        hill.data.transform(Matrix.Diagonal((58, 52, 26, 1.0)))
        hill.data.materials.append(MM("grass"))
        hill.parent = parent
        smooth(hill)
        tex = bpy.data.textures.new("hilltex", "CLOUDS")
        tex.noise_scale = 0.7
        md = hill.modifiers.new("disp", "DISPLACE")
        md.texture = tex
        md.strength = 5.0
        md.mid_level = 0.5
        for s in (-1, 1):
            bx((0, s * 4.2, 3.4), (1.8, 1.4, 6.8), "concrete", parent, bev=0.25, seg=3)
        bx((0, 0, 6.9), (1.8, 10.0, 1.4), "concrete", parent, bev=0.3, seg=3)
        bx((1.0, 0, 3.3), (0.5, 7.0, 6.6), "dark", parent, bev=0)
        for y in (-2.4, 2.4):
            for s in (-0.72, 0.72):
                bx((-15, y + s, 0.35), (30, 0.14, 0.22), "steel", parent, bev=0.03, seg=1)
        bx((-15, 0, 0.12), (30, 9, 0.25), (0.45, 0.43, 0.40), parent, bev=0.04)

    # ------------------------------------------------------------ leafy trees
    def p_tree2(P, parent):
        random.seed(int(P.get("seed", 11)))
        n = int(P.get("n", 1))
        for k in range(n):
            ox, oy = (random.uniform(-9, 9), random.uniform(-9, 9)) if n > 1 else (0, 0)
            s = random.uniform(0.85, 1.35)
            cyl((ox, oy, 1.7 * s), 0.28 * s, 3.4 * s, "brown", parent=parent, verts=10)
            greens = ((0.13, 0.36, 0.10), (0.20, 0.45, 0.13), (0.10, 0.30, 0.09))
            for j in range(4):
                a = random.uniform(0, 6.28)
                r = random.uniform(0.0, 1.5) * s
                ball((ox + math.cos(a) * r, oy + math.sin(a) * r, (4.2 + random.uniform(-0.5, 1.6)) * s),
                     (random.uniform(1.7, 2.3) * s,) * 2 + (random.uniform(1.5, 2.0) * s,), M(greens[j % 3], rough=0.9), parent, seg=14)

    KINDS.update({"cow": p_cow, "person2": p_person2, "bullet": p_bullet, "viaduct": p_viaduct, "tunnel": p_tunnel, "tree2": p_tree2})
