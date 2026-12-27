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
# subject centre height and radius per prop kind, in prop-scale units (see engine.py / props_extra.py)
SIZE = {"matka": (3.0, 3.2), "vapour": (3.5, 4.0), "jug": (4.0, 3.0), "spoon": (0.8, 2.6), "sun": (0.0, 7.0), "house": (5.0, 8.0),
        "station": (4.0, 30.0), "train": (3.0, 14.0), "tracks": (0.5, 30.0), "tree": (4.0, 4.0), "tower": (10.0, 8.0), "bridge": (10.0, 30.0),
        "coin": (3.0, 3.2), "person": (2.5, 2.2), "car": (1.2, 3.0), "boat": (1.0, 4.0), "building": (6.0, 8.0), "sign": (5.0, 4.0),
        "bars": (4.0, 6.0), "stall": (2.5, 4.0), "vault": (1.5, 2.5), "bags": (0.8, 2.5), "bench": (0.8, 2.5), "arrow": (2.0, 5.0),
        "line": (1.0, 6.0), "rain": (10.0, 14.0), "road": (0.1, 20.0), "water": (0.2, 20.0)}
FRAC_SAMPLES = (0.04, 0.3, 0.55, 0.8, 0.96)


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
    return {P.get("id", f"{P['kind']}{i}"): P for i, P in enumerate(B.get("props", []))}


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
            pos = [pos[0] + (to[0] - pos[0]) * f, pos[1] + (to[1] - pos[1]) * f]
        look = [pos[0], pos[1], float(P.get("look_h", 3))]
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


LANDSCAPE = [False]  # set by framing() from the spec's format: 16:9 long-form frames are wide, not tall


def project(loc, look, p, lens):
    fwd = _unit(_v(look, loc))
    right = _unit(_cross(fwd, [0, 0, 1]))
    up = _cross(right, fwd)
    v = _v(p, loc)
    z = _dot(v, fwd)
    if z <= 0.05:
        return None
    if LANDSCAPE[0]:  # 16:9: the 36 mm sensor width spans the horizontal side
        th = 18.0 / lens
        tv = th * 9 / 16
    else:
        tv = 18.0 / lens  # portrait frame: the 36 mm sensor width spans the longer side
        th = tv * 9 / 16
    return _dot(v, right) / z / th, _dot(v, up) / z / tv, z, tv


def subject_ids(sh, props, line):
    s = sh.get("subject")
    if s:
        return [s] if isinstance(s, str) else list(s)
    return [k for k, P in props.items() if isinstance(P.get("show"), dict) and P["show"].get("line") == line and P.get("kind") not in ("line",)]


def framing(spec, errs):
    B = spec["blender"]
    LANDSCAPE[0] = spec.get("format") == "landscape"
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
                if sh.get("cam") == "follow" and sh.get("target") == i and P.get("move"):
                    pos = [look[0], look[1]]  # a follow shot keeps its moving target centred (cam_pose already tracks it)
                z = pos[2] if len(pos) > 2 else 0.0
                if P["kind"] == "vapour":
                    z += float(P.get("rise", 5.0)) / 2
                    rad = float(P.get("rad", 3.0)) + 1.0
                    sc = 1.0
                pr = project(loc, look, [pos[0], pos[1], z + hh * sc], lens)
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


def run(path):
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
