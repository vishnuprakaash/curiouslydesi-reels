"""Real-looking foliage for every Blender reel (Jan 1 2027; Vishnu: "tree tops are round blobs without leaves").

The rule behind it: a tree is a trunk, forking branches and a crown made of hundreds of separate leaves (pointed, slightly folded, each
turned a different way, each a slightly different green), with an uneven outline (several lobes, gaps, a few dead-looking twigs), never a
smooth ball. Pure geometry + one vertex colour, no textures, no alpha, so it renders at the same cost as any mesh on the free runners.

  crown_mesh(bpy, seed, kind="broad"|"round"|"palm"|"conifer", leaves=320) -> bpy mesh (trunk+branches+leaves, one material slot each)
  leaf_material(bpy, name, base)                                          -> Principled material reading the per-leaf colour attribute
  bark_material(bpy)
"""
import math
import random

import bmesh
from mathutils import Matrix, Vector

_mats = {}


def leaf_material(bpy, name="leafmat", base=(0.16, 0.36, 0.09)):
    if name in _mats:
        return _mats[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    ca = nt.nodes.new("ShaderNodeVertexColor")
    ca.layer_name = "lc"
    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    mul.inputs["B"].default_value = (*base, 1)
    nt.links.new(ca.outputs["Color"], mul.inputs["A"])
    oc = nt.nodes.new("ShaderNodeObjectInfo")      # per-object tint (o.color): trees of one species are not one green (Jan 2 2027)
    tint = nt.nodes.new("ShaderNodeMix")
    tint.data_type, tint.blend_type = "RGBA", "MULTIPLY"
    tint.inputs["Factor"].default_value = 1.0
    nt.links.new(mul.outputs["Result"], tint.inputs["A"])
    nt.links.new(oc.outputs["Color"], tint.inputs["B"])
    nt.links.new(tint.outputs["Result"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.55
    try:
        b.inputs["Subsurface Weight"].default_value = 0.15
        b.inputs["Subsurface Radius"].default_value = (0.3, 0.6, 0.1)
    except Exception:
        pass
    try:
        b.inputs["Specular IOR Level"].default_value = 0.35
    except Exception:
        pass
    _mats[name] = m
    return m


def bark_material(bpy):
    if "bark" in _mats:
        return _mats["bark"]
    m = bpy.data.materials.new("bark")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 14.0
    noise.inputs["Detail"].default_value = 8.0
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    nt.links.new(geo.outputs["Position"], noise.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.05, 0.03, 0.02, 1)
    ramp.color_ramp.elements[1].color = (0.22, 0.15, 0.09, 1)
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.95
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.6
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    _mats["bark"] = m
    return m


def _leaf(bm, lay, centre, direction, size, colour, rnd):
    """One pointed leaf (6 vertices, folded along the mid-rib) at `centre`, pointing along `direction`."""
    d = Vector(direction).normalized()
    up = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
    side = d.cross(up).normalized()
    nrm = side.cross(d).normalized()
    roll = rnd.uniform(0, 6.28)
    side = side * math.cos(roll) + nrm * math.sin(roll)
    nrm = side.cross(d).normalized()
    L, W = size, size * rnd.uniform(0.42, 0.6)
    fold = W * 0.35
    pts = [centre,
           centre + d * L * 0.35 + side * W * 0.5 + nrm * fold,
           centre + d * L * 0.75 + side * W * 0.32 + nrm * fold * 0.6,
           centre + d * L,
           centre + d * L * 0.75 - side * W * 0.32 + nrm * fold * 0.6,
           centre + d * L * 0.35 - side * W * 0.5 + nrm * fold]
    vs = [bm.verts.new(p) for p in pts]
    mid = bm.verts.new(centre + d * L * 0.5 - nrm * fold * 0.3)
    for a, b in ((0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 0)):
        try:
            f = bm.faces.new((vs[a], vs[b], mid))
        except ValueError:
            continue
        for lp in f.loops:
            lp[lay] = colour


def crown_mesh(bpy, seed=1, kind="broad", leaves=1100, height=1.0):
    """Tree as a single mesh in metres, base at the origin, about 7 m tall for height=1.0. Material slots: 0 bark, 1 leaves."""
    rnd = random.Random(seed)
    bm = bmesh.new()
    lay = bm.loops.layers.color.new("lc")
    leaves_bm = bmesh.new()
    llay = leaves_bm.loops.layers.color.new("lc")
    H = 7.0 * height * rnd.uniform(0.85, 1.2)
    tr = 0.22 * height * rnd.uniform(0.9, 1.2)

    def limb(a, b, r0, r1):
        d = Vector(b) - Vector(a)
        r = bmesh.ops.create_cone(bm, cap_ends=False, segments=6, radius1=r0, radius2=r1, depth=d.length)
        q = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix()
        bmesh.ops.rotate(bm, verts=r["verts"], cent=(0, 0, 0), matrix=q)
        bmesh.ops.translate(bm, verts=r["verts"], vec=(Vector(a) + Vector(b)) / 2)

    if kind == "palm":
        lean = rnd.uniform(-0.6, 0.6)
        top = Vector((lean, rnd.uniform(-0.3, 0.3), H))
        limb((0, 0, 0), top, tr * 0.9, tr * 0.6)
        for k in range(11):
            a = k / 11 * 6.28 + rnd.uniform(-0.2, 0.2)
            droop = rnd.uniform(0.2, 0.7)
            d = Vector((math.cos(a), math.sin(a), 0.5 - droop))
            for j in range(14):
                t = j / 13
                p = top + d * (t * 3.6) + Vector((0, 0, -t * t * 1.2))
                for s in (-1, 1):
                    sd = d.cross(Vector((0, 0, 1))).normalized() * s
                    _leaf(leaves_bm, llay, p, (sd * 0.9 + d * 0.4 + Vector((0, 0, -0.5))), 0.9 * (1 - 0.4 * t), _col(rnd), rnd)
        return _finish(bpy, bm, leaves_bm, f"palm{seed}")

    # trunk with a slight lean, then 3-5 forking limbs
    lean = Vector((rnd.uniform(-0.5, 0.5), rnd.uniform(-0.5, 0.5), 0))
    fork = Vector((0, 0, H * 0.38)) + lean
    limb((0, 0, 0), fork, tr, tr * 0.75)
    tips = []
    nb = rnd.randint(3, 5)
    for i in range(nb):
        a = i / nb * 6.28 + rnd.uniform(-0.5, 0.5)
        reach = H * rnd.uniform(0.28, 0.45) if kind != "conifer" else H * 0.1
        tip = fork + Vector((math.cos(a) * reach, math.sin(a) * reach, H * rnd.uniform(0.32, 0.55)))
        limb(fork, tip, tr * 0.6, tr * 0.25)
        tips.append(tip)
        for _ in range(rnd.randint(1, 3)):                     # twigs
            a2 = a + rnd.uniform(-1.1, 1.1)
            t2 = tip + Vector((math.cos(a2), math.sin(a2), rnd.uniform(0.1, 0.8))) * rnd.uniform(0.8, 1.6) * height
            limb(tip, t2, tr * 0.2, tr * 0.08)
            tips.append(t2)

    # crown = several lobes (an uneven outline), leaves only near each lobe's surface, a few gaps
    lobes = []
    for t in tips:
        lobes.append((t + Vector((0, 0, rnd.uniform(0.2, 1.0))), rnd.uniform(1.6, 2.6) * height))
    n = int(leaves * (0.7 + 0.3 * height) * 1.0)
    tries = 0
    while n > 0 and tries < n * 30:
        tries += 1
        c, r = rnd.choice(lobes)
        v = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 0.8)))
        if v.length < 1e-3:
            continue
        v.normalize()
        shell = rnd.uniform(0.55, 1.0) ** 0.5
        p = c + v * r * shell
        if kind == "conifer":
            p = Vector((p.x * (1 - p.z / (H * 1.1)), p.y * (1 - p.z / (H * 1.1)), p.z * 0.9 + H * 0.15))
        if rnd.random() < 0.06:                                # gap: light shows through the crown
            continue
        outward = (p - c).normalized() * 0.7 + Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.3, 1.0))) * 0.6
        _leaf(leaves_bm, llay, p, outward, rnd.uniform(0.38, 0.62) * height, _col(rnd, v.z), rnd)
        n -= 1
    return _finish(bpy, bm, leaves_bm, f"{kind}{seed}")


