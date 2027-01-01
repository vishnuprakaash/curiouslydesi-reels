"""Surface detail for EVERY physical thing in a scene (Jan 1 2027, Vishnu: "all physical items should depict some features rather than
plain colour shades", after the train reel's hills, grass, towers and station read as flat colour).

The principle, not a list of terrain types: a material is never a single colour. engine.M() hands every material to `apply()`, which
looks up the material's DETAIL CLASS (a recipe of visible features at metre scale: strata, patches, panel seams, streaks, grain,
stains...) and wires it into the shader. The class comes from the material name (CLASS_OF) or, for a custom colour, from its
roughness/metal numbers (guess()). A new palette colour with no class is a test failure (tests/test_detail.py), and `audit()` fails a
render when any mesh still shows a flat single-colour material, naming the prop kind, so a new prop cannot ship as a plain block.

Recipes use noise, wave, brick and voronoi nodes only: procedural, nothing to download, no licence. Static classes sample world
position (so a feature has a real size in metres on any object, whatever its scale); moving classes (vehicles, animals, people) sample
object space so nothing "swims" over them while they move. Switch off with env DETAIL=0 (frames then match the old look).
"""
import os

# class -> (space, recipe name). Every name in engine.PAL and every material kind must resolve to one of these.
CLASSES = {
    "grass": ("world", "turf"),        # patches of dry/lush, blade-scale speckle, worn earth tracks
    "soil": ("world", "earth"),        # clods, pebbles, wet/dry patches
    "rock": ("world", "strata"),       # layered bands, cracks, scree speckle, lichen
    "masonry": ("world", "panels"),    # panel seams, floor bands, rain streaks, stains
    "paint": ("world", "paint"),       # panel lines, dirt at the foot, edge wear
    "metal": ("world", "brushed"),     # brushed streaks, rust patches, bolts rows
    "timber": ("world", "grain"),      # planks and grain
    "asphalt": ("world", "aggregate"), # stone speckle, patched repairs, oil stains
    "glass": ("world", "glazing"),     # sky reflection gradient and mullion grid
    "vehicle": ("object", "mottle"),   # two-tone dirt, streaks (no grid lines: it moves)
    "organic": ("object", "hide"),     # fur/skin mottling
    "hill": ("object", "hillside"),     # far hills/mountains: forest cover, bare rock above a ragged line, gullies, ridge shading
    "snowpeak": ("world", "snowpeak"), # high range: snow on the gentle faces, bare rock on the steep ones, a broken snow line
    "roof": ("object", "tin"),         # corrugated tin: ribs, rust streaks, patched sheets
    "cloud": ("world", "billow"),      # cloud tops: soft grey hollows between white crowns
    "pane": ("object", "pane"),        # window glass: dark room behind, mirror-sharp sky reflection (clear coat)
    "needles": ("object", "needles"),  # conifer boughs: needle speckle, lighter tips, dark inside
    "emissive": ("object", "none"),    # lamps, screens: the glow is the feature
}

CLASS_OF = {
    "concrete": "masonry", "white": "masonry", "sand": "masonry", "grey": "masonry",
    "red": "paint", "yellow": "paint", "blue": "paint", "green": "paint", "saffron": "paint",
    "steel": "metal", "silver": "metal", "gold": "metal", "dark": "paint",
    "wood": "timber", "brown": "timber", "glass": "glass", "grass": "grass", "road": "asphalt",
    "skin": "organic",
}

# Materials a prop builds itself with its own node tree (it has its own features); the audit accepts them when Base Color is linked.
# Kinds whose surface is a light/sky/volume rather than a lit solid are exempt from the flat-colour audit.
EXEMPT_KINDS = {"sun", "flame", "vapour", "rain", "line", "arrow"}


def enabled():
    return os.environ.get("DETAIL", "1") != "0"


def guess(rgb, rough, metal, emit):
    """Class for a custom colour tuple from its numbers."""
    if emit >= 0.3:
        return "emissive"
    if metal >= 0.5:
        return "metal"
    r, g, b = rgb
    if g > r * 1.15 and g > b * 1.2 and rough >= 0.6:
        return "grass"
    if rough <= 0.12:
        return "glass"
    if max(rgb) < 0.14:
        return "asphalt"
    if r > g * 1.25 and r > b * 1.6 and rough >= 0.6:
        return "soil"
    return "paint" if rough < 0.65 else "masonry"


