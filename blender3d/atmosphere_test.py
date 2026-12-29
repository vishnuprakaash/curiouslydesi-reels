"""Dec 29 2026 test (NOT in the daily pipeline): one small procedural forest-track scene rendered with the current
realism look (`--look old`) and with the natural-atmosphere look (`--look new`, realism_atmosphere.py).
  python atmosphere_test.py --out DIR --look old|new [--res 540] [--samples 24] [--frames 0,1,2]
It does not touch engine.py, scene.py, Navapur or Chenab. Frames are PNGs named f_<n>.png; frame n moves the camera forward.
"""
import argparse, math, os, random, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--look", default="new")
ap.add_argument("--res", type=int, default=540)
ap.add_argument("--samples", type=int, default=24)
ap.add_argument("--frames", default="0,1,2")
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)

import bpy, bmesh
from mathutils import Matrix, Vector

bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
S.render.engine = "CYCLES"
S.cycles.device = "CPU"
S.cycles.samples = A.samples
S.cycles.use_denoising = True
S.render.resolution_x = A.res
S.render.resolution_y = A.res * 16 // 9
S.render.resolution_percentage = 100
S.render.image_settings.file_format = "PNG"
rnd = random.Random(5)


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


def obj(name, me, m, loc=(0, 0, 0), scale=(1, 1, 1), rot=0.0):
    o = bpy.data.objects.new(name, me)
    if m is not None:
        me.materials.append(m)
    o.location, o.scale, o.rotation_euler[2] = loc, scale, rot
    S.collection.objects.link(o)
    return o


def mesh(name, build, smooth=True):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    build(bm)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = smooth
    return me


# ---------------- world: Nishita sky (what realism.setup_world expects) ----------------
w = bpy.data.worlds.new("w")
S.world = w
w.use_nodes = True
nt = w.node_tree
nt.nodes.clear()
sky = nt.nodes.new("ShaderNodeTexSky")
sky.sky_type = "MULTIPLE_SCATTERING"
bg = nt.nodes.new("ShaderNodeBackground")
out = nt.nodes.new("ShaderNodeOutputWorld")
nt.links.new(sky.outputs[0], bg.inputs[0])
nt.links.new(bg.outputs[0], out.inputs[0])
bg.name = "Background"

# ---------------- ground and track ----------------
def track_x(y):  # the track bends gently
    return 2.2 * math.sin(y / 38.0) + 0.012 * y


gm = bpy.data.meshes.new("ground")
bm = bmesh.new()
NX, NY = 60, 160
grid = [[bm.verts.new((-60 + 120 * i / NX, -20 + 260 * j / NY, 0)) for i in range(NX + 1)] for j in range(NY + 1)]
for j in range(NY):
    for i in range(NX):
        bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
bm.to_mesh(gm)
bm.free()
for p in gm.polygons:
    p.use_smooth = True
ca = gm.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
for v in gm.vertices:
    d = abs(v.co.x - track_x(v.co.y))
    t = max(0.0, min(1.0, (d - 1.6) / 1.6))  # 0 on the track, 1 in the grass
    n = 0.8 + 0.4 * rnd.random()
    dirt, grass = (0.20, 0.10, 0.05), (0.07, 0.17, 0.04)
    v.co.z = 0.06 * math.sin(v.co.x * 1.7 + v.co.y * .6) * t - 0.05 * (1 - t) * (math.sin(v.co.y * .8) > 0.7) + 0.3 * t * t * rnd.random()
    ca.data[v.index].color = (*(((1 - t) * dirt[k] + t * grass[k]) * n for k in range(3)), 1)
gmat = bpy.data.materials.new("groundmat")
gmat.use_nodes = True
g_nt = gmat.node_tree
gb = g_nt.nodes["Principled BSDF"]
vc = g_nt.nodes.new("ShaderNodeVertexColor")
vc.layer_name = "Col"
g_nt.links.new(vc.outputs["Color"], gb.inputs["Base Color"])
gb.inputs["Roughness"].default_value = 0.85
obj("ground", gm, gmat)


