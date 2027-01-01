"""Reusable "realistic look" preset for the procedural Blender scenes (Dec 26 2026 test, not in the daily pipeline).

Usage from a scene script, after the scene, world and camera exist and before rendering:

    import realism
    realism.apply(S, bpy, samples=A.samples)        # S = bpy.context.scene

Turn it on in scene.py with `--look realistic`. Every step follows the 12-step realism guide and is free: no image
downloads, only procedural nodes, Cycles on CPU. `LOOK` below holds every number, so one place tunes the whole look.

Steps: 1 noise dirt/rust/grit  2 bump from the same noise  3 roughness variation  4 low warm sun + physical sky
5 soft shadows (sun disc size)  6 bounce light / AO (more diffuse bounces)  7 subsurface on skin  8 puddles
9 low fog  10 bloom (compositor Glare, bright parts only)  11 motion blur 180 degrees  12 AgX tone mapping, exposure reset.
Film finish (grain, vignette) is an ffmpeg filter, FINISH_VF, because it is nearly free there.
"""
import math

LOOK = dict(
    sun_elev=17.0,        # degrees above the horizon (guide: 15-20)
    sun_rot=310.0,      # ahead of the camera and to one side for the Chenab shots (azimuth in the sky node)
    sun_size=2.2,         # degrees: bigger = softer shadows
    sun_intensity=3.0,
    sky_strength=0.35,
    exposure=-1.0,        # AgX, reset after the sky and sun changed (checked: sky keeps its blue, no clipped white)
    view="AgX",
    look="AgX - Punchy",
    max_bounces=5, diffuse=3, glossy=3,
    dirt=0.55,            # 0..1 strength of low dirt
    rust=0.7,
    bump=0.18,
    puddles=True,
    fog=0.0,              # (volume fog dropped, see setup_world)
    fog_height=7.0,       # units over which it thins out
    fog_haze=0.15,         # max share of haze colour in the far distance (Mist pass)
    bloom=True,
    bloom_threshold=4.0,
    motion_blur=0.5,      # shutter 0.5 = 180 degrees
)

# ffmpeg filter for the film finish: soft vignette, fine grain, slight lift of the blacks
FINISH_VF = "vignette=PI/5,noise=alls=5:allf=t,curves=all='0/0.012 1/1'"

EMISSIVE = {"holo", "marker", "cable", "glass", "depth"}  # fogmat* is skipped: no Principled BSDF


def _n(nt, kind, **kw):
    n = nt.nodes.new(kind)
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def _ramp(nt, a, b, lo, hi):
    r = _n(nt, "ShaderNodeValToRGB")
    r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = lo, hi
    r.color_ramp.elements[0].color, r.color_ramp.elements[1].color = (*([a] * 3), 1), (*([b] * 3), 1)
    return r


def _out(n):
    return n.outputs[0]


