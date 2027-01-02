"""Pre-render check for a Blender reel spec. BLOCKS the render (pipeline/gate.py -> reel.yml plan job) like the old visual gate.
  python blender3d/check.py specs/2026-12-27.json

Two kinds of 3D reel (Vishnu, Dec 27: explainer modes are mixed, pure Blender only where it is the right fit):
 - MIXED (default): spec `scenes` carry the usual studio scenes, maps and graphics; a scene with `"bg": "blender"` shows Blender footage
   behind its captions/overlays. Only those scenes' lines are rendered. The old gate (pipeline/visual_check.py, named_check.py, place and
   show rules) decides the mix, so studio scenes still fill at least 40% of the reel.
 - PURE: `"blender": {"pure": true, "pure_reason": "why 3D alone is the right fit"}`: Blender for every line (satellite map shots and cards
   allowed), at least 60% real 3D shots, no non-3D treatment over 40% / 6 s.
Rules for both:
 1. Every 3D shot names its `subject` (a prop id or a list): the thing the line is about. At 5 moments of the shot the subject must be
    inside the portrait frame (centre within 92% of the frame, at least 10% of its height), in front of the camera, and already shown.
    A shot of empty scenery fails.
 2. Every line of a Blender scene has a shot, and every shot sits on a line of a Blender scene (no unrendered shots).
"""
import json, math, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
# subject centre height and radius per prop kind, in prop-scale units (see engine.py / props_extra.py)
SIZE = {"matka": (3.0, 3.2), "vapour": (3.5, 4.0), "jug": (4.0, 3.0), "spoon": (0.8, 2.6), "sun": (0.0, 7.0), "house": (5.0, 8.0),
        "station": (4.0, 30.0), "train": (3.0, 14.0), "tracks": (0.5, 30.0), "tree": (4.0, 4.0), "tower": (10.0, 8.0), "bridge": (10.0, 30.0),
        "coin": (3.0, 3.2), "person": (2.5, 2.2), "car": (1.2, 3.0), "boat": (1.0, 4.0), "building": (6.0, 8.0), "sign": (5.0, 4.0),
        "bars": (4.0, 6.0), "stall": (2.5, 4.0), "vault": (1.5, 2.5), "bags": (0.8, 2.5), "bench": (0.8, 2.5), "arrow": (2.0, 5.0),
        "person2": (2.5, 2.2), "tree2": (4.0, 4.0), "viaduct": (10.0, 40.0), "bullet": (3.0, 25.0), "cow": (1.2, 1.8), "tunnel": (5.0, 25.0), "fields": (1.0, 60.0),
        "skyline": (30.0, 120.0), "section": (25.0, 60.0), "line": (1.0, 6.0), "rain": (10.0, 14.0), "road": (0.1, 20.0), "water": (0.2, 20.0),
        "railpath": (1.0, 30.0), "steamtrain": (1.6, 6.0), "hilltown": (5.0, 30.0), "hillstation": (4.0, 14.0), "teagarden": (1.0, 25.0),
        "cloudsea": (0.0, 200.0), "gauge": (0.4, 0.6), "lamp": (5.5, 30.0)}
FRAC_SAMPLES = (0.04, 0.3, 0.55, 0.8, 0.96)
WALL_KINDS = ("wall", "hedge", "fence")  # props with `length`, `rot`, optional `closed`


def _v(a, b):
    return [x - y for x, y in zip(a, b)]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _unit(a):
    n = math.sqrt(_dot(a, a)) or 1.0
    return [x / n for x in a]


def line_of(s):
    a = s.get("at", {})
    return s["line"] if "line" in s else a.get("line", 0)


