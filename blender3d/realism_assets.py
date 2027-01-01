"""Optional free CC0 assets for the realistic look (Dec 27 2026): Poly Haven HDRI skies and Poly Haven PBR textures.

Everything here is best effort. `fetch()` returns None when a download fails (short timeouts, two tries), and every
function then leaves the scene exactly as the procedural look made it, so a blocked host or no internet changes nothing.
Switch it off with env REALISM_ASSETS=0. Files are cached in env ASSET_DIR (default ~/.cache/ph_assets).
Licence: Poly Haven assets are CC0, no credit needed. Only dl.polyhaven.org is used (ambientCG redirects to a host the sandbox blocks).

Called from realism.apply() after the world exists:   realism_assets.apply(S, bpy, L, mood, sun_rot_deg)
"""
import math
import os
import urllib.request

BASE = os.environ.get("ASSET_BASE", "https://dl.polyhaven.org/file/ph-assets")  # env override is for tests

# mood -> HDRI slug (1k .hdr). Checked Dec 27: sun elevation, strength and no ground in the picture ("puresky").
HDRI = {
    "day": "kloppenheim_02_puresky",       # clear, hard sun at 17 degrees (same height as the look's sun)
    "golden": "table_mountain_1_puresky",   # sun 13 degrees, warm
    "dusk": "qwantani_dusk_2_puresky",      # soft dusk
    "dawn": "kiara_1_dawn",
    "overcast": "overcast_soil_puresky",    # no sun, soft grey light
    "night": "satara_night_no_lamps",
}

# Background strength per mood (found by test renders: strength 1 left the Navapur scene dark and grey, 5 matches the old brightness)
STRENGTH = {"day": 5.0, "golden": 5.0, "dusk": 6.0, "dawn": 5.0, "overcast": 3.0, "night": 1.5}

# material name in engine.py/scene.py -> Poly Haven texture slug, uv scale in metres per tile, strength of the colour mix
TEXTURES = {
    "hillmat": ("aerial_grass_rock", 17.0, 0.55),
    "groundmat": ("grass_path_2", 5.0, 0.55),
    "concrete": ("concrete_wall_008", 3.0, 0.6),
    "steel": ("rusty_metal_02", 2.0, 0.5),
    "wood": ("wood_planks_grey", 2.0, 0.5),
    "rock": ("rock_boulder_cracked", 4.0, 0.6),
    "grass": ("grass_path_2", 5.0, 0.5),   # hill / verge material in props_hsr2.py
    "road": ("asphalt_02", 3.0, 0.6),
}


# Scanned (photographed) surfaces by DETAIL CLASS (Jan 1 2027, Vishnu: use scanned textures wherever applicable). Matching by material name
# alone reached only the handful of palette names above: every custom colour (walls, roofs, ballast, peaks) had no scan at all.
# class -> (Poly Haven CC0 slug, metres per tile, how strongly the scan shows)
CLASS_TEXTURES = {
    "masonry": ("painted_plaster_wall", 3.0, 0.7), "roof": ("corrugated_iron", 2.4, 0.6), "soil": ("gravel_floor", 1.6, 0.9),
    "rock": ("rock_face", 9.0, 0.8), "snowpeak": ("rock_face", 150.0, 0.35), "timber": ("wood_planks_grey", 2.0, 0.6),
    "grass": ("leafy_grass", 2.5, 0.7),
}


def enabled():
    return os.environ.get("REALISM_ASSETS", "1") != "0"


def cache_dir():
    d = os.environ.get("ASSET_DIR") or os.path.join(os.path.expanduser("~"), ".cache", "ph_assets")
    os.makedirs(d, exist_ok=True)
    return d


def fetch(url, name):
    """Download once into the cache. None on any failure (never raises)."""
    p = os.path.join(cache_dir(), name)
    if os.path.exists(p) and os.path.getsize(p) > 1000:
        return p
    for _ in range(2):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "reel-renderer"})
            with urllib.request.urlopen(req, timeout=25) as r:
                data = r.read()
            if len(data) < 1000:
                continue
            with open(p + ".part", "wb") as f:
                f.write(data)
            os.replace(p + ".part", p)
            return p
        except Exception as e:
            print("asset fetch failed:", name, e, flush=True)
    return None


