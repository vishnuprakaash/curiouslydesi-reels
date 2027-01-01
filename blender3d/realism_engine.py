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


def _world(g):
    """(anchors, r, blocked): where the props are (so trees and hills follow the WORLD, not a fixed 190 m box around the origin),
    the radius of that world, and rectangles to keep clear (water, viaduct, tracks, road, cutaway, tunnel hill). Jan 1 2027: a far-hill
    ring built for a 190 m scene sat 40 m from the camera in a 2 km world and filled the frame with one flat colour."""
    props = g["BL"].get("props", [])
    pts = [(float(p["pos"][0]), float(p["pos"][1])) for p in props if p.get("pos") and p.get("kind") not in ("section", "sign", "line")]
    if len(pts) < 2:
        return [(0.0, 0.0)], 190.0, []
    r = max(math.hypot(x, y) for x, y in pts)
    blocked = []
    for p in props:
        k, pos = p.get("kind"), p.get("pos") or [0, 0]
        x, y = float(pos[0]), float(pos[1])
        if k == "water":
            blocked.append((x, y, float(p.get("w", 80)) / 2 + 10, float(p.get("d", 80)) / 2 + 10))
        elif k in ("viaduct", "tracks"):
            blocked.append((x, y, float(p.get("length", 300)) / 2 + 5, 14.0))
        elif k == "road":
            blocked.append((x, y, 14.0, float(p.get("length", 100)) / 2 + 5) if abs(float(p.get("rot", 0))) % 180 == 90 else (x, y, float(p.get("length", 100)) / 2 + 5, 14.0))
        elif k == "tunnel":
            blocked.append((x + 40, y, 75.0, 60.0))
        elif k in ("station", "skyline"):
            blocked.append((x, y, float(p.get("length", p.get("w", 100))) / 2 + 10, 50.0))
    return pts, r, blocked


def scatter(g):
    """Trees, shrubs and grass tufts on the plain, kept clear of the station, tracks and platform (|y| < 24)."""
    bpy, S = g["bpy"], g["S"]
    import bmesh
    import foliage
    from mathutils import Matrix
    rnd = random.Random(31)
    anchors, world_r, blocked = _world(g)
    multi = len(anchors) > 1

    def spot():
        if not multi:
            return rnd.uniform(-190, 190), rnd.uniform(-190, 190)
        ax, ay = rnd.choice(anchors)
        return ax + rnd.gauss(0, 80), ay + rnd.gauss(0, 80)

    keep_clear = g["BL"].get("keep_clear", [])  # [[x, y, r], ...] no trees/shrubs/grass inside (a cover still's camera corridor)

    def clear(x, y):
        if any((x - kx) ** 2 + (y - ky) ** 2 < kr * kr for kx, ky, kr in keep_clear):
            return False
        if not multi:
            return abs(y) >= 24
        return not any(abs(x - bx) < hw and abs(y - by) < hd for bx, by, hw, hd in blocked)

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
        ("tree", [foliage.crown_mesh(bpy, 100 + i, ("broad", "round", "broad", "conifer")[i % 4], 1100) for i in range(5)], (0.07, 0.20, 0.05), 0.0, 160, (0.7, 1.5)),
        ("shrub", mesh("shrub_m", shrub), (0.10, 0.22, 0.06), 0.0, 400, (0.9, 1.8)),
        ("tuft", mesh("tuft_m", tuft), (0.32, 0.36, 0.12), 0.0, 1800, (1.0, 2.4)),
    )
    for name, me, rgb, _, count, (k0, k1) in kinds:
        if isinstance(me, list):   # trees: real leaf crowns (foliage.py), own bark + leaf materials
            placed = 0
            while placed < count:
                x, y = spot()
                if not clear(x, y):
                    continue
                o = bpy.data.objects.new(name, rnd.choice(me))
                o.location = (x, y, g["ground_z"](x, y) - 0.05)
                k = rnd.uniform(k0, k1)
                o.scale = (k, k, k * rnd.uniform(0.9, 1.25))
                o.rotation_euler[2] = rnd.uniform(0, 6.28)
                S.collection.objects.link(o)
                placed += 1
            continue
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
            x, y = spot()
            if not clear(x, y) or (not multi and name != "tree" and abs(y) < 30):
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
    _, world_r, _ = _world(g)
    R0 = max(520.0, world_r + 480.0)          # ring radius follows the world, never closer than 480 m to anything placed in it
    sc = R0 / 650.0
    m = bpy.data.materials.new("far_hills")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.16, 0.24, 0.14, 1)
    b.inputs["Roughness"].default_value = 1.0
    for i in range(26):
        a = rnd.uniform(0, 6.28)
        d = rnd.uniform(R0, R0 * 1.5)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1.0, location=(d * math.cos(a), d * math.sin(a), -10))
        o = bpy.context.object
        o.scale = (rnd.uniform(140, 260) * sc, rnd.uniform(90, 160) * sc, rnd.uniform(14, 34) * sc)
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
    ground(g)
    if g["BL"].get("scenery", True):  # `"scenery": false` = an indoor/studio scene (a kitchen): no trees, hills, clouds or birds
        scatter(g)
        hills(g)
        g2 = dict(g)
        g2["TL"] = [g["END"]]  # realism_scene.life only needs the reel's end time
        realism_scene.life(g2)
    if g["BL"].get("station", True):  # platform lamp posts and masts: only for station scenes
        station(g)
    print("engine realism applied", flush=True)
