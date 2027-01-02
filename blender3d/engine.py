"""Blender reel engine: builds a whole reel from the `blender` block of a spec. No hand-built scene per topic.

  python engine.py --work OUT --spec spec.json --start 0 --end 120 --res 720 [--samples 24] [--still T1,T2]

Spec block (see blender3d/README.md for the full list of kinds):
  "blender": {
    "sky": "day|dusk|night", "sun_rot": 20,
    "ground": {"kind": "plain|hills|gorge|coast|city", "size": 300},
    "props":  [{"id": "t1", "kind": "train", "pos": [-80, 0], "rot": 0, "cars": 6,
                "show": {"line": 0}, "move": {"to": [60, 0], "from": {"line": 1}, "until": {"line": 3}}}, ...],
    "shots":  [{"line": 0, "cam": "orbit|dolly|fly|follow|static", "target": "id or [x,y,z]", "dist": 30, "height": 9,
                "angle": [200, 250], "points": [[x,y,z],..]}, ...],
    "cards":  [...]   (drawn by compose.py)
  }
Times come from timing.json: "line": n = start of line n, plus optional "word": "text" = when that word is spoken.
Units: 1 unit = 1 metre. Everything is procedural (no downloaded models, so no licence to check).
"""
import argparse, json, math, os, random, re, sys, time
import bpy, bmesh
from mathutils import Vector, Matrix

ap = argparse.ArgumentParser()
ap.add_argument("--work", required=True)
ap.add_argument("--spec", required=True)
ap.add_argument("--start", type=int, default=0)
ap.add_argument("--end", type=int, default=0)
ap.add_argument("--res", type=int, default=720)
ap.add_argument("--samples", type=int, default=24)
ap.add_argument("--still", default="")
ap.add_argument("--keys", default="")
ap.add_argument("--hide", default="", help="comma list of prop ids left out of the render (shotcheck.py: subject coverage = what changes when it is hidden)")
ap.add_argument("--outname", default="bl", help="frames folder under --work (default bl)")
ap.add_argument("--fps", type=int, default=24)
ap.add_argument("--look", default="realistic", help="realistic (default, blender3d/realism.py) | atmosphere (realistic + realism_atmosphere.py) | plain")
A = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
FPS = A.fps
random.seed(7)
SPEC = json.load(open(A.spec, encoding="utf-8"))
BL = SPEC["blender"]
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pipeline"))
import gate  # standing rules: a blocked spec does not render (pipeline/gate.py)
gate.require(A.spec)
TM = json.load(open(os.path.join(A.work, "timing.json"), encoding="utf-8"))
LINES = TM["lines"]
END = TM["duration"] + 1.0


def F(t):
    return round(t * FPS) + 1


def norm(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def when(a, default=0.0, end=False):
    """{"line": n, "word": "x", "offset": s} -> seconds. end=True means the END of the line."""
    if a is None:
        return default
    if isinstance(a, (int, float)):
        return float(a)
    ln = LINES[max(0, min(len(LINES) - 1, int(a.get("line", 0))))]
    t = ln["end"] if end else ln["start"]
    if a.get("word"):
        hit = [w for w in ln["words"] if norm(a["word"]) in norm(w["w"])]
        if hit:
            t = hit[0]["start"]
    return t + float(a.get("offset", 0))


bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
bpy.context.preferences.edit.keyframe_new_interpolation_type = "BEZIER"

# ---------------------------------------------------------------- materials
PAL = {"concrete": (0.62, 0.60, 0.56), "white": (0.93, 0.94, 0.96), "red": (0.75, 0.12, 0.10), "yellow": (0.95, 0.75, 0.12),
       "blue": (0.10, 0.25, 0.60), "green": (0.12, 0.45, 0.20), "saffron": (0.95, 0.45, 0.08), "steel": (0.55, 0.58, 0.62),
       "dark": (0.06, 0.07, 0.09), "wood": (0.40, 0.25, 0.12), "glass": (0.10, 0.18, 0.25), "grass": (0.28, 0.40, 0.15),
       "sand": (0.80, 0.70, 0.48), "brown": (0.35, 0.22, 0.12), "skin": (0.62, 0.40, 0.28), "grey": (0.35, 0.36, 0.38),
       "gold": (0.90, 0.68, 0.15), "silver": (0.80, 0.82, 0.86), "road": (0.12, 0.12, 0.13)}
_m = {}


def M(name, emit=0.0, rough=0.7, metal=0.0, kind=None):
    key = (name, emit, rough, metal, kind)
    if key not in _m:
        rgb = PAL.get(name) if isinstance(name, str) else tuple(name)
        rgb = rgb or PAL["concrete"]
        m = bpy.data.materials.new(str(name))
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*rgb, 1)
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metal
        if emit:
            b.inputs["Emission Color"].default_value = (*rgb, 1)
            b.inputs["Emission Strength"].default_value = emit
        try:  # Dec 28: physically based finish (surface variation, clear coat, measured IOR); REALISM_MATERIALS=0 turns it off
            import realism_materials
            realism_materials.finish(bpy, m, rough, metal, emit, kind)
        except ImportError:
            pass
        try:  # Jan 1 2027: every material gets visible surface features for its class (blender3d/detail.py); DETAIL=0 turns it off
            import detail
            detail.apply(bpy, m, name, rgb, rough, metal, emit, kind)
        except ImportError:
            pass
        _m[key] = m
    return _m[key]


def MM(m):
    return m if isinstance(m, bpy.types.Material) else M(tuple(m) if isinstance(m, list) else m)


def glow(name, k=4.0):
    return M(name, emit=k)


# ---------------------------------------------------------------- primitives
def box(loc, size, mat, rot=(0, 0, 0), parent=None):
    bpy.ops.mesh.primitive_cube_add(location=loc, rotation=rot)
    o = bpy.context.object
    o.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    o.data.materials.append(MM(mat))
    if parent:
        o.parent = parent
    return o


def cyl(loc, r, h, mat, rot=(0, 0, 0), parent=None, verts=16):
    bpy.ops.mesh.primitive_cylinder_add(location=loc, radius=r, depth=h, rotation=rot, vertices=verts)
    o = bpy.context.object
    o.data.materials.append(MM(mat))
    if parent:
        o.parent = parent
    return o


def cone(loc, r1, r2, h, mat, parent=None, verts=12):
    bpy.ops.mesh.primitive_cone_add(location=loc, radius1=r1, radius2=r2, depth=h, vertices=verts)
    o = bpy.context.object
    o.data.materials.append(MM(mat))
    if parent:
        o.parent = parent
    return o


def empty(loc=(0, 0, 0), rot=0.0):
    o = bpy.data.objects.new("grp", None)
    S.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (0, 0, math.radians(rot))
    return o


def bar(a, b, r, mat, parent=None):
    """A thin rod between two points."""
    a, b = Vector(a), Vector(b)
    d = b - a
    o = cyl((a + b) / 2, r, d.length, mat, parent=parent, verts=6)
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = d.to_track_quat("Z", "Y")
    return o


