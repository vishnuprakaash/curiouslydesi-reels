"""Chenab bridge, built from scratch in Blender (bpy): terrain, steel arch that grows from both sides,
Eiffel Tower comparison model, train, and a rigged engineer. Camera moves are keyed from the voice timings.

  python scene.py --work OUT --start 0 --end 120 --res 720 [--samples 24] [--still T1,T2] [--blend file.blend]

Everything is procedural: no downloaded models, so there is no licence to check. Units: 1 unit = 10 m.
Runs with the free `bpy` wheel (Blender as a Python module), Cycles on CPU.
"""
import argparse, json, math, os, random, sys
import bpy, bmesh
from mathutils import Vector

ap = argparse.ArgumentParser()
ap.add_argument("--work", required=True)
ap.add_argument("--start", type=int, default=0)
ap.add_argument("--end", type=int, default=0)
ap.add_argument("--res", type=int, default=720)  # width in px, height = 16/9 of it
ap.add_argument("--samples", type=int, default=24)
ap.add_argument("--still", default="")
ap.add_argument("--keys", default="", help="t1,t2,..: colour + depth keyframes for the hybrid (painted) look")
ap.add_argument("--blend", default="")
ap.add_argument("--fps", type=int, default=24)
ap.add_argument("--look", default="realistic", help="realistic (default, blender3d/realism.py preset) | plain")
A = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
FPS = A.fps
random.seed(7)

tm = json.load(open(os.path.join(A.work, "timing.json"), encoding="utf-8"))
TL = [l["start"] for l in tm["lines"]] + [tm["duration"] + 1.0]  # TL[i] = line i starts; TL[-1] = the end
END = TL[-1]
F = lambda t: round(t * FPS) + 1  # time -> frame

bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
bpy.context.preferences.edit.keyframe_new_interpolation_type = "BEZIER"


