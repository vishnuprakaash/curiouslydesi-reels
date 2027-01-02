"""Cinematic rules gate (Jan 2 2027; Vishnu's cinematic checklist as standing rules for EVERY topic and renderer).

Same shape as detail.py / claims.py: the rule is written once, as a gate check that fails closed, not as a reminder in a task file.

  general_problems(spec, date)   every route (old, film, mixed, pure): SOUND matched to the picture and the words (sfx_plan.py) and MUSIC
                                 chosen for the topic, with a reason. Called from gate.common_problems.
  blender_problems(spec)         3D reels: the five picture rules (instancing density, PBR + story wear, emissive light, hero-shot
                                 volumetrics) and continuity (one id per prop). Called from claims.problems, so it follows claims.applies:
                                 reels already rendered are left alone.

What each rule needs in a spec (the reason must be 15+ characters when a rule is left out):
  blender.layers            must include instancing, pbr, lights, fog, bloom, volumetric, grade (claims.LAYERS; `layers_skip.<id>` = reason)
  layers.instancing.density >= 1.5 for a scene with scenery (`layers_skip.density` = reason, e.g. an indoor scene)
  blender.wear              list from mud | dust | rust | moss that the story supports, or `wear_skip` = reason
  shots[].hero              at least one shot flagged `hero: true` (no more than 3), or `layers_skip.volumetric` = reason
  music                     a track or mood (mix.MOODS) + `music_why`; reels dated 2027-01-03 or later
  sound                     optional overrides; sfx_plan.py derives the rest from the picture and the words
"""
import os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

FROM = "2027-01-03"                 # specs dated on or after this must declare music + why; undated (test) specs are treated as new
MIN_DENSITY = 1.5
WEARS = ("mud", "dust", "rust", "moss")
MAX_HERO = 3


def _strict(date, path=""):
    """Dated specs: by date. Undated ones (tests, samples) are new unless they are one of the finished reels claims.LEGACY names."""
    if date:
        return date >= FROM
    import claims
    return not any(k in str(path) for k in claims.LEGACY)


def music_problems(spec, date=None, path=""):
    import mix
    have = {os.path.splitext(f)[0] for f in os.listdir(mix.MUS)} | set(mix.MOODS)
    m = spec.get("music")
    errs = []
    if m and m not in have:
        errs.append(f"music: {m!r} is not a track or mood; known: {sorted(have)}")
    if _strict(date, path):
        if not m:
            errs.append(f"music: set `music` to a mood {sorted(mix.MOODS)} (or a track in assets/music) that fits the topic")
        elif len(str(spec.get("music_why", "")).strip()) < 15:
            errs.append("music: `music_why` (15+ characters) must say why this mood fits this topic")
    return errs


def general_problems(spec, date=None):
    import sfx_plan
    errs = sfx_plan.problems(spec, date)
    errs += music_problems(spec, date, spec.get("_path", ""))
    return errs


def blender_problems(spec):
    B = spec.get("blender") or {}
    errs = []
    skip = B.get("layers_skip") or {}
    layers = B.get("layers") or []
    by_id = {x if isinstance(x, str) else x.get("id"): ({} if isinstance(x, str) else x) for x in layers if isinstance(x, str) or not x.get("skip")}
    why = lambda k: len(str(skip.get(k, "")).strip()) >= 15

    # continuity: a scene is locked once. Two props with one id would silently replace each other (geometry, vehicle or character change)
    ids = [p.get("id") for p in B.get("props", []) if p.get("id")]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        errs.append(f"cinema: prop ids {dup} are used twice: one of them would replace the other (the scene must stay the same between shots)")
    # instancing density (sparse background is a forbidden default)
    inst = by_id.get("instancing")
    if inst is not None and B.get("scenery", True) and float(inst.get("density", 1.8)) < MIN_DENSITY and not why("density"):
        errs.append(f"cinema: instancing density {inst.get('density')} is under {MIN_DENSITY}: a sparse background; raise it or give `layers_skip.density` a reason")
    # PBR wear where the story supports it
    wear = B.get("wear")
    if wear is None:
        if len(str(B.get("wear_skip", "")).strip()) < 15:
            errs.append(f"cinema: no surface wear: add `blender.wear` (a list from {list(WEARS)}) that the story supports, or `wear_skip` with a reason (15+ characters)")
    else:
        bad = [w for w in wear if w not in WEARS]
        if bad or not wear:
            errs.append(f"cinema: `blender.wear` must be a non-empty list from {list(WEARS)} (got {wear!r}); use `wear_skip` for a clean scene")
    # volumetric light in hero shots
    if "volumetric" in by_id:
        heroes = [s for s in B.get("shots", []) if s.get("hero") and s.get("cam") != "map"]
        if by_id["volumetric"].get("hero", True) and not heroes:
            errs.append("cinema: layer `volumetric` is on but no shot has `hero: true`: flag the most dramatic 3D shot (light shafts are rendered there only)")
        hs = int(by_id["volumetric"].get("hero_samples", 32))
        if hs > 32:
            errs.append(f"cinema: volumetric hero_samples {hs} is too slow (proof render: 48 samples with fog ran over the 120 min job limit per 48 frames); use 32 or less")
        if len(heroes) > MAX_HERO:
            errs.append(f"cinema: {len(heroes)} hero shots; at most {MAX_HERO} (each renders at extra samples with fog)")
    return errs


EMITTER_KINDS = {"lamp", "train", "bullet", "steamtrain", "car", "station", "skyline", "building", "sign", "stall"}


def frame_context(spec):
    """What shotcheck should expect in the test frames: {"emitters": light sources are in the scene, "wet": the wet layer is on}."""
    B = spec.get("blender") or {}
    ids = {x if isinstance(x, str) else x.get("id") for x in B.get("layers") or [] if isinstance(x, str) or not x.get("skip")}
    night = str(B.get("mood") or B.get("sky") or "").lower() in ("night", "dusk")
    return {"emitters": night and any(p.get("kind") in EMITTER_KINDS for p in B.get("props", [])), "wet": "wet" in ids and night}