def text3d(s, size, mat, loc=(0, 0, 0), rot=(math.pi / 2, 0, 0), parent=None, extrude=0.06, align="CENTER"):
    cu = bpy.data.curves.new("txt", "FONT")
    cu.body = s
    cu.size = size
    cu.extrude = extrude
    cu.align_x = align
    cu.align_y = "CENTER"
    o = bpy.data.objects.new("txt", cu)
    S.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = rot
    cu.materials.append(MM(mat))
    if parent:
        o.parent = parent
    return o


def pop(o, t_on, t_off=None, dur=0.4):
    """Grow in at t_on, (optionally) shrink away at t_off. The object's own scale is its full size."""
    full = tuple(o.scale)
    o.scale = (0, 0, 0)
    o.keyframe_insert("scale", frame=1)
    o.keyframe_insert("scale", frame=F(max(0, t_on)))
    o.scale = full
    o.keyframe_insert("scale", frame=F(t_on + dur))
    if t_off is not None:
        o.keyframe_insert("scale", frame=F(t_off))
        o.scale = (0, 0, 0)
        o.keyframe_insert("scale", frame=F(t_off + dur))


def linear(o):
    if not o.animation_data or not o.animation_data.action:
        return
    for st in o.animation_data.action.layers[0].strips:
        for cb in st.channelbags:
            for fc in cb.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"


# ---------------------------------------------------------------- ground
def smooth(x, a, b):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def noise(x, y):
    return math.sin(x * 0.07 + y * 0.03) * math.cos(y * 0.09 - x * 0.04) + 0.5 * math.sin(x * 0.19 + y * 0.23)


G = BL.get("ground", {"kind": "plain"})
GK, GS = G.get("kind", "plain"), float(G.get("size", 400))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import terrain
TERR = terrain.Terrain(G, BL.get("props", []))  # real hillsides and track paths (ground kind "mountains", prop kind "railpath")


def height(x, y):
    k = GK
    if k == "mountains":
        return TERR.height(x, y)
    if G.get("flat"):  # `"flat": true`: level ground for scenes with long straight tracks; pipeline/claims.py does not count it as hills
        return 0.0
    if k == "plain":
        return 0.8 * noise(x, y) * smooth(math.hypot(x, y), 60, 120)
    if k == "city":
        return 0.0
    if k == "hills":
        return (4 + 10 * smooth(math.hypot(x, y), 40, 200)) * (0.5 + 0.5 * noise(x * 0.5, y * 0.5)) + 14 * smooth(abs(y), 120, 280)
    if k == "coast":
        return (-3.0 + 4 * smooth(-x, -30, 20) + 0.6 * noise(x, y)) if x > -60 else 2 + 0.5 * noise(x, y)
    if k == "gorge":
        ax = abs(x)
        z = 0.0 if ax < 6 else 0.9 * (ax - 6) ** 1.0
        return min(z, 60) + 3 * noise(x, y) * min(1, ax / 20)
    return 0.0


# real-place pack (placeref.py): real elevation away from the hero spot, satellite colours, photo haze and horizon. Off without PLACE_DIR.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import realism_place
PLACE = realism_place.load(os.environ.get("PLACE_DIR"), unit_m=1, datum=BL.get("place", {}).get("datum", "centre"))
if PLACE:
    height = PLACE.wrap_ground(height, near=float(BL["place"].get("near_m", 60)) / 10, far=float(BL["place"].get("far_m", 250)) / 10)


def _axis(near, far, step=3.0, grow=1.09):
    """Grid lines: every `step` near the action, wider and wider towards `far`."""
    v, s = [0.0], step
    while v[-1] < far:
        v.append(v[-1] + s)
        if v[-1] > near:
            s *= grow
    return [-a for a in v[:0:-1]] + v


