"""Ordered look-layer stack for Blender reels (Dec 31 2026 test, spec `blender.layers`, not in the daily pipeline).

Vishnu's list, applied one after the other in THIS order whatever order the spec lists them in; each layer is skippable per topic:

  1 wet         wet-surface reflection shader: roughness drops with noisy puddle patches on ground, roads and slabs, clear-coat sheen
                elsewhere. [exists: realism_atmosphere._wet, now idempotent and re-run at the end for materials later layers add]
  2 instancing  trees, shrubs, grass tufts, hills, clouds, birds scattered by realism_engine.enhance. [exists]
  3 pbr         CC0 Poly Haven PBR textures (colour + roughness + normal) mixed into named materials. [exists: realism_assets,
                table extended with grass + road]
  3b lights      emissive things glow with a soft gradient and give real light: pools of light on the ground and the things around
                (blender3d/cinema.py). Jan 2 2027.
  4 fog         exponential depth haze from the Mist pass; presets `haze` and `monsoon` (grey-blue, heavier, flatter light). [haze exists;
                monsoon preset NEW]
  5 bloom       glare on bright parts only. [exists, now its own knob set]
  6 ripples     animated rain-ring ripples as a bump on wet ground, plus optional falling rain streaks that follow the camera. OPTIONAL: only
                for topics where rain applies. [ripple material NEW; rain prop exists in props_extra]
  7 volumetric  light shafts through fog banks. NEW placement: the Principled Volume box is parented to the camera and starts `near`
                metres ahead, because headless bpy 5.3 renders a frame black when the camera is INSIDE a volume (or a world volume is on).
  8 grade       ACES 1.3 view transform + one colour grade (lift/gamma/gain, saturation, contrast). [grade exists in
                realism_atmosphere._comp; ACES 1.3 NEW]

Spec: "layers": ["wet", {"id": "fog", "preset": "monsoon", "haze_max": 0.5}, {"id": "ripples", "skip": true}, ...]
A string is a layer with defaults; a dict can carry `skip: true` or any knob from DEFAULTS[id]. A layer missing from the list is skipped.
Fog, bloom and grade are compositor stages; they are built once at the end, always in that order (fog, bloom, grade).
"""
import math

ORDER = ["wet", "instancing", "pbr", "lights", "fog", "bloom", "ripples", "volumetric", "grade"]

DEFAULTS = {
    "wet": {"wet": 0.55},
    "instancing": {"density": 1.8},      # x the scattered trees/shrubs/grass (Jan 2 2027); objects share mesh data, so Cycles instances them
    "pbr": {"textures": True, "ao": 0.55},   # + wear from `blender.wear`: mud, dust, rust, moss (blender3d/cinema.py)
    "lights": {},                        # emissive things glow (gradient, warm) and give real light (blender3d/cinema.py)
    "fog": {"preset": "auto"},           # auto = "night" for a night scene (dark haze, lights show), else "haze"
    "bloom": {"bloom_threshold": 2.2, "bloom_strength": 0.22, "bloom_size": 0.5},
    "ripples": {"scale": 2.6, "strength": 0.35, "speed": 5.0, "rain": False, "rain_n": 90, "targets": ["groundmat", "road", "concrete"]},
    "volumetric": {"vol_density": 0.006, "vol_aniso": 0.5, "near": 6.0, "length": 150.0, "width": 140.0, "height": 70.0,
                   "hero": True, "hero_samples": 32},   # hero: shafts only in shots flagged `hero: true`, rendered at hero_samples
    "grade": {"preset": "aces", "exposure": -0.2},
}
BLOOM_NIGHT = {"bloom_threshold": 1.0, "bloom_strength": 0.6, "bloom_size": 0.7}   # lamps and headlights are the picture at night: a wider, stronger glow
FOG_PRESETS = {
    "night": {"haze_max": 0.5, "haze_k": 2.2, "haze_rgb": (0.035, 0.05, 0.09), "mist_start": 4.0, "mist_depth": 140.0, "sun_dim": 0.3, "world_dim": 1.0, "exposure_add": 1.6},   # dark haze: a night sky is not white-blue
    "haze": {"haze_max": 0.45, "haze_k": 2.6, "haze_rgb": (0.80, 0.87, 0.95), "mist_start": 6.0, "mist_depth": 170.0},
    "monsoon": {"haze_max": 0.34, "haze_k": 2.4, "haze_rgb": (0.66, 0.72, 0.77), "mist_start": 4.0, "mist_depth": 130.0, "sun_dim": 0.55},
}
GRADE_PRESETS = {
    "aces": {"lift": (0.93, 0.95, 0.97), "gamma": (0.95, 0.97, 0.98), "gain": (1.10, 1.05, 0.97), "saturation": 1.18, "contrast": 0.2},
    "monsoon": {"lift": (0.95, 0.99, 1.0), "gamma": (0.97, 1.0, 1.01), "gain": (1.0, 1.02, 1.04), "saturation": 0.95, "contrast": 0.12},
}


