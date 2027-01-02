"""Cinematic finish for ANY Blender reel (Jan 2 2027; Vishnu's cinematic checklist, as topic-agnostic rules, not a train trick).

Three layers of `realism_layers.py` call into here. Nothing below names a topic, a place or a prop kind: each works from what the
scene contains (materials that emit, surfaces of a detail class, shots flagged `hero`).

  lights(g, p)          EMISSIVE. Every material that emits (lamp heads, headlights, lit windows, signs, flames) gets
                        - a soft core-to-edge gradient and a warm tint, so it blooms as a glow and never as a flat white disc;
                        - a real light at it (clustered if there are many), parented to it if it moves, so the light it gives
                          off falls on the ground and the things around it: a pool of light, not just a bright spot.
  pbr_extras(g, p)      PBR. Ambient occlusion in the creases of every solid surface (contact darkening) and story WEAR: the
                        spec's `blender.wear` list ("mud", "dust", "rust", "moss") is painted onto the surfaces it belongs on
                        (mud low on things, dust on upward faces, rust on metal, moss on stone and timber).
  hero_volumetric(g,A,p) VOLUMETRIC. Light shafts are expensive and grainy below ~64 samples, so they are rendered for the shots
                        flagged `hero: true` only: the camera-following fog box is switched on for those seconds and the frames
                        render with more samples; every other frame is unchanged.

Instancing density is in realism_engine.scatter (`density`); colour grade and bloom stay in realism_atmosphere.
"""
import math

EMIT_MIN = 1.5                       # a material emitting at least this strongly is a light source of the scene
BLOOM_MIN = 4.0                      # and must be bright enough for the bloom threshold (realism_layers bloom 2.2) to catch
NOT_LIGHTS = ("water", "sea", "foam", "sun", "flame_base")
WARM_WHITE = (1.0, 0.93, 0.78)
MAX_LIGHTS = 28
AO_CLASSES = {"masonry", "paint", "metal", "timber", "asphalt", "soil", "rock", "vehicle", "roof", "organic"}
WEAR_CLASSES = {
    "mud": {"vehicle", "paint", "masonry", "metal", "timber", "roof", "organic"},
    "dust": {"vehicle", "paint", "masonry", "metal", "timber", "roof", "asphalt", "soil", "rock"},
    "rust": {"metal", "roof"},
    "moss": {"masonry", "rock", "timber", "roof"},
}
WEARS = tuple(WEAR_CLASSES)


def _bsdf(m):
    return next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if m.use_nodes else None


def _emit_strength(b):
    try:
        return float(b.inputs["Emission Strength"].default_value)
    except Exception:
        return 0.0


