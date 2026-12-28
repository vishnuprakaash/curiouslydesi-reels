"""Realism upgrades for spec-driven (engine.py) reels, e.g. Navapur (Dec 26 2026): soft rolling ground without the tile pattern,
trees, shrubs and grass away from the station, distant hills, clouds, birds, lamp posts and overhead masts along the platform.
Called from engine.py in the realistic look only:  import realism_engine; realism_engine.enhance(globals())
Everything is procedural, CPU, no downloads.
"""
import math
import random

import realism_scene


def ground(g):
    bpy = g["bpy"]
    t = bpy.data.objects.get("ground")
    if t is None:
        return
    me = t.data
    old = me.attributes["Col"].data
    acc = [[0.0, 0.0, 0.0] for _ in me.vertices]
    cnt = [0] * len(me.vertices)
    for p in me.polygons:
        c = old[p.index].color
        for v in p.vertices:
            for k in range(3):
                acc[v][k] += c[k]
            cnt[v] += 1
    ca = me.color_attributes.new("Col2", "FLOAT_COLOR", "POINT")
    for i, a in enumerate(acc):
        n = max(cnt[i], 1)
        ca.data[i].color = (a[0] / n, a[1] / n, a[2] / n, 1)
    for m in me.materials:
        for nd in m.node_tree.nodes:
            if nd.type == "VERTEX_COLOR":
                nd.layer_name = "Col2"
    for p in me.polygons:
        p.use_smooth = True
    sub = t.modifiers.new("fine", "SUBSURF")
    sub.levels = sub.render_levels = 2
    tex = bpy.data.textures.new("field", "CLOUDS")
    tex.noise_scale, tex.noise_depth = 1.1, 3
    dis = t.modifiers.new("furrows", "DISPLACE")
    dis.texture, dis.strength, dis.mid_level = tex, 0.35, 0.5


def scatter(g):
    """Trees, shrubs and grass tufts on the plain, kept clear of the station, tracks and platform (|y| < 24)."""
    bpy, S = g["bpy"], g["S"]
    import bmesh
    from mathutils import Matrix
    rnd = random.Random(31)

    def mesh(name, build):
        me = bpy.data.meshes.new(name)
        bm = bmesh.new()
        build(bm)
        bm.to_mesh(me)
        bm.free()
        for p in me.polygons:
            p.use_smooth = True
        return me

    def cone(bm, r1, r2, d, z, seg=6):
        r = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r1, radius2=r2, depth=d)
        bmesh.ops.translate(bm, verts=r["verts"], vec=(0, 0, z))

    def tree(bm):  # broad rounded crown on a trunk, like village trees (neem/banyan type)
        cone(bm, 0.12, 0.09, 1.6, 0.8, 6)
        for dx, dy, dz, rad in ((0, 0, 2.3, 1.5), (0.8, 0.3, 2.0, 1.1), (-0.7, -0.2, 2.1, 1.2), (0.1, -0.8, 2.0, 1.0)):
            r = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=rad)
            bmesh.ops.translate(bm, verts=r["verts"], vec=(dx, dy, dz))

    def shrub(bm):
        r = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.7)
        bmesh.ops.scale(bm, vec=(1.3, 1.3, 0.8), verts=r["verts"])
        bmesh.ops.translate(bm, verts=r["verts"], vec=(0, 0, 0.4))

    def tuft(bm):
        for k in range(5):
            r = bmesh.ops.create_cone(bm, cap_ends=False, segments=3, radius1=0.05, radius2=0.0, depth=0.5)
            bmesh.ops.rotate(bm, verts=r["verts"], cent=(0, 0, 0), matrix=Matrix.Rotation(k * 0.7, 3, "Z"))
            bmesh.ops.translate(bm, verts=r["verts"], vec=(0.08 * math.cos(k * 1.3), 0.08 * math.sin(k * 1.3), 0.25))

    kinds = (
        ("tree", mesh("tree_m", tree), (0.07, 0.20, 0.05), 0.0, 220, (1.2, 2.6)),
        ("shrub", mesh("shrub_m", shrub), (0.10, 0.22, 0.06), 0.0, 400, (0.9, 1.8)),
        ("tuft", mesh("tuft_m", tuft), (0.32, 0.36, 0.12), 0.0, 1800, (1.0, 2.4)),
    )
    for name, me, rgb, _, count, (k0, k1) in kinds:
        m = bpy.data.materials.new(name + "_mat")
        m.use_nodes = True
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        oi = nt.nodes.new("ShaderNodeObjectInfo")
        rp = nt.nodes.new("ShaderNodeValToRGB")
        rp.color_ramp.elements[0].color = (*(c * 0.65 for c in rgb), 1)
        rp.color_ramp.elements[1].color = (*(c * 1.3 for c in rgb), 1)
        nt.links.new(oi.outputs["Random"], rp.inputs["Fac"])
        nt.links.new(rp.outputs["Color"], b.inputs["Base Color"])
        b.inputs["Roughness"].default_value = 0.9
        me.materials.append(m)
        placed = 0
        while placed < count:
            x, y = rnd.uniform(-190, 190), rnd.uniform(-190, 190)
            if abs(y) < 24 or (name != "tree" and abs(y) < 30):
                continue
            o = bpy.data.objects.new(name, me)
            o.location = (x, y, g["ground_z"](x, y) - 0.05)
            k = rnd.uniform(k0, k1)
            o.scale = (k, k, k * rnd.uniform(0.9, 1.3))
            o.rotation_euler[2] = rnd.uniform(0, 6.28)
            S.collection.objects.link(o)
            placed += 1


