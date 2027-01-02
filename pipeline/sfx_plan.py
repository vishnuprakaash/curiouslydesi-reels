"""World sound plan for any reel (Jan 2 2027, Vishnu: "sound effects matched to visible action", for every topic).

  plan(spec, timing) -> [ {clip, t0, t1, gain, role, why} ]   (role: "bed" ambience or "event" an action)
  problems(spec)    -> [str]    gate rules, used by pipeline/gate.py for every route

Not tied to one renderer or one topic. The sound comes from what the reel SHOWS and SAYS:
  1. every prop kind the Blender engine can build has a sound class (PROP_SOUND, or NO_SOUND for abstract things like a coin
     or an arrow). A new kind with no entry is a test failure (tests/test_cinema.py), so no kind can ship silent by accident.
  2. a prop that runs or moves (train, car, boat, person) gets an EVENT sound for exactly the seconds it moves.
  3. places and weather (trees, water, city, rain, night) get a quiet BED under the whole reel.
  4. words in the script (rain, river, market, fire, bell...) add a bed or an event for the seconds of that line, on any route.
Spec escape hatches: `sound: {"add": [{"clip": "bell", "at": {"line": 3}, "until": {"line": 3}}], "skip": {"birds": "<why, 15+ characters>"}}`.
The clips are synthesised by pipeline/sfx_synth.py (assets/sfx/world/*.mp3). Levels: see BED_DB / EVENT_DB (beds about as loud as the music bed, events a little above it, both well under the voice).
"""
import json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORLD = os.path.join(ROOT, "assets", "sfx", "world")
BED_DB, EVENT_DB = -12.0, -6.0          # gain on a clip whose average level is -20 dBFS (sfx_synth): beds sit about 13 dB under the voice, events 7 dB under

# prop kind -> [(clip, role, when)]  when: "always" (bed under the reel or the prop's show window), "moves" (only while it runs/moves)
PROP_SOUND = {
    "train": [("train-pass", "event", "moves"), ("machinery", "bed", "moves")],
    "bullet": [("train-pass", "event", "moves")],
    "steamtrain": [("train-pass", "event", "moves"), ("steam-hiss", "bed", "moves")],
    "car": [("vehicle-pass", "event", "moves")],
    "boat": [("boat", "event", "moves"), ("water", "bed", "always")],
    "person": [("footsteps", "event", "moves")], "person2": [("footsteps", "event", "moves")],
    "cow": [("footsteps", "event", "moves")],
    "rain": [("rain", "bed", "always")],
    "water": [("water", "bed", "always")],
    "section": [("water", "bed", "always")],
    "vapour": [("steam-hiss", "event", "always")],
    "tree": [("wind", "bed", "always")], "tree2": [("wind", "bed", "always")],
    "fields": [("wind", "bed", "always")], "teagarden": [("wind", "bed", "always")], "cloudsea": [("wind", "bed", "always")],
    "hillstation": [("wind", "bed", "always")], "tower": [("wind", "bed", "always")],
    "station": [("crowd", "bed", "always")], "stall": [("crowd", "bed", "always")], "hilltown": [("crowd", "bed", "always")],
    "house": [("room", "bed", "always")], "building": [("room", "bed", "always")],
    "skyline": [("city", "bed", "always")], "road": [("city", "bed", "always")], "bridge": [("wind", "bed", "always")],
    "viaduct": [("wind", "bed", "always")], "tunnel": [("room", "bed", "always")], "vault": [("room", "bed", "always")],
    "matka": [("room", "bed", "always")], "bench": [("room", "bed", "always")], "pan": [("clink", "event", "moves")],
    "jug": [("splash", "event", "moves")], "spoon": [("clink", "event", "moves")], "seedcut": [("clink", "event", "moves")],
    "lamp": [("crickets", "bed", "always")], "tracks": [("wind", "bed", "always")], "railpath": [("wind", "bed", "always")],
}
# kinds that are graphic aids, not things in the world: they make no sound of their own
NO_SOUND = {"arrow", "bars", "bags", "coin", "line", "sign", "sun", "gauge", "seeds"}

