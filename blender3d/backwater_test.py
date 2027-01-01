"""Dec 29 2026 test (NOT in the daily pipeline): Kerala backwater scene with a houseboat, to try the Three.js checklist items in Blender.
  python backwater_test.py --out DIR --look old|new|night|rain [--res 540] [--samples 32] [--frames 0,1,2]
old   = current main look: flat water, 30 palms, no grass, realism.py preset
new   = realism_atmosphere.py + dense geometry-nodes instancing (palms, bushes, grass: size, lean, tint) + layered-ripple water + wake
night = new + moon, warm lanterns with point lights, stronger glare
rain  = new at dusk + rain streaks, ripple rings on the water, lit lanterns (round 2: real boat model, displaced wake with foam, cleaner fog)
"""
import argparse, math, os, random, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--look", default="new")
ap.add_argument("--res", type=int, default=540)
ap.add_argument("--samples", type=int, default=32)
ap.add_argument("--frames", default="0,1,2")
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
OLD, NIGHT, RAIN = A.look == "old", A.look == "night", A.look == "rain"

import bpy, bmesh
from mathutils import Matrix, Vector

bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
S.render.engine = "CYCLES"
S.cycles.device = "CPU"
S.cycles.samples = A.samples
S.cycles.use_denoising = True
S.render.resolution_x, S.render.resolution_y = A.res, A.res * 16 // 9
S.render.image_settings.file_format = "PNG"
rnd = random.Random(9)
FR = [int(x) for x in A.frames.split(",")]
STEP = 3.0


def mat(name, rgb, rough=0.8, emit=None, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit[:3], 1)
        b.inputs["Emission Strength"].default_value = emit[3]
    return m


def mesh(name, build, smooth=True):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    build(bm)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = smooth
    return me


def obj(name, me, m=None, loc=(0, 0, 0), scale=(1, 1, 1), rot=(0, 0, 0)):
    o = bpy.data.objects.new(name, me)
    if m is not None:
        me.materials.append(m)
    o.location, o.scale, o.rotation_euler = loc, scale, rot
    S.collection.objects.link(o)
    return o


# ---------------- world (Nishita-style multiple scattering sky, the node realism*.py expect) ----------------
w = bpy.data.worlds.new("w")
S.world = w
w.use_nodes = True
nt = w.node_tree
nt.nodes.clear()
sky = nt.nodes.new("ShaderNodeTexSky")
sky.sky_type = "MULTIPLE_SCATTERING"
bg = nt.nodes.new("ShaderNodeBackground")
bg.name = "Background"
wo = nt.nodes.new("ShaderNodeOutputWorld")
nt.links.new(sky.outputs[0], bg.inputs[0])
nt.links.new(bg.outputs[0], wo.inputs[0])

# ---------------- banks (terrain either side of a 18 m wide channel along +Y) ----------------
LEN, HALF = 260.0, 9.0


def bank(side):
    me = bpy.data.meshes.new("bank")
    bm = bmesh.new()
    nx, ny = 14, 90
    g = [[bm.verts.new((side * (HALF + 36.0 * i / nx), -40 + LEN * j / ny, 0)) for i in range(nx + 1)] for j in range(ny + 1)]
    for j in range(ny):
        for i in range(nx):
            bm.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]))
    bm.to_mesh(me)
    bm.free()
    for v in me.vertices:
        t = (abs(v.co.x) - HALF) / 36.0
        v.co.z = -0.5 + 0.9 * min(1, t * 6) + 0.6 * math.sin(v.co.y * .3 + side) * t + 0.15 * rnd.random()
    for p in me.polygons:
        p.use_smooth = True
    m = mat("bankmat", (0.05, 0.11, 0.03), 0.9)
    return obj("bank", me, m)


bank(-1), bank(1)

# ---------------- water ----------------
wm = bpy.data.materials.new("water")
wm.use_nodes = True
wn = wm.node_tree
wb = wn.nodes["Principled BSDF"]
wb.inputs["Base Color"].default_value = (0.015, 0.05, 0.035, 1)
wb.inputs["Roughness"].default_value = 0.03 if not OLD else 0.5
try:
    wb.inputs["IOR"].default_value = 1.33
