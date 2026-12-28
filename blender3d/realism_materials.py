"""Physically based finish for engine.py materials (Dec 28 2026, after Vishnu: "3D renders looking plastic?").

Plastic look = one flat colour, one flat roughness, no surface detail. `finish()` is called by engine.M() on every material it
makes and adds what real surfaces have, using object-space noise (no UVs needed, nothing to download):
  - colour variation (a few percent of brightness, so big surfaces are not one flat tone)
  - roughness variation (scratches on metal, uneven matte on clay/wood/concrete)
  - a tiny bump (so highlights break up)
  - clear coat on glossy things, measured IOR on liquids and glass
The class of a material is guessed from the numbers engine.M() already has (metal, rough, emit), or named by M(..., kind=).
Measured values (physicallybased.info style, linear sRGB base colour not touched): water IOR 1.333, cooking oil 1.47, glass 1.52,
plastic/glaze 1.46, most dielectrics 1.5. Metals use the engine's metal=0.7-0.9 and get scratch-like roughness variation.
Switch off with env REALISM_MATERIALS=0 (frames then match the old look exactly). Never raises: any failure leaves the plain material.
"""
import os

# class -> (colour variation, roughness variation, bump strength, noise scale, IOR, clear coat)
CLASSES = {
    "metal": (0.06, 0.12, 0.04, 70.0, 2.5, 0.0),
    "liquid": (0.0, 0.0, 0.0, 1.0, 1.333, 0.0),
    "oil": (0.0, 0.02, 0.0, 1.0, 1.47, 0.0),
    "glass": (0.0, 0.0, 0.0, 1.0, 1.52, 0.0),
    "glaze": (0.06, 0.04, 0.04, 40.0, 1.46, 0.6),
    "glossy": (0.07, 0.07, 0.06, 35.0, 1.46, 0.4),
    "matte": (0.12, 0.18, 0.22, 30.0, 1.5, 0.0),
    "rough": (0.14, 0.14, 0.35, 20.0, 1.5, 0.0),
}


def enabled():
    return os.environ.get("REALISM_MATERIALS", "1") != "0"


def classify(rough, metal, emit):
    if metal >= 0.5:
        return "metal"
    if emit >= 0.3:
        return None  # glowing things stay clean
    if rough <= 0.06:
        return "liquid"
    if rough <= 0.15:
        return "glaze"
    if rough <= 0.45:
        return "glossy"
    if rough >= 0.9:
        return "rough"
    return "matte"


def finish(bpy, m, rough, metal, emit, kind=None):
    if not enabled():
        return
    try:
        _finish(bpy, m, rough, metal, emit, kind)
    except Exception as e:  # never break a render over a material
        print("[materials] skipped", m.name, e)


def _finish(bpy, m, rough, metal, emit, kind):
    cls = kind or classify(rough, metal, emit)
    if not cls or cls not in CLASSES:
        return
    cvar, rvar, bump, scale, ior, coat = CLASSES[cls]
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    b = N["Principled BSDF"]
    if "IOR" in b.inputs:
        b.inputs["IOR"].default_value = ior
    if coat:
        for k, v in (("Coat Weight", coat), ("Coat Roughness", 0.05)):
            if k in b.inputs:
                b.inputs[k].default_value = v
    if not (cvar or rvar or bump):
        return
    tc = N.new("ShaderNodeTexCoord")
    noise = N.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.6
    L.new(tc.outputs["Object"], noise.inputs["Vector"])
    fac = noise.outputs["Fac"]
    if rvar:
        mr = N.new("ShaderNodeMapRange")
        mr.inputs["To Min"].default_value = max(0.02, rough - rvar)
        mr.inputs["To Max"].default_value = min(1.0, rough + rvar)
        L.new(fac, mr.inputs["Value"])
        L.new(mr.outputs["Result"], b.inputs["Roughness"])
    if cvar and not b.inputs["Base Color"].is_linked:
        base = tuple(b.inputs["Base Color"].default_value)
        mix = N.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        mix.inputs["A"].default_value = base
        lo = 1.0 - cvar
        mr2 = N.new("ShaderNodeMapRange")
        mr2.inputs["To Min"].default_value = lo
        mr2.inputs["To Max"].default_value = 1.0 + cvar * 0.4
        L.new(fac, mr2.inputs["Value"])
        # B is a colour: feed the grey value into all three channels
        comb = N.new("ShaderNodeCombineColor")
        for ch in ("Red", "Green", "Blue"):
            L.new(mr2.outputs["Result"], comb.inputs[ch])
        L.new(comb.outputs["Color"], mix.inputs["B"])
        L.new(mix.outputs["Result"], b.inputs["Base Color"])
    if bump:
        bn = N.new("ShaderNodeBump")
        bn.inputs["Strength"].default_value = bump * 4.0
        bn.inputs["Distance"].default_value = 0.02
        L.new(fac, bn.inputs["Height"])
        L.new(bn.outputs["Normal"], b.inputs["Normal"])