def prop_map(B):
    """Props by id. On mountain ground every prop also gets its real height, and trains on a path their start and end points."""
    props = {P.get("id", f"{P['kind']}{i}"): P for i, P in enumerate(B.get("props", []))}
    if (B.get("ground") or {}).get("kind") != "mountains" and not any(P.get("kind") == "railpath" for P in props.values()):
        return props
    import terrain
    T = terrain.Terrain(B.get("ground"), B.get("props", []))
    out = {}
    for i, P in props.items():
        P = dict(P)
        if P["kind"] == "railpath" and i in T.paths:
            P["pos"], P["look_h"] = list(T.paths[i]["centre"]), 0.0
        elif P.get("path") in T.paths:
            path = T.paths[P["path"]]
            if P.get("run"):
                P["pos"], P["move"] = list(terrain.train_pos(P, path, 0)), {"to": list(terrain.train_pos(P, path, 1)), "from": P["run"].get("from"), "until": P["run"].get("until")}
            else:
                P["pos"] = list(terrain.at(path["legs"][int(P.get("leg", 0))], float(P.get("d", 40)))[0])
        elif len(P.get("pos", [0, 0])) < 3:
            x, y = P.get("pos", [0, 0])
            P["pos"] = [x, y, T.height(x, y) if T.on else 0.0]
        out[i] = P
    return out


def cam_pose(sh, f, props):
    """Same maths as engine.py's shot loop (orbit, dolly, static, fly, follow), without easing."""
    kind = sh.get("cam", "orbit")
    dist, hgt = float(sh.get("dist", 30)), float(sh.get("height", 8))
    t = sh.get("target")
    if isinstance(t, str):
        P = props[t]
        pos = P.get("pos", [0, 0])
        mv = P.get("move")
        if mv and kind == "follow":
            to = mv["to"]
            pos = [a + (b - a) * f for a, b in zip(pos, to)]
        look = [pos[0], pos[1], (pos[2] if len(pos) > 2 else 0.0) + float(P.get("look_h", 3))]
    else:
        look = list(t if t is not None else [0, 0, 3])
        if len(look) == 2:
            look.append(2.0)
    a0 = sh.get("angle", [200, 250] if kind == "orbit" else [250])
    if kind == "orbit":
        ang = math.radians(a0[0] + (a0[1] - a0[0]) * f)
        loc = [look[0] + math.cos(ang) * dist, look[1] + math.sin(ang) * dist, look[2] + hgt]
    elif kind == "fly":
        pts = sh["points"]
        g = f * (len(pts) - 1)
        k = min(len(pts) - 2, int(g))
        loc = [pts[k][i] + (pts[k + 1][i] - pts[k][i]) * (g - k) for i in range(3)]
    else:  # dolly, static, follow
        ang = math.radians(a0[0] if isinstance(a0, list) else a0)
        d = dist * (1.0 - 0.45 * f) if kind == "dolly" and sh.get("in", True) else (dist * (0.55 + 0.45 * f) if kind == "dolly" else dist)
        loc = [look[0] + math.cos(ang) * d, look[1] + math.sin(ang) * d, look[2] + hgt]
    loc[2] = max(loc[2], 1.5)
    return loc, look


def project(loc, look, p, lens, landscape=False):
    fwd = _unit(_v(look, loc))
    right = _unit(_cross(fwd, [0, 0, 1]))
    up = _cross(right, fwd)
    v = _v(p, loc)
    z = _dot(v, fwd)
    if z <= 0.05:
        return None
    if landscape:  # 16:9 (long form): the 36 mm sensor spans the longer, horizontal side
        th = 18.0 / lens
        tv = th * 9 / 16
    else:  # portrait frame: the 36 mm sensor width spans the longer side
        tv = 18.0 / lens
        th = tv * 9 / 16
    return _dot(v, right) / z / th, _dot(v, up) / z / tv, z, tv


def subject_ids(sh, props, line):
    s = sh.get("subject")
    if s:
        return [s] if isinstance(s, str) else list(s)
    return [k for k, P in props.items() if isinstance(P.get("show"), dict) and P["show"].get("line") == line and P.get("kind") not in ("line",)]