except Exception:
    pass
WSHIFT = wn.nodes.new("ShaderNodeValue")  # animates the ripples frame to frame
if not OLD:
    geo = wn.nodes.new("ShaderNodeNewGeometry")
    mp = wn.nodes.new("ShaderNodeMapping")
    wn.links.new(geo.outputs["Position"], mp.inputs["Vector"])
    prev = None
    heights = []
    for sc, st, ax in ((0.7, 0.25, 0.3), (2.4, 0.2, 0.5), (7.0, 0.12, 1.0), (22.0, 0.06, 1.0)):  # layered ripples, coarse to fine
        mp2 = wn.nodes.new("ShaderNodeMapping")
        wn.links.new(geo.outputs["Position"], mp2.inputs["Vector"])
        mp2.inputs["Scale"].default_value = (1.0, ax, 1.0)  # stretched along the flow
        nz = wn.nodes.new("ShaderNodeTexNoise")
        nz.noise_dimensions = "4D"
        nz.inputs["Scale"].default_value = sc
        nz.inputs["Detail"].default_value = 3
        wn.links.new(mp2.outputs["Vector"], nz.inputs["Vector"])
        wn.links.new(WSHIFT.outputs[0], nz.inputs["W"])
        mu = wn.nodes.new("ShaderNodeMath")
        mu.operation = "MULTIPLY"
        wn.links.new(nz.outputs["Fac"], mu.inputs[0])
        mu.inputs[1].default_value = st
        heights.append(mu.outputs[0])
    acc = heights[0]
    for h in heights[1:]:
        ad = wn.nodes.new("ShaderNodeMath")
        ad.operation = "ADD"
        wn.links.new(acc, ad.inputs[0])
        wn.links.new(h, ad.inputs[1])
        acc = ad.outputs[0]
    if RAIN:  # rain ripple rings: Voronoi distance to the nearest drop centre, a sine of it gives concentric rings that fade out
        cxyz = wn.nodes.new("ShaderNodeCombineXYZ")
        sx = wn.nodes.new("ShaderNodeSeparateXYZ")
        wn.links.new(geo.outputs["Position"], sx.inputs[0])
        for axis in ("X", "Y"):
            m_ = wn.nodes.new("ShaderNodeMath")
            m_.operation = "MULTIPLY"
            wn.links.new(sx.outputs[axis], m_.inputs[0])
            m_.inputs[1].default_value = 2.2
            wn.links.new(m_.outputs[0], cxyz.inputs[axis])
        wn.links.new(WSHIFT.outputs[0], cxyz.inputs["Z"])
        vor = wn.nodes.new("ShaderNodeTexVoronoi")
        vor.voronoi_dimensions, vor.feature = "3D", "F1"
        vor.inputs["Scale"].default_value = 1.0
        wn.links.new(cxyz.outputs[0], vor.inputs["Vector"])
        ds = wn.nodes.new("ShaderNodeMath")
        ds.operation = "MULTIPLY"
        wn.links.new(vor.outputs["Distance"], ds.inputs[0])
        ds.inputs[1].default_value = 38.0
        sn = wn.nodes.new("ShaderNodeMath")
        sn.operation = "SINE"
        wn.links.new(ds.outputs[0], sn.inputs[0])
        fadeo = wn.nodes.new("ShaderNodeMapRange")
        wn.links.new(vor.outputs["Distance"], fadeo.inputs["Value"])
        fadeo.inputs["From Min"].default_value, fadeo.inputs["From Max"].default_value = 0.0, 0.33
        fadeo.inputs["To Min"].default_value, fadeo.inputs["To Max"].default_value = 1.0, 0.0
        rg = wn.nodes.new("ShaderNodeMath")
        rg.operation = "MULTIPLY"
        wn.links.new(sn.outputs[0], rg.inputs[0])
        wn.links.new(fadeo.outputs["Result"], rg.inputs[1])
        rg2 = wn.nodes.new("ShaderNodeMath")
        rg2.operation = "MULTIPLY"
        wn.links.new(rg.outputs[0], rg2.inputs[0])
        rg2.inputs[1].default_value = 0.09
        ad = wn.nodes.new("ShaderNodeMath")
        ad.operation = "ADD"
        wn.links.new(acc, ad.inputs[0])
        wn.links.new(rg2.outputs[0], ad.inputs[1])
        acc = ad.outputs[0]
    bump = wn.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.55
    bump.inputs["Distance"].default_value = 0.1
    wn.links.new(acc, bump.inputs["Height"])
    wn.links.new(bump.outputs["Normal"], wb.inputs["Normal"])
    # foam from the wake: the water mesh stores a per-vertex "foam" value; broken up by noise, it whitens the surface
    fa = wn.nodes.new("ShaderNodeAttribute")
    fa.attribute_name = "foam"
    fn = wn.nodes.new("ShaderNodeTexNoise")
    fn.inputs["Scale"].default_value, fn.inputs["Detail"].default_value = 9.0, 6
    wn.links.new(geo.outputs["Position"], fn.inputs["Vector"])
    fr = wn.nodes.new("ShaderNodeValToRGB")
    fr.color_ramp.elements[0].position, fr.color_ramp.elements[1].position = 0.5, 0.7
    wn.links.new(fn.outputs["Fac"], fr.inputs["Fac"])
    fm_ = wn.nodes.new("ShaderNodeMath")
    fm_.operation, fm_.use_clamp = "MULTIPLY", True
    wn.links.new(fa.outputs["Fac"], fm_.inputs[0])
    wn.links.new(fr.outputs["Color"], fm_.inputs[1])
    fmix = wn.nodes.new("ShaderNodeMix")
    fmix.data_type = "RGBA"
    fmix.inputs["A"].default_value, fmix.inputs["B"].default_value = (0.015, 0.05, 0.035, 1), (0.85, 0.9, 0.86, 1)
    wn.links.new(fm_.outputs[0], fmix.inputs["Factor"])
    wn.links.new(fmix.outputs["Result"], wb.inputs["Base Color"])
    rmix = wn.nodes.new("ShaderNodeMath")
    rmix.operation = "MAXIMUM"
    rmix.inputs[0].default_value = 0.03
    fm2 = wn.nodes.new("ShaderNodeMath")
    fm2.operation = "MULTIPLY"
    wn.links.new(fm_.outputs[0], fm2.inputs[0])
    fm2.inputs[1].default_value = 0.8
    wn.links.new(fm2.outputs[0], rmix.inputs[1])
    wn.links.new(rmix.outputs[0], wb.inputs["Roughness"])

