"""THE standing-rules gate. One renderer-independent check that runs before ANY render route (Vishnu, Dec 27 2026: "fix things
permanently; tomorrow if I move from blender to something else you will give the same excuse").

  python pipeline/gate.py specs/2026-12-27.json [--alert]     -> prints the route name; reasons on stderr; --alert sends them to Telegram
  routes:  old | film | mixed | pure | blocked            (blocked = nothing renders)

How it stays permanent:
 - The rules work on the SPEC'S SHOT LIST (scenes, studio kinds, maps, `bg`, film segments, blender shots), not on any renderer.
 - Every route needs an ADAPTER (below) that says what each line shows and adds that route's own checks. A spec whose route has no adapter,
   an unknown `"route"` value, or a crash inside the gate all end as `blocked` (fail closed): the render is not started and Telegram is told.
 - reel.yml runs this in its first job and every render job needs it; tests/test_gate.py (run by CI on every PR and push) fails if any workflow runs
   a renderer without calling this gate, or a route exists without an adapter. A new renderer = a new adapter + the gate call, or CI fails.

Common rules (every route): visual_check (studio mix, nothing-new time), place rule (map for place lines), show-what-you-say audit,
named-thing check, mechanism check, style mix. Route rules: film = film_paint.check; mixed/pure = blender3d/check.py (subject in frame...).
"""
import json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "blender3d"))

MECHANISM_Q = re.compile(r"\bhow (does|do|did)\b|mechanism", re.I)
MIX_MAX_SHARE = 0.75


def _spoken(s):
    return re.sub(r"\{([^|}]*)\|([^}]*)\}", r"\2", s)


# ---------------------------------------------------------------- what each route shows (the shot list in one shape)
def _scene_spans(spec):
    n = len(spec["lines"])
    sc = sorted(spec.get("scenes") or [], key=lambda s: s.get("from_line", 0))
    for i, s in enumerate(sc):
        a = int(s.get("from_line", 0))
        b = int(sc[i + 1].get("from_line", n)) if i + 1 < len(sc) else n
        yield s, a, b


def treatments_scenes(spec):
    """Per line: the treatment on screen from the scene list (old style, mixed, pure)."""
    n = len(spec["lines"])
    out = ["text"] * n
    for s, a, b in _scene_spans(spec):
        g = (s.get("graphic") or {}).get("type")
        if s.get("studio"):
            t = "studio"
        elif s.get("bg") == "blender":
            t = "blender"
        elif g and g not in ("stamp", "strike"):
            t = "graphic"
        elif s.get("map"):
            t = "map"
        else:
            t = "map"  # a bare map scene is still the satellite map
        for i in range(a, min(b, n)):
            out[i] = t
    if (spec.get("blender") or {}).get("pure"):
        out = ["blender"] * n
    return out


def treatments_film(spec):
    n = len(spec["lines"])
    segs = (spec.get("film") or {}).get("segments") or []
    out = ["map"] * n
    marks = []
    for s in segs:
        a = s.get("at")
        line = a if isinstance(a, int) else (a or {}).get("line", 0)
        marks.append((int(line), "map" if s.get("image") == "map" else "painted"))
    marks.sort()
    for k, (line, t) in enumerate(marks):
        end = marks[k + 1][0] if k + 1 < len(marks) else n
        for i in range(line, min(end, n)):
            out[i] = t
    return out


# ---------------------------------------------------------------- common rules (renderer independent)
def common_problems(spec, treatments):
    import visual_check, named_check, make_reel
    errors, _ = visual_check.run(spec, quiet=True)
    errors = list(errors)
    errors += make_reel.place_rule(spec) + make_reel.show_rule(spec) + named_check.check(spec)
    # mechanism check: a brief item that asks how it works needs an audit entry saying what visibly happens
    audit = {a.get("line"): a for a in spec.get("_visual_audit") or [] if isinstance(a, dict)}
    for b in spec.get("_visual_brief") or []:
        if isinstance(b, dict) and b.get("done") and MECHANISM_Q.search(str(b.get("question", ""))):
            m = str((audit.get(b.get("line")) or {}).get("mechanism", "")).strip()
            if len(m) < 20:
                errors.append(f"mechanism check: line {b.get('line')} asks \"{b.get('question')}\" but `_visual_audit` has no `mechanism` (what visibly happens, 20+ characters)")
    # style mix: at least two different real treatments, none over 75% of the reel unless the spec states why
    body = [t for t in treatments[1:] if t != "text"] or [t for t in treatments if t != "text"]
    kinds = sorted(set(body))
    reason = str((spec.get("blender") or {}).get("pure_reason") or spec.get("style_reason") or "").strip()
    if body:
        if len(kinds) < 2 and not reason:
            errors.append(f"style mix: the whole reel uses one treatment ({kinds[0]}); mix explainer modes (satellite map, studio scenes, graphics, 3D, paintings) or state `style_reason`")
        share = max(body.count(k) for k in kinds) / len(body)
        if share > MIX_MAX_SHARE and not reason and len(kinds) >= 2:
            top = max(kinds, key=body.count)
            errors.append(f"style mix: {share:.0%} of the lines use {top}; keep every treatment under {MIX_MAX_SHARE:.0%} or state `style_reason`")
    return errors


