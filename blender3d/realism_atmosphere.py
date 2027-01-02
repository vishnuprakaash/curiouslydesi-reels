"""Natural-atmosphere look (Dec 29 2026 test, not in the daily pipeline, not wired into engine.py or scene.py).

Reference: a forest scene where the realism comes from the AIR, not the geometry: a low warm sun in the haze, light shafts,
depth that fades to a cool green-grey, damp surfaces catching the light, a glow around bright things and ONE colour grade.
realism.py (the current look) has a fixed 15% haze, a gentle grade and bloom threshold 4, so the air is nearly invisible.

apply(S, bpy, samples) changes, each one a knob in ATMOS:
  1 light:   sun lower (7 degrees), bigger and warmer, sky fill kept cool and weak, so shadows are blue-green and the sun side glows
  2 haze:    exponential depth falloff from the Mist pass (not 15% flat), cool far colour, near-sun side lifted by a bloom of the haze
  3 volume:  optional local fog banks (Principled Volume boxes the camera is NOT inside; headless bpy 5.3 turns the frame black
             if the camera is inside a volume) that make real light shafts through the canopy; falls back to haze only
  4 wet:     ground and leaves get lower, noisier roughness with puddle patches, so they pick up sky and sun
  5 glare:   bloom threshold 0.8 and a stronger mix, so the sun, lamps and haze glow
  6 grade:   teal-green shadows, warm highlights, lifted blacks, slight desaturation, contrast curve
"""
import math

ATMOS = dict(
    sun_elev=24.0, sun_rot=40.0, sun_size=3.0, sun_intensity=4.0, sky_strength=1.5, air=2.5, dust=3.0, exposure=-1.2,
    haze_k=1.5,           # exponential depth: share of haze = 1 - exp(-k * mist)
    haze_max=0.7,
    haze_rgb=(0.62, 0.74, 0.66),
    mist_start=6.0, mist_depth=170.0,
    volume=True, vol_density=0.007, vol_aniso=0.45,
    wet=0.55,
    bloom_threshold=2.0, bloom_strength=0.3, bloom_size=0.55,
    lift=(0.93, 1.0, 0.98), gamma=(0.97, 1.0, 0.99), gain=(1.08, 1.02, 0.9), saturation=0.95, contrast=0.22,
)


def _world(S, A):
    w = S.world
    nt = w.node_tree
    sky = next(n for n in nt.nodes if n.type == "TEX_SKY")
    sky.sun_elevation = math.radians(A["sun_elev"])
    sky.sun_rotation = math.radians(A["sun_rot"])
    sky.sun_size = math.radians(A["sun_size"])
    sky.sun_intensity = A["sun_intensity"]
    for k, v in (("air_density", A["air"]), ("dust_density", A["dust"]), ("aerosol_density", A["dust"])):
        if hasattr(sky, k):
            setattr(sky, k, v)
    nt.nodes["Background"].inputs["Strength"].default_value = A["sky_strength"]
    S.view_layers[0].use_pass_mist = True
    w.mist_settings.start = A["mist_start"]
    w.mist_settings.depth = A["mist_depth"]
    w.mist_settings.falloff = "LINEAR"


def _wet(bpy, A):
    """Step 4: damp look. Lower roughness with noise, darker puddle patches, on ground and foliage."""
    for m in bpy.data.materials:
        if not m.use_nodes or m.name in ("tail", "head") or m.name.startswith(("water", "lantern", "foam")) or m.get("wet_done"):
            continue
        m["wet_done"] = 1  # idempotent: realism_layers.py runs this again for materials that later layers added
        nt = m.node_tree
        b = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if b is None or b.inputs["Emission Strength"].default_value > 0.5:
            continue
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 0.9, 5
        nt.links.new(geo.outputs["Position"], noise.inputs["Vector"])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.42, 0.58
        nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        ground = m.name in ("groundmat", "road") or m.get("detail_class") in ("asphalt", "soil")   # paved or bare ground: mirror-smooth puddles, darker when wet
        base = b.inputs["Roughness"].default_value
        # puddles: roughness falls to 0.06 where the ramp is high (ground), a milder sheen on everything else
        mr = nt.nodes.new("ShaderNodeMapRange")
        nt.links.new(ramp.outputs["Color"], mr.inputs["Value"])
        mr.inputs["To Min"].default_value = base
        mr.inputs["To Max"].default_value = max(0.05, base * (1 - A["wet"] * (0.95 if ground else 0.55)))
        nt.links.new(mr.outputs["Result"], b.inputs["Roughness"])
        if ground:  # wet mud is darker too
            col = b.inputs["Base Color"]
            src = col.links[0].from_socket if col.links else None
            dk = nt.nodes.new("ShaderNodeMix")
            dk.data_type, dk.blend_type = "RGBA", "MULTIPLY"
            nt.links.new(ramp.outputs["Color"], dk.inputs["Factor"])
            dk.inputs["B"].default_value = (0.45, 0.45, 0.45, 1)
            if src is not None:
                nt.links.new(src, dk.inputs["A"])
            else:
                dk.inputs["A"].default_value = tuple(col.default_value)
            nt.links.new(dk.outputs["Result"], col)
        else:
            try:
                b.inputs["Coat Weight"].default_value = 0.25 * A["wet"]
                b.inputs["Coat Roughness"].default_value = 0.1
            except Exception:
                pass