# water mesh: fine rows around the boat so the wake can be real displacement, coarse rows elsewhere (topology fixed, heights updated per frame)
XS = [-13, -10, -8.0] + [-7 + 0.35 * i for i in range(41)] + [8.0, 10, 13]
YS = [-40 + 5 * i for i in range(7)] + [-5 + 0.35 * i for i in range(86)] + [27 + 5 * i for i in range(48)]
wme = bpy.data.meshes.new("water")
_bm = bmesh.new()
_g = [[_bm.verts.new((x, y, 0)) for x in XS] for y in YS]
for j in range(len(YS) - 1):
    for i in range(len(XS) - 1):
        _bm.faces.new((_g[j][i], _g[j][i + 1], _g[j + 1][i + 1], _g[j + 1][i]))
_bm.to_mesh(wme)
_bm.free()
for p in wme.polygons:
    p.use_smooth = True
wme.attributes.new("foam", "FLOAT", "POINT")
obj("water", wme, wm)


def update_water(sy):
    """Kelvin-style wake behind a stern at y = sy: two diverging wave arms, a churned centre trail, a little bow wave. Also fills the foam mask."""
    co, fo = [], []
    for v in wme.vertices:
        x, y = v.co.x, v.co.y
        d = sy - y
        h = foam = 0.0
        if not OLD:
            if d > 0:
                arm = 1.3 + 0.36 * d
                env = math.exp(-((abs(x) - arm) / (0.55 + 0.06 * d)) ** 2) * math.exp(-d / 8.0) * min(1.0, d / 2.0)
                wash = math.exp(-(x / (0.7 + 0.05 * d)) ** 2) * math.exp(-d / 5.0) * min(1.0, d / 1.5)
                h = 0.15 * env * math.cos(2 * math.pi * d / 1.9 + abs(x) * 0.5) + 0.05 * wash * math.cos(2 * math.pi * d / 0.8)
                foam = min(1.0, 1.1 * env + 0.8 * wash)
            else:
                h = 0.06 * math.exp(-((d + 5.8) / 0.9) ** 2) * math.exp(-(x / 1.6) ** 2)  # bow wave
                foam = 0.4 * math.exp(-((d + 5.8) / 0.7) ** 2) * math.exp(-(x / 1.4) ** 2)
        co += [x, y, h]
        fo.append(foam)
    wme.vertices.foreach_set("co", co)
    wme.attributes["foam"].data.foreach_set("value", fo)
    wme.update()