def upgrade_material(m, L):
    """Steps 1, 2, 3 on one material that has a Principled BSDF."""
    if not m.use_nodes or m.name in EMISSIVE or m.name.startswith(("depth", "riverwater", "seawater", "seasurf", "seacut", "facade", "leafmat", "bark")):
        return
    nt = m.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        return
    if bsdf.inputs["Emission Strength"].default_value > 0.5 and m.name != "water":
        return
    name = m.name
    metal = bsdf.inputs["Metallic"].default_value
    r0 = bsdf.inputs["Roughness"].default_value
    is_water = name == "water"
    is_road = name in ("deckgrey", "rock")
    is_skin = name == "skin"

    geo = _n(nt, "ShaderNodeNewGeometry")
    sep = _n(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Position"], sep.inputs[0])

    # multi-scale procedural noise (no images): large patches + fine grain
    big = _n(nt, "ShaderNodeTexNoise", noise_dimensions="3D")
    big.inputs["Scale"].default_value, big.inputs["Detail"].default_value, big.inputs["Roughness"].default_value = 0.35, 6, 0.6
    fine = _n(nt, "ShaderNodeTexNoise", noise_dimensions="3D")
    fine.inputs["Scale"].default_value, fine.inputs["Detail"].default_value = 9.0, 8
    nt.links.new(geo.outputs["Position"], big.inputs["Vector"])
    nt.links.new(geo.outputs["Position"], fine.inputs["Vector"])

    # --- step 1: base colour = base * (1 - dirt) ; dirt low on walls (small z) and in the noise's dark patches
    base_in = bsdf.inputs["Base Color"]
    src = base_in.links[0].from_socket if base_in.links else None
    base_val = tuple(base_in.default_value)[:3]
    dirt_ramp = _ramp(nt, 0.0, 1.0, 0.38, 0.72)
    nt.links.new(big.outputs["Fac"], dirt_ramp.inputs["Fac"])
    low = _n(nt, "ShaderNodeMapRange", clamp=True)  # 1 near the ground of the object's own height, 0 high up
    nt.links.new(sep.outputs["Z"], low.inputs["Value"])
    low.inputs["From Min"].default_value, low.inputs["From Max"].default_value = 0.0, 16.0 if not is_road else 8.0
    low.inputs["To Min"].default_value, low.inputs["To Max"].default_value = 1.0, 0.25
    dirt = _n(nt, "ShaderNodeMath", operation="MULTIPLY")
    nt.links.new(_out(dirt_ramp), dirt.inputs[0])
    nt.links.new(low.outputs["Result"], dirt.inputs[1])
    dstr = _n(nt, "ShaderNodeMath", operation="MULTIPLY")
    nt.links.new(_out(dirt), dstr.inputs[0])
    dstr.inputs[1].default_value = L["dirt"] * (0.6 if metal > 0.1 else 1.0)
    dirty = _n(nt, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    nt.links.new(dstr.outputs[0], dirty.inputs["Factor"])
    dirty.inputs["B"].default_value = (0.36, 0.30, 0.24, 1) if name != "rock" else (0.30, 0.25, 0.19, 1)  # dust/soot brown
    if src is not None:
        nt.links.new(src, dirty.inputs["A"])
    else:
        dirty.inputs["A"].default_value = (*base_val, 1)

    colour = dirty.outputs["Result"]
    rough_extra = _out(fine)

    # --- step 1b: rust on edges of metal and concrete-steel parts (Bevel normal vs real normal = edge mask)
    if metal > 0.1 or name.startswith("steel"):
        bev = _n(nt, "ShaderNodeBevel")
        bev.inputs["Radius"].default_value = 0.06
        bev.samples = 4
        dotn = _n(nt, "ShaderNodeVectorMath", operation="DOT_PRODUCT")
        nt.links.new(bev.outputs["Normal"], dotn.inputs[0])
        nt.links.new(geo.outputs["Normal"], dotn.inputs[1])
        edge = _n(nt, "ShaderNodeMapRange", clamp=True)
        nt.links.new(dotn.outputs["Value"], edge.inputs["Value"])
        edge.inputs["From Min"].default_value, edge.inputs["From Max"].default_value = 0.999, 0.93
        edge.inputs["To Min"].default_value, edge.inputs["To Max"].default_value = 0.0, 1.0
        rn = _ramp(nt, 0.0, 1.0, 0.45, 0.62)
        nt.links.new(fine.outputs["Fac"], rn.inputs["Fac"])
        rmask = _n(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(edge.outputs["Result"], rmask.inputs[0])
        nt.links.new(_out(rn), rmask.inputs[1])
        rmask2 = _n(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(_out(rmask), rmask2.inputs[0])
        rmask2.inputs[1].default_value = L["rust"] * 2.0
        rust = _n(nt, "ShaderNodeMix", data_type="RGBA", blend_type="MIX")
        nt.links.new(rmask2.outputs[0], rust.inputs["Factor"])
        nt.links.new(colour, rust.inputs["A"])
        rust.inputs["B"].default_value = (0.30, 0.11, 0.04, 1)
        colour = rust.outputs["Result"]
        rm_out = rmask2.outputs[0]
    else:
        rm_out = None

    if name == "rock":  # terrain colours were authored for flat lighting: bring albedo down for a sun-lit render
        dkr = _n(nt, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        dkr.inputs["Factor"].default_value = 1.0
        nt.links.new(colour, dkr.inputs["A"])
        dkr.inputs["B"].default_value = (0.82, 0.80, 0.76, 1)
        colour = dkr.outputs["Result"]
    nt.links.new(colour, base_in)

    # --- step 3: roughness varied per material and by the noise (dust on top ~0.9, paint ~0.4, water < 0.1)
    rough = _n(nt, "ShaderNodeMath", operation="MULTIPLY_ADD")
    nt.links.new(rough_extra, rough.inputs[0])
    rough.inputs[1].default_value = 0.22 if not is_water else 0.0
    rough.inputs[2].default_value = max(0.02, r0 - 0.11) if not is_water else 0.04
    rcur = rough.outputs[0]
    if rm_out is not None:  # rust is matte
        rr = _n(nt, "ShaderNodeMath", operation="MULTIPLY_ADD")
        nt.links.new(rm_out, rr.inputs[0])
        rr.inputs[1].default_value = 0.4
        nt.links.new(rcur, rr.inputs[2])
        rcur = rr.outputs[0]
    # step 8: puddles, only on the low ground (rock/terrain with small z): mirror-smooth, darker
    if name == "rock" and L["puddles"]:
        pn = _n(nt, "ShaderNodeTexNoise", noise_dimensions="2D")
        pn.inputs["Scale"].default_value, pn.inputs["Detail"].default_value = 0.9, 2
        nt.links.new(geo.outputs["Position"], pn.inputs["Vector"])
        pm = _n(nt, "ShaderNodeMapRange", clamp=True)
        nt.links.new(pn.outputs["Fac"], pm.inputs["Value"])
        pm.inputs["From Min"].default_value, pm.inputs["From Max"].default_value = 0.58, 0.62
        flat = _n(nt, "ShaderNodeMapRange", clamp=True)  # only low (z<1.4) and flat (normal up)
        nt.links.new(sep.outputs["Z"], flat.inputs["Value"])
        flat.inputs["From Min"].default_value, flat.inputs["From Max"].default_value = 0.9, 1.6
        flat.inputs["To Min"].default_value, flat.inputs["To Max"].default_value = 1.0, 0.0
        pud = _n(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(pm.outputs["Result"], pud.inputs[0])
        nt.links.new(flat.outputs["Result"], pud.inputs[1])
        pr = _n(nt, "ShaderNodeMix", data_type="FLOAT")
        nt.links.new(pud.outputs[0], pr.inputs["Factor"])
        nt.links.new(rcur, pr.inputs["A"])
        pr.inputs["B"].default_value = 0.02
        rcur = pr.outputs["Result"]
        dk = _n(nt, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        nt.links.new(pud.outputs[0], dk.inputs["Factor"])
        nt.links.new(colour, dk.inputs["A"])
        dk.inputs["B"].default_value = (0.35, 0.37, 0.40, 1)
        nt.links.new(dk.outputs["Result"], base_in)
    nt.links.new(rcur, bsdf.inputs["Roughness"])

    # --- step 2: relief from the same noise
    if not is_water:
        bump = _n(nt, "ShaderNodeBump")
        bump.inputs["Strength"].default_value = L["bump"] * (1.6 if is_road else 1.0)
        bump.inputs["Distance"].default_value = 0.05
        mix = _n(nt, "ShaderNodeMath", operation="ADD")
        nt.links.new(fine.outputs["Fac"], mix.inputs[0])
        nt.links.new(big.outputs["Fac"], mix.inputs[1])
        nt.links.new(_out(mix), bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    else:  # ripples on the water
        bump = _n(nt, "ShaderNodeBump")
        bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.06, 0.02
        nt.links.new(fine.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    # --- step 7: subsurface on skin (cheap: short radius)
    if is_skin:
        bsdf.inputs["Subsurface Weight"].default_value = 0.35
        bsdf.inputs["Subsurface Radius"].default_value = (0.012, 0.004, 0.002)
    if metal <= 0.1 and not is_skin and not is_water:
        bsdf.inputs["Specular IOR Level"].default_value = 0.35


def setup_world(S, bpy, L):
    w = S.world
    nt = w.node_tree
    sky = next(n for n in nt.nodes if n.type == "TEX_SKY")
    sky.sun_elevation = math.radians(L["sun_elev"])
    if L["sun_rot"] is not None:
        sky.sun_rotation = math.radians(L["sun_rot"])
    try:
        sky.sun_size = math.radians(L["sun_size"])
        sky.sun_intensity = L["sun_intensity"]
        sky.air_density, sky.dust_density = 1.2, 1.6  # a bit of dust warms and softens the low sun
    except Exception:
        pass
    nt.nodes["Background"].inputs["Strength"].default_value = L["sky_strength"]
    # step 9: fog. Real volumes were not usable here: a world volume, or any volume box the camera sits inside, turned
    # the whole frame black in bpy 5.3 (CPU, headless). So the fog is distance haze from the Mist pass, mixed in the
    # compositor (see setup_bloom). Cheap (no extra render time) but it is not thicker near the ground.
    S.view_layers[0].use_pass_mist = True
    w.mist_settings.start = 30.0
    w.mist_settings.depth = 260.0
    w.mist_settings.falloff = "QUADRATIC"


def setup_bloom(S, L):
    """Step 10: gentle bloom on bright parts only (compositor Glare). Returns False if this Blender has no compositor API."""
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
    gl = nt.nodes.new("CompositorNodeGlare")
    for k, v in (("glare_type", "BLOOM"), ("quality", "MEDIUM"), ("threshold", L["bloom_threshold"]), ("size", 7), ("mix", -0.8)):
        try:
            setattr(gl, k, v)
        except Exception:
            pass
    for k, v in (("Type", "Bloom"), ("Quality", "Medium"), ("Threshold", L["bloom_threshold"]), ("Strength", 0.12), ("Size", 0.2), ("Smoothness", 0.5)):
        try:
            gl.inputs[k].default_value = v
        except Exception:
            pass
    try:
        out = nt.nodes.new("NodeGroupOutput")
        nt.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    except Exception:
        out = nt.nodes.new("CompositorNodeComposite")
    nt.links.new(rl.outputs["Image"], gl.inputs["Image"])
    last = gl.outputs["Image"]
    if L["fog_haze"] > 0:
        mix = nt.nodes.new("ShaderNodeMix")  # Blender 5 compositor uses the shader Mix and Math nodes
        mix.data_type = "RGBA"
        fac = nt.nodes.new("ShaderNodeMath")
        fac.operation = "MULTIPLY"
        nt.links.new(rl.outputs["Mist"], fac.inputs[0])
        fac.inputs[1].default_value = L["fog_haze"]
        nt.links.new(fac.outputs[0], mix.inputs["Factor"])
        nt.links.new(last, mix.inputs["A"])
        mix.inputs["B"].default_value = (*L.get("haze_rgb", (0.78, 0.84, 0.95)), 1)
        last = mix.outputs["Result"]
    try:  # one warm golden-hour grade for the whole reel (gain: warmer highlights, lift: slightly cool shadows)
        cb = nt.nodes.new("CompositorNodeColorBalance")
        for k, v in (("Type", "Lift/Gamma/Gain"),):
            try:
                cb.inputs[k].default_value = v
            except Exception:
                pass
        col = lambda nm: next(i for i in cb.inputs if i.name == nm and i.type == "RGBA")  # names repeat (float and colour)
        col("Gain").default_value = (1.04, 1.0, 0.93, 1)
        col("Lift").default_value = (0.98, 0.99, 1.02, 1)
        nt.links.new(last, cb.inputs["Image"])
        last = cb.outputs["Image"]
    except Exception as e:
        print("grade skipped:", e, flush=True)
    nt.links.new(last, out.inputs[0])
    return True


def upgrade_terrain(S, bpy, L):
    """Terrain: smooth shading, colours blended across the vertices, a subdivision pass, and scattered trees on the green patches."""
    import random
    rnd = random.Random(11)
    t = bpy.data.objects.get("terrain")
    if t is None:
        return
    me = t.data
    for p in me.polygons:
        p.use_smooth = True
    # blend the per-face colours across the vertices (no tiled look): average of the faces around each vertex
    old = me.attributes["Col"].data
    acc = [[0.0, 0.0, 0.0, 0.0] for _ in me.vertices]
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
    for mat_ in me.materials:
        for nd in mat_.node_tree.nodes:
            if nd.type == "VERTEX_COLOR":
                nd.layer_name = "Col2"
    sub = t.modifiers.new("fine", "SUBSURF")
    sub.levels = sub.render_levels = 2
    tex = bpy.data.textures.new("crag", "CLOUDS")
    tex.noise_scale, tex.noise_depth = 0.9, 4
    dis = t.modifiers.new("crags", "DISPLACE")  # real small crags and gullies, on top of the smoothed mesh
    dis.texture, dis.strength, dis.mid_level = tex, 0.55, 0.5
    # trees: one shared mesh (trunk + two cones), instanced by linked duplicates
    tm = bpy.data.meshes.new("tree")
    bm = __import__("bmesh").new()
    from mathutils import Matrix
    r = __import__("bmesh").ops.create_cone(bm, cap_ends=True, segments=5, radius1=0.05, radius2=0.04, depth=0.25)
    __import__("bmesh").ops.translate(bm, verts=r["verts"], vec=(0, 0, 0.12))
    for rad, h, z in ((0.28, 0.55, 0.45), (0.2, 0.45, 0.8)):
        r = __import__("bmesh").ops.create_cone(bm, cap_ends=True, segments=6, radius1=rad, radius2=0.0, depth=h)
        __import__("bmesh").ops.translate(bm, verts=r["verts"], vec=(0, 0, z))
    bm.to_mesh(tm)
    bm.free()
    for p in tm.polygons:
        p.use_smooth = True
    m = bpy.data.materials.new("leaf")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    oi = nt.nodes.new("ShaderNodeObjectInfo")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.05, 0.14, 0.04, 1)
    ramp.color_ramp.elements[1].color = (0.16, 0.30, 0.07, 1)
    nt.links.new(oi.outputs["Random"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.85
    tm.materials.append(m)
    verts = me.vertices
    col = old
    n = 0
    for p in me.polygons:
        c = p.center
        if not (1.2 <= c.z < 34) or abs(c.x) < 4 or p.normal.z < 0.8:
            continue
        v = col[p.index].color
        if not (v[1] > v[0] + 0.02) or rnd.random() > 0.8:   # green patches only
            continue
        o = bpy.data.objects.new("tree", tm)
        o.location = (c.x + rnd.uniform(-0.5, 0.5), c.y + rnd.uniform(-0.5, 0.5), c.z - 0.03)
        k = rnd.uniform(1.6, 3.0)
        o.scale = (k, k, k * rnd.uniform(0.9, 1.4))
        o.rotation_euler[2] = rnd.uniform(0, 6.28)
        S.collection.objects.link(o)
        n += 1
        if n >= 2500:
            break
    print("terrain upgraded; trees:", n, flush=True)


def apply(S, bpy, samples=24, look=None):
    L = dict(LOOK)
    L.update(look or {})
    import json, os
    L.update(json.loads(os.environ.get('REALISM_LOOK', '{}')))  # quick tuning: REALISM_LOOK='{"fog": 0}'
    for m in list(bpy.data.materials):
        upgrade_material(m, L)
    setup_world(S, bpy, L)
    if L.get('terrain', True):
        upgrade_terrain(S, bpy, L)
    try:  # optional CC0 Poly Haven sky + textures; any failure leaves the procedural look untouched
        import realism_assets
        realism_assets.apply(S, bpy, L, L.get("mood", "day"), L.get("sun_rot"))
    except Exception as e:
        print("realism assets skipped:", e, flush=True)
    if L.get('denoise') is False:
        S.cycles.use_denoising = False
    if L.get('vb') is not None:
        S.cycles.volume_bounces = L['vb']
    S.cycles.max_bounces = L["max_bounces"]
    S.cycles.diffuse_bounces = L["diffuse"]
    S.cycles.glossy_bounces = L["glossy"]
    # step 11: motion blur, 180 degree shutter (the camera follows the train, so the train stays sharp)
    S.render.use_motion_blur = True
    S.render.motion_blur_shutter = L["motion_blur"]
    # step 12: filmic tone mapping, exposure reset
    S.view_settings.view_transform = L["view"]
    try:
        S.view_settings.look = L["look"]
    except Exception:
        pass
    S.view_settings.exposure = L["exposure"]
    ok = False
    if L["bloom"]:
        try:
            ok = setup_bloom(S, L)
        except Exception as e:  # keep the render going; report it
            print("bloom not set up:", e, flush=True)
    print("realism look applied; bloom:", ok, flush=True)
    return L