def _volume(S, bpy, A):
    """Step 3: fog banks as Principled Volume boxes in front of the camera. The camera must start outside them.
    Height falloff (denser near the ground) plus slow noise, anisotropic so it glows towards the sun (light shafts)."""
    cam = S.camera
    d = A["vol_density"]
    m = bpy.data.materials.new("fogbank")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    pv = nt.nodes.new("ShaderNodeVolumePrincipled")
    pv.inputs["Color"].default_value = (0.85, 0.92, 0.88, 1)
    pv.inputs["Anisotropy"].default_value = A["vol_aniso"]
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Position"], sep.inputs[0])
    h = nt.nodes.new("ShaderNodeMapRange")  # 1 near the ground, 0 above 9 m
    nt.links.new(sep.outputs["Z"], h.inputs["Value"])
    h.inputs["From Min"].default_value, h.inputs["From Max"].default_value = 0.0, 9.0
    h.inputs["To Min"].default_value, h.inputs["To Max"].default_value = 1.0, 0.0
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 0.12, 3
    nt.links.new(geo.outputs["Position"], noise.inputs["Vector"])
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    nt.links.new(h.outputs["Result"], mul.inputs[0])
    nt.links.new(noise.outputs["Fac"], mul.inputs[1])
    dens = nt.nodes.new("ShaderNodeMath")
    dens.operation = "MULTIPLY"
    nt.links.new(mul.outputs[0], dens.inputs[0])
    dens.inputs[1].default_value = d * 4.0
    nt.links.new(dens.outputs[0], pv.inputs["Density"])
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(pv.outputs["Volume"], out.inputs["Volume"])
    # one long box ahead of the camera (its near face sits 4 m in front of the first camera position)
    me = bpy.data.meshes.new("fogbox")
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("fogbank", me)
    y0 = A.get("vol_y0", cam.location.y + 4)
    o.scale = (70, 230, 12)
    o.location = (0, y0 + 115, 5.0)
    o.data.materials.append(m)
    o.visible_shadow = False
    S.collection.objects.link(o)
    S.cycles.volume_bounces = 0  # single scattering is what makes the shafts; more bounces only add fireflies
    S.cycles.sample_clamp_indirect = 3.0  # cap isolated bright samples from the fog (the grain in the first test)
    S.cycles.volume_step_rate = 2.0
    S.cycles.volume_preview_step_rate = 2.0
    return o