# ---------------- vegetation templates (kept hidden; geometry nodes instance them) ----------------
def tint_mat(name, a, b, rough=0.75, sss=0.2):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n = m.node_tree
    bs = n.nodes["Principled BSDF"]
    at = n.nodes.new("ShaderNodeAttribute")
    at.attribute_type, at.attribute_name = "INSTANCER", "tint"
    mx = n.nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    mx.inputs["A"].default_value, mx.inputs["B"].default_value = (*a, 1), (*b, 1)
    n.links.new(at.outputs["Fac"], mx.inputs["Factor"])
    n.links.new(mx.outputs["Result"], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = rough
    try:
        bs.inputs["Subsurface Weight"].default_value = sss
        bs.inputs["Subsurface Radius"].default_value = (0.3, 0.5, 0.1)
    except Exception:
        pass
    return m


def palm(bm, lean=0.0, h=11.0):
    prev = None
    segs = 7
    for i in range(segs + 1):
        t = i / segs
        c = (lean * t * t * 2.0, 0, h * t)
        r = 0.28 - 0.1 * t
        ring = [bm.verts.new((c[0] + r * math.cos(a * 6.2832 / 6), r * math.sin(a * 6.2832 / 6), c[2])) for a in range(6)]
        if prev:
            for k in range(6):
                bm.faces.new((prev[k], prev[(k + 1) % 6], ring[(k + 1) % 6], ring[k]))
        prev = ring
    top = (lean * 2.0, 0, h)
    for k in range(9):  # drooping fronds
        a = k * 6.2832 / 9
        d = (math.cos(a), math.sin(a))
        pts = []
        for j in range(6):
            u = j / 5
            pts.append((top[0] + d[0] * 4.2 * u, top[1] + d[1] * 4.2 * u, top[2] + 1.2 * math.sin(u * 2.4) - 2.2 * u * u))
        wv = 0.0
        row = []
        for j, pt in enumerate(pts):
            ww = 0.55 * math.sin((j + 0.6) / 6.0 * math.pi)
            row.append((bm.verts.new((pt[0] - d[1] * ww, pt[1] + d[0] * ww, pt[2])), bm.verts.new((pt[0] + d[1] * ww, pt[1] - d[0] * ww, pt[2]))))
        for j in range(5):
            bm.faces.new((row[j][0], row[j][1], row[j + 1][1], row[j + 1][0]))


def bush(bm):
    for dx, dy, dz, r in ((0, 0, .6, .9), (.6, .3, .5, .7), (-.5, -.2, .5, .75)):
        q = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r)
        bmesh.ops.translate(bm, verts=q["verts"], vec=(dx, dy, dz))