# a pass-by clip is one swell of fixed length; a movement that lasts longer than that plays its steady "run" loop instead of repeating the swell
CLIP_SEC = {"train-pass": 9.0, "vehicle-pass": 6.0, "thunder": 6.0, "bell": 5.0, "horn": 2.4, "splash": 2.5, "steam-hiss": 5.0, "footsteps": 8.0, "clink": 6.0, "fly-by": 3.0}
QUIET = {"steam-hiss": -6.0, "machinery": -4.0}   # extra dB under the bed level for sounds that would tire the ear over a long stretch
RUN_LOOP = {"train-pass": "train-run", "vehicle-pass": "vehicle-run"}

# setting: ground / sky / mood -> bed
GROUND_BED = {"mountains": "wind", "sea": "waves", "desert": "wind"}
NIGHT_BED = "crickets"
DAY_BED = "birds"

# spoken word -> (clip, role). Only for things that make a sound without anything moving in the picture.
WORDS = [
    (r"\b(?:rain|rains|raining|monsoon|downpour|drizzle)\b", "rain", "bed"),
    (r"\b(?:thunder|lightning|storm)\b", "thunder", "event"),
    (r"\b(?:sea|ocean|waves?|coast|shore|beach)\b", "waves", "bed"),
    (r"\b(?:rivers?|streams?|waterfalls?|canal|creek)\b", "water", "bed"),
    (r"\b(?:fire|flames?|burn(?:s|ed|ing|t)?|furnace|kiln)\b", "fire", "bed"),
    (r"\b(?:market|bazaar|crowds?|festival|queue|busy)\b", "crowd", "bed"),
    (r"\b(?:traffic|highway|busy road|city|cities|metro)\b", "city", "bed"),
    (r"\b(?:forest|jungle|woods|trees)\b", "forest", "bed"),
    (r"\b(?:factory|machines?|engine|mill|turbine|generator)\b", "machinery", "bed"),
    (r"\b(?:bell|bells|temple|alarm)\b", "bell", "event"),
    (r"\b(?:horn|whistle|siren)\b", "horn", "event"),
    (r"\b(?:splash|pour(?:s|ed|ing)?)\b", "splash", "event"),
    (r"\b(?:steam|hiss(?:es)?|boil(?:s|ed|ing)?)\b", "steam-hiss", "event"),
]
WORD_RE = [(re.compile(p, re.I), c, r) for p, c, r in WORDS]
HERO_SKIP_WORDS = {"city", "busy"}        # too common in explainers ("this city"): never trigger on their own


def clips():
    return sorted(os.path.splitext(f)[0] for f in os.listdir(WORLD)) if os.path.isdir(WORLD) else []


def _blender(spec):
    return spec.get("blender") or {}


def _props(spec):
    return [(p.get("id", f"{p.get('kind')}{i}"), p) for i, p in enumerate(_blender(spec).get("props", []))]


def _when(timing, a, end=False):
    if a is None:
        return 0.0
    if isinstance(a, (int, float)):
        return float(a)
    L = timing["lines"]
    ln = L[max(0, min(len(L) - 1, int(a.get("line", 0))))]
    t = ln["end"] if end else ln["start"]
    if a.get("word"):
        hit = [w for w in ln.get("words", []) if a["word"].lower() in w["w"].lower()]
        if hit:
            t = hit[0]["start"]
    return t + float(a.get("offset", 0))


def _window(p, timing):
    """(t0, t1) seconds a prop is on screen; (t0, t1, moves) when it runs or moves, else moving window is None."""
    dur = float(timing.get("duration") or timing["lines"][-1]["end"] + 1.0)
    t0 = _when(timing, p["show"]) if isinstance(p.get("show"), dict) else 0.0
    t1 = _when(timing, p["hide"]) if isinstance(p.get("hide"), dict) else dur
    mv = None
    for key in ("run", "move"):
        m = p.get(key)
        if isinstance(m, dict):
            a = _when(timing, m.get("from")) if m.get("from") is not None else t0
            b = _when(timing, m["until"], True) if m.get("until") else dur
            mv = (max(t0, a), min(t1, b))
    return (t0, t1), mv