def framing(spec, errs):
    B = spec["blender"]
    props = prop_map(B)
    lens = float(B.get("lens", 30))
    shots = sorted(B.get("shots", []), key=line_of)
    for sh in shots:
        if sh.get("cam") in ("map", "painted"):
            continue
        ln = line_of(sh)
        ids = subject_ids(sh, props, ln)
        if not ids:
            errs.append(f"shot at line {ln}: no `subject` (the prop the line is about); a shot must show its subject, not scenery")
            continue
        bad = [i for i in ids if i not in props]
        if bad:
            errs.append(f"shot at line {ln}: subject {bad} is not a prop id")
            continue
        late = [i for i in ids if (props[i].get("show") or {}).get("line", 0) > ln or (props[i].get("hide") or {}).get("line", 10 ** 6) <= ln]
        ids = [i for i in ids if i not in late]
        if not ids:
            errs.append(f"shot at line {ln}: its subject {late} is not on screen at that line (show/hide lines)")
            continue
        for f in FRAC_SAMPLES:
            loc, look = cam_pose(sh, f, props)
            ok = False
            why = []
            for i in ids:
                P = props[i]
                hh, rad = SIZE.get(P["kind"], (3.0, 4.0))
                sc = float(P.get("scale", 1.0))
                pos = P.get("pos", [0, 0])
                z = pos[2] if len(pos) > 2 else 0.0
                if sh.get("cam") == "follow" and sh.get("target") == i and P.get("move"):
                    pos = [look[0], look[1]]
                    z = look[2] - float(P.get("look_h", 3))  # a follow camera keeps the moving subject centred (the static pos would be wrong mid-move)
                if P["kind"] == "vapour":
                    z += float(P.get("rise", 5.0)) / 2
                    rad = float(P.get("rad", 3.0)) + 1.0
                    sc = 1.0
                pr = project(loc, look, [pos[0], pos[1], z + hh * sc], lens, bool(B.get("aspect") in ("16:9", "landscape")))
                if pr is None:
                    why.append(f"{i}: behind the camera")
                    continue
                x, y, depth, tv = pr
                frac = (rad * sc * 2 / depth) / (2 * tv)  # object height as a share of the frame height
                if abs(x) > 0.92 or abs(y) > 0.92:
                    why.append(f"{i}: off screen (x {x:+.2f}, y {y:+.2f})")
                elif frac < 0.10:
                    why.append(f"{i}: too small ({frac * 100:.0f}% of the frame height)")
                else:
                    ok = True
                    break
            if not ok:
                errs.append(f"shot at line {ln}, {int(f * 100)}% through: subject not in frame ({'; '.join(why)}); only scenery shows. Fix target/dist/height/angle")
                break


# ---------------------------------------------------------------- shot plan (Dec 28 2026)
PLAN_FROM = "2026-12-29"  # specs dated on or after this MUST carry a plan per 3D shot; earlier ones only get warnings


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


def shot_spans(spec, timing, visible=True):
    """(shot, start s, end s) as engine.py cuts them. visible=True clips a shot at the end of the last Blender line it covers: in a
    mixed reel the lines after that show studio scenes, so the 3D shot is not seen there (and its props may already be gone)."""
    B = spec["blender"]
    shots = sorted(B.get("shots", []), key=line_of)
    end = timing.get("duration") or timing["lines"][-1]["end"] + 1.0
    out = []
    for i, s in enumerate(shots):
        at = s.get("at", {"line": line_of(s)})
        t0 = 0.0 if i == 0 else _when(timing, at) - 0.05
        nxt = shots[i + 1] if i + 1 < len(shots) else None
        t1 = (_when(timing, nxt.get("at", {"line": line_of(nxt)})) - 0.125) if nxt else end
        if visible and not B.get("pure"):
            bl = mixed_scenes(spec)
            k = line_of(s)
            while k + 1 in bl and (not nxt or k + 1 < line_of(nxt)):
                k += 1
            t1 = min(t1, timing["lines"][k]["end"])
        out.append((s, t0, t1))
    return out