def clump(bm):
    for k in range(7):
        q = bmesh.ops.create_cone(bm, cap_ends=False, segments=3, radius1=0.05, radius2=0.0, depth=0.9)
        bmesh.ops.rotate(bm, verts=q["verts"], cent=(0, 0, 0), matrix=Matrix.Rotation(0.25, 3, "X"))
        bmesh.ops.translate(bm, verts=q["verts"], vec=(0, 0.12, 0.45))
        bmesh.ops.rotate(bm, verts=q["verts"], cent=(0, 0, 0), matrix=Matrix.Rotation(k * 0.9, 3, "Z"))


palm_m = tint_mat("palmleaf", (0.04, 0.17, 0.03), (0.16, 0.30, 0.05))
bark_m = mat("palmbark", (0.18, 0.13, 0.09), 0.9)
bush_m = tint_mat("bushm", (0.03, 0.13, 0.03), (0.10, 0.26, 0.05))
grass_m = tint_mat("grassm", (0.12, 0.26, 0.05), (0.30, 0.40, 0.09))


def template(name, build_fn, mats):
    me = mesh(name, build_fn, smooth=True)
    for m in mats:
        me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    return o


def palm_with_trunk(lean):
    def f(bm):
        palm(bm, lean)
    me = mesh("palm", f)
    # trunk faces get bark, fronds get leaf material: faces 0..41 are the trunk (7 segments x 6)
    me.materials.append(bark_m)
    me.materials.append(palm_m)
    for i, p in enumerate(me.polygons):
        p.material_index = 0 if i < 42 else 1
    return bpy.data.objects.new("palm", me)


coll = bpy.data.collections.new("templates")
bpy.context.scene.collection.children.link(coll)
coll.hide_render = True
TP = {k: bpy.data.collections.new(k) for k in ("palms", "bushes", "grass")}
for c in TP.values():
    bpy.context.scene.collection.children.link(c)
    c.hide_render = True
    c.hide_viewport = True
for lean in (0.0, 1.2, -1.0):
    TP["palms"].objects.link(palm_with_trunk(lean))
b1 = template("bush", bush, [bush_m])
TP["bushes"].objects.link(b1)
g1 = template("clump", clump, [grass_m])
TP["grass"].objects.link(g1)


def instancer(name, coll_name, x0, x1, density, smin, smax, lean, zoff=0.0, seed=1):
    """Geometry nodes: distribute points on a strip, instance a random template from the collection, random size / lean / yaw, store a tint."""
    surf_me = bpy.data.meshes.new(name + "_surf")
    bm = bmesh.new()
    for side in (-1, 1):
        a, b = sorted((side * x0, side * x1))
        v = [bm.verts.new(p) for p in ((a, -30, 0), (b, -30, 0), (b, 200, 0), (a, 200, 0))]
        bm.faces.new(v)
    bm.to_mesh(surf_me)
    bm.free()
    so = bpy.data.objects.new(name + "_surf", surf_me)
    S.collection.objects.link(so)
    ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N = ng.nodes
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    dp = N.new("GeometryNodeDistributePointsOnFaces")
    dp.distribute_method = "RANDOM"
    dp.inputs["Density"].default_value = density
    dp.inputs["Seed"].default_value = seed
    ci = N.new("GeometryNodeCollectionInfo")
    ci.inputs["Collection"].default_value = TP[coll_name]
    ci.inputs["Separate Children"].default_value = True
    ci.inputs["Reset Children"].default_value = True
    ci.transform_space = "RELATIVE"
    ion = N.new("GeometryNodeInstanceOnPoints")
    ion.inputs["Pick Instance"].default_value = True
    rs = N.new("FunctionNodeRandomValue")
    rs.data_type = "FLOAT_VECTOR"
    rs.inputs["Min"].default_value = (smin, smin, smin * 0.85)
    rs.inputs["Max"].default_value = (smax, smax, smax * 1.25)
    rs.inputs["Seed"].default_value = seed + 1
    rr = N.new("FunctionNodeRandomValue")
    rr.data_type = "FLOAT_VECTOR"
    rr.inputs["Min"].default_value = (-lean, -lean, 0.0)
    rr.inputs["Max"].default_value = (lean, lean, 6.2832)
    rr.inputs["Seed"].default_value = seed + 2
    rt = N.new("FunctionNodeRandomValue")
    rt.data_type = "FLOAT"
    rt.inputs["Seed"].default_value = seed + 3
    st = N.new("GeometryNodeStoreNamedAttribute")
    st.data_type, st.domain = "FLOAT", "INSTANCE"
    st.inputs["Name"].default_value = "tint"
    ng.links.new(gi.outputs[0], dp.inputs["Mesh"])
    ng.links.new(dp.outputs["Points"], ion.inputs["Points"])
    ng.links.new(ci.outputs["Instances"], ion.inputs["Instance"])
    ng.links.new(rs.outputs["Value"], ion.inputs["Scale"])
    ng.links.new(rr.outputs["Value"], ion.inputs["Rotation"])
    ng.links.new(ion.outputs["Instances"], st.inputs["Geometry"])
    ng.links.new(rt.outputs[1] if len(rt.outputs) > 1 else rt.outputs[0], st.inputs["Value"])
    ng.links.new(st.outputs["Geometry"], go.inputs[0])
    md = so.modifiers.new(name, "NODES")
    md.node_group = ng
    return so


