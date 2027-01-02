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
    sub.levels = sub.render_levels = 1 if g.get("GK") == "mountains" else 2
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
    import props_hill
    from mathutils import Matrix
    rnd = random.Random(31)
    anchors, world_r, blocked = _world(g)
    multi = len(anchors) > 1

    hilly = g.get("GK") == "mountains"
    T = g.get("TERR")
    keep = []          # towns, stations, tea gardens: no wild trees inside
    if hilly:
        for p in g["BL"].get("props", []):
            if p.get("kind") in ("hilltown", "teagarden", "hillstation"):
                keep.append((p["pos"][0], p["pos"][1], float(p.get("w", p.get("length", 50))) / 2 + 4, float(p.get("d", 36)) / 2 + 4))
            elif p.get("shape") == "zigzag":      # the legs are the point of the picture: no trees across them
                keep.append((p["pos"][0], p["pos"][1], float(p.get("w", 90)) / 2 + 28, float(p.get("rise_y", 22)) * int(p.get("legs", 3)) / 2 + 14))
            elif p.get("shape") == "loop":
                keep.append((p["pos"][0], p["pos"][1], float(p.get("r", 24)) + 5, float(p.get("r", 24)) + 5))
    sight = g.get("SIGHT") or []

    def open_view(x, y):
        """Nothing wild grows between a shot's camera and what it looks at."""
        for (ax, ay), (bx, by) in sight:
            dx, dy = bx - ax, by - ay
            u = ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy or 1.0)
            if -0.1 < u < 1.05 and math.hypot(x - ax - dx * u, y - ay - dy * u) < 5.0 + 16.0 * max(0.0, u):
                return False
        return True

    def spot():
        if hilly:
            return rnd.uniform(-420, 420), rnd.uniform(-230, 330)
        if not multi:
            return rnd.uniform(-190, 190), rnd.uniform(-190, 190)
        ax, ay = rnd.choice(anchors)
        return ax + rnd.gauss(0, 80), ay + rnd.gauss(0, 80)

    def clear(x, y):
        if hilly:
            return not T.near_track(x, y, 7.0) and not any(abs(x - a) < w and abs(y - b) < d for a, b, w, d in keep) and open_view(x, y)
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

    dens = float(g.get("DENSITY", 1.0))   # layers.instancing.density: x the number of trees, shrubs and tufts (Jan 2 2027)
    kinds = (
        ("tree", [props_hill.conifer(g, i) for i in range(6)] if hilly else [foliage.crown_mesh(bpy, 100 + i, (("conifer",) * 4 if hilly else ("broad", "round", "broad", "conifer"))[i % 4], 1100) for i in range(5)], (0.07, 0.20, 0.05), 0.0, 1500 if hilly else 160, (1.3, 2.9) if hilly else (0.7, 1.5)),
        ("shrub", [foliage.crown_mesh(bpy, 200 + i, "round", 420) for i in range(4)], (0.10, 0.22, 0.06), 0.0, 260, (0.16, 0.34)) if hilly else ("shrub", mesh("shrub_m", shrub), (0.10, 0.22, 0.06), 0.0, 400, (0.9, 1.8)),
        ("tuft", mesh("tuft_m", tuft), (0.32, 0.36, 0.12), 0.0, 1800, (1.0, 2.4)),
    )
    for name, me, rgb, _, count, (k0, k1) in kinds:
        count = int(count * dens)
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
                o.rotation_euler = (rnd.uniform(-0.05, 0.05), rnd.uniform(-0.05, 0.05), rnd.uniform(0, 6.28))
                v = rnd.uniform(0.82, 1.18)
                o.color = (v * rnd.uniform(0.92, 1.05), v, v * rnd.uniform(0.88, 1.02), 1.0)   # per-tree tint: leaf material multiplies by Object Color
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
    m = g["M"]((0.16, 0.24, 0.14), rough=1.0, kind="hill")     # detail.py "hill": treeline, bare rock, gullies, ridges (not one green)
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
        if g.get("glow"):
            box((x, 9.0, 4.48), (0.6, 0.3, 0.08), g["glow"]((1.0, 0.93, 0.78), 5.0))   # the lamp itself: emits, and the lights layer adds its light
    for i in range(-5, 6):
        x = i * 10.0
        box((x, -3.2, 4.6), (0.22, 0.22, 9.2), "steel")
    box((0, -3.2, 8.8), (110, 0.05, 0.05), "dark")  # overhead wire
    box((0, 0.0, 7.6), (110, 0.04, 0.04), "dark")


def enhance(g):
    ground(g)
    if g["BL"].get("scenery", True):  # `"scenery": false` = an indoor/studio scene (a kitchen): no trees, hills, clouds or birds
        scatter(g)
        if g.get("GK") != "mountains":   # real terrain brings its own hills and range
            hills(g)
        if str(g["BL"].get("mood") or g["BL"].get("sky") or "").lower() != "night":   # clouds and birds are a day sky: none at night (Jan 2 2027)
            g2 = dict(g)
            g2["TL"] = [g["END"]]  # realism_scene.life only needs the reel's end time
            realism_scene.life(g2)
    if g["BL"].get("station", True) and g.get("GK") != "mountains":  # platform lamp posts and masts: only for station scenes
        station(g)
    print("engine realism applied", flush=True)