def _comp(S, A):
    try:
        grp = getattr(S, "compositing_node_group", None)
        if grp is None:
            import bpy
            grp = bpy.data.node_groups.new("comp", "CompositorNodeTree")
            S.compositing_node_group = grp
        nt = grp
        for n in list(nt.nodes):
            nt.nodes.remove(n)
    except Exception:
        S.use_nodes = True
        nt = S.node_tree
        nt.nodes.clear()
    rl = nt.nodes.new("CompositorNodeRLayers")
    last = rl.outputs["Image"]

    def math_(op, a=None, b=None, clamp=False):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation = op
        n.use_clamp = clamp
        for i, v in ((0, a), (1, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                nt.links.new(v, n.inputs[i])
        return n.outputs[0]

    # 2 haze: 1 - exp(-k * mist), capped; a warm cast near the bottom-centre (sun side) is added by the bloom below
    dens = math_("MULTIPLY", rl.outputs["Mist"], -A["haze_k"])
    ex = math_("EXPONENT", dens)
    fac = math_("MULTIPLY", math_("SUBTRACT", 1.0, ex), A["haze_max"], clamp=True)
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    nt.links.new(fac, mix.inputs["Factor"])
    nt.links.new(last, mix.inputs["A"])
    mix.inputs["B"].default_value = (*A["haze_rgb"], 1)
    last = mix.outputs["Result"]
    # Jan 1 2027: isolated hot pixels (fireflies) were blooming into soft white dots across the sky; remove them before the glare
    try:
        ds = nt.nodes.new("CompositorNodeDespeckle")
        ds.threshold, ds.threshold_neighbor = 0.35, 0.35
        nt.links.new(last, ds.inputs["Image"])
        last = ds.outputs["Image"]
    except Exception as e:
        print("despeckle skipped:", e, flush=True)
    # 5 glare: low threshold so sun, lamps and bright haze glow
    gl = nt.nodes.new("CompositorNodeGlare")
    for k, v in (("Type", "Bloom"), ("Quality", "Medium"), ("Threshold", A["bloom_threshold"]), ("Strength", A["bloom_strength"]), ("Size", A["bloom_size"]), ("Smoothness", 0.6)):
        try:
            gl.inputs[k].default_value = v
        except Exception:
            pass
    for k, v in (("glare_type", "BLOOM"), ("quality", "MEDIUM"), ("threshold", A["bloom_threshold"])):
        try:
            setattr(gl, k, v)
        except Exception:
            pass
    nt.links.new(last, gl.inputs["Image"])
    last = gl.outputs["Image"]
    # 6 one grade
    try:
        cb = nt.nodes.new("CompositorNodeColorBalance")
        try:
            cb.inputs["Type"].default_value = "Lift/Gamma/Gain"
        except Exception:
            pass
        col = lambda nm: next(i for i in cb.inputs if i.name == nm and i.type == "RGBA")
        col("Lift").default_value = (*A["lift"], 1)
        col("Gamma").default_value = (*A["gamma"], 1)
        col("Gain").default_value = (*A["gain"], 1)
        nt.links.new(last, cb.inputs["Image"])
        last = cb.outputs["Image"]
    except Exception as e:
        print("grade skipped:", e, flush=True)
    try:
        hs = nt.nodes.new("CompositorNodeHueSat")
        hs.inputs["Saturation"].default_value = A["saturation"]
        hs.inputs["Value"].default_value = 1.0
        nt.links.new(last, hs.inputs["Image"])
        last = hs.outputs["Image"]
    except Exception as e:
        print("sat skipped:", e, flush=True)
    try:
        bc = nt.nodes.new("CompositorNodeBrightContrast")
        bc.inputs["Contrast"].default_value = A["contrast"] * 10
        nt.links.new(last, bc.inputs["Image"])
        last = bc.outputs["Image"]
    except Exception as e:
        print("contrast skipped:", e, flush=True)
    try:
        out = nt.nodes.new("NodeGroupOutput")
        nt.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    except Exception:
        out = nt.nodes.new("CompositorNodeComposite")
    nt.links.new(last, out.inputs[0])


def apply(S, bpy, samples=24, look=None):
    A = dict(ATMOS)
    A.update(look or {})
    import json, os
    A.update(json.loads(os.environ.get("ATMOS_LOOK", "{}")))
    if A.get("world", True):  # False = keep the scene's own sky/HDRI and mist settings (engine and scene reels)
        _world(S, A)
    _wet(bpy, A)
    if A["volume"] and S.camera is not None:
        try:
            _volume(S, bpy, A)
        except Exception as e:
            print("volume skipped:", e, flush=True)
    if A.get("world", True):
        S.cycles.max_bounces, S.cycles.diffuse_bounces, S.cycles.glossy_bounces = 6, 4, 4
    S.view_settings.view_transform = "AgX"
    try:
        S.view_settings.look = "AgX - Base Contrast"
    except Exception:
        pass
    S.view_settings.exposure = A["exposure"]
    try:
        _comp(S, A)
    except Exception as e:
        print("compositor skipped:", e, flush=True)
    print("atmosphere look applied", flush=True)
    return A