def parse(layers, mood=None):
    """-> [(id, params)] in canonical ORDER, skipped and unlisted layers dropped. Unknown ids raise ValueError."""
    got = {}
    for item in layers or []:
        d = {"id": item} if isinstance(item, str) else dict(item)
        lid = d.get("id")
        if lid not in ORDER:
            raise ValueError(f"unknown layer {lid!r}; known: {ORDER}")
        if d.get("skip"):
            continue
        p = dict(DEFAULTS[lid])
        p.update({k: v for k, v in d.items() if k not in ("id", "skip")})
        if lid == "bloom" and str(mood).lower() == "night":
            p.update({k: v for k, v in BLOOM_NIGHT.items() if k not in d})      # unless the spec set that knob itself
        if lid == "fog" and p.get("preset", "auto") == "auto":
            p["preset"] = "night" if str(mood).lower() == "night" else "haze"
        got[lid] = p
    return [(i, got[i]) for i in ORDER if i in got]


def base_look(plan):
    """Parameters the base realism look needs before any layer runs (sky mood, light dimming)."""
    look = {"textures": False, "bloom": False, "terrain": False}  # textures and bloom are layers 3 and 5
    for lid, p in plan:
        if lid == "fog":
            fp = FOG_PRESETS[p.get("preset", "haze")]
            if fp.get("sun_dim"):
                look["sun_intensity"] = 3.0 * fp["sun_dim"]
    return look


def apply(g):
    bpy, S = g["bpy"], g["S"]
    import realism, realism_scene, realism_engine, realism_atmosphere, realism_assets
    BL = g["BL"]
    plan = parse(BL.get("layers"), BL.get("mood") or BL.get("hdri") or g["SKY"])
    ids = [i for i, _ in plan]
    print("layers:", " > ".join(ids) or "(none)", flush=True)
    PLACE = g.get("PLACE")
    SKY = g["SKY"]
    look = {"terrain": False, "mood": BL.get("mood") or BL.get("hdri") or SKY, "sun_rot": float(BL.get("real_sun_rot", 305)), "fog_haze": 0.0,
            **base_look(plan), **(PLACE.look() if PLACE else {})}
    L = realism.apply(S, bpy, samples=g["A"].samples, look=look)
    if PLACE:
        PLACE.backdrop(S, bpy, y_u=1500.0, width_u=3900.0, z0=-150.0)
    realism_scene.camera(g)
    comp = dict(realism_atmosphere.ATMOS)
    comp.update({"haze_max": 0.0, "bloom_strength": 0.0, "lift": (1, 1, 1), "gamma": (1, 1, 1), "gain": (1, 1, 1), "saturation": 1.0, "contrast": 0.0})
    A = dict(comp)
    A.update(BL.get("atmos") or {})
    for lid, p in plan:
        if lid == "wet":
            A["wet"] = p["wet"]
            realism_atmosphere._wet(bpy, A)
        elif lid == "instancing":
            g["DENSITY"] = float(p.get("density", 1.0))
            realism_engine.enhance(g)
        elif lid == "pbr":
            if p.get("textures", True) and realism_assets.enabled():
                n = realism_assets.apply_textures(S, bpy, L)
                print("pbr textures:", n, flush=True)
            import cinema
            cinema.pbr_extras(g, {**p, "wear": p.get("wear") if p.get("wear") is not None else BL.get("wear")})
        elif lid == "lights":
            import cinema
            cinema.lights(g, p)
        elif lid == "fog":
            fp = dict(FOG_PRESETS[p.get("preset", "haze")])
            fp.pop("sun_dim", None)
            dim = fp.pop("world_dim", None)
            if fp.get("exposure_add"):   # night frames are mostly dark: open the exposure so lamps, light pools and reflections read
                S.view_settings.exposure = S.view_settings.exposure + fp["exposure_add"]
            fp.pop("exposure_add", None)
            if dim:    # a night sky is dark: the HDRI is scaled down so lamps and their light pools show (else twilight-bright, lamps lost)
                for w in (S.world.node_tree.nodes if S.world and S.world.use_nodes else []):
                    if w.type == "BACKGROUND":
                        w.inputs["Strength"].default_value *= dim
                    elif w.type == "TEX_SKY":      # the sky the camera sees: sun well below the horizon = deep twilight blue, not a day sky
                        w.sun_elevation = math.radians(-3.5)
                        try:
                            w.sun_disc = False
                        except Exception:
                            pass
            fp.update({k: v for k, v in p.items() if k in fp})
            A.update(fp)
        elif lid == "bloom":
            A.update({k: v for k, v in p.items() if k.startswith("bloom")})
        elif lid == "ripples":
            _ripples(g, p)
        elif lid == "volumetric":
            if p.get("hero", True):
                import cinema
                cinema.hero_volumetric(g, A, p, lambda: _volumetric(g, A, p))
            elif int(g["A"].samples) < 64 and not p.get("force"):
                # a camera-following volume is grainy below ~64 samples (Jan 1 2027: the grain Vishnu saw); skipped, not rendered noisy
                print("volumetric skipped: needs >= 64 samples, got", g["A"].samples, "(set force:true to override)", flush=True)
            else:
                _volumetric(g, A, p)
        elif lid == "grade":
            gp = dict(GRADE_PRESETS.get(p.get("preset", "aces"), GRADE_PRESETS["aces"]))
            gp.update({k: v for k, v in p.items() if k in gp})
            A.update(gp)
            try:
                S.view_settings.view_transform = "ACES 1.3"
                try:
                    S.view_settings.look = "None"
                except Exception:
                    pass
            except Exception as e:
                print("ACES 1.3 not available, keeping", S.view_settings.view_transform, e, flush=True)
            S.view_settings.exposure = p.get("exposure", -0.2)
    if "wet" in ids:                       # materials created by later layers (trees, hills) get the wet pass too
        realism_atmosphere._wet(bpy, A)
    S.view_layers[0].use_pass_mist = True
    S.world.mist_settings.start = A["mist_start"]
    S.world.mist_settings.depth = A["mist_depth"]
    S.world.mist_settings.falloff = "LINEAR"
    realism_atmosphere._comp(S, A)         # fog -> bloom -> grade, in that order
    print("layers applied:", ids, flush=True)


