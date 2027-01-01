"""Scene-level realism upgrades for the Chenab scene (Dec 26 2026): cliff strata, bridge truss detail, flowing river with
foam, vegetation, birds, clouds, handheld camera, depth of field. Called from scene.py after realism.apply:

    import realism_scene; realism_scene.enhance(globals())

It reads what scene.py already built (S, bpy, segs, key_vis, box, mat, cam, cam_d, tgt, TL, F, DECK_Z, SPRING_X ...), so it
only runs in the realistic look and never touches the flat look. Everything is procedural, CPU, no downloads.
"""
import math
import os
import random


def _n(nt, kind, **kw):
    n = nt.nodes.new(kind)
    for k, v in kw.items():
        setattr(n, k, v)
    return n


# ---------- cliffs: layered strata and cracks on steep faces of the terrain material ----------
def strata(bpy):
    m = bpy.data.materials.get("rock")
    if m is None or not m.use_nodes:
        return
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    geo = _n(nt, "ShaderNodeNewGeometry")
    sep = _n(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Position"], sep.inputs[0])
    # steepness: 1 on a wall, 0 on flat ground
    sz = _n(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Normal"], sz.inputs[0])
    steep = _n(nt, "ShaderNodeMapRange", clamp=True)
    nt.links.new(sz.outputs["Z"], steep.inputs["Value"])
    steep.inputs["From Min"].default_value, steep.inputs["From Max"].default_value = 0.85, 0.35
    # bands in height, bent by noise so the layers wander like real rock
    dist = _n(nt, "ShaderNodeTexNoise", noise_dimensions="3D")
    dist.inputs["Scale"].default_value, dist.inputs["Detail"].default_value = 0.18, 3
    nt.links.new(geo.outputs["Position"], dist.inputs["Vector"])
    wv = _n(nt, "ShaderNodeTexWave", wave_type="BANDS", bands_direction="Z", wave_profile="SAW")
    wv.inputs["Scale"].default_value = 0.9
    wv.inputs["Distortion"].default_value, wv.inputs["Detail"].default_value = 5.0, 2.0
    nt.links.new(geo.outputs["Position"], wv.inputs["Vector"])
    # cracks: very stretched noise (long vertical streaks)
    mp = _n(nt, "ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.9, 0.9, 0.12)
    nt.links.new(geo.outputs["Position"], mp.inputs["Vector"])
    ck = _n(nt, "ShaderNodeTexNoise", noise_dimensions="3D")
    ck.inputs["Scale"].default_value, ck.inputs["Detail"].default_value = 1.8, 4
    nt.links.new(mp.outputs["Vector"], ck.inputs["Vector"])
    crack = _n(nt, "ShaderNodeMapRange", clamp=True)
    nt.links.new(ck.outputs["Fac"], crack.inputs["Value"])
    crack.inputs["From Min"].default_value, crack.inputs["From Max"].default_value = 0.47, 0.38
    # colour: darker bands + dark cracks, only on steep faces
    link = bsdf.inputs["Base Color"].links[0]
    base = link.from_socket
    bands = _n(nt, "ShaderNodeMapRange", clamp=True)
    nt.links.new(wv.outputs["Fac"], bands.inputs["Value"])
    bands.inputs["To Min"].default_value, bands.inputs["To Max"].default_value = 0.55, 1.1
    k1 = _n(nt, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    nt.links.new(steep.outputs["Result"], k1.inputs["Factor"])
    nt.links.new(base, k1.inputs["A"])
    nt.links.new(bands.outputs["Result"], k1.inputs["B"])
    cm = _n(nt, "ShaderNodeMath", operation="MULTIPLY")
    nt.links.new(crack.outputs["Result"], cm.inputs[0])
    nt.links.new(steep.outputs["Result"], cm.inputs[1])
    k2 = _n(nt, "ShaderNodeMix", data_type="RGBA", blend_type="MIX")
    nt.links.new(cm.outputs[0], k2.inputs["Factor"])
    nt.links.new(k1.outputs["Result"], k2.inputs["A"])
    k2.inputs["B"].default_value = (0.10, 0.08, 0.07, 1)
    nt.links.new(k2.outputs["Result"], bsdf.inputs["Base Color"])
    # relief: the layers stand out as ledges, cracks cut in
    bump_in = bsdf.inputs["Normal"].links[0].from_node if bsdf.inputs["Normal"].links else None
    if bump_in is not None and bump_in.type == "BUMP":
        h = bump_in.inputs["Height"].links[0].from_socket
        ledge = _n(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(wv.outputs["Fac"], ledge.inputs[0])
        nt.links.new(steep.outputs["Result"], ledge.inputs[1])
        crk = _n(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(crack.outputs["Result"], crk.inputs[0])
        crk.inputs[1].default_value = -1.0
        a1 = _n(nt, "ShaderNodeMath", operation="ADD")
        nt.links.new(h, a1.inputs[0])
        nt.links.new(ledge.outputs[0], a1.inputs[1])
        a2 = _n(nt, "ShaderNodeMath", operation="ADD")
        nt.links.new(a1.outputs[0], a2.inputs[0])
        nt.links.new(crk.outputs[0], a2.inputs[1])
        nt.links.new(a2.outputs[0], bump_in.inputs["Height"])
        bump_in.inputs["Strength"].default_value = 0.55


# ---------- river: flowing ripples, deeper colour, foam at the banks ----------
def river(bpy):
    m = bpy.data.materials.get("water")
    if m is None or not m.use_nodes:
        return
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Emission Strength"].default_value = 0.0
    bsdf.inputs["Base Color"].default_value = (0.04, 0.22, 0.26, 1)
    bsdf.inputs["Roughness"].default_value = 0.03
    bsdf.inputs["IOR"].default_value = 1.33
    geo = _n(nt, "ShaderNodeNewGeometry")
    mp = _n(nt, "ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.4, 0.35, 1.0)  # stretched along the flow
    drv = mp.inputs["Location"].driver_add("default_value", 1).driver  # the water slides downstream with the frame number
    drv.type = "SCRIPTED"
    drv.expression = "frame * 0.12"
    nt.links.new(geo.outputs["Position"], mp.inputs["Vector"])
    rp = _n(nt, "ShaderNodeTexNoise", noise_dimensions="3D")
    rp.inputs["Scale"].default_value, rp.inputs["Detail"].default_value = 9.0, 5
    nt.links.new(mp.outputs["Vector"], rp.inputs["Vector"])
    bump = _n(nt, "ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.35, 0.03
    nt.links.new(rp.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    # foam: near the banks (|x| close to 3) and in broken streaks
    sep = _n(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Position"], sep.inputs[0])
    ab = _n(nt, "ShaderNodeMath", operation="ABSOLUTE")
    nt.links.new(sep.outputs["X"], ab.inputs[0])
    edge = _n(nt, "ShaderNodeMapRange", clamp=True)
    nt.links.new(ab.outputs[0], edge.inputs["Value"])
    edge.inputs["From Min"].default_value, edge.inputs["From Max"].default_value = 2.2, 3.0
    fn = _n(nt, "ShaderNodeMapRange", clamp=True)
    nt.links.new(rp.outputs["Fac"], fn.inputs["Value"])
    fn.inputs["From Min"].default_value, fn.inputs["From Max"].default_value = 0.5, 0.62
    fm = _n(nt, "ShaderNodeMath", operation="MULTIPLY")
    nt.links.new(edge.outputs["Result"], fm.inputs[0])
    nt.links.new(fn.outputs["Result"], fm.inputs[1])
    mx = _n(nt, "ShaderNodeMix", data_type="RGBA")
    nt.links.new(fm.outputs[0], mx.inputs["Factor"])
    mx.inputs["A"].default_value = (0.04, 0.22, 0.26, 1)
    mx.inputs["B"].default_value = (0.9, 0.93, 0.95, 1)
    nt.links.new(mx.outputs["Result"], bsdf.inputs["Base Color"])
    r2 = _n(nt, "ShaderNodeMix", data_type="FLOAT")
    nt.links.new(fm.outputs[0], r2.inputs["Factor"])
    r2.inputs["A"].default_value, r2.inputs["B"].default_value = 0.03, 0.8
    nt.links.new(r2.outputs["Result"], bsdf.inputs["Roughness"])


# ---------- bridge: truss lattice, rail posts, sleepers ----------
def bridge(g):
    bpy, box, mat, key_vis = g["bpy"], g["box"], g["mat"], g["key_vis"]
    DECK_Z, segs = g["DECK_Z"], g["segs"]
    steel = bpy.data.materials["steel"]
    steel_o = bpy.data.materials["steel_orange"]
    dark = mat("rail_dark", (0.12, 0.12, 0.13), rough=0.5, metal=0.8)
    # box-section arch: two side chords per segment, grown with the segment
    by_half = {}
    for (o, cx, cz, t_on) in segs:
        for sy in (-0.78, 0.78):
            c = box("chord", (cx, sy, cz), (o.scale[0] * 2, 0.06, 0.08), steel)
            c.rotation_euler = o.rotation_euler
            c.location.z += 0.33
            key_vis(c, t_on, pop=0.25)
            c2 = box("chord", (cx, sy, cz - 0.33), (o.scale[0] * 2, 0.06, 0.08), steel)
            c2.rotation_euler = o.rotation_euler
            key_vis(c2, t_on, pop=0.25)
        by_half.setdefault(cx > 0, []).append((cx, cz, t_on))
    # rail posts, track rails and sleepers on the deck
    for i in range(-48, 49, 2):
        for s in (-1, 1):
            box("post", (i * 1.0, 0.52 * s, DECK_Z + 0.36), (0.05, 0.05, 0.34), dark)
    for s in (-1, 1):
        box("track", (0, 0.16 * s, DECK_Z + 0.27), (96, 0.04, 0.05), dark)
    for i in range(-48, 49):
        box("sleeper", (i * 1.0, 0, DECK_Z + 0.24), (0.14, 0.5, 0.03), dark)


# ---------- vegetation: more trees, shrubs, grass tufts ----------
def vegetation(g):
    bpy, S = g["bpy"], g["S"]
    import bmesh
    rnd = random.Random(23)
    t = bpy.data.objects.get("terrain")
    if t is None:
        return
    me = t.data
    old = me.attributes["Col"].data
    # shrub: squashed icosphere; tuft: three crossed thin cones
    sm = bpy.data.meshes.new("shrub")
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.22)
    bmesh.ops.scale(bm, vec=(1.3, 1.3, 0.8), verts=bm.verts)
    bm.to_mesh(sm)
    bm.free()
    gm = bpy.data.meshes.new("tuft")
    bm = bmesh.new()
    for k in range(4):
        r = bmesh.ops.create_cone(bm, cap_ends=False, segments=3, radius1=0.06, radius2=0.0, depth=0.3)
        bmesh.ops.rotate(bm, verts=r["verts"], cent=(0, 0, 0), matrix=__import__("mathutils").Matrix.Rotation(k * 0.8, 3, "Z"))
        bmesh.ops.translate(bm, verts=r["verts"], vec=(0.05 * math.cos(k * 1.6), 0.05 * math.sin(k * 1.6), 0.15))
    bm.to_mesh(gm)
    bm.free()
    for me_, rgb in ((sm, (0.10, 0.20, 0.06)), (gm, (0.30, 0.34, 0.10))):
        m = bpy.data.materials.new(me_.name + "_m")
        m.use_nodes = True
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        oi = nt.nodes.new("ShaderNodeObjectInfo")
        rp = nt.nodes.new("ShaderNodeValToRGB")
        rp.color_ramp.elements[0].color = (*(c * 0.6 for c in rgb), 1)
        rp.color_ramp.elements[1].color = (*(c * 1.25 for c in rgb), 1)
        nt.links.new(oi.outputs["Random"], rp.inputs["Fac"])
        nt.links.new(rp.outputs["Color"], b.inputs["Base Color"])
        b.inputs["Roughness"].default_value = 0.9
        me_.materials.append(m)
    ns = ng = 0
    for p in me.polygons:
        c = p.center
        if c.z < 0.5 or c.z > 38 or p.normal.z < 0.75 or abs(c.x) < 3:
            continue
        v = old[p.index].color
        green = v[1] > v[0] + 0.02
        for kind, prob, cap in (("shrub", 0.35 if green else 0.06, 1800), ("tuft", 0.9 if green else 0.35, 5000)):
            if rnd.random() > prob:
                continue
            if kind == "shrub" and ns >= cap or kind == "tuft" and ng >= cap:
                continue
            for _ in range(1 if kind == "shrub" else 2):
                o = bpy.data.objects.new(kind, sm if kind == "shrub" else gm)
                o.location = (c.x + rnd.uniform(-0.6, 0.6), c.y + rnd.uniform(-0.6, 0.6), c.z - 0.02)
                k = rnd.uniform(0.8, 1.6) if kind == "shrub" else rnd.uniform(0.5, 1.2)
                o.scale = (k, k, k)
                o.rotation_euler[2] = rnd.uniform(0, 6.28)
                S.collection.objects.link(o)
            ns += kind == "shrub"
            ng += kind == "tuft"
    print(f"vegetation: {ns} shrubs, {ng} tuft groups", flush=True)


# ---------- life: birds and clouds ----------
def life(g):
    bpy, S, F, TL = g["bpy"], g["S"], g["F"], g["TL"]
    rnd = random.Random(5)
    END = TL[-1]
    wing = bpy.data.meshes.new("wing")
    wing.from_pydata([(0, 0, 0), (0.9, 0.12, 0), (0.7, -0.05, 0.0), (0.0, 0.18, 0)], [], [(0, 2, 1), (0, 1, 3)])
    dark = bpy.data.materials.new("bird")
    dark.use_nodes = True
    dark.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.04, 0.04, 0.05, 1)
    wing.materials.append(dark)
    for b in range(9):  # a loose flock crossing the gorge
        root = bpy.data.objects.new("bird", None)
        S.collection.objects.link(root)
        y0, z0 = rnd.uniform(-70, -40), rnd.uniform(34, 52)
        x0 = -70 + b * 1.4
        root.location = (x0, y0, z0)
        root.keyframe_insert("location", frame=1)
        root.location = (x0 + 190, y0 + rnd.uniform(-8, 8), z0 + rnd.uniform(-3, 4))
        root.keyframe_insert("location", frame=F(END))
        root.rotation_euler = (0, 0, 0)
        for s in (-1, 1):
            w = bpy.data.objects.new("w", wing)
            w.parent = root
            w.scale = (s, 1, 1)
            w.rotation_mode = "XYZ"
            ph = rnd.uniform(0, 6.28)
            for f in range(1, F(END), 6):
                w.rotation_euler = (0, 0.55 * math.sin(f * 0.9 + ph), 0)
                w.keyframe_insert("rotation_euler", frame=f)
            S.collection.objects.link(w)
        for c in root.children:
            pass
    # clouds: flat clusters of soft white blobs drifting slowly
    cm = bpy.data.materials.new("cloud")
    cm.use_nodes = True
    cb = cm.node_tree.nodes["Principled BSDF"]
    cb.inputs["Base Color"].default_value = (1, 1, 1, 1)
    cb.inputs["Roughness"].default_value = 1.0
    cb.inputs["Emission Color"].default_value = (1, 0.95, 0.88, 1)
    cb.inputs["Emission Strength"].default_value = 0.35
    for k in range(7):
        cx, cy, cz = rnd.uniform(-160, 160), rnd.uniform(150, 280), rnd.uniform(95, 150)
        grp = bpy.data.objects.new("cloud", None)
        S.collection.objects.link(grp)
        for j in range(rnd.randint(5, 9)):
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=rnd.uniform(9, 18),
                                                  location=(cx + rnd.uniform(-26, 26), cy + rnd.uniform(-6, 6), cz + rnd.uniform(-3, 3)))
            o = bpy.context.object
            o.scale.z = 0.35
            o.data.materials.append(cm)
            o.visible_shadow = False
            for pp in o.data.polygons:
                pp.use_smooth = True
            o.modifiers.new('soft', 'SUBSURF').levels = 2
            o.parent = grp
        grp.location = (0, 0, 0)
        grp.keyframe_insert("location", frame=1)
        grp.location = (rnd.uniform(15, 30), 0, 0)
        grp.keyframe_insert("location", frame=F(END))


# ---------- camera: handheld sway and depth of field ----------
def camera(g):
    cam, cam_d, tgt, bpy = g["cam"], g["cam_d"], g["tgt"], g["bpy"]
    for obj, strength, scale in ((cam, 0.05, 40.0), (tgt, 0.18, 55.0)):
        ad = obj.animation_data
        if ad is None or ad.action is None:
            continue
        layers = getattr(ad.action, "layers", None)
        fcs = []
        if layers:
            for st in layers[0].strips:
                for cb in st.channelbags:
                    fcs.extend(cb.fcurves)
        else:
            fcs = list(ad.action.fcurves)
        for i, fc in enumerate(fcs):
            md = fc.modifiers.new("NOISE")
            md.scale, md.strength, md.phase = scale, strength, 7.0 * i + 1
            md.depth = 1
    cam_d.dof.use_dof = os.environ.get("NODOF") != "1"
    cam_d.dof.focus_object = tgt
    cam_d.dof.aperture_fstop = 9.0  # gentle: close shots soften their background, wide shots stay crisp


def enhance(g):
    bpy = g["bpy"]
    strata(bpy)
    river(bpy)
    bridge(g)
    vegetation(g)
    life(g)
    camera(g)
    print("scene realism applied", flush=True)