def gz(x, y):
    return 0.0


# ---------------- vegetation: trunks, canopy, ferns, grass ----------------
def trunk(bm):
    r = bmesh.ops.create_cone(bm, cap_ends=True, segments=7, radius1=0.35, radius2=0.18, depth=9.0)
    bmesh.ops.translate(bm, verts=r["verts"], vec=(0, 0, 4.5))


def crown(bm):
    for dx, dy, dz, rad in ((0, 0, 10.5, 3.3), (1.8, .5, 9.2, 2.4), (-1.7, -.3, 9.6, 2.6), (.3, -1.8, 9.0, 2.2), (0, 0, 12.2, 2.2)):
        r = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=rad)
        bmesh.ops.translate(bm, verts=r["verts"], vec=(dx, dy, dz))


def fern(bm):
    for k in range(9):
        r = bmesh.ops.create_cone(bm, cap_ends=False, segments=3, radius1=0.09, radius2=0.0, depth=1.1)
        bmesh.ops.rotate(bm, verts=r["verts"], cent=(0, 0, 0), matrix=Matrix.Rotation(0.5, 3, "X"))
        bmesh.ops.translate(bm, verts=r["verts"], vec=(0, 0.5, 0.45))
        bmesh.ops.rotate(bm, verts=r["verts"], cent=(0, 0, 0), matrix=Matrix.Rotation(k * 0.7, 3, "Z"))


def grass(bm):
    for k in range(6):
        r = bmesh.ops.create_cone(bm, cap_ends=False, segments=3, radius1=0.035, radius2=0.0, depth=0.7)
        bmesh.ops.translate(bm, verts=r["verts"], vec=(0.1 * math.cos(k * 1.7), 0.1 * math.sin(k * 1.7), 0.3))


tm = mat("bark", (0.10, 0.07, 0.05), 0.95)
me_trunk, me_crown, me_fern, me_grass = mesh("trunk", trunk), mesh("crown", crown), mesh("fern", fern), mesh("grass", grass)