def _mood(spec):
    B = _blender(spec)
    sky = str(B.get("mood") or B.get("sky") or B.get("hdri") or "day").lower()
    return "night" if sky in ("night", "dusk") else "day"


def visible_spans(spec, timing):
    """Seconds in which the Blender picture is on screen: the whole reel for a pure reel, the lines of `bg: blender` scenes for a mixed one."""
    B = _blender(spec)
    dur = float(timing.get("duration") or timing["lines"][-1]["end"] + 1.0)
    if not B or B.get("pure") or B.get("legacy_scene"):
        return [(0.0, dur)]
    sc = sorted(spec.get("scenes") or [], key=lambda s: s.get("from_line", 0))
    n = len(timing["lines"])
    out = []
    for i, s in enumerate(sc):
        a = int(s.get("from_line", 0))
        b = int(sc[i + 1].get("from_line", n)) if i + 1 < len(sc) else n
        if s.get("bg") == "blender" and a < n:
            out.append((0.0 if a == 0 else timing["lines"][a]["start"], dur if b >= n else timing["lines"][b]["start"]))
    return out


def needs(spec):
    """Sound classes the picture calls for, with no timing: {clip: why}. Used by the gate."""
    out = {}
    B = _blender(spec)
    for i, p in _props(spec):
        for clip, role, when in PROP_SOUND.get(p.get("kind"), []):
            if when == "moves" and not (isinstance(p.get("run"), dict) or isinstance(p.get("move"), dict)):
                continue
            out.setdefault(clip, f"{p.get('kind')} `{i}`")
    g = (B.get("ground") or {}).get("kind")
    if g in GROUND_BED:
        out.setdefault(GROUND_BED[g], f"ground {g}")
    if B and B.get("scenery", True):
        out.setdefault(NIGHT_BED if _mood(spec) == "night" else DAY_BED, "outdoor scene")
    return out


def _spoken(spec):
    L = spec.get("lines") or spec.get("script") or []
    return [str(x if isinstance(x, str) else (x.get("say") or x.get("text") or "")) for x in L]


def plan(spec, timing):
    """-> sorted list of sound items for mix.py. Works for every route; a reel with nothing to sound returns []."""
    out = []
    dur = float(timing.get("duration") or timing["lines"][-1]["end"] + 1.0)
    skip = set((spec.get("sound") or {}).get("skip") or {})
    have = set(clips())
    B = _blender(spec)

    vis = visible_spans(spec, timing)

    def add(clip, t0, t1, role, why, action=False, weak=False, world=False):
        if world:    # a sound of the 3D picture plays only while that picture is on screen (mixed reels cut to studio scenes)
            for a, b in vis:
                add(clip, max(t0, a), min(t1, b), role, why, action, weak)
            return
        if clip in skip or clip not in have or t1 - t0 < 0.3:
            return
        out.append({"clip": clip, "t0": round(max(0.0, t0), 2), "t1": round(min(dur, t1), 2), "role": role, "why": why, "action": action, "weak": weak,
                    "gain": (BED_DB + QUIET.get(clip, 0.0)) if role == "bed" else EVENT_DB})

    for i, p in _props(spec):
        (a, b), mv = _window(p, timing)
        for clip, role, when in PROP_SOUND.get(p.get("kind"), []):
            if when == "moves":
                if mv:
                    add(clip, mv[0], mv[1], role, f"{p.get('kind')} `{i}` moves", True, world=True)
            else:
                add(clip, a, b, role, f"{p.get('kind')} `{i}` in view", world=True)
    g = (B.get("ground") or {}).get("kind")
    if g in GROUND_BED:
        add(GROUND_BED[g], 0.0, dur, "bed", f"ground {g}", world=True)
    if B and B.get("scenery", True):
        add(NIGHT_BED if _mood(spec) == "night" else DAY_BED, 0.0, dur, "bed", "outdoor scene", weak=True, world=True)
    # words: the seconds of the line that names the thing
    for n, text in enumerate(_spoken(spec)):
        if n >= len(timing["lines"]):
            break
        ln = timing["lines"][n]
        for rx, clip, role in WORD_RE:
            m = rx.search(text)
            if m and m.group(0).lower() not in HERO_SKIP_WORDS:
                t0 = _when(timing, {"line": n, "word": m.group(0)}) if role == "event" else ln["start"]
                add(clip, t0, (t0 + 4.0) if role == "event" else ln["end"] + 0.5, role, f"line {n + 1} says '{m.group(0)}'")
    for a in (spec.get("sound") or {}).get("add") or []:
        t0 = _when(timing, a.get("at"))
        t1 = _when(timing, a["until"], True) if a.get("until") else t0 + 4.0
        add(a["clip"], t0, t1, a.get("role", "event"), "spec `sound.add`")
    # same clip asked for twice with windows that touch or overlap: one item (a single clip never plays twice at once)
    merged = []
    for it in sorted(out, key=lambda x: (x["clip"], x["role"], x["t0"])):
        last = merged[-1] if merged else None
        if last and last["clip"] == it["clip"] and last["role"] == it["role"] and it["t0"] <= last["t1"] + 0.5:
            last["t1"] = max(last["t1"], it["t1"])
            last["action"] = last["action"] or it["action"]
            last["weak"] = last["weak"] and it["weak"]
            last["why"] += "; " + it["why"] if it["why"] not in last["why"] else ""
        else:
            merged.append(dict(it))
    for it in merged:    # a long movement: the steady loop, not the swell over and over
        if it["role"] == "event" and it["clip"] in RUN_LOOP and it["t1"] - it["t0"] > CLIP_SEC[it["clip"]] * 1.3 and RUN_LOOP[it["clip"]] in have:
            it["clip"], it["role"], it["gain"], it["action"] = RUN_LOOP[it["clip"]], "bed", BED_DB + 5.0, True
    best = {(x["clip"], x["role"], x["t0"]): x for x in merged}
    # no more than 4 beds at once: sound mud is the opposite of cinematic
    res = sorted(best.values(), key=lambda x: (x["t0"], x["clip"]))
    beds = [x for x in res if x["role"] == "bed"]
    if len(beds) > 4:
        keep = {id(x) for x in sorted(beds, key=lambda x: (not x["action"], x["weak"], x["t0"] - x["t1"]))[:4]}
        res = [x for x in res if x["role"] != "bed" or id(x) in keep]
    return res