def plan_problems(spec, path="", timing=None):
    """The shot plan: for every 3D shot the exact scene, the camera path and what changes, plus three mechanical checks.
    Returns (errors, warnings); older specs only get warnings."""
    import re
    m = re.search(r"(20\d\d-\d\d-\d\d)", str(path))
    import claims
    # an undated file is a new reel, not an old one: until Jan 1 2027 it only got warnings, which is how the first Ghum reel got through
    strict = (m.group(1) >= PLAN_FROM) if m else not any(k in str(path) for k in claims.LEGACY)
    B = spec.get("blender") or {}
    if B.get("legacy_scene"):
        return [], []
    if timing is None:
        import visual_check
        timing = visual_check.estimate_timing(spec)
    props = prop_map(B)
    msgs = []
    for sh, t0, t1 in shot_spans(spec, timing):
        if sh.get("cam") in ("map", "painted"):
            continue
        ln = line_of(sh)
        if ln in (sh.get("plan_skip") or []) or ln in (spec.get("shot_skip") or []):
            continue
        tag = f"shot at line {ln}"
        pl = sh.get("plan") or {}
        for k, mn, what in (("scene", 25, "what is built and where (prop ids, positions), subject complete and in frame"),
                            ("camera", 10, "the camera path: start, end, why it moves"),
                            ("change", 15, "what changes on screen during the shot, and when"),
                            ("complete", 10, "how the subject is complete in frame (nothing still being built or cut off)"),
                            ("reads_as", 20, "why this prop, seen like this, reads as what the line says (what a viewer sees and recognises)")):
            if len(str(pl.get(k) or "").strip()) < mn:
                msgs.append(f"{tag}: `plan.{k}` missing or too short: state {what}")
        cam = sh.get("cam", "orbit")
        ids = [i for i in subject_ids(sh, props, ln) if i in props]
        # 1. orbit around nothing: the point the camera circles/looks at must be on the subject
        t = sh.get("target")
        if ids and not isinstance(t, str):
            look = list(t if t is not None else [0, 0, 3])
            pts = [(props[i].get("pos", [0, 0]), SIZE.get(props[i]["kind"], (3.0, 4.0))[1] * float(props[i].get("scale", 1.0))) for i in ids]
            cx, cy = sum(p[0][0] for p in pts) / len(pts), sum(p[0][1] for p in pts) / len(pts)
            reach = max(math.hypot(p[0][0] - cx, p[0][1] - cy) + p[1] for p in pts)  # circle around all subjects of the shot
            best = math.hypot(look[0] - cx, look[1] - cy) - reach
            if best is not None and best > 6.0:
                msgs.append(f"{tag}: the camera {'circles' if cam == 'orbit' else 'looks at'} {look[:2]}, {best:.0f} units from the subject {ids}: orbit around nothing. Set `target` to the subject")
        # 2. something must change on screen
        a0 = sh.get("angle", [200, 250] if cam == "orbit" else [250])
        moving = cam in ("dolly", "fly", "follow") or (cam == "orbit" and isinstance(a0, list) and len(a0) > 1 and abs(a0[1] - a0[0]) >= 25)
        events = False
        _, look_mid = cam_pose(sh, 0.5, props)
        for i, P in props.items():
            if math.hypot(P.get("pos", [0, 0])[0] - look_mid[0], P.get("pos", [0, 0])[1] - look_mid[1]) > 45 and i not in ids:
                continue  # too far from what the camera looks at to be seen in this shot
            for key in ("show", "hide", "crack", "pop", "point", "walls_at"):
                v = P.get(key)
                if isinstance(v, dict) and t0 - 0.2 <= _when(timing, v) <= t1:
                    events = True
            # props that animate on their own while visible (wisps, rain, hopping seeds, a pan on a flame)
            live = P["kind"] in ("vapour", "rain") or (P["kind"] == "seeds" and P.get("hot", True)) or (P["kind"] == "pan" and P.get("flame"))
            shown = _when(timing, P["show"]) if isinstance(P.get("show"), dict) else 0.0
            gone = _when(timing, P["hide"]) if isinstance(P.get("hide"), dict) else 9e9
            if live and shown < t1 and gone > t0:
                events = True
            mv = P.get("move")
            mv_from = _when(timing, mv.get("from")) if mv and mv.get("from") else 0.0
            mv_until = _when(timing, mv["until"], True) if mv and mv.get("until") else 9e9  # no `until`: moves to the end
            if mv and mv_from < t1 and mv_until > t0:
                events = True
        if not moving and not events and (t1 - t0) > 2.5:
            msgs.append(f"{tag}: nothing changes on screen for {t1 - t0:.0f} s (static camera, no prop appears, moves or reacts): add a camera move or a change")
        # 3. the subject must be finished before the camera sits on it
        for i in ids:
            P = props[i]
            grow = P.get("grow")
            if grow is None and P["kind"] == "line":
                grow = 1.5
            if grow is not None:
                done = _when(timing, P.get("show")) + float(grow)
                if done > t0 + 0.5 * (t1 - t0):
                    msgs.append(f"{tag}: subject {i} is still building until {done:.1f} s but the shot runs {t0:.1f}-{t1:.1f} s; the camera would show an unfinished {P['kind']}. Shorten `grow` or show it earlier")
    # same subject in 3+ consecutive 3D shots: the picture stops telling anything new
    seq = [(line_of(sh), frozenset(i for i in subject_ids(sh, props, line_of(sh)) if i in props)) for sh, _, _ in shot_spans(spec, timing)
           if sh.get("cam") not in ("map", "painted") and line_of(sh) not in (spec.get("shot_skip") or [])]
    for k in range(2, len(seq)):
        if seq[k][1] and seq[k][1] == seq[k - 1][1] == seq[k - 2][1]:
            msgs.append(f"shots at lines {seq[k - 2][0]}, {seq[k - 1][0]}, {seq[k][0]} all show {sorted(seq[k][1])}: the same subject fills 3 shots in a row; show another aspect or cut to another treatment")
    # wall / hedge / fence: an open end in view reads as unfinished. Ends must be out of frame, or the ring `closed`.
    for sh, t0, t1 in shot_spans(spec, timing):
        if sh.get("cam") in ("map", "painted") or line_of(sh) in (spec.get("shot_skip") or []):
            continue
        for i, P in props.items():
            if P.get("kind") not in WALL_KINDS or P.get("closed"):
                continue
            ln_ = float(P.get("length", P.get("len", 20.0)))
            rot = math.radians(float(P.get("rot", 0)))
            pos = P.get("pos", [0, 0])
            ends = [[pos[0] + math.cos(rot) * ln_ / 2 * sg, pos[1] + math.sin(rot) * ln_ / 2 * sg, 0.0] for sg in (-1, 1)]
            if i not in subject_ids(sh, props, line_of(sh)):
                continue
            for f in FRAC_SAMPLES:
                loc, look = cam_pose(sh, f, props)
                seen = []
                for e in ends:
                    pr = project(loc, look, e, float(B.get("lens", 30)), bool(B.get("aspect") in ("16:9", "landscape")))
                    if pr and abs(pr[0]) < 0.95 and abs(pr[1]) < 0.95:
                        seen.append(e)
                if seen:
                    msgs.append(f"shot at line {line_of(sh)}: an open end of {P['kind']} {i} is in frame at {int(f * 100)}%: it reads as unfinished. Move the camera so both ends are out of frame, or set `closed: true` on a ring")
                    break

    msgs += grounding_problems(spec, props, timing, path)
    return (msgs, []) if strict else ([], msgs)


