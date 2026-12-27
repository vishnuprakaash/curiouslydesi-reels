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
    errors += overlap_problems(spec) + reveal_problems(spec) + count_problems(spec)   # animation vs hook / headline / caption zones, for every renderer
    # fit, not a quota: every line says WHY its treatment explains it (a chart where there is a number to compare, a map where the point
    # is a place, 3D where it is a physical thing happening). A line best told in pure Blender is fine; nothing forces a style.
    for i, a in sorted(audit.items(), key=lambda x: str(x[0])):
        if len(str(a.get("why", "")).strip()) < 15:
            errors.append(f"fit check: `_visual_audit` line {i} has no `why` (15+ characters: what this treatment explains that another would not)")
    if len(audit) < len(spec.get("lines") or spec.get("script") or []):
        errors.append("fit check: `_visual_audit` must have one entry per line")
    return errors




REVEAL_MAX_S = 2.0   # a studio scene must show something this soon after it starts (Vishnu, Dec 27: empty blue gaps before the picture appears)


def reveal_problems(spec):
    """Studio scenes: every `at` word must be one the narrator actually says in that scene (written numbers like 2,000 are spoken as
    "two thousand", so they never match), and the first reveal may not come later than REVEAL_MAX_S after the scene starts."""
    import copy, visual_check
    sp = copy.deepcopy(spec)
    sp["lines"] = [visual_check._spoken(x) if hasattr(visual_check, "_spoken") else x for x in spec["lines"]]
    L = visual_check.estimate_timing(sp)["lines"]
    sc = sorted(spec.get("scenes", []), key=lambda x: x.get("from_line", 0))
    errs = []
    for i, s in enumerate(sc):
        st = s.get("studio")
        if not st:
            continue
        a = int(s.get("from_line", 0))
        b = int(sc[i + 1].get("from_line", len(L))) if i + 1 < len(sc) else len(L)
        ats = []

        def walk(o):
            if isinstance(o, dict):
                if isinstance(o.get("at"), str):
                    ats.append(o["at"])
                for v in o.values():
                    walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
        walk(st)
        t0 = L[a]["start"]
        times = []
        for at in ats:
            k = at.lower().split()[0].strip(".,?!")
            hit = next((w["start"] for j in range(a, b) for w in L[j]["words"] if w["w"].lower().strip(".,?!").startswith(k)), None)
            if hit is None:
                errs.append(f"reveal check: studio scene at line {a} waits for the word {at!r}, which is not spoken in its lines (numbers are spoken in words, e.g. 2,000 is 'thousand')")
            else:
                times.append(hit - t0)
        if times and min(times) > REVEAL_MAX_S:
            errs.append(f"reveal check: studio scene at line {a} ({st.get('kind')}) shows nothing for {min(times):.1f}s after it starts (max {REVEAL_MAX_S}s); trigger its first item on an earlier word")
    return errs



# ---------------------------------------------------------------- counts: a drawn number must match the narrated number
NUMWORDS = {"a": 1, "an": 1, "one": 1, "single": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}


def count_problems(spec):
    """Picture counts must not contradict the narration: "one spoonful" is drawn as 1 spoon, not the renderer default of 8.
    Applies to chart `picto` items (`n`) and `show` items (`count`). The number is read from the word before the item's `at` word."""
    import re, visual_check
    errs = []
    spoken = [visual_check._spoken(x).lower() for x in spec["lines"]]
    sc = sorted(spec.get("scenes", []), key=lambda x: x.get("from_line", 0))
    for i, s in enumerate(sc):
        a = int(s.get("from_line", 0))
        b = int(sc[i + 1].get("from_line", len(spoken))) if i + 1 < len(sc) else len(spoken)
        text = " ".join(spoken[a:b])
        toks = re.findall(r"[a-z0-9,.']+", text)
        items = []
        st = s.get("studio") or {}
        if st.get("kind") == "chart" and st.get("type") == "picto":
            items += [(it, "n") for it in st.get("items", [])]
        items += [(it, "count") for it in (s.get("show") or [])]
        for it, key in items:
            disp = re.match(r"\s*(\d+)\b", str(it.get("display") or ""))
            if key == "n" and disp and int(disp.group(1)) <= 10 and it.get("n") != int(disp.group(1)):
                errs.append(f"count check: line {a} picto item {str(it.get('display'))!r} shows the number {disp.group(1)} but draws n={it.get('n')}; set n: {disp.group(1)}")
            at = str(it.get("at") or "").lower().split()[:1]
            if not at:
                continue
            k = at[0].strip(".,?!")
            idx = next((j for j, t in enumerate(toks) if t.strip(".,?!").startswith(k)), None)
            if idx is None or idx == 0:
                continue
            prev = toks[idx - 1].strip(".,")
            num = int(prev) if prev.isdigit() else NUMWORDS.get(prev)
            if num is None:
                continue
            drawn = it.get(key)
            if key == "n" and drawn is None:
                errs.append(f"count check: line {a} picto item {str(it.get('display') or it.get('label'))!r} is narrated as {num} ('{prev} {k}') but has no `n`, so the renderer draws its default; set n: {num}")
            elif drawn is not None and int(drawn) != num:
                errs.append(f"count check: line {a} item {str(it.get('display') or it.get('label') or it.get('icon'))!r} draws {drawn} but the narration says {num} ('{prev} {k}')")
            elif key == "count" and drawn is None and num > 1:
                errs.append(f"count check: line {a} `show` item narrated as {num} ('{prev} {k}') has no `count`")
    return errs