def foliage_mat(name, rgb):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n = m.node_tree
    b = n.nodes["Principled BSDF"]
    oi = n.nodes.new("ShaderNodeObjectInfo")
    rp = n.nodes.new("ShaderNodeValToRGB")
    rp.color_ramp.elements[0].color = (*(c * 0.6 for c in rgb), 1)
    rp.color_ramp.elements[1].color = (*(c * 1.35 for c in rgb), 1)
    n.links.new(oi.outputs["Random"], rp.inputs["Fac"])
    n.links.new(rp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.8
    b.inputs["Subsurface Weight"].default_value = 0.25  # light through leaves
    b.inputs["Subsurface Radius"].default_value = (0.3, 0.5, 0.1)
    return m


leaf_m, fern_m, grass_m = foliage_mat("leaf", (0.05, 0.18, 0.04)), foliage_mat("fernm", (0.08, 0.26, 0.05)), foliage_mat("grassm", (0.14, 0.30, 0.06))
me_crown.materials.append(leaf_m)
me_trunk.materials.append(tm)
me_fern.materials.append(fern_m)
me_grass.materials.append(grass_m)
for _ in range(260):  # tall forest on both sides, deeper behind
    y = rnd.uniform(-8, 235)
    side = rnd.choice((-1, 1))
    x = track_x(y) + side * rnd.uniform(4.5, 38)
    k = rnd.uniform(0.8, 1.4)
    rz = rnd.uniform(0, 6.28)
    for me in (me_trunk, me_crown):
        o = bpy.data.objects.new("tree", me)
        o.location, o.scale, o.rotation_euler[2] = (x, y, 0), (k, k, k * rnd.uniform(1.0, 1.5)), rz
        S.collection.objects.link(o)
for me, n, lo, hi, band in ((me_fern, 1100, 0.7, 1.4, (2.2, 16)), (me_grass, 3500, 0.35, 0.9, (1.8, 20))):
    for _ in range(n):
        y = rnd.uniform(-6, 150)
        x = track_x(y) + rnd.choice((-1, 1)) * rnd.uniform(*band)
        o = bpy.data.objects.new("under", me)
        k = rnd.uniform(lo, hi)
        o.location, o.scale, o.rotation_euler[2] = (x, y, 0), (k, k, k * rnd.uniform(.9, 1.4)), rnd.uniform(0, 6.28)
        S.collection.objects.link(o)

# ---------------- the jeep (simple, orange, glowing tail lights) ----------------
JEEP = []


def box(name, loc, size, m):
    me = mesh(name, lambda bm: bmesh.ops.create_cube(bm, size=1.0), smooth=False)
    o = obj(name, me, m, loc, size)
    JEEP.append((o, o.location.y))
    return o


JY = 6.0
body = mat("jeep", (0.55, 0.16, 0.04), 0.35)
dark = mat("jeepdark", (0.02, 0.02, 0.02), 0.6)
tail = mat("tail", (1, 0.1, 0.02), 0.3, emit=(1, 0.2, 0.05, 6.0))
head = mat("head", (1, 0.9, 0.7), 0.2, emit=(1, 0.85, 0.6, 18.0))
box("jb", (track_x(JY), JY, 1.05), (1.8, 3.6, 1.25), body)
box("jr", (track_x(JY), JY + 0.2, 1.8), (1.7, 3.3, 0.12), dark)  # roof rack
box("jw", (track_x(JY), JY - 1.81, 1.25), (1.3, 0.04, 0.55), dark)
for sx in (-0.72, 0.72):
    box("t", (track_x(JY) + sx, JY - 1.82, 1.0), (0.14, 0.05, 0.3), tail)
    box("h", (track_x(JY) + sx, JY + 1.82, 1.1), (0.28, 0.05, 0.22), head)
for sx in (-0.95, 0.95):
    for sy in (-1.1, 1.2):
        me = mesh("wh", lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=14, radius1=0.46, radius2=0.46, depth=0.38))
        o = obj("wheel", me, dark, (track_x(JY) + sx, JY + sy, 0.46))
        JEEP.append((o, o.location.y))
        o.rotation_euler[1] = math.pi / 2
# spare tyre on the back
me = mesh("sp", lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=14, radius1=0.45, radius2=0.45, depth=0.3))
o = obj("spare", me, dark, (track_x(JY), JY - 2.0, 1.15))
o.rotation_euler[0] = math.pi / 2
JEEP.append((o, o.location.y))

# ---------------- camera: follows the jeep from behind, drifting forward over the frames ----------------
cam_d = bpy.data.cameras.new("cam")
cam_d.lens = 28
cam = bpy.data.objects.new("cam", cam_d)
S.collection.objects.link(cam)
S.camera = cam

# ---------------- look ----------------
t0 = time.time()
if A.look == "old":
    import realism
    realism.apply(S, bpy, samples=A.samples, look=dict(terrain=False, sun_rot=0.0))
else:
    import realism_atmosphere
    realism_atmosphere.apply(S, bpy, samples=A.samples, look=dict(vol_y0=JY - 8 + 3.0 * max(int(x) for x in A.frames.split(',')) + 3.0))

for f in [int(x) for x in A.frames.split(",")]:
    d = f * 3.0
    for jo, jy in JEEP:
        jo.location.y = jy + d
    cx = track_x(JY - 8 + d)
    cam.location = (cx, JY - 8 + d, 2.4 - 0.3 * f)
    tgt = Vector((track_x(JY + 6 + d), JY + 6 + d, 1.7))
    cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
    S.render.filepath = os.path.join(A.out, f"f_{f}.png")
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"frame {f}: {time.time() - t:.1f}s", flush=True)
print("done", A.look, f"{time.time() - t0:.1f}s total", flush=True)