# ---------------------------------------------------------------- emissive
def _shade_emitter(m, b):
    """Core-to-edge gradient + warm tint on a light-source material (idempotent)."""
    if m.get("cinema_lit"):
        return
    m["cinema_lit"] = 1
    nt = m.node_tree
    col = list(b.inputs["Emission Color"].default_value)[:3]
    if min(col) > 0.85:                                   # pure white is the flat disc: a warm white reads as a lamp
        col = list(WARM_WHITE)
    s = max(_emit_strength(b), BLOOM_MIN)
    b.inputs["Emission Strength"].default_value = s
    core = tuple(min(1.0, c * 0.6 + 0.4) for c in col) + (1.0,)     # hot centre, a little towards white
    edge = tuple(c * c * 0.85 for c in col) + (1.0,)                # saturated, darker rim: the soft falloff
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mid = nt.nodes.new("ShaderNodeVectorMath")
    mid.operation = "DISTANCE"
    mid.inputs[1].default_value = (0.5, 0.5, 0.5)
    nt.links.new(tc.outputs["Generated"], mid.inputs[0])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0.12, core
    ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 0.62, edge
    nt.links.new(mid.outputs["Value"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Emission Color"])


def _local_centre(o):
    from mathutils import Vector
    return sum((Vector(c) for c in o.bound_box), Vector()) / 8.0


def _size_area(o):
    d = [abs(v) * s for v, s in zip(o.dimensions, (1, 1, 1))]
    a = sorted(d)
    return max(a[1] * a[2], 0.01)


def lights(g, p):
    bpy, S = g["bpy"], g["S"]
    from mathutils import Vector
    min_e = float(p.get("min_emit", EMIT_MIN))
    gain = float(p.get("gain", 1.0))
    emitters = []     # (object, material, strength, colour)
    for m in list(bpy.data.materials):
        b = _bsdf(m)
        if b is None or m.name.startswith(NOT_LIGHTS) or m.name.split(".")[0] in NOT_LIGHTS:
            continue
        s = _emit_strength(b)
        if s < min_e:
            continue
        col = tuple(b.inputs["Emission Color"].default_value)[:3]
        if min(col) > 0.85:
            col = WARM_WHITE
        _shade_emitter(m, b)
        emitters.append((m, max(s, BLOOM_MIN), col))
    mats = {m: (s, c) for m, s, c in emitters}
    found = []
    for o in bpy.data.objects:
        if o.type != "MESH" or o.hide_render:
            continue
        for slot in o.material_slots:
            if slot.material in mats:
                found.append((o, *mats[slot.material]))
                break
    # moving emitters (an animated object or one under an animated parent) carry their own light; static ones are clustered on a grid
    def animated(o):
        while o is not None:
            if o.animation_data and o.animation_data.action:
                return True
            o = o.parent
        return False

    S.frame_set(1)
    cams = [tuple(t) for t in g.get("SIGHT", [])]
    made, clusters = 0, {}
    for o, s, col in found:
        area = _size_area(o)
        if animated(o):
            if made >= MAX_LIGHTS:
                continue
            _light(bpy, S, f"cin_{o.name}", col, _energy(s, area) * gain, max(0.1, math.sqrt(area) / 2), parent=o, local=_local_centre(o))
            made += 1
        else:
            c = o.matrix_world @ _local_centre(o)
            key = (round(c.x / 14.0), round(c.y / 14.0), round(c.z / 6.0), tuple(round(x, 1) for x in col))
            cl = clusters.setdefault(key, {"p": Vector(), "n": 0, "e": 0.0, "col": col, "r": 0.1})
            cl["p"] += c
            cl["n"] += 1
            cl["e"] += _energy(s, area)
            cl["r"] = max(cl["r"], math.sqrt(area) / 2)

    def near(cl):
        p0 = cl["p"] / cl["n"]
        return min([(p0.x - a[0]) ** 2 + (p0.y - a[1]) ** 2 for a, _ in cams] or [0.0])
    for cl in sorted(clusters.values(), key=near)[: max(0, MAX_LIGHTS - made)]:
        pos = cl["p"] / cl["n"]
        if cl["n"] <= 2 and pos.z >= 3.0:      # one lamp head up on a pole: a downward cone lights the ground under it (a pool of light)
            _light(bpy, S, "cin_lamp", cl["col"], max(6000.0, cl["e"] * 4) * gain, cl["r"], loc=pos, spot=True)
        else:                                  # lit windows, signs, flames: a soft point light, in proportion
            _light(bpy, S, "cin_cluster", cl["col"], max(400.0, min(cl["e"], 2500.0)) * gain, cl["r"], loc=pos)
        made += 1
    print(f"lights layer: {len(found)} emitting objects, {len(emitters)} materials shaded, {made} lights added", flush=True)
    return made


def _energy(strength, area):
    """Watts of the point light standing in for an emitter: a lamp head lights a few metres of road, a headlight a little less."""
    return max(150.0, min(2500.0, strength * area * 60.0))


def _light(bpy, S, name, col, energy, radius, parent=None, local=None, loc=None, spot=False):
    data = bpy.data.lights.new(name, "SPOT" if spot else "POINT")
    if spot:
        data.spot_size = math.radians(115.0)
        data.spot_blend = 0.85
    data.color = col
    data.energy = energy
    data.shadow_soft_size = radius
    o = bpy.data.objects.new(name, data)
    S.collection.objects.link(o)
    if parent is not None:
        o.parent = parent
        o.location = local
    else:
        o.location = loc
    return o


# ---------------------------------------------------------------- PBR extras: AO + wear
def _mix(nt, a_sock, b_sock, fac, b_default=None):
    n = nt.nodes.new("ShaderNodeMix")
    n.data_type, n.blend_type = "RGBA", "MIX"
    if isinstance(fac, (int, float)):
        n.inputs["Factor"].default_value = fac
    else:
        nt.links.new(fac, n.inputs["Factor"])
    for sock, key, dflt in ((a_sock, "A", None), (b_sock, "B", b_default)):
        if sock is not None and not isinstance(sock, tuple):
            nt.links.new(sock, n.inputs[key])
        elif isinstance(sock, tuple):
            n.inputs[key].default_value = (*sock, 1.0)
    return n


def _base_source(nt, b):
    inp = b.inputs["Base Color"]
    return (inp.links[0].from_socket if inp.links else tuple(inp.default_value)[:3])


def _mask(nt, kind, scale, lo, hi):
    """0..1 wear mask: noise (scale) x a position or normal term, pushed through a ramp."""
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 6.0
    if kind == "low":                                       # mud: the bottom of each object (generated coordinates)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
        term = nt.nodes.new("ShaderNodeMapRange")
        term.clamp = True
        term.inputs["From Min"].default_value, term.inputs["From Max"].default_value = 0.0, 0.35
        term.inputs["To Min"].default_value, term.inputs["To Max"].default_value = 1.0, 0.0
        nt.links.new(sep.outputs["Z"], term.inputs["Value"])
        term_out = term.outputs["Result"]
    else:                                                   # dust, moss: upward-facing (world normal z)
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        nt.links.new(geo.outputs["Position"], noise.inputs["Vector"])
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(geo.outputs["Normal"], sep.inputs["Vector"])
        term = nt.nodes.new("ShaderNodeMapRange")
        term.clamp = True
        term.inputs["From Min"].default_value, term.inputs["From Max"].default_value = 0.35, 0.95
        term.inputs["To Min"].default_value, term.inputs["To Max"].default_value = 0.0, 1.0
        nt.links.new(sep.outputs["Z"], term.inputs["Value"])
        term_out = term.outputs["Result"]
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    nt.links.new(noise.outputs["Fac"], mul.inputs[0])
    nt.links.new(term_out, mul.inputs[1])
    rm = nt.nodes.new("ShaderNodeMapRange")
    rm.clamp = True
    rm.inputs["From Min"].default_value, rm.inputs["From Max"].default_value = lo, hi
    nt.links.new(mul.outputs[0], rm.inputs["Value"])
    return rm.outputs["Result"]


def _rust_mask(nt):
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 3.5
    noise.inputs["Detail"].default_value = 8.0
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    nt.links.new(geo.outputs["Position"], noise.inputs["Vector"])
    rm = nt.nodes.new("ShaderNodeMapRange")
    rm.clamp = True
    rm.inputs["From Min"].default_value, rm.inputs["From Max"].default_value = 0.52, 0.66
    nt.links.new(noise.outputs["Fac"], rm.inputs["Value"])
    return rm.outputs["Result"]


WEAR_LOOK = {   # colour, strength of the mask, roughness it pushes towards
    "mud": ((0.20, 0.13, 0.08), 0.85, 0.95), "dust": ((0.62, 0.54, 0.42), 0.55, 0.9),
    "rust": ((0.42, 0.17, 0.06), 0.9, 0.85), "moss": ((0.12, 0.26, 0.07), 0.8, 0.95),
}


def pbr_extras(g, p):
    bpy = g["bpy"]
    ao = float(p.get("ao", 0.55))
    wear = [w for w in (p.get("wear") or []) if w in WEARS]
    n_ao = n_wear = 0
    for m in list(bpy.data.materials):
        b = _bsdf(m)
        if b is None or m.get("cinema_pbr") or _emit_strength(b) > 0.5 or m.name.startswith(("water", "sea", "foam", "fogbank", "cloud")):
            continue
        cls = m.get("detail_class") or ""
        nt = m.node_tree
        m["cinema_pbr"] = 1
        for w in wear:
            if cls not in WEAR_CLASSES[w]:
                continue
            colr, k, rough = WEAR_LOOK[w]
            mask = _rust_mask(nt) if w == "rust" else _mask(nt, "low" if w == "mud" else "up", 2.2 if w == "mud" else 5.0, 0.25 if w == "mud" else 0.2, 0.7)
            src = _base_source(nt, b)
            mx = _mix(nt, src, colr, 0.0)
            scaled = nt.nodes.new("ShaderNodeMath")
            scaled.operation = "MULTIPLY"
            scaled.inputs[1].default_value = k
            nt.links.new(mask, scaled.inputs[0])
            nt.links.new(scaled.outputs[0], mx.inputs["Factor"])
            nt.links.new(mx.outputs["Result"], b.inputs["Base Color"])
            r0 = b.inputs["Roughness"]
            rsrc = r0.links[0].from_socket if r0.links else None
            rmix = nt.nodes.new("ShaderNodeMix")          # worn patches are rougher
            rmix.data_type = "FLOAT"
            nt.links.new(scaled.outputs[0], rmix.inputs["Factor"])
            if rsrc is not None:
                nt.links.new(rsrc, rmix.inputs["A"])
            else:
                rmix.inputs["A"].default_value = r0.default_value
            rmix.inputs["B"].default_value = rough
            nt.links.new(rmix.outputs["Result"], r0)
            n_wear += 1
        if cls in AO_CLASSES and ao > 0:
            src = _base_source(nt, b)
            node = nt.nodes.new("ShaderNodeAmbientOcclusion")
            node.samples = 4
            node.inputs["Distance"].default_value = 1.2
            if isinstance(src, tuple):
                node.inputs["Color"].default_value = (*src, 1.0)
            else:
                nt.links.new(src, node.inputs["Color"])
            mx = _mix(nt, src, None, ao)
            nt.links.new(node.outputs["Color"], mx.inputs["B"])
            nt.links.new(mx.outputs["Result"], b.inputs["Base Color"])
            n_ao += 1
    print(f"pbr extras: ambient occlusion on {n_ao} materials, wear {wear or 'none'} on {n_wear} material slots", flush=True)
    return n_ao, n_wear


# ---------------------------------------------------------------- hero-shot volumetrics
def hero_volumetric(g, A, p, make_box):
    """make_box() -> the camera-following fog box (realism_layers builds it). It is hidden except during `hero` shots."""
    spans = g.get("HERO_SPANS") or []
    if not spans:
        print("volumetric: no shot is flagged `hero`, so no light shafts (flag the most dramatic shot with hero: true)", flush=True)
        return None
    S = g["S"]
    box = make_box()
    box.hide_render = True
    base = int(S.cycles.samples)
    want = int(p.get("hero_samples", 32))
    fps = float(g["FPS"])
    still = bool(getattr(g["A"], "still", ""))

    def hook(frame):
        t = (frame - 1) / fps
        if g.get("DEGRADE"):  # time budget ran short: no fog box, samples stay as the budget set them
            box.hide_render = True
            return
        inside = any(a - 0.05 <= t <= b + 0.05 for a, b in spans)
        box.hide_render = not inside
        S.cycles.samples = max(base, 16 if still else want) if inside else base

    g.setdefault("FRAME_HOOKS", []).append(hook)
    print(f"volumetric: light shafts in {len(spans)} hero shot(s) at {want}+ samples, every other frame unchanged", flush=True)
    return box