# ---------------------------------------------------------------- overlap: animation must not sit on text (renderer independent)
# Text zones per layout, in the renderer's pixel space (portrait 1080x1920). A layout with no entry here fails closed: whoever adds a new
# layout (e.g. the 16:9 long-form) must say where its text lives before anything renders in it.
LAYOUTS = {
    "portrait": {
        "size": (1080, 1920),
        "handle": (0, 120, 1080, 230),            # @curiouslydesi
        "hook": (0, 280, 1080, 740),               # kicker 330, big line 480, small line 660: on screen from 0 to the end of line 0
        "headline": (60, 270, 1020, 450),          # a scene `headline` (390 without a sub line)
        "captions": (60, 1180, 1020, 1450),        # render.py zone 1180-1420, Remotion Captions top 1250 (2 rows of 100 px)
        "show_default_y": 640,
        "content_band": (230, 1180),               # where explainer content lives: below the handle/hook, above the captions
    },
}


def show_box(n, it, y0):
    """Pixel box of one `show` pictogram (mirrors studio/src/Show.tsx: circle R, icon rows, label 58 px under the circle)."""
    cnt = max(1, min(12, int(it.get("count") or 1)))
    big = 70 if cnt > 1 else (120 if n > 2 else 150)
    R = big * 1.9 if cnt > 1 else big * 0.72
    rows = -(-cnt // (min(cnt, 3 if n > 1 else 4)))
    top = y0 - max(R, big * rows / 2) - 12
    bottom = y0 + ((R * 0.75 if cnt > 1 else R) + 58 + 24 if it.get("label") else max(R, big * rows / 2)) + 12
    return top, bottom


def hit(a_top, a_bot, zone):
    return a_top < zone[3] and a_bot > zone[1]


def overlap_problems(spec, timing=None):
    import visual_check
    lay = LAYOUTS.get(spec.get("layout", "portrait"))
    if lay is None:
        return [f"overlap check: no text-zone map for layout {spec.get('layout')!r}; add it to gate.LAYOUTS before rendering in it"]
    timing = timing or visual_check.estimate_timing(spec)
    L = timing["lines"]
    hook_end = (L[1]["start"] if len(L) > 1 else 3.0) + 0.4   # estimated timing is approximate: pad it
    errs = []
    for sc in sorted(spec.get("scenes", []), key=lambda x: x.get("from_line", 0)):
        li = int(sc.get("from_line", 0))
        items = (sc.get("show") or [])[:4]
        y0 = sc.get("show_y", lay["show_default_y"])
        for k, it in enumerate(items):
            top, bot = show_box(len(items), it, y0)
            when = None
            for w in L[min(li, len(L) - 1)]["words"]:
                if it.get("at") and str(w["w"]).lower().strip(".,?!") .startswith(str(it["at"]).lower().split()[0]):
                    when = w["start"]; break
            when = L[min(li, len(L) - 1)]["start"] + 0.3 + k * 0.5 if when is None else when
            if li == 0 and when < hook_end and hit(top, bot, lay["hook"]):
                errs.append(f"overlap: line {li} `show` item {it.get('label') or it.get('icon')} (y {top:.0f}-{bot:.0f}) appears at {when:.1f}s on top of the hook text (y {lay['hook'][1]}-{lay['hook'][3]}, shown until {hook_end:.1f}s); move it with `show_y` or drop it")
            if sc.get("headline") and hit(top, bot, lay["headline"]):
                errs.append(f"overlap: line {li} `show` item sits on the scene headline (y {lay['headline'][1]}-{lay['headline'][3]})")
            if hit(top, bot, lay["captions"]):
                errs.append(f"overlap: line {li} `show` item (y {top:.0f}-{bot:.0f}) reaches the caption zone (y {lay['captions'][1]}+)")
        g = sc.get("graphic") or {}
        if g.get("type") in ("compare", "stat", "icon", "quiz", "list", "bars", "card") and g.get("type") != "quiz":
            gz = (0, 520, 1080, 1100)                 # draw_graphic: centred on GY=800
            if li == 0 and hit(gz[1], gz[3], lay["hook"]):
                errs.append(f"overlap: line 0 graphic {g['type']} sits on the hook text")
            if sc.get("headline") and hit(gz[1], gz[3], lay["headline"]):
                errs.append(f"overlap: line {li} graphic sits on the scene headline")
    return errs



# ---------------------------------------------------------------- QA on the FINISHED video: balance (renderer independent: it only looks at pixels)
def frame_issues(rgb, band, size):
    """rgb: HxWx3 uint8 of one frame. Looks at the content band only. Returns the problems with the explainer picture in it."""
    import numpy as np
    from PIL import Image, ImageFilter
    im = Image.fromarray(rgb)
    w, h = 270, int(270 * size[1] / size[0])
    im = im.resize((w, h))
    a = np.asarray(im).astype(np.float32)
    bg = np.asarray(im.filter(ImageFilter.GaussianBlur(40)).convert("L")).astype(np.float32)
    ink = (np.abs(a.mean(2) - bg) > 40) | ((a.max(2) - a.min(2)) > 90)
    y0, y1 = int(h * band[0] / size[1]), int(h * band[1] / size[1])
    m = ink[y0:y1]
    pct = 100 * m.mean()
    ys, xs = np.nonzero(m)
    out = []
    if pct < 1.0 or len(xs) < 30:
        return [f"empty (only {pct:.1f}% of the content area has any picture)"]
    cx = (xs.min() + xs.max()) / 2 / w
    if abs(cx - 0.5) > 0.15:
        out.append(f"lopsided (the picture hugs the {'left' if cx < 0.5 else 'right'}, centre at {cx:.0%} of the width)")
    if (xs.max() - xs.min()) / w < 0.30 and pct < 4:
        out.append(f"tiny (the picture is {(xs.max() - xs.min()) / w:.0%} of the width with large empty areas)")
    return out


def qa_video(work, spec):
    """Samples each explainer scene (studio, pictograms, cards; not 3D, not map) twice in the finished reel and returns the scenes whose
    frames are empty, lopsided or tiny in BOTH samples. Used by make_reel before the reel can be delivered or posted. Skip lines with `qa_skip`."""
    import subprocess, numpy as np
    lay = LAYOUTS.get(spec.get("layout", "portrait"))
    if lay is None:
        return [f"qa: no layout {spec.get('layout')!r}"]
    tm = json.load(open(os.path.join(work, "timing.json"), encoding="utf-8"))
    L = tm["lines"]
    sc = sorted(spec.get("scenes", []), key=lambda x: x.get("from_line", 0))
    W, H = lay["size"]
    skip = set(spec.get("qa_skip") or [])
    errs = []
    for i, s in enumerate(sc):
        a = int(s.get("from_line", 0))
        if a in skip or s.get("bg") == "blender" or not (s.get("studio") or s.get("graphic") or s.get("show")):
            continue
        t0 = L[min(a, len(L) - 1)]["start"]
        t1 = L[min(int(sc[i + 1]["from_line"]), len(L) - 1)]["start"] if i + 1 < len(sc) else tm["duration"]
        if t1 - t0 < 1.8 or (s.get("graphic") or {}).get("type") in ("quiz", "cta"):
            continue
        bad = []
        for f in (0.5, 0.85):
            t = t0 + f * (t1 - t0)
            raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", os.path.join(work, "reel.mp4"), "-frames:v", "1",
                                  "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
            if len(raw) != W * H * 3:
                continue
            bad.append((t, frame_issues(np.frombuffer(raw, np.uint8).reshape(H, W, 3), lay["content_band"], lay["size"])))
        if len(bad) == 2 and all(b[1] for b in bad):
            errs.append(f"qa: scene at line {a} ({(s.get('studio') or {}).get('kind') or 'card'}), at {bad[0][0]:.1f}s and {bad[1][0]:.1f}s: " + "; ".join(bad[1][1]))
    return errs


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
    import contextlib
    with contextlib.redirect_stdout(sys.stderr):  # the checks print summaries; stdout must carry ONLY the route word
        route, why = decide(sys.argv[1])
    for w in why:
        print(f"gate {route}: {w}", file=sys.stderr)
    if route == "blocked" and "--alert" in sys.argv:
        try:
            alert(sys.argv[1], why)
        except Exception as e:
            print("telegram alert failed:", e, file=sys.stderr)
    print(route)