def build_ground():
    n = 110
    half = GS / 2
    verts, faces = [], []
    if GK == "mountains":
        xs, ys = _axis(210, GS / 2), _axis(190, 1100)
        verts = [(x, y, height(x, y)) for y in ys for x in xs]
        w = len(xs)
        faces = [(j * w + i, j * w + i + 1, (j + 1) * w + i + 1, (j + 1) * w + i) for j in range(len(ys) - 1) for i in range(w - 1)]
        n = -1
    for j in range(n + 1):
        for i in range(n + 1):
            x, y = -half + GS * i / n, -half + GS * j / n
            verts.append((x, y, 0.0 if G.get("flat") else height(x, y)))
    for j in range(n):
        for i in range(n):
            a = j * (n + 1) + i
            faces.append((a, a + 1, a + n + 2, a + n + 1))
    me = bpy.data.meshes.new("ground")
    me.from_pydata(verts, [], faces)
    me.update()
    ca = me.color_attributes.new("Col", "FLOAT_COLOR", "FACE")
    for p in me.polygons:
        z = sum(verts[v][2] for v in p.vertices) / 4
        x = sum(verts[v][0] for v in p.vertices) / 4
        y = sum(verts[v][1] for v in p.vertices) / 4
        r = random.uniform(-0.04, 0.04)
        if GK == "mountains":   # meadow and forest floor; bare earth where it is steep or freshly cut for the line
            nz = p.normal.z
            k = 0.5 + 0.5 * math.sin(x * 0.05 + 2 * math.sin(y * 0.04))
            c = tuple(a + (b - a) * k for a, b in zip((0.085, 0.15, 0.045), (0.16, 0.22, 0.07)))
            if nz < 0.74:
                f = min(1.0, (0.74 - nz) / 0.12)
                c = tuple(a + (b - a) * f for a, b in zip(c, (0.27, 0.20, 0.13)))
        elif GK == "city":
            c = (0.36, 0.36, 0.35)
        elif GK == "coast":
            c = (0.78, 0.68, 0.46) if z < 1.2 else (0.30, 0.42, 0.16)
        elif GK == "gorge":
            c = (0.50, 0.40, 0.30) if z > 3 else (0.30, 0.38, 0.16)
        else:
            c = (0.17, 0.30, 0.09) if z < 9 else (0.36, 0.30, 0.18)
        if G.get("colour"):  # a flat colour for studio/kitchen floors (spec ground.colour)
            c = tuple(G["colour"])
        ca.data[p.index].color = (c[0] + r, c[1] + r, c[2] + r, 1)
    o = bpy.data.objects.new("ground", me)
    S.collection.objects.link(o)
    m = bpy.data.materials.new({"concrete": "concrete", "flat": "kitchenmat"}.get(G.get("surface"), "hillmat" if GK == "mountains" else "groundmat"))  # concrete = a worktop/floor texture instead of grass
    m.use_nodes = True
    cn = m.node_tree.nodes.new("ShaderNodeVertexColor")
    cn.layer_name = "Col"
    m.node_tree.links.new(cn.outputs["Color"], m.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.95
    me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = False
    if GK == "coast":  # the sea
        sea = box((-GS * 0.15, 0, -0.2), (GS, GS, 0.1), M((0.05, 0.35, 0.50), emit=0.1, rough=0.1))
        sea.location = (-GS * 0.15 - 130, 0, -0.9)
    return o


GROUND = build_ground()
if PLACE:
    PLACE.recolor(GROUND, hero_r=float(BL["place"].get("near_m", 60)) / 10)
bpy.ops.mesh.primitive_circle_add(vertices=48, radius=6000, fill_type="NGON", location=(0, 0, -0.6))  # far land to the horizon
_far = bpy.context.object
_far.data.materials.append(M(tuple(G["colour"]) if G.get("colour") else ((0.17, 0.28, 0.10) if GK != "city" else (0.30, 0.30, 0.30)), rough=1.0))


def ground_z(x, y):
    return max(height(x, y), -0.5)


# ---------------------------------------------------------------- props
def p_tracks(P, parent):
    n = int(P.get("tracks", 2))
    L = float(P.get("length", 120))
    for k in range(n):
        y = (k - (n - 1) / 2) * 5.0
        for s in (-0.72, 0.72):
            box((0, y + s, 0.35), (L, 0.12, 0.18), "steel", parent=parent)
        for i in range(int(L / 1.2)):
            box((-L / 2 + i * 1.2, y, 0.18), (0.4, 2.4, 0.16), "wood", parent=parent)
    box((0, 0, 0.05), (L, 5.0 * n + 2, 0.1), (0.35, 0.32, 0.28), parent=parent)  # ballast bed


def p_station(P, parent):
    L = float(P.get("length", 100))
    box((0, 6.0, 0.6), (L, 7.0, 1.2), "concrete", parent=parent)  # platform
    box((0, 6.0, 1.22), (L, 0.5, 0.05), "yellow", parent=parent)  # safety edge
    box((-L * 0.18, 12.0, 3.6), (L * 0.36, 7, 6.4), P.get("color", "white") if isinstance(P.get("color", "white"), str) else P["color"], parent=parent)
    box((-L * 0.18, 12.0, 6.9), (L * 0.38, 8, 0.5), "red", parent=parent)  # roof slab
    for i in range(3):
        box((-L * 0.34 + i * L * 0.16, 8.4, 3.0), (2.0, 0.2, 2.0), "glass", parent=parent)  # windows on the platform side
    box((L * 0.2, 6.0, 4.6), (L * 0.5, 5.5, 0.3), "steel", parent=parent)  # canopy
    for i in range(6):
        box((L * 0.0 + i * L * 0.09, 3.6, 2.9), (0.4, 0.4, 5.4), "steel", parent=parent)
    bk = box((0, 0, 0), (1, 1, 1), "dark", parent=parent)
    bk.scale = (0, 0, 0)


def p_train(P, parent):
    cars = int(P.get("cars", 6))
    cl = P.get("color", "blue")
    for i in range(cars):
        x = -i * 20.5
        box((x, 0, 3.0), (20, 3.0, 3.6), "white", parent=parent)
        box((x, 0, 2.0), (20.1, 3.05, 0.9), cl, parent=parent)
        box((x, 0, 3.7), (18, 3.06, 1.1), "glass", parent=parent)
        box((x, 0, 1.0), (16, 2.8, 0.6), "dark", parent=parent)
    nose = box((10.6, 0, 2.9), (4.0, 2.9, 3.0), "white", parent=parent)
    box((12.4, 0, 3.4), (0.6, 2.4, 0.9), "glass", parent=parent)
    box((12.5, 0, 1.2), (0.5, 2.6, 0.4), cl, parent=parent)


def p_sign(P, parent):
    s = str(P.get("text", ""))
    w = max(6.0, 0.9 * len(s) + 2.0) * float(P.get("size", 1))
    h = 2.4 * float(P.get("size", 1))
    z = float(P.get("height", 5.0))
    box((-w / 2 + 0.2, 0, z / 2), (0.25, 0.25, z), "steel", parent=parent)
    box((w / 2 - 0.2, 0, z / 2), (0.25, 0.25, z), "steel", parent=parent)
    box((0, 0, z + h / 2), (w, 0.3, h), P.get("board", "blue"), parent=parent)
    text3d(s, 1.5 * float(P.get("size", 1)), P.get("ink", "white"), loc=(0, -0.22, z + h / 2), parent=parent)


def p_building(P, parent):
    w, d, h = float(P.get("w", 14)), float(P.get("d", 12)), float(P.get("h", 20))
    box((0, 0, h / 2), (w, d, h), P.get("color", "concrete"), parent=parent)
    box((0, 0, h + 0.2), (w + 0.6, d + 0.6, 0.4), "dark", parent=parent)
    for fl in range(int(h // 3.5)):
        for k in range(max(1, int(w // 3))):
            box((-w / 2 + 1.6 + k * 3.0, -d / 2 - 0.05, 2.4 + fl * 3.5), (1.4, 0.1, 1.6), "glass", parent=parent)


def p_house(P, parent):
    box((0, 0, 2.0), (8, 7, 4), P.get("color", "sand"), parent=parent)
    r = cone((0, 0, 5.2), 6.4, 0.0, 2.8, "red", parent=parent, verts=4)
    r.rotation_euler = (0, 0, math.radians(45))
    box((0, -3.55, 1.3), (1.4, 0.1, 2.6), "wood", parent=parent)


def p_tree(P, parent):
    for k in range(int(P.get("n", 1))):
        o = (random.uniform(-6, 6), random.uniform(-6, 6)) if P.get("n", 1) > 1 else (0, 0)
        s = random.uniform(0.8, 1.3)
        cyl((o[0], o[1], 1.5 * s), 0.3 * s, 3 * s, "brown", parent=parent, verts=6)
        cone((o[0], o[1], 5.0 * s), 2.2 * s, 0.0, 5 * s, "green", parent=parent, verts=7)


def p_tower(P, parent):
    h = float(P.get("h", 40))
    hw = 3.0
    levels = [(hw, 0.0), (hw * 0.55, h * 0.5), (hw * 0.18, h)]
    pts = []
    for hw_, z in levels:
        pts.append([(-hw_, -hw_, z), (hw_, -hw_, z), (hw_, hw_, z), (-hw_, hw_, z)])
    for a, b in zip(pts, pts[1:]):
        for i in range(4):
            bar(a[i], b[i], 0.12, "steel", parent)
            bar(a[i], b[(i + 1) % 4], 0.07, "steel", parent)
    for lv in pts:
        for i in range(4):
            bar(lv[i], lv[(i + 1) % 4], 0.08, "steel", parent)
    for k in range(3):  # antennas
        a = k * 2 * math.pi / 3
        box((math.cos(a) * 1.2, math.sin(a) * 1.2, h - 2), (0.5, 0.2, 2.4), "white", parent=parent)
    if P.get("beacon", True):
        sp = cyl((0, 0, h + 0.8), 0.45, 0.9, glow("red", 6), parent=parent)


def star_mesh(r, mat, loc, parent, depth=0.12):
    me = bpy.data.meshes.new("star")
    bm = bmesh.new()
    pts = [(math.sin(i * math.pi / 5) * (r if i % 2 == 0 else r * 0.42), math.cos(i * math.pi / 5) * (r if i % 2 == 0 else r * 0.42)) for i in range(10)]
    vs = [bm.verts.new((x, 0, z)) for x, z in pts]
    f = bm.faces.new(vs)
    ex = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, vec=(0, -depth, 0), verts=[v for v in ex["geom"] if isinstance(v, bmesh.types.BMVert)])
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("star", me)
    S.collection.objects.link(o)
    me.materials.append(MM(mat))
    o.location = loc
    o.parent = parent
    return o


def p_coin(P, parent):
    """A rupee-style coin standing on its edge, facing -y: ring, value, year and the mint mark under the year
    (diamond = Mumbai, star = Hyderabad, dot = Noida, none = Kolkata). Own design, not official artwork."""
    r = float(P.get("r", 3.0))
    body = M((0.62, 0.64, 0.68) if P.get("color", "silver") == "silver" else P["color"], rough=0.35, metal=0.6)
    cyl((0, 0, r), r, 0.4, body, rot=(math.pi / 2, 0, 0), parent=parent, verts=64)
    ring = cyl((0, -0.12, r), r * 0.9, 0.3, M((0.85, 0.65, 0.18), rough=0.4, metal=0.6), rot=(math.pi / 2, 0, 0), parent=parent, verts=64)
    cyl((0, -0.3, r), r * 0.78, 0.1, body, rot=(math.pi / 2, 0, 0), parent=parent, verts=64)
    text3d(str(P.get("value", "10")), r * 0.9, "dark", loc=(0, -0.42, r + r * 0.12), parent=parent, extrude=0.06)
    yr = P.get("year", "2024")
    text3d(str(yr), r * 0.32, "dark", loc=(0, -0.42, r - r * 0.48), parent=parent, extrude=0.05)
    mk, my = P.get("mark", "none"), r - r * 0.72
    if mk == "diamond":
        d = box((0, -0.42, my), (r * 0.16, 0.08, r * 0.16), "dark", rot=(0, math.radians(45), 0), parent=parent)
    elif mk == "star":
        star_mesh(r * 0.12, "dark", (0, -0.36, my), parent)
    elif mk == "dot":
        cyl((0, -0.4, my), r * 0.07, 0.1, "dark", rot=(math.pi / 2, 0, 0), parent=parent, verts=20)
    if P.get("label"):
        text3d(str(P["label"]), r * 0.55, P.get("label_color", "white"), loc=(0, -0.6, -r * 0.4), parent=parent, extrude=0.05)
    box((0, 0, 0.05), (r * 0.5, r * 0.2, 0.1), "dark", parent=parent)  # little foot so it reads as standing


def p_stall(P, parent):
    """A roadside chai stall: counter, striped roof, kettle on a flame, glasses."""
    box((0, 0, 1.0), (6, 2.2, 2.0), "wood", parent=parent)
    box((0, 0, 2.05), (6.2, 2.4, 0.15), "steel", parent=parent)
    for i in range(6):
        box((-2.5 + i * 1.0, -1.5, 5.0), (1.0, 4.0, 0.2), "red" if i % 2 == 0 else "white", parent=parent, rot=(0.25, 0, 0))
    for x in (-2.9, 2.9):
        box((x, -1.0, 2.5), (0.2, 0.2, 5), "steel", parent=parent)
    cyl((-1.5, 0, 2.7), 0.45, 0.8, "steel", parent=parent)
    cone((-1.5, 0, 2.15), 0.35, 0.0, 0.5, glow("saffron", 6), parent=parent)
    for i in range(4):
        cyl((0.2 + i * 0.5, -0.3, 2.35), 0.14, 0.3, "glass", parent=parent, verts=8)
    text3d("CHAI", 0.9, "yellow", loc=(0, -1.35, 3.8), parent=parent)


def p_vault(P, parent):
    box((0, 0, 1.4), (3.2, 2.4, 2.8), "steel", parent=parent)
    cyl((0, -1.3, 1.5), 0.7, 0.2, "dark", rot=(math.pi / 2, 0, 0), parent=parent)
    cyl((0, -1.45, 1.5), 0.18, 0.2, "gold", rot=(math.pi / 2, 0, 0), parent=parent)


def p_bags(P, parent):
    for i in range(int(P.get("n", 6))):
        box(((i % 3 - 1) * 1.4, (i // 3) * 1.1, 0.5 + 0.0), (1.2, 0.9, 1.0), (0.55, 0.45, 0.30), parent=parent, rot=(0, 0, random.uniform(-0.2, 0.2)))


def p_bars(P, parent):
    vals = [float(v) for v in P.get("values", [1, 2, 3])]
    mx = max(vals)
    labels = P.get("labels") or [""] * len(vals)
    cols = P.get("colors") or ["saffron", "white", "green", "blue", "red", "yellow"]
    for i, v in enumerate(vals):
        h = 12 * v / mx
        x = (i - (len(vals) - 1) / 2) * 5.0
        b = box((x, 0, h / 2), (3.4, 3.4, h), cols[i % len(cols)], parent=parent)
        if labels[i]:
            text3d(str(labels[i]), 1.1, "white", loc=(x, -1.9, 0.9), rot=(math.pi / 2, 0, 0), parent=parent, extrude=0.03)


def p_arrow(P, parent):
    a, b = Vector(P.get("from", [0, 0, 1])), Vector(P.get("to", [10, 0, 1]))
    d = b - a
    bar(a, b - d.normalized() * 1.5, 0.35, glow(P.get("color", "yellow")), parent)
    c = cone(b - d.normalized() * 0.75, 1.0, 0.0, 1.5, glow(P.get("color", "yellow")), parent=parent)
    c.rotation_mode = "QUATERNION"
    c.rotation_quaternion = d.to_track_quat("Z", "Y")


def p_line(P, parent):
    """A glowing line that draws itself along its points (a route, a border, a path)."""
    pts = [Vector(p if len(p) == 3 else (p[0], p[1], 0.3)) for p in P["points"]]
    cu = bpy.data.curves.new("line", "CURVE")
    cu.dimensions = "3D"
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for q, v in zip(sp.points, pts):
        q.co = (*v, 1)
    cu.bevel_depth = float(P.get("width", 0.3))
    cu.use_fill_caps = True
    cu.materials.append(glow(P.get("color", "yellow"), 5.0))
    o = bpy.data.objects.new("line", cu)
    S.collection.objects.link(o)
    o.parent = parent
    t0 = when(P.get("show"), 0.0)
    cu.bevel_factor_end = 0.0
    cu.keyframe_insert("bevel_factor_end", frame=1)
    cu.keyframe_insert("bevel_factor_end", frame=F(t0))
    cu.bevel_factor_end = 1.0
    cu.keyframe_insert("bevel_factor_end", frame=F(t0 + float(P.get("grow", 1.5))))
    return o


def p_bench(P, parent):
    box((0, 0, 0.9), (3.0, 0.9, 0.12), "wood", parent=parent)
    box((0, 0.4, 1.4), (3.0, 0.1, 0.8), "wood", parent=parent)
    for x in (-1.3, 1.3):
        box((x, 0, 0.45), (0.12, 0.8, 0.9), "steel", parent=parent)


def p_road(P, parent):
    L, w = float(P.get("length", 200)), float(P.get("w", 10))
    box((0, 0, 0.08), (L, w, 0.16), "road", parent=parent)
    for i in range(int(L / 8)):
        box((-L / 2 + 4 + i * 8, 0, 0.17), (3.5, 0.3, 0.02), "white", parent=parent)


def p_car(P, parent):
    box((0, 0, 0.9), (4.2, 1.8, 0.9), P.get("color", "red"), parent=parent)
    box((-0.2, 0, 1.7), (2.2, 1.6, 0.8), "glass", parent=parent)
    for x in (-1.3, 1.3):
        for y in (-0.9, 0.9):
            cyl((x, y, 0.4), 0.4, 0.3, "dark", rot=(math.pi / 2, 0, 0), parent=parent, verts=10)
    for y in (-0.62, 0.62):   # Jan 2 2027: headlights and tail lights emit (the `lights` layer makes them glow and light the road)
        box((2.12, y, 0.95), (0.08, 0.36, 0.2), glow((1.0, 0.93, 0.78), 9.0), parent=parent)
        box((-2.12, y, 1.0), (0.08, 0.32, 0.14), glow((1.0, 0.12, 0.05), 4.0), parent=parent)


def p_boat(P, parent):
    box((0, 0, 0.7), (9, 3, 1.4), P.get("color", "wood"), parent=parent)
    box((-1.5, 0, 2.0), (3, 2.4, 1.6), "white", parent=parent)
    bar((2, 0, 1.4), (2, 0, 6), 0.1, "steel", parent)
    box((3.2, 0.0, 4.0), (2.8, 0.05, 3.4), "white", parent=parent)


def p_water(P, parent):
    w, d = float(P.get("w", 80)), float(P.get("d", 80))
    box((0, 0, 0.05), (w, d, 0.2), M((0.05, 0.38, 0.52), emit=0.12, rough=0.1), parent=parent)


def p_bridge(P, parent):
    span = float(P.get("span", 40))
    rise = float(P.get("rise", 12))
    for i in range(16):
        x0, x1 = -span / 2 + span * i / 16, -span / 2 + span * (i + 1) / 16
        z = lambda x: rise * (1 - (2 * x / span) ** 2)
        bar((x0, 0, z(x0)), (x1, 0, z(x1)), 0.6, P.get("color", "white"), parent)
        if i % 2:
            bar(((x0 + x1) / 2, 0, z((x0 + x1) / 2)), ((x0 + x1) / 2, 0, rise + 1.5), 0.2, "steel", parent)
    box((0, 0, rise + 1.5), (span + 20, 6, 0.8), "concrete", parent=parent)


KINDS = {"tracks": p_tracks, "station": p_station, "train": p_train, "sign": p_sign, "building": p_building, "house": p_house,
         "tree": p_tree, "tower": p_tower, "coin": p_coin, "bars": p_bars, "arrow": p_arrow, "line": p_line, "bench": p_bench,
         "road": p_road, "car": p_car, "boat": p_boat, "water": p_water, "bridge": p_bridge, "stall": p_stall, "vault": p_vault, "bags": p_bags}


# ---- the person: low-poly body on a real armature (vertex groups + keyed pose)
def p_person(P, parent):
    colors = {"vest": P.get("vest", "saffron"), "pants": P.get("pants", "blue"), "skin": P.get("skin", "skin"),
              "helmet": P.get("helmet", "yellow"), "shirt": P.get("shirt", "white")}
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
    parts = [("spine", (0, 0, 1.25), (0.42, 0.24, 0.5), "vest"), ("hips", (0, 0, 1.0), (0.38, 0.22, 0.2), "pants"),
             ("head", (0, 0, 1.6), (0.24, 0.24, 0.26), "skin"), ("head", (0, 0, 1.74), (0.34, 0.34, 0.1), "helmet"),
             ("arm.L", (0.22, 0, 1.27), (0.12, 0.12, 0.34), "shirt"), ("arm.R", (-0.22, 0, 1.27), (0.12, 0.12, 0.34), "shirt"),
             ("thigh.L", (0.1, 0, 0.73), (0.16, 0.16, 0.46), "pants"), ("thigh.R", (-0.1, 0, 0.73), (0.16, 0.16, 0.46), "pants"),
             ("shin.L", (0.1, 0, 0.28), (0.14, 0.14, 0.46), "pants"), ("shin.R", (-0.1, 0, 0.28), (0.14, 0.14, 0.46), "pants")]
    names = list(colors)
    me = bpy.data.meshes.new("person")
    o = bpy.data.objects.new("person", me)
    S.collection.objects.link(o)
    bm = bmesh.new()
    groups = {}
    for bone, c, sz, mn in parts:
        r = bmesh.ops.create_cube(bm, size=1.0)
        vs = r["verts"]
        bmesh.ops.scale(bm, vec=sz, verts=vs)
        bmesh.ops.translate(bm, vec=c, verts=vs)
        groups.setdefault(bone, []).extend(v.index for v in vs)
        for f in {f for v in vs for f in v.link_faces}:
            f.material_index = names.index(mn)
    bm.verts.ensure_lookup_table()
    bm.to_mesh(me)
    bm.free()
    for n in names:
        me.materials.append(M(colors[n]))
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


KINDS["person"] = p_person
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import props_extra  # matka, vapour, rain, jug, spoon, sun
props_extra.register(globals())
import props_hsr  # viaduct, bullet, cow, tunnel, fields (Dec 31 fast-cut test)
props_hsr.register(globals())
import props_hsr2  # polish pass: organic cow, smooth person2, rounded train/viaduct/tunnel, leafy trees
props_hsr2.register(globals())
import props_world  # Jan 1 2027: real water, leafy trees, skyline, underwater section, walls built up at a word
props_world.register(globals())
import props_structures  # Jan 1 2027: buildings, skyline towers and stations with real facade/station features
props_structures.register(globals())
import props_hill  # Jan 1 2027: mountain railway, steam engine, hill town, tea, cloud layer
props_hill.register(globals())
if GK == "mountains" and G.get("snow", True):
    props_hill.snow_wall(globals())


def walk_person(arm, t0, t1, speed_cycle=0.55):
    n = max(2, int((t1 - t0) / (speed_cycle / 2)))
    for k in range(n + 1):
        tt = t0 + k * (t1 - t0) / n
        sg = 1 if k % 2 == 0 else -1
        for name, r in (("thigh.L", (sg * 0.55, 0, 0)), ("thigh.R", (-sg * 0.55, 0, 0)), ("shin.L", (max(0, -sg) * 0.6, 0, 0)),
                        ("shin.R", (max(0, sg) * 0.6, 0, 0)), ("arm.L", (-sg * 0.5, 0, 0)), ("arm.R", (sg * 0.5, 0, 0))):
            pb = arm.pose.bones[name]
            pb.rotation_euler = r
            pb.keyframe_insert("rotation_euler", frame=F(tt))


def point_person(arm, t):
    for name, r in (("thigh.L", (0, 0, 0)), ("thigh.R", (0, 0, 0)), ("shin.L", (0, 0, 0)), ("shin.R", (0, 0, 0)),
                    ("arm.L", (0, 0, 0)), ("arm.R", (-1.5, 0, 0.3))):
        pb = arm.pose.bones[name]
        pb.rotation_euler = r
        pb.keyframe_insert("rotation_euler", frame=F(t))


# ---------------------------------------------------------------- place props, show/hide, move
PROPS = {}
if os.environ.get("KIND_AUDIT"):  # CI (tests/detail_audit.sh): build every prop kind once with default settings and fail if any is a flat colour
    import detail
    _built, _skipped = {}, []
    for _k in sorted(KINDS):
        if _k in ("railpath", "steamtrain", "gauge"):   # need a path
            TERR.paths["_a"] = terrain.build_path({"pos": [0, 0], "shape": "loop"}, lambda x, y: 0.0)
        _g = empty((0, 0, 0))
        try:
            KINDS[_k]({"kind": _k, "id": "_a", "path": "_a", "run": {}, "pos": [0, 0], **({"w": 24, "d": 12} if _k == "teagarden" else {})}, _g)   # a full garden is thousands of bushes: slow here
            _built[_k] = ({"kind": _k}, _g)
            for _o in _g.children_recursive:   # out of the live scene: every later bpy.ops call re-evaluates what is visible
                _o.hide_viewport = True
        except Exception as _e:
            _skipped.append((_k, repr(_e)[:80]))
    print("KIND_AUDIT built", len(_built), "kinds; could not build with defaults (not audited):", _skipped, flush=True)
    _bad = detail.audit(bpy, _built)
    for _k, _i, _n in _bad:
        print(f"FLAT: prop kind {_k!r} material {_n!r}", flush=True)
    sys.exit(1 if _bad else 0)
# rule (Jan 1 2027): a prop that is a shot's subject is already fully there when the shot starts (no empty frame while it pops in)
_FIRST_SHOT = {}
for _sh in BL.get("shots", []):
    if _sh.get("subject") and "at" in _sh:
        for _id in ([_sh["subject"]] if isinstance(_sh["subject"], str) else _sh["subject"]):
            _FIRST_SHOT.setdefault(_id, when(_sh["at"]))
for P in BL.get("props", []):
    k = P["kind"]
    if k not in KINDS:
        raise SystemExit(f"unknown prop kind {k!r}; known: {sorted(KINDS)}")
    x, y = P.get("pos", [0, 0])[:2]
    z = P["pos"][2] if len(P.get("pos", [])) > 2 else ground_z(x, y)
    g = empty((x, y, z + float(P.get("lift", 0))), float(P.get("rot", 0)))
    s = float(P.get("scale", 1.0)) if k not in ("person", "person2") else 1.0
    g.scale = (s, s, s)
    _tb = time.time()
    KINDS[k](P, g)
    if time.time() - _tb > 2:
        print(f"built {P.get('id', k)} ({k}) in {time.time() - _tb:.1f} s", flush=True)
    PROPS[P.get("id", f"{k}{len(PROPS)}")] = (P, g)
    if P.get("run") and (P.get("show") or P.get("hide")):   # a train on a path is cut in and out whole (scaling it in would slide it across the scene)
        for _o in g.children_recursive:
            if _o.type != "MESH":
                continue
            for _t, _h in ((0.0, bool(P.get("show"))), (when(P["show"]) - 0.1 if P.get("show") else None, False), (when(P["hide"]) if P.get("hide") else None, True)):
                if _t is not None and (_t > 0 or not P.get("show") or _h):
                    _o.hide_render = _h
                    _o.keyframe_insert("hide_render", frame=F(max(0.0, _t)))
    elif P.get("show") and k != "line":
        _t_on = when(P["show"])
        _fs = _FIRST_SHOT.get(P.get("id"))
        if _fs is not None and _t_on >= _fs - 0.05:
            _t_on = max(0.0, _fs - float(P.get("pop", 0.5)) - 0.1)
        pop(g, _t_on, when(P["hide"]) if P.get("hide") else None, dur=float(P.get("pop", 0.5)))
    mv = P.get("move")
    if mv:
        t0, t1 = when(mv.get("from"), 0.0), when(mv.get("until"), END, end=True)
        a = g.location.copy()
        g.keyframe_insert("location", frame=F(t0))
        b = mv["to"]
        g.location = (b[0], b[1], b[2] if len(b) > 2 else ground_z(b[0], b[1]) + float(P.get("lift", 0)))
        g.keyframe_insert("location", frame=F(t1))
        linear(g)
        if k in ("person", "person2"):
            walk_person(P["_arm"], t0, t1)
    if k in ("person", "person2") and P.get("point"):
        point_person(P["_arm"], when(P["point"]))

try:  # the standing rule: no prop kind may render as a plain colour (detail.py names the offender and stops)
    import detail
    detail.require(bpy, PROPS)
except ImportError:
    pass

# ---------------------------------------------------------------- sky, sun, camera
SKY = BL.get("sky", "day")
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
sky.sun_elevation = math.radians({"day": 35, "dusk": 7, "night": -12}.get(SKY, 28))
sky.sun_rotation = math.radians(float(BL.get("sun_rot", 200)))
try:
    sky.sun_intensity = 0.35
except Exception:
    pass
nt.links.new(sky.outputs["Color"], nt.nodes["Background"].inputs["Color"])
nt.nodes["Background"].inputs["Strength"].default_value = 0.55 if SKY != "night" else 0.15

cam_d = bpy.data.cameras.new("cam")
cam_d.lens = float(BL.get("lens", 30))
cam_d.clip_end = 9000.0  # far ranges (the default 100-1000 m cut the snow peaks off)
cam = bpy.data.objects.new("cam", cam_d)
S.collection.objects.link(cam)
S.camera = cam
tgt = bpy.data.objects.new("tgt", None)
S.collection.objects.link(tgt)
tc = cam.constraints.new("TRACK_TO")
tc.target = tgt
tc.track_axis = "TRACK_NEGATIVE_Z"
tc.up_axis = "UP_Y"


def tpos(t):
    """A shot's target: a prop id (its centre) or a point."""
    if isinstance(t, str):
        P, g = PROPS[t]
        if P.get("kind") == "railpath":
            return Vector(TERR.paths[t]["centre"])
        return Vector(g.location) + Vector((0, 0, float(P.get("look_h", 3))))
    return Vector(t if len(t) == 3 else (t[0], t[1], ground_z(t[0], t[1]) + 2))


def prop_at(t_id, t):
    """Where a moving prop is at time t (for follow shots)."""
    P, g = PROPS[t_id]
    mv = P.get("move")
    if P.get("run"):   # a train on a railpath
        R = P["run"]
        r0, r1 = when(R.get("from"), 0.0), when(R.get("until"), END, end=True)
        return Vector(terrain.train_pos(P, TERR.paths[P["path"]], (t - r0) / max(0.01, r1 - r0)))
    a = Vector((P.get("pos", [0, 0])[0], P.get("pos", [0, 0])[1], 0))
    if not mv:
        return a
    t0, t1 = when(mv.get("from"), 0.0), when(mv.get("until"), END, end=True)
    f = max(0.0, min(1.0, (t - t0) / max(0.01, t1 - t0)))
    b = Vector((mv["to"][0], mv["to"][1], 0))
    return a + (b - a) * f


LAST = [None]
EASE = bool(BL.get("ease")) or os.environ.get("CAM_EASE") == "1"


HERO_SPANS = []   # (t0, t1) of every shot flagged `hero: true`: cinema.hero_volumetric renders light shafts there only
T_START = time.time()
BUDGET_S = float(os.environ.get("RENDER_BUDGET_MIN", "92")) * 60   # the chunk job limit is 120 min; install and packing need the rest
DEGRADE = {}  # set when the time budget runs short: hero fog box stays off, samples stay lowered
FRAME_HOOKS = []  # called with the frame number before each render (per-shot settings such as the hero samples)
SIGHT = []  # (camera, target) ground positions of every shot, so scattered trees never stand in the view


def ck(t, loc, look):
    SIGHT.append(((loc[0], loc[1]), (look[0], look[1])))
    LAST[0] = (Vector(loc), Vector(look))
    cam.location = loc
    cam.keyframe_insert("location", frame=F(t))
    tgt.location = look
    tgt.keyframe_insert("location", frame=F(t))


shots = sorted(BL.get("shots", []), key=lambda s: when(s.get("at", {"line": s.get("line", 0)})))
for i, sh in enumerate(shots):
    t0 = 0.0 if i == 0 else when(sh.get("at", {"line": sh.get("line", 0)})) - 0.05
    # 3 frames before the next shot's first key: 0.08 s rounded onto the same frame, so the next shot's pose overwrote this shot's last key
    t1 = (when(shots[i + 1].get("at", {"line": shots[i + 1].get("line", 0)})) - 0.125) if i + 1 < len(shots) else END
    kind = sh.get("cam", "orbit")
    if sh.get("hero") and kind != "map":
        HERO_SPANS.append((t0, t1))
    if kind == "map":  # drawn by compose.py (satellite map); the 3D camera just holds still under it
        if LAST[0]:
            ck(t0 + 0.8, *LAST[0])
        continue
    prev_map = i > 0 and shots[i - 1].get("cam") == "map"
    dist, hgt = float(sh.get("dist", 30)), float(sh.get("height", 8))
    # optional eased camera (spec "ease": true on the blender block or env CAM_EASE=1): 6 keys with smoothstep progress, so
    # orbit/dolly/fly moves start and stop softly (default off: the daily path keeps its 3 keys)
    if EASE and kind in ("orbit", "dolly", "fly", "follow"):
        steps = [(t0 + (t1 - t0) * k / 5.0, k / 5.0) for k in range(6)]
    else:
        steps = [(t0, 0.0), ((t0 + t1) / 2, 0.5), (t1, 1.0)]
    for tt, frac in steps:
        tshape = frac * frac * (3 - 2 * frac) if EASE and kind in ("orbit", "dolly", "fly") else frac  # shape of the move; time stays linear
        look_id = sh.get("target")
        if kind == "follow" and isinstance(look_id, str):
            c = prop_at(look_id, tt)
            look = c + Vector((0, 0, float(PROPS[look_id][0].get("look_h", 3))))
        else:
            look = tpos(look_id if look_id is not None else [0, 0, 3])
        if kind == "orbit":
            a0, a1 = sh.get("angle", [200, 250])
            ang = math.radians(a0 + (a1 - a0) * tshape)
            loc = look + Vector((math.cos(ang) * dist, math.sin(ang) * dist, hgt))
        elif kind == "dolly":
            ang = math.radians(float(sh.get("angle", [250])[0] if isinstance(sh.get("angle"), list) else sh.get("angle", 250)))
            d = dist * (1.0 - 0.45 * tshape) if sh.get("in", True) else dist * (0.55 + 0.45 * tshape)
            loc = look + Vector((math.cos(ang) * d, math.sin(ang) * d, hgt))
        elif kind == "fly":
            pts = [Vector(p) for p in sh["points"]]
            f = tshape * (len(pts) - 1)
            k = min(len(pts) - 2, int(f))
            loc = pts[k].lerp(pts[k + 1], f - k)
        elif kind == "follow":
            ang = math.radians(float(sh.get("angle", [250])[0] if isinstance(sh.get("angle"), list) else sh.get("angle", 250)))
            c = prop_at(look_id, tt)
            loc = c + Vector((math.cos(ang) * dist, math.sin(ang) * dist, hgt))
        else:  # static
            a0 = sh.get("angle", [250])
            ang = math.radians(a0[0] if isinstance(a0, list) else a0)
            loc = look + Vector((math.cos(ang) * dist, math.sin(ang) * dist, hgt))
        g0 = ground_z(loc.x, loc.y) + 1.5
        loc.z = max(loc.z, g0)
        if frac == 0.0 and prev_map:  # the map zooms into this exact first frame
            ck(max(0.0, tt - 0.8), loc, look)
        ck(tt if frac < 1 else t1, loc, look)
        if frac == 1.0 and i + 1 < len(shots):  # hold the end pose, then the next shot's first key is a cut
            pass


# ---------------------------------------------------------------- pins: screen position of labelled objects per frame
# spec blender.pins: [{"id", "prop": prop id | "point": [x,y,z], "offset": [x,y,z], "text"}]; written as pins_<start>.json
# ({frame: {id: [u, v, in_front]}}, u/v 0..1 from the top-left) and drawn by compose.py as pill labels with a leader line.
PIN_LOG = {}


def pin_positions():
    from bpy_extras.object_utils import world_to_camera_view
    out = {}
    for pn in BL.get("pins", []):
        if pn.get("prop") in PROPS:
            c = Vector(PROPS[pn["prop"]][1].matrix_world.translation)
        else:
            c = Vector(pn["point"])
        c = c + Vector(pn.get("offset", [0, 0, 0]))
        v = world_to_camera_view(S, cam, c)
        out[pn["id"]] = [round(v.x, 4), round(1 - v.y, 4), 1 if v.z > 0 else 0]
    return out

# ---------------------------------------------------------------- render
S.render.engine = "CYCLES"
S.cycles.device = "CPU"
S.cycles.samples = A.samples
S.cycles.use_denoising = True
try:
    S.cycles.denoiser = "OPENIMAGEDENOISE"
except Exception:
    pass
S.cycles.max_bounces = 3
S.cycles.transparent_max_bounces = 48   # overlapping steam puffs turned into black holes at the default 8
S.cycles.sample_clamp_direct = 8.0     # Jan 1 2027: stray white sparkles in the sky/specular came from single very bright samples
S.cycles.sample_clamp_indirect = 3.0
S.cycles.use_adaptive_sampling = True
S.cycles.adaptive_threshold = 0.05
S.render.resolution_x = A.res
S.render.resolution_y = int(round(A.res * (9 / 16 if BL.get("aspect") in ("16:9", "landscape") else 16 / 9) / 2)) * 2  # portrait default; spec blender.aspect "16:9" for long form
S.render.fps = FPS
# Shot changes are quick straight moves, not Bezier swings: auto-clamped handles made the camera drift towards the next shot's
# target during the last seconds of a shot (seen on the close-up matka shots), since a cut is only 0.03 s of travel
linear(cam)
linear(tgt)
S.frame_start, S.frame_end = 1, F(END)
S.view_settings.view_transform = "Standard"
S.view_settings.exposure = float(BL.get("exposure", -2.4))
S.render.image_settings.file_format = "PNG"
S.render.image_settings.compression = 15
LOOK_NAME = BL.get("look", A.look)  # spec `blender.look: "atmosphere"` opts one reel into the natural-atmosphere look (Dec 29 test); default unchanged
if BL.get("layers") is not None:  # ordered layer stack (Dec 31 test): wet > instancing > pbr > fog > bloom > ripples > volumetric > grade
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import realism_layers
    realism_layers.apply(globals())
elif LOOK_NAME in ("realistic", "atmosphere"):  # same look preset as the Chenab scene; the spec's own sun direction is kept
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import realism, realism_scene
    import realism_engine
    realism.apply(S, bpy, samples=A.samples, look={"terrain": False, "mood": BL.get("mood") or BL.get("hdri") or SKY, "sun_rot": float(BL.get("real_sun_rot", 305)), "fog_haze": 0.1, **(PLACE.look() if PLACE else {})})
    if PLACE:
        PLACE.backdrop(S, bpy, y_u=1500.0, width_u=3900.0, z0=-150.0)
    realism_scene.camera(globals())
    realism_engine.enhance(globals())
    if LOOK_NAME == "atmosphere":  # on top of the realistic look: exp depth haze, grade, wet surfaces, softer bloom. No fog volume: the camera moves through these scenes and a camera inside a volume renders black.
        import realism_atmosphere
        realism_atmosphere.apply(S, bpy, samples=A.samples, look={"volume": False, "world": False, "exposure": -1.0, "haze_k": 3.5, "haze_max": 0.6, "bloom_threshold": 3.0, "bloom_strength": 0.15, "contrast": 0.15, "wet": 0.3, **(BL.get("atmos") or {})})
for _id in [x for x in A.hide.split(",") if x]:
    if _id in PROPS:
        for _o in [PROPS[_id][1], *PROPS[_id][1].children_recursive]:
            _o.hide_render = True
try:  # scene-wide: ground, far hills, clouds... any mesh left as a bare colour stops the render (detail.py)
    import detail
    detail.require_scene(bpy)
except ImportError:
    pass
out = os.path.join(A.work, A.outname)
os.makedirs(out, exist_ok=True)
if A.still:
    for t in [float(x) for x in A.still.split(",")]:
        S.frame_set(F(t))
        for _h in FRAME_HOOKS:
            _h(S.frame_current)
        if os.environ.get("STILL_DEBUG"):   # what does the camera actually see? rays through a 5x5 grid of the frame
            from bpy_extras.object_utils import world_to_camera_view
            dg = bpy.context.evaluated_depsgraph_get()
            cm = S.camera.matrix_world
            print(f"DEBUG t={t} cam={tuple(round(c, 1) for c in cm.translation)}", flush=True)
            hits = {}
            for gx in (0.1, 0.3, 0.5, 0.7, 0.9):
                for gy in (0.1, 0.3, 0.5, 0.7, 0.9):
                    fr = S.camera.data.view_frame(scene=S)
                    d = (cm.to_3x3() @ (fr[2].lerp(fr[0], gx).lerp(fr[3].lerp(fr[1], gx), gy))).normalized() if False else None
                    v = [cm.to_3x3() @ c for c in fr]
                    tl, tr, br, bl = v[1], v[0], v[3], v[2]
                    top, bot = tl.lerp(tr, gx), bl.lerp(br, gx)
                    d = top.lerp(bot, gy).normalized()
                    ok, loc, nrm, idx, ob, mat = S.ray_cast(dg, cm.translation, d)
                    hits[(gx, gy)] = (ob.name if ok else None, round((loc - cm.translation).length) if ok else None)
            print("DEBUG hits", hits, flush=True)
        S.render.filepath = os.path.join(out, f"still_{t:06.2f}.png")
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"still t={t}: {time.time() - t0:.1f}s", flush=True)
else:
    for f in range(A.start, A.end or F(END) - 1):
        fp = os.path.join(out, f"{f:05d}.png")
        if os.path.exists(fp):
            continue
        S.frame_set(f + 1)
        for _h in FRAME_HOOKS:
            _h(S.frame_current)
        S.render.filepath = fp
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"frame {f}: {time.time() - t0:.1f}s", flush=True)
        # Time budget (Jan 2 2027 proof render: two fog-heavy chunks ran past the 120 min job limit and the whole reel fell
        # back to the painted route). If the rest of this chunk cannot finish in time, drop the fog box and lower samples.
        _dt = time.time() - t0
        _avg = _dt if "_avg" not in globals() else 0.7 * _avg + 0.3 * _dt
        _left = (A.end or F(END) - 1) - f - 1
        if _left > 0 and time.time() - T_START + _left * _avg > BUDGET_S and S.cycles.samples > 8:
            DEGRADE["on"] = True
            S.cycles.samples = max(8, int(S.cycles.samples * 0.6))
            _avg *= 0.6
            print(f"budget: {_left} frames left would pass {BUDGET_S / 60:.0f} min; fog box off, samples now {S.cycles.samples}", flush=True)
        if BL.get("pins"):
            PIN_LOG[f] = pin_positions()
    if BL.get("pins"):
        json.dump(PIN_LOG, open(os.path.join(A.work, f"pins_{A.start:05d}.json"), "w"))