# ---------------------------------------------------------------- 6 ripples
def _ripples(g, p):
    bpy, S, END, F = g["bpy"], g["S"], g["END"], g["F"]
    done = 0
    for m in bpy.data.materials:
        if m.name not in p["targets"] or not m.use_nodes or m.get("ripples"):
            continue
        nt = m.node_tree
        b = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if b is None:
            continue
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.voronoi_dimensions = "3D"
        vor.feature = "F1"
        vor.inputs["Scale"].default_value = p["scale"]
        vor.inputs["Randomness"].default_value = 1.0
        nt.links.new(geo.outputs["Position"], vor.inputs["Vector"])
        tv = nt.nodes.new("ShaderNodeValue")
        tv.label = "ripple_t"
        tv.outputs[0].default_value = 0.0
        tv.outputs[0].keyframe_insert("default_value", frame=1)
        tv.outputs[0].default_value = float(p["speed"]) * (END + 1.0)
        tv.outputs[0].keyframe_insert("default_value", frame=F(END))
        try:
            for fc in tv.id_data.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"
        except Exception:
            pass

        def mth(op, a, b_=None, clamp=False):
            n = nt.nodes.new("ShaderNodeMath")
            n.operation = op
            n.use_clamp = clamp
            for i, v in ((0, a), (1, b_)):
                if v is None:
                    continue
                if isinstance(v, (int, float)):
                    n.inputs[i].default_value = v
                else:
                    nt.links.new(v, n.inputs[i])
            return n.outputs[0]

        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(vor.outputs["Color"], sep.inputs["Color"])
        phase = mth("MULTIPLY", sep.outputs[0], 6.28)
        d = vor.outputs["Distance"]
        wave = mth("SINE", mth("ADD", mth("SUBTRACT", mth("MULTIPLY", d, 38.0), tv.outputs[0]), phase))
        decay = mth("SUBTRACT", 1.0, mth("MULTIPLY", d, 2.2), clamp=True)
        h = mth("MULTIPLY", wave, decay)
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = p["strength"]
        bump.inputs["Distance"].default_value = 0.05
        nt.links.new(h, bump.inputs["Height"])
        if b.inputs["Normal"].links:
            nt.links.new(b.inputs["Normal"].links[0].from_socket, bump.inputs["Normal"])
        nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
        m["ripples"] = 1
        done += 1
    print("ripples on", done, "materials", flush=True)
    if p.get("rain"):
        KINDS, cam = g["KINDS"], S.camera
        holder = g["empty"]((0, 0, 0), 0.0)
        cl = holder.constraints.new("COPY_LOCATION")
        cl.target = cam
        KINDS["rain"]({"n": int(p["rain_n"]), "area": 60, "top": 26}, holder)


# ---------------------------------------------------------------- 7 volumetric light
def _volumetric(g, A, p):
    bpy, S = g["bpy"], g["S"]
    import realism_atmosphere
    cam = S.camera
    V = dict(A)
    V.update({"vol_density": p["vol_density"], "vol_aniso": p["vol_aniso"]})
    o = realism_atmosphere._volume(S, bpy, V)
    # follow the camera: parent the box to it and push its near face `near` m ahead (camera looks down its local -Z)
    o.parent = cam
    from mathutils import Matrix
    o.matrix_parent_inverse = Matrix.Identity(4)
    o.location = (0.0, 0.0, -(p["near"] + p["length"] / 2.0))
    o.rotation_euler = (0.0, 0.0, 0.0)
    o.scale = (p["width"], p["height"], p["length"])
    print("volume box parented to the camera, near face", p["near"], "m ahead", flush=True)
    return o