def pick_hdri(mood):
    slug = HDRI.get(mood) or (mood if isinstance(mood, str) and mood.replace("_", "").isalnum() and mood not in ("", "auto") else None)
    return slug or HDRI["day"]


def apply_hdri(S, bpy, L, mood, sun_rot_deg):
    """Replace the procedural sky by an HDRI, rotated so its sun sits where the scene's sun was. False = nothing changed."""
    import numpy as np
    slug = pick_hdri(mood)
    path = fetch(f"{BASE}/HDRIs/hdr/1k/{slug}_1k.hdr", f"{slug}_1k.hdr")
    if not path:
        return False
    try:
        im = bpy.data.images.load(path, check_existing=True)
        w, h = im.size
        a = np.empty(w * h * 4, dtype=np.float32)
        im.pixels.foreach_get(a)
        lum = a.reshape(h, w, 4)[..., :3].sum(-1)
        y, x = np.unravel_index(lum.argmax(), lum.shape)
        rot = 0.0
        if lum.max() > 30 and sun_rot_deg is not None:  # a real sun disc: turn it to the wanted azimuth (calibrated against the Nishita sky)
            rot = math.radians(sun_rot_deg) + 2 * math.pi * (0.25 - x / w)
        nt = S.world.node_tree
        bg = nt.nodes["Background"]
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        env.image = im
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Rotation"].default_value[2] = rot
        tc = nt.nodes.new("ShaderNodeTexCoord")
        nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = L.get("hdri_strength", 1.0) * STRENGTH.get(mood, 5.0)
        # Jan 1 2027: a 1k HDRI magnified to a phone frame shows its hot texels as soft white dots all over the sky (Vishnu: "white noise").
        # The HDRI only LIGHTS the scene; camera rays see the clean procedural sky (same sun direction) instead.
        try:
            sky = next(n for n in nt.nodes if n.type == "TEX_SKY")
            out = next(n for n in nt.nodes if n.type == "OUTPUT_WORLD")
            cam_bg = nt.nodes.new("ShaderNodeBackground")
            nt.links.new(sky.outputs["Color"], cam_bg.inputs["Color"])
            cam_bg.inputs["Strength"].default_value = L.get("sky_strength", 1.0)
            lp = nt.nodes.new("ShaderNodeLightPath")
            mixw = nt.nodes.new("ShaderNodeMixShader")
            nt.links.new(lp.outputs["Is Camera Ray"], mixw.inputs["Fac"])
            nt.links.new(bg.outputs["Background"], mixw.inputs[1])
            nt.links.new(cam_bg.outputs["Background"], mixw.inputs[2])
            nt.links.new(mixw.outputs["Shader"], out.inputs["Surface"])
        except Exception as e:
            print("clean camera sky skipped:", e, flush=True)
        L["exposure"] = L["exposure"] + L.get("hdri_exposure", 0.3)  # realism.apply sets the view exposure after this
        print(f"hdri {slug} sun at u={x / w:.2f} rot={math.degrees(rot):.0f}", flush=True)
        return True
    except Exception as e:
        print("hdri skipped:", e, flush=True)
        return False


def _load(bpy, path, data):
    im = bpy.data.images.load(path, check_existing=True)
    if data:
        im.colorspace_settings.name = "Non-Color"
    return im


_MEANS = {}


def _mean(im):
    import numpy as np
    if im.name in _MEANS:
        return _MEANS[im.name]
    n = im.size[0] * im.size[1] * 4
    a = np.empty(n, dtype=np.float32)
    im.pixels.foreach_get(a)
    _MEANS[im.name] = float(a.reshape(-1, 4)[:, :3].mean()) or 0.5
    return _MEANS[im.name]