# ---------- helpers ----------
def mat(name, rgb, rough=0.7, emit=0.0, metal=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = emit
    return m


def box(name, loc, size, m, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    o.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    o.data.materials.append(m)
    return o


def smooth(x, a, b):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def key_vis(o, t_on, t_off=None, pop=0.4, full=None):
    """Object grows from nothing at t_on (and shrinks away at t_off). Its own scale is the full size."""
    full = tuple(full or o.scale)
    o.scale = (0, 0, 0)
    o.keyframe_insert("scale", frame=1)
    o.scale = (0, 0, 0)
    o.keyframe_insert("scale", frame=F(t_on))
    o.scale = full
    o.keyframe_insert("scale", frame=F(t_on + pop))
    if t_off is not None:
        o.keyframe_insert("scale", frame=F(t_off))
        o.scale = (0, 0, 0)
        o.keyframe_insert("scale", frame=F(t_off + pop))


# ---------- terrain ----------
SPRING_X, SPRING_Z, DECK_Z, CROWN_Z = 23.35, 12.2, 36.0, 32.1


def ground(x, y):
    cx = 1.6 * math.sin(y * 0.05)
    ax = abs(x - cx)
    if ax < 3:
        z = 0.0 + 0.15 * math.sin(y * 0.7)
    elif ax < SPRING_X:
        z = 0.52 * (ax - 3) ** 1.04
    else:
        z = SPRING_Z + (DECK_Z - SPRING_Z) * smooth(ax, SPRING_X, SPRING_X + 4.0) ** 0.8
        if ax > SPRING_X + 4.0:
            z = DECK_Z + 0.22 * (ax - SPRING_X - 4.0)
    # ridges and broken rock
    z += (0.45 + 0.02 * ax) * (math.sin(x * 0.9 + y * 0.35) * math.cos(y * 0.6 - x * 0.2) + 0.5 * math.sin(y * 1.7 + x * 0.5)) * min(1, ax / 6)
    z += 0.05 * ax * math.sin(y * 0.11 + x * 0.03) * min(1, ax / 15)
    if abs(x) > SPRING_X + 1:  # the railway shelf the bridge runs onto
        w = smooth(abs(y), 9.0, 22.0)
        z = DECK_Z * (1 - w) + z * w - 0.2 * (1 - w)
    z += 80 * smooth(abs(y), 190, 295)  # the gorge ends in far mountains, so there is no empty horizon
    return max(z, 0.0)


def build_terrain():
    NX, NY, X0, X1, Y0, Y1 = 120, 330, -105.0, 105.0, -300.0, 300.0
    me = bpy.data.meshes.new("terrain")
    verts, faces = [], []
    for j in range(NY + 1):
        for i in range(NX + 1):
            x = X0 + (X1 - X0) * i / NX
            y = Y0 + (Y1 - Y0) * j / NY
            verts.append((x, y, ground(x, y)))
    for j in range(NY):
        for i in range(NX):
            a = j * (NX + 1) + i
            faces.append((a, a + 1, a + NX + 2, a + NX + 1))
    me.from_pydata(verts, [], faces)
    me.update()
    ca = me.color_attributes.new("Col", "FLOAT_COLOR", "FACE")
    for p in me.polygons:
        z = sum(verts[v][2] for v in p.vertices) / 4
        xs = sum(verts[v][0] for v in p.vertices) / 4
        ys = sum(verts[v][1] for v in p.vertices) / 4
        n = random.uniform(-0.05, 0.05)
        band = 0.04 * math.sin(z * 2.2)
        if z < 1.2:
            c = (0.30, 0.34, 0.17)   # green river bank
        elif z < 22:
            c = (0.50 + band, 0.40 + band, 0.29)  # warm rock
        elif z < 38.5:
            c = (0.44 + band, 0.38 + band, 0.31)
        elif z < 75:
            c = (0.36 + band, 0.32 + band, 0.20)   # dry olive hills
            if math.sin(xs * 0.21 - ys * 0.13) > 0.3:
                c = (0.17, 0.27, 0.13)
        elif z < 110:
            c = (0.40, 0.37, 0.34)   # grey slopes
        else:
            c = (0.80, 0.82, 0.86)   # snow
        # a few dark green patches of forest low on the slopes
        if 1.2 <= z < 34 and math.sin(xs * 0.31 + ys * 0.17) * math.cos(ys * 0.23 - xs * 0.11) > 0.55:
            c = (0.20, 0.30, 0.15)
        for k in p.loop_indices:
            ca.data[p.index].color = (c[0] + n, c[1] + n, c[2] + n, 1)
    o = bpy.data.objects.new("terrain", me)
    S.collection.objects.link(o)
    m = bpy.data.materials.new("rock")
    m.use_nodes = True
    nt = m.node_tree
    cn = nt.nodes.new("ShaderNodeVertexColor")
    cn.layer_name = "Col"
    nt.links.new(cn.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    nt.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.95
    me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = False
    return o


# real-place pack (blender3d/placeref.py): real elevation away from the bridge, satellite colours, photo palette and horizon.
# Off unless PLACE_DIR points at a pack, so every existing render is unchanged.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import realism_place
PLACE = realism_place.load(os.environ.get("PLACE_DIR"), unit_m=10)
if PLACE:
    ground = PLACE.wrap_ground(ground)
terrain = build_terrain()
if PLACE:
    PLACE.recolor(terrain)

# river
rv = bpy.data.meshes.new("river")
rv.from_pydata([(-3, -120, 0.12), (3, -120, 0.12), (3, 120, 0.12), (-3, 120, 0.12)], [], [(0, 1, 2, 3)])
rvo = bpy.data.objects.new("river", rv)
S.collection.objects.link(rvo)
rv.materials.append(mat("water", (0.05, 0.38, 0.50), rough=0.12, emit=0.15))
rvo.modifiers.new("w", "SUBSURF")  # keeps the file ordinary; flat plane anyway

# ---------- the bridge ----------
steel = mat("steel", (0.88, 0.89, 0.93), rough=0.45, metal=0.3)
steel_o = mat("steel_orange", (0.95, 0.42, 0.10), rough=0.5, metal=0.2)
concrete = mat("concrete", (0.70, 0.68, 0.64), rough=0.9)

deck = box("deck", (0, 0, DECK_Z), (96, 1.1, 0.45), mat("deckgrey", (0.30, 0.31, 0.34), rough=0.8))
for s in (-1, 1):
    box("rail", (0, 0.5 * s, DECK_Z + 0.3), (96, 0.05, 0.22), steel)
    for sx in (-1, 1):  # concrete piers from the rock face up to the deck
        pass
PIER_X = SPRING_X + 1.6
for sx in (-1, 1):
    box("pier", (sx * PIER_X, 0, (DECK_Z + 8) / 2), (1.8, 1.1, DECK_Z - 8), concrete)

# arch: two halves of segments, each its own object so the halves can be built outward-in
NSEG = 22
arch_t = lambda x: SPRING_Z + (CROWN_Z - SPRING_Z) * (1 - (x / SPRING_X) ** 2)
T_ARCH0, T_ARCH1 = TL[4] + 0.6, TL[6] - 0.5
segs = []
for half in (-1, 1):
    for j in range(NSEG):
        x0 = half * SPRING_X * (1 - j / NSEG)
        x1 = half * SPRING_X * (1 - (j + 1) / NSEG)
        z0, z1 = arch_t(x0), arch_t(x1)
        cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
        ln = math.hypot(x1 - x0, z1 - z0) + 0.05
        ang = math.atan2(z1 - z0, x1 - x0)
        o = box("arch", (cx, 0, cz), (ln, 1.3, 0.7), steel_o if j % 2 == 0 else steel, rot=(0, -ang, 0))
        t_on = T_ARCH0 + (T_ARCH1 - T_ARCH0) * j / (NSEG - 1)
        key_vis(o, t_on, pop=0.25)
        segs.append((o, cx, cz, t_on))
        # spandrel column from the arch up to the deck
        if abs(cx) < SPRING_X - 1.0 and j % 2 == 1:
            h = DECK_Z - cz
            c = box("col", (cx, 0, cz + h / 2), (0.32, 0.7, h), steel)
            key_vis(c, t_on + 0.1, pop=0.25)

# temporary cable stays from two pylons while the halves are built
cabm = mat("cable", (1.0, 0.8, 0.3), emit=1.5)
for half in (-1, 1):
    py = box("pylon", (half * 27.5, 0, DECK_Z + 8), (0.9, 0.9, 16), steel_o)
    key_vis(py, T_ARCH0 - 1.0, TL[6] + 0.2, pop=0.5)
    for (o, cx, cz, t_on) in segs:
        if (cx > 0) == (half > 0) and abs(cx) > 3:
            tip = Vector((half * 27.5, 0, DECK_Z + 16))
            end = Vector((cx, 0, cz + 0.3))
            mid, d = (tip + end) / 2, tip - end
            bpy.ops.mesh.primitive_cylinder_add(radius=0.035, depth=d.length, location=mid, vertices=6)
            cb = bpy.context.object
            cb.rotation_mode = "QUATERNION"
            cb.rotation_quaternion = d.to_track_quat("Z", "Y")
            cb.data.materials.append(cabm)
            key_vis(cb, t_on, TL[6] + 0.2, pop=0.2)

# ---------- Eiffel Tower comparison (glowing model, 324 m = 32.4 units) ----------
E_LV = [(6.2, 0.0), (3.4, 5.7), (1.7, 11.5), (0.45, 27.6), (0.0, 32.4)]
ev, ee = [], []
for k, (hw, z) in enumerate(E_LV):
    for cxs, cys in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        ev.append((cxs * hw, cys * hw, z))
for k in range(len(E_LV) - 1):
    a, b = k * 4, (k + 1) * 4
    for i in range(4):
        ee.append((a + i, b + i))
        ee.append((a + i, a + (i + 1) % 4))
        ee.append((a + i, b + (i + 1) % 4))  # cross-bracing
ee += [(16 + i, 16 + (i + 1) % 4) for i in range(4)]
em = bpy.data.meshes.new("eiffel")
bm = bmesh.new()
for (i, j) in ee:
    p, q = Vector(ev[i]), Vector(ev[j])
    d = q - p
    r = bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=0.07, radius2=0.07, depth=d.length)
    rot = d.to_track_quat("Z", "Y").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=__import__("mathutils").Matrix.Translation((p + q) / 2) @ rot, verts=r["verts"])
bm.to_mesh(em)
bm.free()
eo = bpy.data.objects.new("eiffel", em)
S.collection.objects.link(eo)
em.materials.append(mat("holo", (0.20, 0.85, 1.0), emit=4.0))
eo.location = (0, -11, 0.2)
key_vis(eo, TL[0] + 1.2, TL[3] + 0.3, pop=1.0)
# a marker plane at the Eiffel's top and the deck: shows the 35 m gap
mk = mat("marker", (1.0, 0.72, 0.15), emit=5.0)
meas = box("measure", (0.0, -0.9, DECK_Z / 2), (0.14, 0.14, DECK_Z), mk)
key_vis(meas, TL[2] + 1.0, TL[3] + 0.3, pop=1.2)
gap = box("gap", (0, -11, 32.4), (13.5, 0.12, 0.12), mk)
key_vis(gap, TL[2] + 2.4, TL[3] + 0.3, pop=0.6)
gap2 = box("gap2", (0, -5.5, DECK_Z), (0.12, 11, 0.12), mk)
key_vis(gap2, TL[2] + 2.4, TL[3] + 0.3, pop=0.6)

# ---------- why so high: the red path down and up the gorge versus the straight green deck ----------
def path_curve(name, pts, rgb, t_on, t_off, grow=1.5, radius=0.16):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p, v in zip(sp.points, pts):
        p.co = (*v, 1)
    cu.bevel_depth = radius
    cu.bevel_resolution = 1
    cu.use_fill_caps = True
    o = bpy.data.objects.new(name, cu)
    S.collection.objects.link(o)
    cu.materials.append(mat(name, rgb, emit=4.0))
    cu.bevel_factor_end = 0.0
    cu.keyframe_insert("bevel_factor_end", frame=1)
    cu.keyframe_insert("bevel_factor_end", frame=F(t_on))
    cu.bevel_factor_end = 1.0
    cu.keyframe_insert("bevel_factor_end", frame=F(t_on + grow))
    o.scale = (1, 1, 1)
    key_vis_hide = o
    o.hide_render = False
    return o


xs = [-SPRING_X - 4 + i * (2 * (SPRING_X + 4) / 60) for i in range(61)]
red = path_curve("redpath", [(x, -0.4, ground(x, 0) + 0.25) for x in xs], (1.0, 0.12, 0.10), TL[3] + 0.6, 0, grow=3.4)
green = path_curve("greenpath", [(x, -0.4, DECK_Z + 1.0) for x in xs], (0.2, 1.0, 0.35), TL[3] + 4.4, 0, grow=1.6)
for o, off in ((red, TL[4] - 0.3), (green, TL[4] - 0.3)):  # both lines go once the arch is being built
    o.hide_render = False
    o.keyframe_insert("hide_render", frame=1)
    o.hide_render = True
    o.keyframe_insert("hide_render", frame=F(off))
red.hide_render = False
# curve objects start at hide_render False; keyframed to True at the end of the scene


# ---------- train (stylised, white and blue) ----------
tw = mat("train_white", (0.95, 0.96, 0.98), rough=0.35, metal=0.1)
tb = mat("train_blue", (0.08, 0.22, 0.55), rough=0.4)
train = bpy.data.objects.new("train", None)
S.collection.objects.link(train)
NCAR = 8
for i in range(NCAR):
    x = -i * 2.05
    c = box("car", (x, 0, DECK_Z + 0.65), (1.95, 0.62, 0.62), tw)
    c.parent = train
    s = box("stripe", (x, 0, DECK_Z + 0.5), (1.97, 0.64, 0.12), tb)
    s.parent = train
    w = box("win", (x, 0, DECK_Z + 0.72), (1.6, 0.66, 0.16), mat("glass", (0.05, 0.08, 0.15), rough=0.1))
    w.parent = train
nose = box("nose", (0.95, 0, DECK_Z + 0.62), (0.7, 0.58, 0.5), tw, rot=(0, 0, 0))
nose.parent = train
T_TR0, T_TR1 = TL[6] + 1.8, TL[9] + 1.5
train.location = (-75, 0, 0)
train.keyframe_insert("location", frame=1)
train.keyframe_insert("location", frame=F(T_TR0))
train.location = (62, 0, 0)
train.keyframe_insert("location", frame=F(T_TR1))

def linear(o):
    for st in o.animation_data.action.layers[0].strips:
        for cb in st.channelbags:
            for fc in cb.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"


linear(train)
tx = lambda t: -75 + (62 + 75) * max(0.0, min(1.0, (t - T_TR0) / (T_TR1 - T_TR0)))

# ---------- the engineer: low-poly body on a real armature (bones, vertex groups, keyed pose) ----------
def build_engineer(loc, yaw):
    bpy.ops.object.armature_add(location=(0, 0, 0))
    arm = bpy.context.object
    arm.name = "engineer_rig"
    ad = arm.data
    bpy.ops.object.mode_set(mode="EDIT")
    for b in list(ad.edit_bones):
        ad.edit_bones.remove(b)
    spec = {  # name: (head, tail, parent)
        "hips": ((0, 0, 0.95), (0, 0, 1.05), None),
        "spine": ((0, 0, 1.05), (0, 0, 1.45), "hips"),
        "head": ((0, 0, 1.45), (0, 0, 1.75), "spine"),
        "arm.L": ((0.22, 0, 1.42), (0.22, 0, 1.12), "spine"),
        "arm.R": ((-0.22, 0, 1.42), (-0.22, 0, 1.12), "spine"),
        "thigh.L": ((0.1, 0, 0.95), (0.1, 0, 0.5), "hips"),
        "thigh.R": ((-0.1, 0, 0.95), (-0.1, 0, 0.5), "hips"),
        "shin.L": ((0.1, 0, 0.5), (0.1, 0, 0.06), "thigh.L"),
        "shin.R": ((-0.1, 0, 0.5), (-0.1, 0, 0.06), "thigh.R"),
    }
    for n, (h, t, p) in spec.items():
        eb = ad.edit_bones.new(n)
        eb.head, eb.tail = h, t
        eb.parent = ad.edit_bones[p] if p else None
    bpy.ops.object.mode_set(mode="OBJECT")
    parts = [  # bone, centre, size, material
        ("spine", (0, 0, 1.25), (0.42, 0.24, 0.5), "vest"),
        ("hips", (0, 0, 1.0), (0.38, 0.22, 0.2), "pants"),
        ("head", (0, 0, 1.6), (0.24, 0.24, 0.26), "skin"),
        ("head", (0, 0, 1.74), (0.34, 0.34, 0.1), "helmet"),
        ("arm.L", (0.22, 0, 1.27), (0.12, 0.12, 0.34), "shirt"),
        ("arm.R", (-0.22, 0, 1.27), (0.12, 0.12, 0.34), "shirt"),
        ("thigh.L", (0.1, 0, 0.73), (0.16, 0.16, 0.46), "pants"),
        ("thigh.R", (-0.1, 0, 0.73), (0.16, 0.16, 0.46), "pants"),
        ("shin.L", (0.1, 0, 0.28), (0.14, 0.14, 0.46), "pants"),
        ("shin.R", (-0.1, 0, 0.28), (0.14, 0.14, 0.46), "pants"),
    ]
    ms = {"vest": mat("vest", (0.95, 0.45, 0.05)), "pants": mat("pants", (0.12, 0.16, 0.30)), "skin": mat("skin", (0.62, 0.40, 0.28)),
          "helmet": mat("helmet", (1.0, 0.85, 0.1)), "shirt": mat("shirt", (0.9, 0.9, 0.92))}
    me = bpy.data.meshes.new("engineer")
    o = bpy.data.objects.new("engineer", me)
    S.collection.objects.link(o)
    bm = bmesh.new()
    groups = {}
    mats = list(ms.values())
    for bone, c, sz, mn in parts:
        r = bmesh.ops.create_cube(bm, size=1.0)
        vs = r["verts"]
        bmesh.ops.scale(bm, vec=sz, verts=vs)
        bmesh.ops.translate(bm, vec=c, verts=vs)
        groups.setdefault(bone, []).extend(v.index for v in vs)
        for f in {f for v in vs for f in v.link_faces}:
            f.material_index = list(ms).index(mn)
    bm.verts.ensure_lookup_table()
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    for bone, idx in groups.items():
        vg = o.vertex_groups.new(name=bone)
        vg.add(idx, 1.0, "REPLACE")
    o.parent = arm
    md = o.modifiers.new("arm", "ARMATURE")
    md.object = arm
    arm.location = loc
    arm.rotation_euler = (0, 0, yaw)
    arm.scale = (ENG_S,) * 3
    for pb in arm.pose.bones:
        pb.rotation_mode = "XYZ"
    return arm


ENG_S = 1.0


def pose(arm, t, **rot):
    for n, r in rot.items():
        n = n.replace("_L", ".L").replace("_R", ".R")
        pb = arm.pose.bones[n]
        pb.rotation_euler = r
        pb.keyframe_insert("rotation_euler", frame=F(t))


# placed on the railway shelf at the end of the bridge, in front of the camera at the end of the reel
ENG_S = 0.9
ENG_LOC = (-35.5, -7.5, DECK_Z)
eng = build_engineer(ENG_LOC, math.radians(-80))
ENG_T0 = TL[9]
walk_t = 1.8
fr = 0.55
for k in range(int(walk_t / (fr / 2)) + 1):  # walk cycle toward the bridge, then stop and point at it
    tt = ENG_T0 + k * fr / 2
    sgn = 1 if k % 2 == 0 else -1
    pose(eng, tt, thigh_L=(sgn * 0.55, 0, 0), thigh_R=(-sgn * 0.55, 0, 0), shin_L=(max(0, -sgn) * 0.6, 0, 0),
         shin_R=(max(0, sgn) * 0.6, 0, 0), arm_L=(-sgn * 0.5, 0, 0), arm_R=(sgn * 0.5, 0, 0), spine=(0, 0, 0.04 * sgn))
t_stop = ENG_T0 + walk_t
pose(eng, t_stop + 0.5, thigh_L=(0, 0, 0), thigh_R=(0, 0, 0), shin_L=(0, 0, 0), shin_R=(0, 0, 0),
     arm_L=(0, 0, 0), arm_R=(-1.5, 0, 0.3), spine=(0, 0, 0))
pose(eng, END - 0.2, thigh_L=(0, 0, 0), thigh_R=(0, 0, 0), shin_L=(0, 0, 0), shin_R=(0, 0, 0),
     arm_L=(0, 0, 0), arm_R=(-1.6, 0, 0.4), spine=(0, 0, 0))
# before the walk he is out of sight
eng.location = (ENG_LOC[0] - 6, ENG_LOC[1], ENG_LOC[2])
eng.keyframe_insert("location", frame=1)
eng.keyframe_insert("location", frame=F(ENG_T0))
eng.location = (ENG_LOC[0], ENG_LOC[1], ENG_LOC[2])
eng.keyframe_insert("location", frame=F(t_stop))
eng.hide_render = True
eng.keyframe_insert("hide_render", frame=1)
for ch in eng.children:
    ch.hide_render = True
eng.hide_render = False
for ch in eng.children:
    ch.hide_render = True
    ch.keyframe_insert("hide_render", frame=1)
    ch.hide_render = False
    ch.keyframe_insert("hide_render", frame=F(ENG_T0 - 0.05))

SUNROT = float(os.environ.get('SUNROT', '20'))
# ---------- sky, sun, camera ----------
w = bpy.data.worlds.new("sky")
S.world = w
w.use_nodes = True
nt = w.node_tree
sky = nt.nodes.new("ShaderNodeTexSky")
for kind in ("MULTIPLE_SCATTERING", "SINGLE_SCATTERING", "NISHITA"):
    try:
        sky.sky_type = kind
        break
    except TypeError:
        continue
sky.sun_elevation = math.radians(24)
sky.sun_rotation = math.radians(SUNROT)
try:
    sky.sun_size = math.radians(1.2)
    sky.sun_intensity = 0.5
except Exception:
    pass
nt.links.new(sky.outputs["Color"], nt.nodes["Background"].inputs["Color"])
nt.nodes["Background"].inputs["Strength"].default_value = 0.55

cam_d = bpy.data.cameras.new("cam")
cam_d.lens = 28
cam = bpy.data.objects.new("cam", cam_d)
S.collection.objects.link(cam)
S.camera = cam
tgt = bpy.data.objects.new("tgt", None)
S.collection.objects.link(tgt)
tc = cam.constraints.new("TRACK_TO")
tc.target = tgt
tc.track_axis = "TRACK_NEGATIVE_Z"
tc.up_axis = "UP_Y"


def ck(t, loc, look):
    cam.location = loc
    cam.keyframe_insert("location", frame=F(t))
    tgt.location = look
    tgt.keyframe_insert("location", frame=F(t))


T = TL
# A: a wide look at the gorge, then in toward the deck
ck(0.0, (-80, -120, 100), (0, 0, 26))
ck(T[1], (-56, -78, 66), (0, 0, 28))
ck(T[2], (-44, -36, 40), (0, -6, 22))
# B: low in the gorge, beside the Eiffel model, then up to the deck
ck(T[2] + 1.0, (-16, -34, 9), (0, -6, 20))
ck(T[2] + 3.4, (22, -34, 20), (0, -6, 22))
ck(T[3] - 0.2, (26, -26, 40), (0, 0, 24))
# C: side-on across the gorge, so the V and the straight line read clearly
ck(T[3] + 0.4, (-6, -95, 28), (0, 0, 18))
ck(T[4] - 0.4, (6, -88, 30), (0, 0, 20))
# D: the arch grows: from the river up, then wide
ck(T[4] + 0.3, (-10, -34, 5), (0, 0, 24))
ck(T[5] + 0.5, (14, -30, 12), (0, 0, 26))
ck(T[6] - 0.3, (0, -52, 30), (0, 0, 27))
# E: finished bridge
ck(T[6] + 0.6, (-52, -62, 52), (0, 0, 27))
ck(T[7], (-28, -66, 46), (0, 0, 28))
# F: follow the train from the gorge side, so the arch and the drop show
ck(T[7] + 0.9, (tx(T[7] + 0.9) + 8, -13, DECK_Z + 4.5), (tx(T[7] + 0.9) - 2, 0, DECK_Z + 0.8))
ck(T[8], (tx(T[8]) + 7, -13, DECK_Z + 4), (tx(T[8]) - 2, 0, DECK_Z + 0.8))
ck(T[8] + 2.6, (tx(T[8] + 2.6) - 8, -30, DECK_Z + 8), (tx(T[8] + 2.6), 0, DECK_Z - 3))
# G: over the engineer's shoulder, toward the bridge
ck(T[9] - 0.1, (-8, -62, 52), (0, 0, 26))
ck(T[9] + 1.8, (-41.0, -9.5, DECK_Z + 2.2), (-8, 0, 31))
ck(END, (-40.4, -9.2, DECK_Z + 2.0), (-8, 0, 30))

# ---------- render ----------
S.render.engine = "CYCLES"
S.cycles.device = "CPU"
S.cycles.samples = A.samples
S.cycles.use_denoising = True
try:
    S.cycles.denoiser = "OPENIMAGEDENOISE"
except Exception:
    pass
S.cycles.max_bounces = 3
S.cycles.diffuse_bounces = 2
S.cycles.glossy_bounces = 2
S.cycles.transmission_bounces = 1
S.cycles.use_adaptive_sampling = True
S.cycles.adaptive_threshold = 0.05
S.render.resolution_x = A.res
S.render.resolution_y = int(round(A.res * 16 / 9 / 2)) * 2
S.render.resolution_percentage = 100
S.render.fps = FPS
S.frame_start, S.frame_end = 1, F(END)
S.view_settings.view_transform = "Standard"
S.view_settings.exposure = -1.6
S.view_settings.gamma = 1.0
S.render.image_settings.file_format = "PNG"
S.render.image_settings.compression = 15
S.render.threads_mode = "AUTO"
if A.look in ("realistic", "atmosphere"):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import realism
    realism.apply(S, bpy, samples=A.samples, look=PLACE.look() if PLACE else None)
    if PLACE:
        PLACE.backdrop(S, bpy, flip=os.environ.get("PLACE_FLIP") == "1")
    import realism_scene
    realism_scene.enhance(globals())
    if A.look == "atmosphere":  # opt-in natural-atmosphere layer (Dec 29 test), no fog volume because the camera moves
        import realism_atmosphere
        realism_atmosphere.apply(S, bpy, samples=A.samples, look={"volume": False, "world": False, "exposure": -1.0, "haze_k": 3.5, "haze_max": 0.6, "bloom_threshold": 3.0, "bloom_strength": 0.15, "contrast": 0.15, "wet": 0.3})

out = os.path.join(A.work, "bl")
os.makedirs(out, exist_ok=True)
if A.blend:
    bpy.ops.wm.save_as_mainfile(filepath=A.blend)
import time


def render_depth(path):
    """Depth map for 2.5D camera moves: near = white, far = black (16-bit, linear)."""
    w = S.world
    for n in w.node_tree.nodes:
        if n.type == "BACKGROUND":
            n.inputs["Color"].default_value = (0, 0, 0, 1)
            n.inputs["Strength"].default_value = 0.0
    for l in list(w.node_tree.links):
        if l.to_node.type == "BACKGROUND":
            w.node_tree.links.remove(l)
    m = bpy.data.materials.new("depth")
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    cd, mr = nt.nodes.new("ShaderNodeCameraData"), nt.nodes.new("ShaderNodeMapRange")
    em, out = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeOutputMaterial")
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = 4.0, 260.0
    mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = 1.0, 0.0
    mr.clamp = True
    nt.links.new(cd.outputs["View Z Depth"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    S.view_layers[0].material_override = m
    S.cycles.samples = 1
    S.cycles.use_denoising = False
    S.view_settings.view_transform = "Raw"
    S.view_settings.exposure = 0.0
    S.render.image_settings.color_depth = "16"
    S.render.filepath = path
    bpy.ops.render.render(write_still=True)


if A.keys:
    for k, t in enumerate(float(x) for x in A.keys.split(",")):
        S.frame_set(F(t))
        S.render.filepath = os.path.join(out, f"key_{k:02d}.png")
        bpy.ops.render.render(write_still=True)
        print(f"key {k} t={t}", flush=True)
    for k, t in enumerate(float(x) for x in A.keys.split(",")):  # depth after colour: it changes the world and materials
        S.frame_set(F(t))
        render_depth(os.path.join(out, f"depth_{k:02d}.png"))
        print(f"depth {k}", flush=True)
elif A.still:
    for t in [float(x) for x in A.still.split(",")]:
        S.frame_set(F(t))
        S.render.filepath = os.path.join(out, f"still_{t:06.2f}.png")
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"still t={t}: {time.time() - t0:.1f}s", flush=True)
else:
    f0 = A.start
    f1 = A.end or F(END) - 1
    for f in range(f0, f1):
        fp = os.path.join(out, f"{f:05d}.png")
        if os.path.exists(fp):
            continue
        S.frame_set(f + 1)
        S.render.filepath = fp
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"frame {f}: {time.time() - t0:.1f}s", flush=True)