if OLD:  # what main has now: a few palms and nothing else
    instancer("palms", "palms", 12, 30, 0.004, 0.8, 1.2, 0.05)
else:
    instancer("palms", "palms", 11.5, 40, 0.032, 0.7, 1.35, 0.09, seed=3)       # about 450 either side of 130 m
    instancer("bushes", "bushes", 9.8, 28, 0.085, 0.6, 1.6, 0.0, seed=13)
    instancer("grass", "grass", 9.2, 22, 0.55, 0.5, 1.5, 0.18, seed=23)

# ---------------- houseboat (kettuvallam style): lofted hull with raised bow and stern, bamboo walls with windows, barrel thatch roof ----------------
BOAT = []


def bpart(o):
    BOAT.append((o, o.location.y))
    return o


def cube(name, loc, size, m, rot=(0, 0, 0)):
    return bpart(obj(name, mesh(name, lambda b: bmesh.ops.create_cube(b, size=1.0), smooth=False), m, loc, size, rot))


def loft(name, rings, m, close=True, smooth=True, loc=(0, 0, 0)):
    """rings: list of lists of (x, y, z); consecutive rings are bridged, the two ends capped."""
    def b(bm):
        vs = [[bm.verts.new(p) for p in r] for r in rings]
        n = len(rings[0])
        for a in range(len(vs) - 1):
            for k in range(n if close else n - 1):
                bm.faces.new((vs[a][k], vs[a][(k + 1) % n], vs[a + 1][(k + 1) % n], vs[a + 1][k]))
        if close:
            bm.faces.new(vs[0][::-1])
            bm.faces.new(vs[-1])
    return bpart(obj(name, mesh(name, b, smooth), m, loc))


hull_m = mat("hullwood", (0.20, 0.09, 0.04), 0.55)
bamboo_m = mat("bamboo", (0.55, 0.40, 0.16), 0.6)
thatch_m = mat("thatch", (0.33, 0.24, 0.10), 0.95)
dark_m = mat("interior", (0.02, 0.015, 0.01), 0.9)
for m, sc, st in ((bamboo_m, 60, 0.5), (thatch_m, 90, 0.8), (hull_m, 25, 0.3)):  # wave-texture bump: bamboo canes, thatch strands, planks
    n = m.node_tree
    bs = n.nodes["Principled BSDF"]
    nz = n.nodes.new("ShaderNodeTexWave")
    nz.inputs["Scale"].default_value = sc * 0.2
    nz.inputs["Distortion"].default_value = 4
    bp = n.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = st
    n.links.new(nz.outputs["Fac"], bp.inputs["Height"])
    n.links.new(bp.outputs["Normal"], bs.inputs["Normal"])