# ---------------------------------------------------------------- grounding rules (Jan 1 2027, from the bullet-train test reel)
# Vishnu: "no geographical intelligence", "walls should be built up in order", "beneath the sea lacks visual perfection". Rules, not fixes:
#   place   a line that names a place must be drawn with something that says that place near what the camera looks at
#   order   a feature the narration introduces ("tall walls on both sides") must not already be on screen before that line
#   under   "beneath / under the sea / underground" is drawn as a cutaway (kind `section`), never the surface
FEATURES = [  # (narration words, prop kind, the param that times its build-up, what it is)
    (("wall", "walls", "barrier", "barriers"), "viaduct", "walls_at", "noise walls"),
]
UNDER_WORDS = ("beneath the sea", "under the sea", "beneath the water", "under the water", "underwater", "under the river", "beneath the river",
               "under the creek", "beneath the creek", "under the ground", "beneath the ground", "underground")
CUE_KINDS = ("skyline", "sign", "station", "building", "house", "tower")


def _say(spec, i):
    import re
    L = spec.get("lines") or []
    t = L[i] if i < len(L) else ""
    t = t if isinstance(t, str) else (t.get("say") or t.get("text") or "")
    return re.sub(r"\{([^|}]*)\|[^}]*\}", r"\1", t)


def grounding_problems(spec, props, timing, path=""):
    import re
    B = spec.get("blender") or {}
    out = []
    shots = [(sh, t0, t1) for sh, t0, t1 in shot_spans(spec, timing) if sh.get("cam") not in ("map", "painted")]
    import claims
    by_claims = claims.applies(spec, path)   # newer specs: claims.py checks that each name is really in view (a sign near by is not enough)
    places = [k for k in (B.get("emph") or {}) if k[:1].isupper() and k.lower() not in ("quiz",) and "." not in k]
    for sh, t0, t1 in shots:
        ln = line_of(sh)
        text = _say(spec, ln)
        ids = [i for i in subject_ids(sh, props, ln) if i in props]
        _, look = cam_pose(sh, 0.5, props)
        # place: a line that names places needs a cue prop for at least one of them near the look point (id or sign text carries the name)
        named = [] if by_claims else [pl for pl in places if re.search(r"\b" + re.escape(pl) + r"\b", text)]
        if named:
            def cue(i, P, pl):
                name = (str(P.get("id", i)) + " " + str(P.get("text", ""))).lower()
                return pl.lower() in name and P.get("kind") in CUE_KINDS + ("tunnel", "water", "section")
            near = [i for i, P in props.items() for pl in named if cue(i, P, pl)
                    and math.hypot(P.get("pos", [0, 0])[0] - look[0], P.get("pos", [0, 0])[1] - look[1]) < 260]
            if not near:
                out.append(f"shot at line {ln}: the line names {', '.join(named)} but nothing in or near the frame says so (no prop whose id/sign text contains "
                           f"{' or '.join(repr(n.lower()) for n in named)} within 260 units of what the camera looks at). Add a skyline/sign/landmark prop for the place so the viewer knows where this is")
        # under: underwater / underground claims need the cutaway
    for ln in sorted({line_of(sh) for sh, _, _ in shots}):
        text = _say(spec, ln).lower()
        if any(w in text for w in UNDER_WORDS) and not any(props[i]["kind"] == "section" for sh, _, _ in shots if line_of(sh) == ln
                                                           for i in subject_ids(sh, props, ln) if i in props):
            out.append(f"line {ln} says '{text[:60]}...': going under the sea/water/ground must be drawn as a cutaway (a shot whose subject is a `section` prop: water above, seabed layers, the bore cut open), not a view of the surface")
    # order: a feature introduced by the narration at line N must not be on screen before line N
    for words, kind, param, label in FEATURES:
        first = next((k for k in range(len(timing["lines"])) if any(re.search(r"\b" + w + r"\b", _say(spec, k).lower()) for w in words)), None)
        if first is None:
            continue
        for i, P in props.items():
            if P.get("kind") != kind:
                continue
            at = P.get(param)
            if not at and P.get("barriers", True) and first > 0:
                out.append(f"{label} are introduced at line {first} but {kind} {i} shows them from the first frame: set `{param}` to the word that introduces them so the viewer sees the open {kind} first and the {label} added as they are named")
            elif at and _when(timing, at) < _when(timing, {"line": first}) - 0.5:
                out.append(f"{label} on {kind} {i} are built at {_when(timing, at):.1f} s, before the line that introduces them (line {first}); build them at the spoken word")
    return out


