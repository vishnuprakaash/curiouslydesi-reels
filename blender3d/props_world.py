"""World props that carry the look of a real place (Jan 1 2027, from Vishnu's notes on the bullet-train test reel).

Principles, not one reel's fixes:
  * water is never a flat blue patch: it reflects the sky, has ripples that move, a darker deep middle, lighter shallow banks with foam,
    a flow direction for a river and big slow swell for a sea ("water" kind, replaces the box).
  * a tree is leaves, not a ball (foliage.py): "tree" and "tree2" now build trunk, limbs and hundreds of leaves.
  * things appear in the order the narration introduces them: the viaduct's noise walls can be built up at a spoken word (`walls_at`), so
    the viewer first sees the open deck and then watches the walls rise.
  * a place named in the narration looks like that place ("skyline": city towers with lit windows, for Mumbai and similar).
  * "under the sea / underground" is drawn as a cutaway ("section": water above with fish and bubbles, seabed strata, the tunnel
    bore as a cut tube with a train inside), never as a view of the surface.
register(globals()) adds them to engine.KINDS (registered last so they replace the older blobs/box).
"""
import math
import random

from mathutils import Vector


def register(G):
    bpy, S, M, MM, glow, box, cyl, empty, pop, F, when, END, KINDS = (
        G[k] for k in ("bpy", "S", "M", "MM", "glow", "box", "cyl", "empty", "pop", "F", "when", "END", "KINDS"))
    import foliage
    import bmesh

    def link(me, name, parent, mat=None):
        o = bpy.data.objects.new(name, me)
        S.collection.objects.link(o)
        if mat is not None:
            me.materials.append(mat)
        o.parent = parent
        return o

    # ------------------------------------------------------------------ water
    def water_material(name, sea=False, flow=True):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        b = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(b.outputs["BSDF"], out.inputs["Surface"])
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        tc = nt.nodes.new("ShaderNodeTexCoord")
        ca = nt.nodes.new("ShaderNodeVertexColor")          # r = distance to the bank (0 middle, 1 bank)
        ca.layer_name = "bank"
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(ca.outputs["Color"], sep.inputs["Color"])

        def mapping(scale, speed_vec):
            mp = nt.nodes.new("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = scale
            nt.links.new(geo.outputs["Position"], mp.inputs["Vector"])
            if flow:
                mp.inputs["Location"].default_value = (0, 0, 0)
                mp.inputs["Location"].keyframe_insert("default_value", frame=1)
                mp.inputs["Location"].default_value = tuple(-c * (END + 1.0) for c in speed_vec)
                mp.inputs["Location"].keyframe_insert("default_value", frame=F(END))
                try:
                    for fc in mp.id_data.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
                        for kp in fc.keyframe_points:
                            kp.interpolation = "LINEAR"
                except Exception:
                    pass
            return mp

        def noise(mp, scale, detail=5.0):
            n = nt.nodes.new("ShaderNodeTexNoise")
            n.noise_dimensions = "4D" if False else "3D"
            n.inputs["Scale"].default_value = scale
            n.inputs["Detail"].default_value = detail
            n.inputs["Roughness"].default_value = 0.55
            nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
            return n

        if sea:   # broad slow swell + chop that drifts
            m1 = mapping((0.05, 0.08, 1.0), (0.0, 0.9, 0))
            m2 = mapping((0.35, 0.5, 1.0), (0.4, 1.7, 0))
            n1, n2 = noise(m1, 1.0, 4.0), noise(m2, 1.0, 6.0)
            s1, s2 = 0.9, 0.35
        else:     # river: ripples stretched along the flow (y), moving downstream at 2.5 m/s
            m1 = mapping((0.5, 0.09, 1.0), (0.0, 2.6, 0))
            m2 = mapping((1.6, 0.35, 1.0), (0.0, 3.4, 0))
            n1, n2 = noise(m1, 1.0, 5.0), noise(m2, 1.0, 7.0)
            s1, s2 = 0.55, 0.45
        add = nt.nodes.new("ShaderNodeMath")
        add.operation = "ADD"
        a1 = nt.nodes.new("ShaderNodeMath")
        a1.operation = "MULTIPLY"
        a1.inputs[1].default_value = s1
        a2 = nt.nodes.new("ShaderNodeMath")
        a2.operation = "MULTIPLY"
        a2.inputs[1].default_value = s2
        nt.links.new(n1.outputs["Fac"], a1.inputs[0])
        nt.links.new(n2.outputs["Fac"], a2.inputs[0])
        nt.links.new(a1.outputs[0], add.inputs[0])
        nt.links.new(a2.outputs[0], add.inputs[1])
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.8 if not sea else 1.0
        bump.inputs["Distance"].default_value = 0.5
        nt.links.new(add.outputs[0], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
        # colour: deep middle -> shallow bank (lighter, browner for a river, turquoise for the sea)
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        if sea:
            ramp.color_ramp.elements[0].color = (0.003, 0.025, 0.05, 1)
            ramp.color_ramp.elements[1].color = (0.02, 0.12, 0.14, 1)
        else:
            ramp.color_ramp.elements[0].color = (0.012, 0.05, 0.045, 1)
            ramp.color_ramp.elements[1].color = (0.13, 0.17, 0.08, 1)
        nt.links.new(sep.outputs["Red"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
        b.inputs["Roughness"].default_value = 0.06
        try:
            b.inputs["IOR"].default_value = 1.333
            b.inputs["Specular IOR Level"].default_value = 0.45
        except Exception:
            pass
        # foam / white water: thresholded fine noise, strongest at the banks and on crests
        thr = nt.nodes.new("ShaderNodeMath")
        thr.operation = "GREATER_THAN"
        thr.inputs[1].default_value = 0.74 if not sea else 0.80
        nt.links.new(n2.outputs["Fac"], thr.inputs[0])
        edge = nt.nodes.new("ShaderNodeMapRange")
        edge.inputs["From Min"].default_value, edge.inputs["From Max"].default_value = 0.82, 1.0
        edge.inputs["To Min"].default_value, edge.inputs["To Max"].default_value = 0.0, 1.0
        nt.links.new(sep.outputs["Red"], edge.inputs["Value"])
        crest = nt.nodes.new("ShaderNodeMath")
        crest.operation = "MULTIPLY"
        crest.inputs[1].default_value = 0.0 if not sea else 0.18
        nt.links.new(thr.outputs[0], crest.inputs[0])
        fo = nt.nodes.new("ShaderNodeMath")
        fo.operation = "ADD"
        em = nt.nodes.new("ShaderNodeMath")
        em.operation = "MULTIPLY"
        nt.links.new(thr.outputs[0], em.inputs[0])
        nt.links.new(edge.outputs["Result"], em.inputs[1])
        nt.links.new(em.outputs[0], fo.inputs[0])
        nt.links.new(crest.outputs[0], fo.inputs[1])
        fo.use_clamp = True
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        nt.links.new(fo.outputs[0], mix.inputs["Factor"])
        nt.links.new(ramp.outputs["Color"], mix.inputs["A"])
        mix.inputs["B"].default_value = (0.55, 0.6, 0.6, 1)
        nt.links.new(mix.outputs["Result"], b.inputs["Base Color"])
        nt.links.new(fo.outputs[0], b.inputs["Roughness"])
        m["water_kind"] = "sea" if sea else "river"
        return m

    def p_water(P, parent):
        w, d = float(P.get("w", 80)), float(P.get("d", 80))
        sea = bool(P.get("sea")) or max(w, d) > 400
        meander = float(P.get("meander", 0.0 if sea else 0.12))
        nx, ny = (10, 40) if not sea else (24, 24)
        bm = bmesh.new()
        lay = bm.loops.layers.color.new("bank")
        rows = []
        for j in range(ny + 1):
            v = j / ny
            y = (v - 0.5) * d
            cx = meander * w * (math.sin(v * 9.4) * 0.6 + math.sin(v * 3.1 + 1.0) * 0.4) * 1.5
            wid = w * (1 + meander * 0.8 * math.sin(v * 6.3 + 0.7))
            row = []
            for i in range(nx + 1):
                u = i / nx
                row.append(bm.verts.new((cx + (u - 0.5) * wid, y, 0.05)))
            rows.append(row)
        for j in range(ny):
            for i in range(nx):
                f = bm.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))
                for lp in f.loops:
                    u = lp.vert.index % (nx + 1) / nx
                    bk = abs(u - 0.5) * 2
                    lp[lay] = (bk ** 1.5, 0, 0, 1)
        me = bpy.data.meshes.new("waterbody")
        bm.to_mesh(me)
        bm.free()
        for p in me.polygons:
            p.use_smooth = True
        name = "seawater" if sea else "riverwater"
        link(me, name, parent, water_material(name + str(len(bpy.data.materials)), sea=sea, flow=True))
        if not sea:      # reeds and a muddy bank line along both edges
            rnd = random.Random(int(P.get("seed", 2)))
            for j in range(0, ny, 2):
                v = j / ny
                cx = meander * w * (math.sin(v * 9.4) * 0.6 + math.sin(v * 3.1 + 1.0) * 0.4) * 1.5
                wid = w * (1 + meander * 0.8 * math.sin(v * 6.3 + 0.7))
                for s in (-1, 1):
                    if rnd.random() < 0.7:
                        x = cx + s * wid * 0.5 * rnd.uniform(0.98, 1.08)
                        y = (v - 0.5) * d + rnd.uniform(-2, 2)
                        for _ in range(3):
                            box((x + rnd.uniform(-0.6, 0.6), y + rnd.uniform(-1, 1), 0.7), (0.07, 0.07, rnd.uniform(1.0, 1.8)),
                                (0.30, 0.38, 0.12), rot=(rnd.uniform(-0.15, 0.15), rnd.uniform(-0.15, 0.15), 0), parent=parent)

    # ------------------------------------------------------------------ trees made of leaves
    variants = {}

    def tree_mesh(seed, kind="broad", leaves=300, height=1.0):
        k = (seed, kind, leaves, round(height, 1))
        if k not in variants:
            variants[k] = foliage.crown_mesh(bpy, seed, kind, leaves, height)
        return variants[k]

    G["tree_mesh"] = tree_mesh

    def p_tree(P, parent):
        rnd = random.Random(int(P.get("seed", 11)))
        n = int(P.get("n", 1))
        kind = P.get("species", "broad")
        for k in range(n):
            ox, oy = (rnd.uniform(-9, 9), rnd.uniform(-9, 9)) if n > 1 else (0, 0)
            s = rnd.uniform(0.85, 1.35)
            o = link(tree_mesh(rnd.randint(1, 6), kind, int(P.get("leaves", 1100))), "tree", parent)
            o.location = (ox, oy, 0)
            o.scale = (s, s, s * rnd.uniform(0.9, 1.15))
            o.rotation_euler[2] = rnd.uniform(0, 6.28)

    # ------------------------------------------------------------------ city skyline (a named city looks like a city)
    def facade(name, tint, win=(0.05, 0.09, 0.13), pitch=(0.36, 0.5)):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (pitch[0], pitch[0], pitch[1])
        nt.links.new(geo.outputs["Position"], mp.inputs["Vector"])
        chk = nt.nodes.new("ShaderNodeTexChecker")
        chk.inputs["Scale"].default_value = 1.0
        nt.links.new(mp.outputs["Vector"], chk.inputs["Vector"])
        # windows only on every second row of the checker: thin mullions between them read as a real facade
        brick = nt.nodes.new("ShaderNodeTexBrick")
        brick.inputs["Scale"].default_value = 1.0
        brick.inputs["Mortar Size"].default_value = 0.16
        brick.inputs["Brick Width"].default_value = 0.6
        brick.inputs["Row Height"].default_value = 0.5
        nt.links.new(mp.outputs["Vector"], brick.inputs["Vector"])
        nz = nt.nodes.new("ShaderNodeTexWhiteNoise")
        nt.links.new(brick.outputs["Color"], nz.inputs["Vector"])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        nt.links.new(brick.outputs["Fac"], mix.inputs["Factor"])       # 1 = window, 0 = mortar/frame
        mix.inputs["A"].default_value = (*tint, 1)
        mix.inputs["B"].default_value = (*win, 1)
        nt.links.new(mix.outputs["Result"], b.inputs["Base Color"])
        lit = nt.nodes.new("ShaderNodeMath")
        lit.operation = "GREATER_THAN"
        lit.inputs[1].default_value = 0.8
        nt.links.new(nz.outputs["Value"], lit.inputs[0])
        w2 = nt.nodes.new("ShaderNodeMath")
        w2.operation = "MULTIPLY"
        nt.links.new(lit.outputs[0], w2.inputs[0])
        nt.links.new(brick.outputs["Fac"], w2.inputs[1])
        w3 = nt.nodes.new("ShaderNodeMath")
        w3.operation = "MULTIPLY"
        w3.inputs[1].default_value = 1.2
        nt.links.new(w2.outputs[0], w3.inputs[0])
        nt.links.new(w3.outputs[0], b.inputs["Emission Strength"])
        b.inputs["Emission Color"].default_value = (1.0, 0.78, 0.45, 1)
        rough = nt.nodes.new("ShaderNodeMath")
        rough.operation = "SUBTRACT"
        rough.inputs[0].default_value = 0.7
        rough.inputs[1].default_value = 0.0
        nt.links.new(brick.outputs["Fac"], rough.inputs[1])       # windows glossy (0.7-1 -> clamp), frames rough
        rough.use_clamp = True
        rough.inputs[0].default_value = 0.85
        nt.links.new(rough.outputs[0], b.inputs["Roughness"])
        return m

    def p_skyline(P, parent):
        rnd = random.Random(int(P.get("seed", 5)))
        w, n = float(P.get("w", 260)), int(P.get("n", 26))
        tints = [(0.74, 0.66, 0.52), (0.58, 0.64, 0.70), (0.80, 0.74, 0.66), (0.55, 0.45, 0.40), (0.85, 0.85, 0.82), (0.42, 0.50, 0.56)]
        wins = [(0.04, 0.08, 0.12), (0.10, 0.16, 0.20), (0.06, 0.07, 0.09)]
        mats = [facade(f"facade{i}", t, wins[i % 3], (0.33 + 0.05 * (i % 3), 0.5)) for i, t in enumerate(tints)]
        for i in range(n):        # towers at the back (tall, stepped), midrise in front (dense, low)
            x = -w / 2 + w * (i + rnd.uniform(0.0, 0.8)) / n
            tall = i % 3 != 0
            h = (rnd.choice((45, 60, 80, 105, 130)) if tall else rnd.choice((14, 20, 26, 34))) * rnd.uniform(0.85, 1.15) * (1.3 - 0.5 * abs(x) / w)
            y = rnd.uniform(10, 40) if tall else rnd.uniform(-20, 0)
            bw, bd = rnd.uniform(11, 20) if tall else rnd.uniform(14, 26), rnd.uniform(11, 18)
            m_ = mats[rnd.randrange(len(mats))]
            box((x, y, h / 2), (bw, bd, h), m_, parent=parent)
            if tall and h > 70:
                box((x, y, h + 4), (bw * 0.55, bd * 0.55, 8), m_, parent=parent)      # stepped crown
                box((x, y, h + 11), (0.5, 0.5, 6), "steel", parent=parent)               # mast
            if not tall:
                box((x, y, h + 0.6), (bw * 0.7, bd * 0.7, 1.2), "concrete", parent=parent)  # water tank / roof plant
        for k in range(24):                                       # street trees at the foot
            tm_ = tree_mesh(rnd.randint(1, 6), "round", 500, 1.0)
            o = link(tm_, "tree", parent)
            o.location = (rnd.uniform(-w / 2, w / 2), rnd.uniform(-34, -26), 0)
            o.scale = (1.2,) * 3
        box((0, -30, 0.2), (w * 1.05, 10, 0.4), (0.18, 0.18, 0.19), parent=parent)  # road in front
        if P.get("seabridge", False):
            for k in (-1, 1):
                cyl((k * 40, -95, 30), 1.6, 60, "concrete", parent=parent)
                for s_ in range(-5, 6):
                    G["bar"]((k * 40, -95, 58), (k * 40 + s_ * 12, -95, 8.2), 0.07, "steel", parent)
            box((0, -95, 8), (170, 9, 1.4), "concrete", parent=parent)

    # ------------------------------------------------------------------ underwater cutaway
    def p_section(P, parent):
        """The cut face is the plane y=0 (camera looks along +y at it). Everything else is behind it, y in [0, depth]."""
        L, D, Hw = float(P.get("length", 90)), float(P.get("depth", 24)), float(P.get("water", 30))
        soil = float(P.get("soil", 30))
        R = float(P.get("bore", 6.4))
        zc = -soil * 0.45
        rnd = random.Random(int(P.get("seed", 4)))
        cols = [(0.62, 0.50, 0.30), (0.45, 0.30, 0.18), (0.30, 0.26, 0.24)]
        lining = M((0.66, 0.65, 0.62), rough=0.6)
        bore = bpy.data.objects.new("bore_cutter", None)
        bpy.ops.mesh.primitive_cylinder_add(radius=R, depth=L + 4, vertices=48, rotation=(0, math.pi / 2, 0), location=(0, 0, zc))
        cutter = bpy.context.object
        cutter.data.materials.append(lining)
        cutter.parent = parent
        cutter.hide_render = True
        cutter.hide_viewport = True
        th = soil / 3
        for k, c in enumerate(cols):
            o = box((0, D / 2, -k * th - th / 2), (L, D, th), c, parent=parent)
            o.data.materials[0] = M(c, rough=0.95)
            md = o.modifiers.new("bore", "BOOLEAN")
            md.operation, md.object, md.solver = "DIFFERENCE", cutter, "EXACT"
        # strata wobble: thin darker bands and pebbles on the cut face so it reads as layered earth, not flat slabs
        for k in range(16):
            box((rnd.uniform(-L / 2, L / 2), -0.03, rnd.uniform(-soil, -1.5)), (rnd.uniform(2, 7), 0.05, rnd.uniform(0.25, 0.7)), (0.22, 0.17, 0.12), parent=parent)
        box((0, R * 0.2, zc - R * 0.93), (L, R * 1.4, 0.5), (0.45, 0.43, 0.40), parent=parent)       # track bed in the bore
        for y_ in (-0.3, 1.1, 2.5):
            box((0, y_ + R * 0.25, zc - R * 0.93 + 0.4), (L, 0.14, 0.25), "steel", parent=parent)
        lamp = glow((1.0, 0.92, 0.75), 6.0)
        for x in range(int(-L / 2 + 5), int(L / 2), 12):
            box((x, R * 0.45, zc + R * 0.85), (1.0, 0.3, 0.2), lamp, parent=parent)
        # back wall + water body (transparent in front of it)
        bw_ = bpy.data.materials.new("seaback")
        bw_.use_nodes = True
        bnt = bw_.node_tree
        bb = bnt.nodes["Principled BSDF"]
        bg_ = bnt.nodes.new("ShaderNodeNewGeometry")
        bs_ = bnt.nodes.new("ShaderNodeSeparateXYZ")
        bnt.links.new(bg_.outputs["Position"], bs_.inputs[0])
        bm_ = bnt.nodes.new("ShaderNodeMapRange")
        bm_.inputs["From Min"].default_value, bm_.inputs["From Max"].default_value = 0.0, Hw
        bnt.links.new(bs_.outputs["Z"], bm_.inputs["Value"])
        br_ = bnt.nodes.new("ShaderNodeValToRGB")
        br_.color_ramp.elements[0].color = (0.0, 0.02, 0.07, 1)
        br_.color_ramp.elements[1].color = (0.06, 0.34, 0.44, 1)
        bnt.links.new(bm_.outputs["Result"], br_.inputs["Fac"])
        bnt.links.new(br_.outputs["Color"], bb.inputs["Base Color"])
        bnt.links.new(br_.outputs["Color"], bb.inputs["Emission Color"])
        bb.inputs["Emission Strength"].default_value = 0.9
        box((0, D + 0.1, Hw / 2), (L, 0.2, Hw), bw_, parent=parent)
        wm = bpy.data.materials.new("seacut")
        wm.use_nodes = True
        nt = wm.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        mixs = nt.nodes.new("ShaderNodeMixShader")
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        b = nt.nodes.new("ShaderNodeBsdfPrincipled")
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        sp = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(geo.outputs["Position"], sp.inputs[0])
        g = nt.nodes.new("ShaderNodeMapRange")
        g.inputs["From Min"].default_value, g.inputs["From Max"].default_value = 0.0, Hw
        g.inputs["To Min"].default_value, g.inputs["To Max"].default_value = 0.0, 1.0
        nt.links.new(sp.outputs["Z"], g.inputs["Value"])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = (0.0, 0.05, 0.12, 1)
        ramp.color_ramp.elements[1].color = (0.05, 0.36, 0.46, 1)
        nt.links.new(g.outputs["Result"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
        nt.links.new(ramp.outputs["Color"], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = 0.5
        b.inputs["Roughness"].default_value = 0.25
        mixs.inputs["Fac"].default_value = 0.30
        nt.links.new(tr.outputs[0], mixs.inputs[1])
        nt.links.new(b.outputs[0], mixs.inputs[2])
        nt.links.new(mixs.outputs[0], out.inputs["Surface"])
        wb = box((0, D / 2, Hw / 2), (L, D, Hw), wm, parent=parent)
        wb.visible_shadow = False
        box((0, D / 2, Hw + 0.05), (L, D, 0.1), water_material("seasurf" + str(len(bpy.data.materials)), sea=True), parent=parent)
        ray = glow((0.6, 0.9, 1.0), 0.7)
        for k in range(6):
            x = rnd.uniform(-L / 2 + 5, L / 2 - 5)
            r = box((x, 1.0 + k * 0.3, Hw * 0.55), (2.2, 0.05, Hw * 1.1), ray, rot=(0, math.radians(rnd.uniform(-20, -8)), 0), parent=parent)
            r.visible_shadow = False
        fm, fm2 = M((0.78, 0.80, 0.82), rough=0.3, metal=0.5), M((0.95, 0.55, 0.15), rough=0.3)
        for k in range(int(P.get("fish", 14))):
            fx, fy, fz = rnd.uniform(-L / 2, L / 2), rnd.uniform(2, D * 0.6), rnd.uniform(Hw * 0.15, Hw * 0.8)
            f = empty((fx, fy, fz), 0.0)
            f.parent = parent
            bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=12, ring_count=8)
            body = bpy.context.object
            body.scale = (1.7, 0.4, 0.6)
            mt = fm if k % 3 else fm2
            body.data.materials.append(mt)
            body.parent = f
            for pp in body.data.polygons:
                pp.use_smooth = True
            tail = box((-1.8, 0, 0), (0.9, 0.1, 0.9), mt, parent=f)
            f.keyframe_insert("location", frame=1)
            f.location = (fx + 24 * (1 if k % 2 else -1), fy, fz + rnd.uniform(-3, 3))
            f.keyframe_insert("location", frame=F(END))
            f.rotation_euler[2] = 0 if k % 2 else math.pi
            for t in range(0, int((END + 1) * 3)):
                tail.rotation_euler[2] = 0.5 * (1 if t % 2 else -1)
                tail.keyframe_insert("rotation_euler", frame=1 + int(t * 8))
        bub = glow((0.8, 0.95, 1.0), 0.6)
        for k in range(26):
            bpy.ops.mesh.primitive_uv_sphere_add(radius=rnd.uniform(0.12, 0.3), segments=8, ring_count=6,
                                                 location=(rnd.uniform(-L / 2, L / 2), rnd.uniform(0.5, 5), rnd.uniform(-2, Hw * 0.6)))
            o = bpy.context.object
            o.data.materials.append(bub)
            o.parent = parent
            o.keyframe_insert("location", frame=1)
            o.location.z = Hw - 1
            o.keyframe_insert("location", frame=F(END))
        if P.get("train", True):
            tr_ = empty((-L / 2 + 5, R * 0.25, zc - R * 0.93 + 0.5), 0.0)
            tr_.parent = parent
            KINDS["bullet"]({"cars": 3}, tr_)
            tr_.scale = (0.8, 0.8, 0.8)
            tr_.keyframe_insert("location", frame=1)
            tr_.location.x = L / 2 + 40
            tr_.keyframe_insert("location", frame=F(END))
            for fc in tr_.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"

    # ------------------------------------------------------------------ viaduct whose noise walls are built up at a spoken word
    orig_viaduct = KINDS["viaduct"]

    def p_viaduct(P, parent):
        at = P.get("walls_at")
        if not at:
            return orig_viaduct(P, parent)
        Q = dict(P)
        Q["barriers"] = False
        orig_viaduct(Q, parent)
        L, h = float(P.get("length", 300)), float(P.get("height", 9))
        wall = empty((0, 0, h + 0.95), 0.0)
        wall.parent = parent
        for s in (-1, 1):
            b1 = box((0, s * 5.3, 0.8), (L, 0.22, 1.2), (0.45, 0.58, 0.70), parent=wall)
            b2 = box((0, s * 5.3, 0.17), (L, 0.45, 0.35), "concrete", parent=wall)
        t0 = when(at)
        wall.scale = (1, 1, 0.001)
        wall.keyframe_insert("scale", frame=1)
        wall.keyframe_insert("scale", frame=F(t0))
        wall.scale = (1, 1, 1)
        wall.keyframe_insert("scale", frame=F(t0 + float(P.get("walls_dur", 1.6))))

    KINDS.update({"water": p_water, "tree": p_tree, "tree2": p_tree, "skyline": p_skyline, "section": p_section, "viaduct": p_viaduct})