BY = 4.0
HL = 11.0
rings = []
for k in range(25):  # hull: pointed, upswept bow and stern
    t = k / 24
    u = abs(2 * t - 1)
    w = 1.5 * (1 - 0.55 * u ** 3) * (1 - 0.0 * u)
    top = 0.85 + 0.55 * u ** 3
    y = BY - HL / 2 + HL * t
    rings.append([(-0.6 * w, y, -0.25), (-w, y, 0.25), (-w * 0.97, y, top), (w * 0.97, y, top), (w, y, 0.25), (0.6 * w, y, -0.25)])
loft("hull", rings, hull_m)
cube("deck", (0, BY, 0.8), (2.7, 9.6, 0.08), bamboo_m)
WY0, WY1 = BY - 3.5, BY + 3.3  # cabin walls run from WY0 to WY1
for sx in (-1.18, 1.18):
    for i in range(3):  # three panels per side, each with a window gap between the sill and the upper strip
        yc = WY0 + (i + 0.5) * (WY1 - WY0) / 3
        cube("sill", (sx, yc, 1.1), (0.08, 2.05, 0.55), bamboo_m)
        cube("strip", (sx, yc, 1.95), (0.08, 2.05, 0.3), bamboo_m)
    for i in range(4):
        cube("post", (sx, WY0 + i * (WY1 - WY0) / 3, 1.5), (0.1, 0.1, 1.5), hull_m)
cube("back_l", (-0.78, WY0, 1.5), (0.85, 0.08, 1.4), bamboo_m)  # stern wall with a doorway
cube("back_r", (0.78, WY0, 1.5), (0.85, 0.08, 1.4), bamboo_m)
cube("back_top", (0, WY0, 2.0), (0.8, 0.08, 0.4), bamboo_m)
cube("front", (0, WY1, 1.5), (2.4, 0.08, 1.4), bamboo_m)
cube("inner_floor", (0, (WY0 + WY1) / 2, 0.86), (2.2, WY1 - WY0, 0.02), dark_m)
arch = []
for k in range(11):  # barrel roof: outer and inner shell, overhanging the walls
    a = math.pi * k / 10
    arch.append((1.8 * math.cos(a), 0.95 * math.sin(a)))
roof = []
for y in (BY - 4.4, BY + 4.2):
    roof.append([(x, y, 2.25 + z) for x, z in arch] + [(x * 0.93, y, 2.25 + z * 0.9 - 0.08) for x, z in arch][::-1])
loft("roof", roof, thatch_m, smooth=True)
lant = mat("lantern", (1, .55, .2), 0.3, emit=(1.0, 0.5, 0.15, 1.5 if not (NIGHT or RAIN) else 40.0))
LAN = ((1.5, BY - 4.2, 1.9), (-1.5, BY - 4.2, 1.9), (1.5, BY + 0.3, 1.9), (-1.5, BY + 0.3, 1.9), (0.0, BY + 4.1, 1.7), (0.0, BY - 0.2, 1.4))
for lx, ly, lz in LAN:
    me = mesh("lan", lambda b: bmesh.ops.create_icosphere(b, subdivisions=2, radius=0.13))
    bpart(obj("lantern", me, lant, (lx, ly, lz)))
    if NIGHT or RAIN:
        L = bpy.data.lights.new("lamp", "POINT")
        L.energy, L.color, L.shadow_soft_size = 380.0 if lz > 1.5 else 120.0, (1.0, 0.6, 0.28), 0.14
        lo = bpy.data.objects.new("lamp", L)
        lo.location = (lx, ly, lz)
        S.collection.objects.link(lo)
        bpart(lo)