def mixed_scenes(spec):
    n = len(spec["lines"])
    sc = sorted(spec.get("scenes") or [], key=lambda s: s.get("from_line", 0))
    blender_lines = set()
    for i, s in enumerate(sc):
        a = int(s.get("from_line", 0))
        b = int(sc[i + 1].get("from_line", n)) if i + 1 < len(sc) else n
        if s.get("bg") == "blender":
            blender_lines |= set(range(a, b))
    return blender_lines


def run(path, date_path=None):
    d = json.load(open(path, encoding="utf-8"))
    B = d.get("blender") or {}
    shots = B.get("shots", [])
    n = len(d["lines"])
    errs, warns = [], []
    pure = bool(B.get("pure"))
    bl = mixed_scenes(d)
    legacy = bool(B.get("legacy_scene"))
    if pure:
        if not str(B.get("pure_reason") or "").strip():
            errs.append("pure Blender reel needs `blender.pure_reason`: why 3D alone is the right fit (mixed reels use `bg: blender` scenes)")
        if bl:
            errs.append("`blender.pure` and `bg: blender` scenes cannot be mixed in one spec")
    elif not bl:
        errs.append("no scene has `\"bg\": \"blender\"` and the reel is not declared `blender.pure`: nothing would show the 3D scene")
    kinds = [("map" if s.get("cam") == "map" else "painted" if s.get("cam") == "painted" else "3d") for s in shots]
    shots_s = sorted(shots, key=line_of)
    if pure:
        span = {}
        for i, s in enumerate(shots_s):
            b = line_of(shots_s[i + 1]) if i + 1 < len(shots_s) else n
            span[i] = max(1, b - line_of(s))
        tot = sum(span.values()) or 1
        ks = [("map" if s.get("cam") == "map" else "painted" if s.get("cam") == "painted" else "3d") for s in shots_s]
        share3 = sum(span[i] for i, k in enumerate(ks) if k == "3d") / tot
        print(f"{n} lines, {len(shots)} shots, 3D share {share3:.0%} (pure Blender reel)")
        if share3 < 0.60:
            errs.append("pure Blender reel: under 60% of the reel is real 3D shots; make it a mixed reel")
        for k in ("map", "painted"):
            f = sum(span[i] for i, kk in enumerate(ks) if kk == k) / tot
            if f > 0.40:
                errs.append(f"{k} fills {f:.0%} of the reel (max 40%)")
        for i, k in enumerate(ks):
            if k != "3d":
                if (ks[i + 1] if i + 1 < len(ks) else None) != "3d":
                    errs.append(f"shot {i} ({k}) is not followed by a 3D shot")
                if i > 0 and ks[i - 1] != "3d":
                    errs.append(f"shot {i} ({k}) follows another non-3D shot")
    else:
        covered = set()
        for i, s in enumerate(shots_s):
            a = line_of(s)
            if a not in bl:
                errs.append(f"shot at line {a} is not on a `bg: blender` scene, so it would never be rendered or seen")
            covered.add(a)
        for ln in sorted(bl):
            if not any(line_of(s) <= ln for s in shots_s):
                errs.append(f"line {ln} is on a Blender scene but no shot starts at or before it")
        starts = sorted(bl)
        for ln in starts:
            if ln not in covered and (ln - 1) not in bl:
                errs.append(f"the Blender scene starting at line {ln} has no shot of its own (the previous shot would be reused from a different place)")
        print(f"{n} lines, {len(shots)} shots on {len(bl)} Blender lines (mixed reel)")
    if legacy:
        warns.append("legacy hand-built scene (scene.py): subject-in-frame check skipped")
    else:
        framing(d, errs)
        pe, pw = plan_problems(d, date_path or path)
        errs += pe
        warns += pw
        import claims
        errs += claims.problems(d, date_path or path)
    for c in B.get("cards", []):
        if c.get("kind") not in ("title", "stat", "route", "none", None):
            warns.append(f"unknown card kind {c.get('kind')}")
    return errs, warns


if __name__ == "__main__":
    errs, warns = run(sys.argv[1])
    for w in warns:
        print("warn:", w)
    for e in errs:
        print("ERROR:", e)
    print("blender check:", "FAILED" if errs else "ok")
    sys.exit(1 if errs else 0)