def class_for(name, rgb, rough, metal, emit, kind=None):
    if kind in CLASSES:
        return kind
    if emit >= 0.3:
        return "emissive"
    if isinstance(name, str) and name in CLASS_OF:
        return CLASS_OF[name]
    return guess(rgb, rough, metal, emit)


# ----------------------------------------------------------------------------- node helpers
class _B:
    def __init__(self, bpy, m, space):
        self.nt, self.N, self.L = m.node_tree, m.node_tree.nodes, m.node_tree.links
        self.b = self.N["Principled BSDF"]
        geo = self.N.new("ShaderNodeNewGeometry") if space == "world" else self.N.new("ShaderNodeTexCoord")
        self.p = geo.outputs["Position" if space == "world" else "Object"]
        self.base = tuple(self.b.inputs["Base Color"].default_value)[:3]
        self.col = None           # current colour socket
        self.bump = None          # current height socket (added up)

    def node(self, t, **kw):
        n = self.N.new(t)
        for k, v in kw.items():
            setattr(n, k, v)
        return n

    def map(self, sx, sy=None, sz=None):
        sy = sx if sy is None else sy
        sz = sx if sz is None else sz
        mp = self.node("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (sx, sy, sz)
        self.L.new(self.p, mp.inputs["Vector"])
        return mp.outputs["Vector"]

    def noise(self, scale, detail=4.0, rough=0.55, sx=None, sy=None, sz=None, vec=None):
        n = self.node("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = 1.0
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        self.L.new(vec or self.map(sx or scale, sy or sx or scale, sz or sx or scale), n.inputs["Vector"])
        return n.outputs["Fac"]

    def ramp(self, fac, lo, hi, a=0.0, b=1.0):
        r = self.node("ShaderNodeMapRange")
        r.inputs["From Min"].default_value, r.inputs["From Max"].default_value = a, b
        r.inputs["To Min"].default_value, r.inputs["To Max"].default_value = lo, hi
        r.clamp = True
        self.L.new(fac, r.inputs["Value"])
        return r.outputs["Result"]

    def math(self, op, a, b=None, clamp=False):
        n = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                self.L.new(v, n.inputs[i])
        return n.outputs[0]

    def tint(self, fac, colour, amount=1.0):
        """Mix the running colour toward `colour` by fac*amount."""
        mx = self.node("ShaderNodeMix", data_type="RGBA")
        f = self.math("MULTIPLY", fac, amount, clamp=True) if amount != 1.0 else fac
        self.L.new(f, mx.inputs["Factor"])
        if self.col is None:
            mx.inputs["A"].default_value = (*self.base, 1)
        else:
            self.L.new(self.col, mx.inputs["A"])
        mx.inputs["B"].default_value = (*colour, 1)
        self.col = mx.outputs["Result"]

    def shade(self, fac, lo, hi):
        """Multiply the running colour by a brightness that runs lo..hi with fac."""
        v = self.ramp(fac, lo, hi)
        mx = self.node("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        mx.inputs["Factor"].default_value = 1.0
        if self.col is None:
            mx.inputs["A"].default_value = (*self.base, 1)
        else:
            self.L.new(self.col, mx.inputs["A"])
        c = self.node("ShaderNodeCombineColor")
        for ch in ("Red", "Green", "Blue"):
            self.L.new(v, c.inputs[ch])
        self.L.new(c.outputs["Color"], mx.inputs["B"])
        self.col = mx.outputs["Result"]

    def height(self, fac, w=1.0):
        self.bump = fac if self.bump is None else self.math("ADD", self.bump, self.math("MULTIPLY", fac, w))

    def z(self, scale):
        sep = self.node("ShaderNodeSeparateXYZ")
        self.L.new(self.map(1.0), sep.inputs["Vector"])
        return self.math("MULTIPLY", sep.outputs["Z"], scale)

    def finish(self, strength=0.3, dist=0.05):
        if self.col is not None:
            self.L.new(self.col, self.b.inputs["Base Color"])
        if self.bump is not None:
            bn = self.node("ShaderNodeBump")
            bn.inputs["Strength"].default_value = strength
            bn.inputs["Distance"].default_value = dist
            self.L.new(self.bump, bn.inputs["Height"])
            if self.b.inputs["Normal"].is_linked:      # keep finish()'s micro bump underneath
                self.L.new(self.b.inputs["Normal"].links[0].from_socket, bn.inputs["Normal"])
            self.L.new(bn.outputs["Normal"], self.b.inputs["Normal"])


def _dark(c, k):
    return tuple(max(0.0, x * k) for x in c)


def _shift(c, r, g, b):
    return (min(1, c[0] * r), min(1, c[1] * g), min(1, c[2] * b))


# ----------------------------------------------------------------------------- recipes (each adds VISIBLE features)
def turf(B):
    big = B.noise(0, 3, 0.5, 0.045)                       # 20 m patches: lush vs dry
    B.tint(B.ramp(big, 0.0, 1.0, 0.4, 0.65), _shift(B.base, 1.45, 1.15, 0.55), 0.85)
    mid = B.noise(0, 4, 0.55, 0.35)                       # 3 m clumps
    B.shade(mid, 0.62, 1.22)
    blades = B.noise(0, 2, 0.7, 6.0, 6.0, 2.0)            # blade-scale speckle
    B.shade(blades, 0.78, 1.18)
    path = B.math("MULTIPLY", B.ramp(B.noise(0, 2, 0.5, 0.02, 0.09, 0.02), 0, 1, 0.5, 0.56), 1.0)   # worn earth tracks
    B.tint(path, (0.42, 0.33, 0.20), 0.6)
    B.height(blades, 0.6)
    B.height(mid, 0.4)
    B.finish(0.5, 0.08)


def earth(B):
    B.shade(B.noise(0, 4, 0.6, 0.08), 0.6, 1.25)
    B.tint(B.ramp(B.noise(0, 3, 0.5, 0.3), 0, 1, 0.55, 0.7), _dark(B.base, 0.55), 0.8)     # damp patches
    peb = B.node("ShaderNodeTexVoronoi")
    B.L.new(B.map(2.5), peb.inputs["Vector"])
    peb.inputs["Scale"].default_value = 1.0
    B.tint(B.ramp(peb.outputs["Distance"], 1, 0, 0.0, 0.25), _shift(B.base, 1.4, 1.35, 1.3), 0.7)
    B.height(peb.outputs["Distance"], 0.7)
    B.finish(0.6, 0.1)


def strata(B):
    """Rock: tilted layers (wave texture, warped by noise), cracks, scree speckle. Also reads as cliff, hill flank or boulder."""
    warp = B.noise(0, 4, 0.6, 0.03)
    w = B.node("ShaderNodeTexWave", wave_type="BANDS", bands_direction="Z")
    w.inputs["Scale"].default_value = 1.0
    w.inputs["Distortion"].default_value = 6.0
    w.inputs["Detail"].default_value = 3.0
    B.L.new(B.map(0.22), w.inputs["Vector"])
    w.inputs["Distortion"].default_value = 5.0
    band = w.outputs["Fac"]
    B.tint(band, _shift(B.base, 1.35, 1.2, 0.95), 0.55)
    B.shade(B.noise(0, 5, 0.65, 0.5), 0.7, 1.2)
    crack = B.node("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
    B.L.new(B.map(0.35), crack.inputs["Vector"])
    B.shade(B.ramp(crack.outputs["Distance"], 0, 1, 0.0, 0.08), 0.45, 1.0)
    scree = B.noise(0, 2, 0.75, 4.0)
    B.shade(scree, 0.85, 1.15)
    B.tint(B.ramp(B.math("MULTIPLY", warp, B.noise(0, 3, 0.5, 0.12)), 0, 1, 0.3, 0.5), (0.36, 0.42, 0.22), 0.5)  # lichen/moss
    B.height(band, 1.0)
    B.height(crack.outputs["Distance"], 0.8)
    B.finish(1.0, 0.25)


def panels(B):
    """Walls, platforms, concrete: panel seams with a floor band every 3.5 m, rain streaks, damp stains near the ground."""
    brick = B.node("ShaderNodeTexBrick")
    for k, v in (("Scale", 1.0), ("Mortar Size", 0.02), ("Brick Width", 1.2), ("Row Height", 3.5), ("Mortar Smooth", 0.1)):
        brick.inputs[k].default_value = v
    brick.inputs["Color1"].default_value = (1, 1, 1, 1)
    brick.inputs["Color2"].default_value = (0.9, 0.9, 0.9, 1)
    B.L.new(B.map(1.0), brick.inputs["Vector"])
    B.shade(brick.outputs["Color"], 0.86, 1.0)
    B.shade(B.ramp(brick.outputs["Fac"], 1, 0, 0, 1), 0.55, 1.0)        # dark seams
    streak = B.noise(0, 3, 0.6, 1.6, 1.6, 0.06)
    B.shade(streak, 0.72, 1.12)                                          # rain streaks
    zz = B.z(1.0)
    B.tint(B.ramp(zz, 1, 0, 0.0, 2.5), _dark(B.base, 0.5), 0.6)         # damp at the foot
    B.shade(B.noise(0, 5, 0.6, 0.6), 0.8, 1.1)
    B.height(brick.outputs["Fac"], 0.8)
    B.finish(0.6, 0.04)


def paint(B):
    B.shade(B.noise(0, 4, 0.6, 0.5), 0.78, 1.12)
    B.tint(B.ramp(B.z(1.0), 1, 0, 0.0, 1.2), (0.16, 0.14, 0.11), 0.55)   # road dirt at the foot
    seam = B.node("ShaderNodeTexBrick")
    for k, v in (("Scale", 1.0), ("Mortar Size", 0.015), ("Brick Width", 2.5), ("Row Height", 1.6)):
        seam.inputs[k].default_value = v
    B.L.new(B.map(1.0), seam.inputs["Vector"])
    B.shade(B.ramp(seam.outputs["Fac"], 1, 0, 0, 1), 0.6, 1.0)          # panel lines
    B.tint(B.ramp(B.noise(0, 5, 0.7, 1.5), 0, 1, 0.62, 0.7), (0.55, 0.53, 0.5), 0.6)   # chipped edges
    B.height(seam.outputs["Fac"], 0.5)
    B.finish(0.4, 0.02)


def brushed(B):
    B.shade(B.noise(0, 3, 0.6, 0.3, 40.0, 40.0), 0.72, 1.2)              # brushed streaks
    B.tint(B.ramp(B.noise(0, 4, 0.6, 0.35), 0, 1, 0.6, 0.72), (0.42, 0.2, 0.08), 0.75)  # rust patches
    B.height(B.noise(0, 3, 0.6, 0.3, 40.0, 40.0), 0.4)
    B.finish(0.3, 0.01)


def grain(B):
    w = B.node("ShaderNodeTexWave", wave_type="BANDS", bands_direction="X")
    w.inputs["Distortion"].default_value = 3.0
    B.L.new(B.map(6.0, 0.6, 0.6), w.inputs["Vector"])
    B.shade(w.outputs["Fac"], 0.66, 1.15)
    plank = B.node("ShaderNodeTexBrick")
    for k, v in (("Mortar Size", 0.01), ("Brick Width", 2.0), ("Row Height", 0.18)):
        plank.inputs[k].default_value = v
    B.L.new(B.map(1.0), plank.inputs["Vector"])
    B.shade(B.ramp(plank.outputs["Fac"], 1, 0, 0, 1), 0.5, 1.0)
    B.height(w.outputs["Fac"], 0.6)
    B.finish(0.5, 0.02)


def aggregate(B):
    sp = B.node("ShaderNodeTexVoronoi")
    B.L.new(B.map(9.0), sp.inputs["Vector"])
    B.shade(B.ramp(sp.outputs["Distance"], 0, 1, 0.05, 0.5), 0.7, 1.35)
    B.shade(B.noise(0, 3, 0.5, 0.07), 0.7, 1.2)                          # patched repairs
    B.tint(B.ramp(B.noise(0, 2, 0.5, 0.6, 0.15, 0.6), 0, 1, 0.55, 0.7), (0.30, 0.30, 0.31), 0.6)   # tyre-polished lane
    B.height(sp.outputs["Distance"], 0.6)
    B.finish(0.6, 0.02)


def glazing(B):
    B.shade(B.ramp(B.z(0.02), 0, 1, 0, 1), 0.7, 1.5)                    # sky reflection gradient up the glass
    g = B.node("ShaderNodeTexBrick")
    for k, v in (("Mortar Size", 0.03), ("Brick Width", 1.5), ("Row Height", 3.5)):
        g.inputs[k].default_value = v
    B.L.new(B.map(1.0), g.inputs["Vector"])
    B.shade(B.ramp(g.outputs["Fac"], 1, 0, 0, 1), 0.45, 1.0)            # frames
    B.finish(0.2, 0.02)


def hillside(B):
    """Far hills seen from hundreds of metres. Object space (each hill is a scaled sphere, z runs 0 at the foot to 1 at the crest), so the
    features keep their proportion at any size: forest cover up to a ragged treeline, bare rock above it, gullies running down the
    slope, crown speckle and broad light/shadow ridges."""
    z = B.z(1.0)
    rocky = B.math("ADD", z, B.math("MULTIPLY", B.noise(0, 4, 0.6, 7.0), 0.35))
    B.tint(B.ramp(rocky, 0, 1, 0.32, 0.6), (0.50, 0.42, 0.34), 0.95)        # bare rock above a ragged treeline
    gul = B.noise(0, 3, 0.55, 14.0, 14.0, 2.0)                             # gullies stretched down the slope
    B.shade(gul, 0.35, 1.3)
    B.shade(B.noise(0, 2, 0.7, 70.0), 0.7, 1.25)                          # tree crowns
    B.shade(B.noise(0, 4, 0.6, 4.0), 0.55, 1.3)                            # broad light/shadow ridges
    B.height(gul, 1.0)
    B.finish(1.5, 1.0)


def snowpeak(B):
    geo = B.node("ShaderNodeNewGeometry")
    sep = B.node("ShaderNodeSeparateXYZ")
    B.L.new(geo.outputs["Normal"], sep.inputs["Vector"])
    B.shade(B.noise(0, 5, 0.65, 0.02), 0.6, 1.4)                          # rock faces
    line = B.math("ADD", B.z(0.0022), B.math("MULTIPLY", B.noise(0, 5, 0.6, 0.008), 0.5))     # ragged snow line
    flat = B.math("ADD", sep.outputs["Z"], B.math("MULTIPLY", B.noise(0, 5, 0.65, 0.03), 0.35))
    snow = B.math("MULTIPLY", B.ramp(line, 0, 1, 0.72, 0.95), B.ramp(flat, 0, 1, 0.62, 0.80))
    B.tint(snow, (0.90, 0.93, 0.98))
    B.tint(B.ramp(line, 1, 0, 0.45, 0.72), (0.07, 0.12, 0.08), 0.8)        # forest at the foot
    B.height(B.noise(0, 6, 0.65, 0.02), 1.0)
    B.finish(0.9, 9.0)


def pane(B):
    b = B.b
    for k, v in (("Roughness", 0.03), ("IOR", 1.52), ("Coat Weight", 1.0), ("Coat Roughness", 0.02), ("Coat IOR", 1.9), ("Specular IOR Level", 0.8)):
        if k in b.inputs:
            for l in list(b.inputs[k].links):
                B.nt.links.remove(l)
            b.inputs[k].default_value = v
    B.shade(B.noise(0, 2, 0.5, 0.9), 0.35, 1.5)        # curtains and dark rooms behind the glass
    B.finish(0.02, 0.01)


def needles(B):
    B.shade(B.noise(0, 3, 0.8, 9.0, 9.0, 4.0), 0.35, 1.6)
    B.tint(B.ramp(B.noise(0, 2, 0.6, 1.6), 0, 1, 0.5, 0.75), (0.13, 0.20, 0.06), 0.6)
    B.height(B.noise(0, 3, 0.8, 9.0, 9.0, 4.0), 1.0)
    B.finish(0.8, 0.1)


def tin(B):
    w = B.node("ShaderNodeTexWave", wave_type="BANDS", bands_direction="X")
    w.inputs["Scale"].default_value = 1.0
    B.L.new(B.map(1.6, 0.0, 0.0), w.inputs["Vector"])
    B.shade(w.outputs["Fac"], 0.72, 1.12)                                 # corrugation ribs
    B.tint(B.ramp(B.noise(0, 5, 0.65, 1.2, 0.25, 0.25), 0, 1, 0.55, 0.72), (0.30, 0.13, 0.05), 0.7)     # rust streaks down the sheet
    B.shade(B.noise(0, 2, 0.5, 0.25), 0.7, 1.25)                          # faded and newer sheets
    B.height(w.outputs["Fac"], 1.0)
    B.finish(0.6, 0.04)


def billow(B):
    B.shade(B.noise(0, 5, 0.6, 0.012), 0.80, 1.06)
    B.tint(B.ramp(B.noise(0, 4, 0.6, 0.03), 0, 1, 0.45, 0.75), (0.66, 0.71, 0.80), 0.45)
    B.height(B.noise(0, 6, 0.6, 0.03), 1.0)
    B.finish(0.8, 5.0)


def mottle(B):
    B.shade(B.noise(0, 5, 0.65, 3.0), 0.82, 1.14)
    B.tint(B.ramp(B.noise(0, 3, 0.5, 0.5, 0.5, 4.0), 0, 1, 0.6, 0.75), (0.25, 0.24, 0.22), 0.5)
    B.finish(0.2, 0.02)


def hide(B):
    B.shade(B.noise(0, 4, 0.65, 5.0), 0.7, 1.2)
    B.tint(B.ramp(B.noise(0, 2, 0.5, 1.2), 0, 1, 0.5, 0.62), _dark(B.base, 0.45), 0.7)     # patches
    B.height(B.noise(0, 3, 0.7, 40.0), 0.5)
    B.finish(0.3, 0.01)


RECIPES = {"pane": pane, "needles": needles, "snowpeak": snowpeak, "tin": tin, "billow": billow, "hillside": hillside, "turf": turf, "earth": earth, "strata": strata, "panels": panels, "paint": paint, "brushed": brushed,
           "grain": grain, "aggregate": aggregate, "glazing": glazing, "mottle": mottle, "hide": hide}


def apply(bpy, m, name, rgb, rough, metal, emit, kind=None):
    """Called by engine.M() for every material. Never raises (a failure leaves the plain material, and audit() then names it)."""
    if not enabled():
        return
    cls = class_for(name, rgb, rough, metal, emit, kind)
    space, recipe = CLASSES[cls]
    m["detail_class"] = cls
    if recipe == "none":
        return
    try:
        RECIPES[recipe](_B(bpy, m, space))
        m["detailed"] = 1
    except Exception as e:
        print("[detail] skipped", m.name, e, flush=True)


# ----------------------------------------------------------------------------- audit (the gate for renders)
def material_is_detailed(m):
    """True when the material shows features: one of ours, or any material whose Base Color is driven by a texture node."""
    if m is None or not m.use_nodes:
        return False
    if m.get("detailed") or m.get("detail_class") == "emissive":
        return True
    if m.get("detail_class"):          # made by engine.M() but the recipe did not apply: flat (finish() alone only varies a few percent)
        return False
    b = m.node_tree.nodes.get("Principled BSDF")
    return bool(b and (b.inputs["Base Color"].is_linked or b.inputs["Emission Strength"].default_value >= 0.3))


def audit(bpy, prop_roots):
    """prop_roots: {prop id: (spec dict, root object)}. Returns [(prop kind, prop id, material name)] for meshes left as a flat colour."""
    bad, seen = [], set()
    for pid, (P, root) in prop_roots.items():
        kind = P.get("kind")
        if kind in EXEMPT_KINDS:
            continue
        for o in [root, *root.children_recursive]:
            if o.type != "MESH":
                continue
            for slot in o.material_slots:
                m = slot.material
                if m is None or (kind, m.name) in seen:
                    continue
                seen.add((kind, m.name))
                if not material_is_detailed(m):
                    bad.append((kind, pid, m.name))
    return bad


def audit_scene(bpy):
    """Everything that renders and was not a prop (ground, far hills, clouds, birds...): a mesh whose material is a bare Principled
    colour with nothing driving it is a plain shade. Returns [(object name, material name)]."""
    bad, seen = [], set()
    for o in bpy.data.objects:
        if o.type != "MESH" or o.hide_render:
            continue
        for slot in o.material_slots:
            m = slot.material
            if m is None or m.name in seen:
                continue
            seen.add(m.name)
            if not material_is_detailed(m) and not _has_own_tree(m):
                bad.append((o.name, m.name))
    return bad


def _has_own_tree(m):
    """A hand-built node tree (water, sky, facade...) is the prop's own detail: more than the default Principled + Output pair."""
    return m.use_nodes and len(m.node_tree.nodes) > 2 and not m.get("detail_class")


def require_scene(bpy):
    if not enabled():
        return
    bad = audit_scene(bpy)
    if bad:
        raise SystemExit("DETAIL GATE: plain colour shades in the scene (every physical item needs visible features):\n"
                         + "\n".join(f"  object {o!r}: material {n!r}" for o, n in bad))


def require(bpy, prop_roots):
    if not enabled():
        return
    bad = audit(bpy, prop_roots)
    if bad:
        lines = "\n".join(f"  prop kind {k!r} (id {i}): material {n!r} is a flat colour" for k, i, n in bad)
        raise SystemExit("DETAIL GATE: these surfaces would render as plain colour shades (every physical item needs visible features; "
                         "give the material a class in blender3d/detail.py):\n" + lines)