def hills(g):
    """Soft blue-green ridges on the horizon (the haze pass does the rest)."""
    bpy, S = g["bpy"], g["S"]
    rnd = random.Random(8)
    cx, cy = (g.get("BL") or {}).get("hills_center") or (0.0, 0.0)  # long-form worlds are far from the origin
    m = bpy.data.materials.new("far_hills")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.16, 0.24, 0.14, 1)
    b.inputs["Roughness"].default_value = 1.0
    for i in range(26):
        a = rnd.uniform(0, 6.28)
        d = rnd.uniform(520, 800) + float((g.get("BL") or {}).get("hills_pad", 0))
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1.0, location=(cx + d * math.cos(a), cy + d * math.sin(a), -10))
        o = bpy.context.object
        o.scale = (rnd.uniform(140, 260), rnd.uniform(90, 160), rnd.uniform(14, 34))
        for p in o.data.polygons:
            p.use_smooth = True
        o.data.materials.append(m)
        o.visible_shadow = False


def station(g):
    """Lamp posts along the platform edge and overhead masts with a wire (Navapur platform is at y 3..9, x -50..50)."""
    box, S, bpy = g["box"], g["S"], g["bpy"]
    for i in range(-5, 6):
        x = i * 9.0
        box((x, 9.3, 2.6), (0.18, 0.18, 4.0), "dark")
        box((x, 9.0, 4.6), (0.9, 0.5, 0.15), "steel")
    for i in range(-5, 6):
        x = i * 10.0
        box((x, -3.2, 4.6), (0.22, 0.22, 9.2), "steel")
    box((0, -3.2, 8.8), (110, 0.05, 0.05), "dark")  # overhead wire
    box((0, 0.0, 7.6), (110, 0.04, 0.04), "dark")


def enhance(g):
    custom = bool((g.get("BL") or {}).get("hills_center"))  # spec-placed world: no Navapur scatter or station
    ground(g)
    if g["BL"].get("scenery", True):  # `"scenery": false` = an indoor/studio scene (a kitchen): no trees, hills, clouds or birds
        if not custom:
            scatter(g)
        hills(g)
        g2 = dict(g)
        g2["TL"] = [g["END"]]  # realism_scene.life only needs the reel's end time
        realism_scene.life(g2)
    if not custom and g["BL"].get("station", True):  # platform lamp posts and masts: only for station scenes
        station(g)
    print("engine realism applied", flush=True)