# ---------------------------------------------------------------- adapters: one per route (what it shows + its own checks)
def adapter_old(spec):
    return treatments_scenes(spec), []


def adapter_film(spec):
    import film_paint
    return treatments_film(spec), film_paint.check(spec)


def adapter_blender(spec):
    import check as blender_check
    # blender3d/check.py takes a path; write nothing: run its logic on the spec
    tmp = os.path.join(ROOT, "out", ".gate_spec.json")
    os.makedirs(os.path.dirname(tmp), exist_ok=True)
    json.dump(spec, open(tmp, "w", encoding="utf-8"))
    errs, _ = blender_check.run(tmp)
    why = list(errs)
    B = spec.get("blender") or {}
    if not B.get("shots") or not (B.get("props") or B.get("legacy_scene")):
        why.append("`blender` block has no props or no shots")
    if not B.get("legacy_scene"):
        known = engine_kinds()
        bad = sorted({p.get("kind") for p in B.get("props", []) if p.get("kind") not in known})
        if bad:
            why.append(f"engine.py cannot build: {bad}")
    return treatments_scenes(spec), why


ADAPTERS = {"old": adapter_old, "film": adapter_film, "mixed": adapter_blender, "pure": adapter_blender}


def engine_kinds():
    src = open(os.path.join(ROOT, "blender3d", "engine.py"), encoding="utf-8").read()
    kinds = set(re.findall(r'"(\w+)":\s*p_\w+', src)) | set(re.findall(r'KINDS\["(\w+)"\]\s*=', src))
    extra = os.path.join(ROOT, "blender3d", "props_extra.py")
    if os.path.exists(extra):
        m = re.search(r"KINDS\.update\(\{(.*?)\}\)", open(extra, encoding="utf-8").read(), re.S)
        kinds |= set(re.findall(r'"(\w+)":', m.group(1))) if m else set()
    return kinds


def resolve_route(spec):
    r = spec.get("route")
    if r:
        return str(r)
    if spec.get("blender"):
        return "pure" if spec["blender"].get("pure") else "mixed"
    if isinstance(spec.get("film"), dict) and spec["film"]:
        return "film"
    return "old"


def validate_basics(spec):
    for k in ("lines", "scenes", "hook"):
        if not spec.get(k):
            return [f"spec is missing '{k}'"]
    return []


def decide(path):
    """-> (route, reasons). Anything that is not a clean pass is `blocked`."""
    try:
        if os.environ.get("REEL_FORCE_FILM") == "1":
            return "film", ["REEL_FORCE_FILM=1"]
        spec = json.load(open(path, encoding="utf-8"))
        bad = validate_basics(spec)
        if bad:
            return "blocked", bad
        route = resolve_route(spec)
        if route not in ADAPTERS:
            return "blocked", [f"no gate adapter for route {route!r}: add one in pipeline/gate.py (ADAPTERS) before any renderer can use it"]
        treat, why = ADAPTERS[route](spec)
        why = list(why) + common_problems(spec, treat)
        if why:
            return "blocked", why
        return route, ["ok"]
    except BaseException as e:  # a crash in the gate is a block, never a pass
        return "blocked", [f"the gate itself failed ({type(e).__name__}: {e}); nothing renders until that is fixed"]


def require(path):
    """Called by every renderer's entry point (make_reel.py, blender3d/engine.py, blender3d/compose.py): refuses to run on a blocked spec,
    so a workflow that forgets the gate step still cannot render. REEL_GATE_EXEMPT="reason" lets a MANUAL look test render a spec that is not
    a reel; tests/test_gate.py allows that variable only in the workflows listed in tests/gate_exempt.json (never reel.yml or post.yml)."""
    if os.environ.get("REEL_GATE_EXEMPT", "").strip():
        print("GATE EXEMPT (manual test, not a reel):", os.environ["REEL_GATE_EXEMPT"], flush=True)
        return
    route, why = decide(path)
    if route == "blocked":
        print("GATE BLOCKED this render:", *["  - " + w for w in why], sep="\n", file=sys.stderr)
        raise SystemExit(3)


def alert(path, why):
    tok = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not tok:
        return
    import deliver
    name = os.path.splitext(os.path.basename(path))[0]
    deliver.call(tok, "sendMessage", {"chat_id": deliver.chat_id(tok), "disable_web_page_preview": True,
                 "text": (f"⛔ Reel {name} NOT rendered: it breaks the standing rules.\n\n" + "\n".join("• " + w for w in why))[:3900]})


if __name__ == "__main__":
    route, why = decide(sys.argv[1])
    for w in why:
        print(f"gate {route}: {w}", file=sys.stderr)
    if route == "blocked" and "--alert" in sys.argv:
        try:
            alert(sys.argv[1], why)
        except Exception as e:
            print("telegram alert failed:", e, file=sys.stderr)
    print(route)