def _col(rnd, z=0.0):
    # per-leaf brightness/hue variation; upward-facing leaves are lighter (sun), with a few yellow-green young leaves
    k = rnd.uniform(0.65, 1.2) * (0.9 + 0.2 * max(-1.0, min(1.0, z)))
    y = 1.5 if rnd.random() < 0.12 else 1.0
    return (min(1.4, k * y * 1.05), k * 1.0, k * (0.75 if y > 1 else 0.9), 1.0)


def _finish(bpy, bm, leaves_bm, name):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    lm = bpy.data.meshes.new(name + "_l")
    leaves_bm.to_mesh(lm)
    leaves_bm.free()
    # join leaves into the same mesh (two material slots)
    import bmesh as _b
    b2 = _b.new()
    b2.from_mesh(me)
    nb = len(b2.faces)
    b2.from_mesh(lm)
    lay = b2.loops.layers.color.get("lc") or b2.loops.layers.color.new("lc")
    b2.faces.ensure_lookup_table()
    for i, f in enumerate(b2.faces):
        f.material_index = 0 if i < nb else 1
        f.smooth = i < nb
    b2.to_mesh(me)
    b2.free()
    bpy.data.meshes.remove(lm)
    me.materials.append(bark_material(bpy))
    me.materials.append(leaf_material(bpy))
    return me