def apply_textures(S, bpy, L):
    """Mix CC0 PBR textures (colour, roughness, normal) into the matching materials. Returns how many were done."""
    done = 0
    jobs = [(bpy.data.materials.get(name), t) for name, t in TEXTURES.items()]
    named = {m.name for m, _ in jobs if m is not None}
    jobs += [(m, CLASS_TEXTURES[m["detail_class"]]) for m in bpy.data.materials if m.get("detail_class") in CLASS_TEXTURES and m.name not in named]
    for m, (slug, metres, mix_) in jobs:
        if m is None or not m.use_nodes or m.get("scanned"):
            continue
        name = m.name
        nt = m.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None or bsdf.inputs["Emission Strength"].default_value > 0.5:
            continue
        files = {}
        for key in ("diff", "rough", "nor_gl"):
            files[key] = fetch(f"{BASE}/Textures/jpg/1k/{slug}/{slug}_{key}_1k.jpg", f"{slug}_{key}_1k.jpg")
            if key == "diff" and not files[key]:
                break  # host unreachable: do not wait for the other two
        if not files.get("diff"):
            continue
        files.setdefault("rough", None)
        files.setdefault("nor_gl", None)
        try:
            tc = nt.nodes.new("ShaderNodeTexCoord")
            mp = nt.nodes.new("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = (1 / metres,) * 3
            nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

            def tex(path, data):
                t = nt.nodes.new("ShaderNodeTexImage")
                t.image = _load(bpy, path, data)
                t.projection, t.projection_blend = "BOX", 0.25  # no UVs needed: projected on the 3 axes
                nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
                return t

            d = tex(files["diff"], False)
            base_in = bsdf.inputs["Base Color"]
            src = base_in.links[0].from_socket if base_in.links else None
            # colour = original * (texture / its average): keeps the scene's colours, adds the real grain and variation
            norm = nt.nodes.new("ShaderNodeMix")
            norm.data_type, norm.blend_type = "RGBA", "MULTIPLY"
            norm.inputs["Factor"].default_value = mix_
            if src is not None:
                nt.links.new(src, norm.inputs["A"])
            else:
                norm.inputs["A"].default_value = tuple(base_in.default_value)
            k = 1.0 / max(_mean(d.image), 0.05)
            sc = nt.nodes.new("ShaderNodeVectorMath")
            sc.operation = "SCALE"
            sc.inputs["Scale"].default_value = min(k, 4.0)
            nt.links.new(d.outputs["Color"], sc.inputs[0])
            nt.links.new(sc.outputs[0], norm.inputs["B"])
            nt.links.new(norm.outputs["Result"], base_in)
            if files["rough"]:
                r = tex(files["rough"], True)
                rm = nt.nodes.new("ShaderNodeMix")  # blend the old roughness with the photographed one
                rm.data_type = "FLOAT"
                rm.inputs["Factor"].default_value = 0.5
                rm.inputs["A"].default_value = bsdf.inputs["Roughness"].default_value
                sep = nt.nodes.new("ShaderNodeSeparateColor")
                nt.links.new(r.outputs["Color"], sep.inputs["Color"])
                nt.links.new(sep.outputs["Red"], rm.inputs["B"])
                nt.links.new(rm.outputs["Result"], bsdf.inputs["Roughness"])
            if files["nor_gl"]:
                n = tex(files["nor_gl"], True)
                nm = nt.nodes.new("ShaderNodeNormalMap")
                nm.inputs["Strength"].default_value = 0.6
                nt.links.new(n.outputs["Color"], nm.inputs["Color"])
                nin = bsdf.inputs["Normal"]
                bump = nin.links[0].from_node if nin.links else None
                if bump is not None and bump.type == "BUMP":
                    nt.links.new(nm.outputs["Normal"], bump.inputs["Normal"])
                else:
                    nt.links.new(nm.outputs["Normal"], nin)
            m["scanned"] = slug
            done += 1
        except Exception as e:
            print("texture skipped:", name, e, flush=True)
    return done


def apply(S, bpy, L, mood="day", sun_rot_deg=None):
    """Sky and textures; each part falls back alone. Returns (hdri_ok, textures_done)."""
    if not enabled():
        return (False, 0)
    ok = apply_hdri(S, bpy, L, mood, sun_rot_deg) if L.get("hdri", True) else False
    n = apply_textures(S, bpy, L) if L.get("textures", True) else 0
    print(f"realism assets: hdri={ok} textures={n}", flush=True)
    return (ok, n)