# ---------------- rain: thin translucent streaks in front of the camera (re-scattered each frame) ----------------
RAINDROPS = []
if RAIN:
    rm = bpy.data.materials.new("rainstreak")
    rm.use_nodes = True
    n = rm.node_tree
    n.nodes.clear()
    em, tr, mx_, ot = n.nodes.new("ShaderNodeEmission"), n.nodes.new("ShaderNodeBsdfTransparent"), n.nodes.new("ShaderNodeMixShader"), n.nodes.new("ShaderNodeOutputMaterial")
    em.inputs["Color"].default_value, em.inputs["Strength"].default_value = (0.8, 0.9, 1.0, 1), 2.0
    mx_.inputs[0].default_value = 0.35
    n.links.new(tr.outputs[0], mx_.inputs[1])
    n.links.new(em.outputs[0], mx_.inputs[2])
    n.links.new(mx_.outputs[0], ot.inputs[0])
    streak = mesh("streak", lambda b: bmesh.ops.create_cube(b, size=1.0), smooth=False)
    streak.materials.append(rm)
    for _ in range(2600):
        o = bpy.data.objects.new("drop", streak)
        o.scale = (0.006, 0.006, 0.55)
        o.rotation_euler = (0.0, 0.12, 0.0)
        o.visible_shadow = False
        S.collection.objects.link(o)
        RAINDROPS.append(o)


def scatter_rain(f, cam_y):
    r = random.Random(100 + f)
    for o in RAINDROPS:
        o.location = (r.uniform(-9, 9), cam_y + r.uniform(1.5, 38) ** 1.0, r.uniform(0.3, 9))
        o.scale[2] = r.uniform(0.35, 0.8)


# ---------------- camera ----------------
cd = bpy.data.cameras.new("cam")
cd.lens = 26
cam = bpy.data.objects.new("cam", cd)
S.collection.objects.link(cam)
S.camera = cam
if NIGHT:  # moon
    mo = bpy.data.lights.new("moon", "SUN")
    mo.energy, mo.color, mo.angle = 0.9, (0.65, 0.78, 1.0), math.radians(2.0)
    mob = bpy.data.objects.new("moon", mo)
    mob.rotation_euler = (math.radians(55), 0, math.radians(35))
    S.collection.objects.link(mob)

# ---------------- look ----------------
t0 = time.time()
if OLD:
    import realism
    realism.apply(S, bpy, samples=A.samples, look=dict(terrain=False, sun_rot=0.0, sun_elev=17.0))
else:
    import realism_atmosphere
    look = dict(vol_y0=-15 + STEP * max(FR) + 3.0, sun_rot=200.0, sun_elev=20.0, vol_density=0.004, exposure=-1.2, sky_strength=0.5, haze_rgb=(0.30, 0.44, 0.40), haze_max=0.55, contrast=0.4, saturation=1.1)
    if RAIN:  # grey dusk
        look.update(sun_intensity=0.3, sky_strength=0.35, sun_elev=6.0, exposure=-0.3, haze_rgb=(0.22, 0.28, 0.30), haze_max=0.7, haze_k=2.2, vol_density=0.007,
                    bloom_threshold=1.0, bloom_strength=0.45, lift=(0.95, 1.0, 1.04), gain=(1.08, 1.0, 0.92), saturation=0.9, contrast=0.35)
    if NIGHT:
        look.update(sun_intensity=0.0, sky_strength=0.03, exposure=0.5, haze_rgb=(0.03, 0.05, 0.09), haze_max=0.8, haze_k=1.3,
                    vol_density=0.008, bloom_threshold=0.6, bloom_strength=0.7, bloom_size=0.6,
                    lift=(0.9, 0.96, 1.06), gain=(1.12, 1.0, 0.9), saturation=1.0, contrast=0.25)
    realism_atmosphere.apply(S, bpy, samples=A.samples, look=look)

for f in FR:
    d = f * STEP
    for o, y0 in BOAT:
        o.location.y = y0 + d
    WSHIFT.outputs[0].default_value = f * 0.6
    update_water(BY - HL / 2 + d)
    if RAIN:
        scatter_rain(f, -15.0 + d)
    cam.location = (0.8, -15.0 + d, 2.6)
    tgt = Vector((0.2, 8.0 + d, 1.5))
    cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
    S.render.filepath = os.path.join(A.out, f"f_{f}.png")
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"frame {f}: {time.time() - t:.1f}s", flush=True)
print("done", A.look, f"{time.time() - t0:.1f}s total", flush=True)