def problems(spec, date=None):
    """Gate rules (every route). Blocks: unknown clip or kind, override without a reason, a blender reel with moving props and no sound."""
    errs = []
    snd = spec.get("sound") or {}
    have = set(clips())
    for k, why in (snd.get("skip") or {}).items():
        if len(str(why).strip()) < 15:
            errs.append(f"sound: `sound.skip.{k}` needs a reason (15+ characters)")
    for a in snd.get("add") or []:
        if a.get("clip") not in have:
            errs.append(f"sound: `sound.add` names clip {a.get('clip')!r}; known: {sorted(have)}")
    B = _blender(spec)
    known = set(PROP_SOUND) | NO_SOUND
    bad = sorted({p.get("kind") for _, p in _props(spec) if p.get("kind") not in known})
    if bad:
        errs.append(f"sound: prop kinds {bad} have no sound class: add them to sfx_plan.PROP_SOUND (or NO_SOUND when they are only a graphic aid)")
    if B and not have:
        errs.append("sound: assets/sfx/world is empty; run pipeline/sfx_synth.py")
    if B:
        skip = set(snd.get("skip") or {})
        miss = [c for c in needs(spec) if c not in have and c not in skip]
        if miss:
            errs.append(f"sound: the picture needs clips {miss} that assets/sfx/world does not have")
        moving = [(i, p) for i, p in _props(spec) if isinstance(p.get("run"), dict) or isinstance(p.get("move"), dict)]
        for i, p in moving:
            ev = [c for c, r, w in PROP_SOUND.get(p.get("kind"), []) if w == "moves"]
            if ev and all(c in skip for c in ev):
                errs.append(f"sound: `{i}` ({p.get('kind')}) moves on screen but every sound for it is skipped")
    return errs


if __name__ == "__main__":
    import sys
    sp = json.load(open(sys.argv[1], encoding="utf-8"))
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import visual_check
    tm = visual_check.estimate_timing(sp)
    for it in plan(sp, tm):
        print(it)
    print(problems(sp))
