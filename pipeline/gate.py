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
def _date_of(spec):
    m = re.search(r"(20\d\d-\d\d-\d\d)", str(spec.get("_path", "")))
    return m.group(1) if m else None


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
    errors += cutaway_problems(spec)
    import cinema_rules
    errors += cinema_rules.general_problems(spec, _date_of(spec))    # sound matched to the picture and words, music for the topic (every route)
    errors += overlap_problems(spec) + reveal_problems(spec) + count_problems(spec) + reach_problems(spec, _date_of(spec))   # animation vs hook / headline / caption zones, for every renderer
    # fit, not a quota: every line says WHY its treatment explains it (a chart where there is a number to compare, a map where the point
    # is a place, 3D where it is a physical thing happening). A line best told in pure Blender is fine; nothing forces a style.
    for i, a in sorted(audit.items(), key=lambda x: str(x[0])):
        if len(str(a.get("why", "")).strip()) < 15:
            errors.append(f"fit check: `_visual_audit` line {i} has no `why` (15+ characters: what this treatment explains that another would not)")
    if len(audit) < len(spec.get("lines") or spec.get("script") or []):
        errors.append("fit check: `_visual_audit` must have one entry per line")
    return errors




def cutaway_problems(spec):
    """C++ cutaways (`studio.kind == "cpp"`, cpp3d/): a cutaway is only for a line whose narration the shot literally shows (Vishnu, Dec 31:
    "don't keep in your mind that something from C++ should be added, it should be relevant"). So each one must name a library shot, say WHY
    it fits (`why`), bind the shot's cues to spoken words (checked by reveal_problems like any `at`), and carry a `fallback` studio block so the
    reel still ships if the C++ build or render fails."""
    import cpp_clips
    lib = cpp_clips.library()
    errs = []
    for sc in spec.get("scenes", []):
        st = sc.get("studio") or {}
        if st.get("kind") != "cpp":
            continue
        a = sc.get("from_line", 0)
        if st.get("shot") not in lib:
            errs.append(f"cutaway check: line {a} uses unknown C++ shot {st.get('shot')!r}; library: {sorted(lib)}")
            continue
        if len(str(st.get("why", "")).strip()) < 40:
            errs.append(f"cutaway check: line {a} needs `why` (40+ characters): what the narration says that this shot literally shows")
        fb = st.get("fallback") or {}
        if not fb.get("kind") or fb.get("kind") == "cpp":
            errs.append(f"cutaway check: line {a} needs a `fallback` studio block (a normal kind) for when the C++ render fails")
        names = {c.get("name") for c in st.get("cues") or []}
        bad = sorted(n for n in names if n not in lib[st["shot"]]["cues"])
        if bad:
            errs.append(f"cutaway check: line {a} binds unknown cue(s) {bad} for shot {st['shot']!r}; it understands {lib[st['shot']]['cues']}")
        if not names:
            errs.append(f"cutaway check: line {a} binds no cue to a spoken word, so the shot's action cannot land on the narration")
        if a == 0:
            errs.append("cutaway check: line 0 is the satellite map; open a cutaway later")
    return errs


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



# ---------------------------------------------------------------- script + reach rules (measurable parts of a retention / reach review)
STOP = set("a an the of to in on at is are was were be it its and or for with without that this how why what who does do did your you from by as".split())


def _kw(text):
    return {w for w in re.findall(r"[a-z]{3,}", str(text).lower()) if w not in STOP}


def is_longform(spec):
    """Long-form (16:9, YouTube) episode: `format: landscape|longform` or `longform: true`. Only specs under specs/longform/ may claim it."""
    return str(spec.get("format", "")).lower() in ("landscape", "longform") or bool(spec.get("longform"))


def longform_problems(spec):
    """YouTube long-form replaces the reel rules on length, hook, caption/description, hashtags and cover; every other rule still applies."""
    import visual_check
    errs = plug_problems(spec)
    sp = [visual_check._spoken(x) for x in spec["lines"]]
    if spec.get("_dir") != "longform":
        errs.append("longform: `format: landscape|longform` is only allowed for specs under specs/longform/; a reel must meet the reel rules (120-260 words, 6-word cover, comment-question caption)")
    desc = str(spec.get("caption", spec.get("description", "")))
    if len(desc) < 300:
        errs.append(f"description: {len(desc)} characters; a YouTube description needs 300+ (what the episode covers, the key facts, sources)")
    if not (_kw(desc[:125]) & _kw(spec.get("title", ""))):
        errs.append("description: the first 125 characters (shown before 'show more') must contain the title's topic keywords")
    t = str(spec.get("title", ""))
    if not 30 <= len(t) <= 70:
        errs.append(f"title: {len(t)} characters; a YouTube title is 30-70 (longer is cut off in search and suggested)")
    th = spec.get("thumbnail") or {}
    if not str(th.get("text", "")).strip() or len(str(th["text"]).split()) > 5:
        errs.append("thumbnail: `thumbnail.text` is required and at most 5 words (it must read at phone size next to the title)")
    ch = spec.get("chapters") or []
    if len(ch) < 3 or ch[0].get("line") != 0 or any(not str(c.get("title", "")).strip() for c in ch) or [c.get("line") for c in ch] != sorted(c.get("line", 0) for c in ch):
        errs.append("chapters: YouTube chapters need 3+ entries with titles, the first at line 0, in order")
    tags = spec.get("hashtags") or []
    if not 3 <= len(tags) <= 15 or len(set(x.lower() for x in tags)) != len(tags) or "#curiouslydesi" not in [x.lower() for x in tags]:
        errs.append("hashtags: 3-15 distinct, including #CuriouslyDesi (YouTube ignores all hashtags when there are more than 15)")
    tot = sum(len(x.split()) for x in sp)
    if not 1000 <= tot <= 1600:
        errs.append(f"length: {tot} spoken words (long form 1,000-1,600: about 7-12 minutes at the house pace)")
    return errs


PLUG = re.compile(r"daily\s*-?quiz|https?://|\bwww\.|\b[a-z0-9-]{2,}\.(?:in|com|org|net|io|co|app|gov|edu|ly|me|tv|xyz)\b|\bdot\s+(?:in|com|org|net|io|co)\b|\blink in (?:the )?bio\b", re.I)


def plug_problems(spec):
    """Standing rule (Vishnu, repeated Jan 1 2027): NEVER name DailyQuiz.in or any website / plug in spoken lines, captions, cover, hashtags,
    on-screen text or the comments we post. Scans every string in the spec except `sources` (citations may carry URLs) and `_` notes."""
    errs = []

    def walk(o, path):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "sources" or str(k).startswith("_"):
                    continue
                walk(v, f"{path}.{k}" if path else str(k))
        elif isinstance(o, list):
            for i, v in enumerate(o):
                walk(v, f"{path}[{i}]")
        elif isinstance(o, str):
            m = PLUG.search(o)
            if m:
                errs.append(f"no website / plug: {path} contains {m.group(0)!r}; never name DailyQuiz.in or any site, URL or link-in-bio in lines, captions, cover or on-screen text")
    walk(spec, "")
    return errs


def reach_problems(spec, date=None):
    """What a retention editor can actually measure. Judgement calls (is the hook emotionally strong, does each visual earn its time, is the
    cover irresistible, is the topic interesting) stay with the writer and Vishnu: see DAILY_TASK 'Retention and reach'."""
    import visual_check
    errs = []
    sp = [visual_check._spoken(x) for x in spec["lines"]]
    n = len(sp)
    first = sp[0].split()
    hook = spec.get("hook") or {}
    lf = is_longform(spec)
    if lf:
        errs += longform_problems(spec)
    if len(first) > (16 if lf else 8):
        errs.append(f"hook: line 0 has {len(first)} words; the hook is at most {16 if lf else 8} (spoken first, then the why)")
    style, l0 = str(hook.get("style", "")), sp[0].lower()
    if style == "question" and "?" not in sp[0]:
        errs.append("hook: style is `question` but line 0 is not a question")
    if style == "you" and not re.search(r"\b(you|your|you're)\b", l0):
        errs.append("hook: style is `you` but line 0 never addresses the viewer")
    if style == "myth" and not re.search(r"n't|\bnot\b|\bmyth\b|\bwrong\b|\bnever\b|\bactually\b|\breally\b", l0):
        errs.append("hook: style is `myth` but line 0 does not contradict a belief")
    card = " ".join(str(hook.get(k, "")) for k in ("kicker", "big", "small"))
    for num in re.findall(r"\d[\d,.]*", card):
        if num.replace(",", "") not in " ".join(sp[:2]).replace(",", ""):
            errs.append(f"hook: the card shows {num}, which lines 0-1 never say")
    if not (_kw(card) & _kw(spec.get("title", ""))):
        errs.append("hook: the opening card shares no keyword with the title, so the first 3 seconds do not tell a searcher what this is about")
    if n > 1 and not (sp[1].rstrip().endswith("?") or re.search(r"\b(so|but|here's|that's|because|why|how)\b", sp[1].lower())):
        errs.append("open loop: line 1 must carry the why / open a question right after the hook")
    for i, ln in enumerate(sp):
        w = len(ln.split())
        if w > 22:
            errs.append(f"pacing: line {i} has {w} words (max 22, about 7.5 s on screen); split it so the picture can change")
        if not re.search(r"[.?!,:;]$", ln.strip()):
            errs.append(f"voice: line {i} does not end with punctuation, so the voice will run it into the next line")
    tot = sum(len(x.split()) for x in sp)
    if not lf and not 120 <= tot <= 260:
        errs.append(f"length: {tot} spoken words (120-260: flow over length, but not a stub or a lecture)")
    q = spec.get("quiz") or {}
    if not (q.get("question") and len(q.get("options") or []) >= 3 and isinstance(q.get("answer"), int) and 0 <= q["answer"] < len(q["options"])):
        errs.append("ending: `quiz` needs a question, 3+ options and a valid answer index (a question only; it never names a website)")
    if not re.search(r"comment|quiz|answer|subscribe|next episode|part two|next time", sp[-1].lower()) if lf else not re.search(r"comment|quiz|answer", sp[-1].lower()):
        errs.append("ending: the last line must prompt a comment or the quiz")
    cap = str(spec.get("caption", ""))
    if not lf and not cap.strip().endswith("?"):
        errs.append("caption: must end with a question that drives comments")
    if not lf and not (_kw(cap[:125]) & _kw(spec.get("title", ""))):
        errs.append("caption: the first 125 characters (all that shows before 'more') must contain the topic keywords")
    tags = spec.get("hashtags") or []
    bad_tags = not lf and (not 3 <= len(tags) <= 8 or len(set(t.lower() for t in tags)) != len(tags) or "#curiouslydesi" not in [t.lower() for t in tags])
    if bad_tags:  # (long-form hashtag count is checked in longform_problems: 3-15)
        errs.append("hashtags: 3-8 distinct, including #CuriouslyDesi")
    elif not any((_kw(t.lstrip("#")) & (_kw(spec.get("title", "")) | _kw(spec.get("topic", ""))))
                 or any(k in t.lower() for k in (_kw(spec.get("title", "")) | _kw(spec.get("topic", ""))) if len(k) >= 4)  # #GreatHedgeOfIndia holds "hedge"
                 for t in tags if t.lower() != "#curiouslydesi"):
        errs.append("hashtags: at least one must be the topic itself (a searchable keyword), not only generic tags")
    if len(spec.get("sources") or []) < 2 or not all(x.get("url") for x in spec["sources"]):
        errs.append("sources: at least 2, each with a url (every claim checked in 2 reliable sources)")
    if not str(spec.get("_fact_check_notes", "")).strip():
        errs.append("sources: `_fact_check_notes` missing")
    c = spec.get("cover") or {}
    ct = c.get("text") or " ".join(str(hook.get(k, "")) for k in ("kicker", "big", "small"))
    if not lf and len(ct.split()) > 6:
        errs.append(f"cover: {len(ct.split())} words; a cover reads in 1 second (max 6)")
    if not lf and c.get("highlight") and str(c["highlight"]).lower() not in ct.lower():
        errs.append("cover: `highlight` is not in the cover text")
    for k, v in (spec.get("say") or {}).items():
        if str(v).isascii() and not spec.get("say_latin_ok"):
            errs.append(f"pronunciation: say[{k!r}] = {v!r} is Latin letters; give the name in its own language's script (never an English respelling), or set `say_latin_ok` for a Latin-script language")
    errs += pronunciation_problems(spec)
    rel = spec.get("relevance") or {}
    if rel.get("kind") not in ("evergreen", "seasonal", "news") or len(str(rel.get("why", ""))) < 15:
        errs.append("reach: `relevance` {kind: evergreen|seasonal|news, why, months?} is required: say why people want this NOW")
    elif rel["kind"] == "seasonal" and date and int(date[5:7]) not in rel.get("months", []) and len(str(rel.get("off_season_reason", ""))) < 15:
        errs.append(f"reach: a seasonal topic published out of season (month {int(date[5:7])}) needs `relevance.off_season_reason`; in-season topics get far more search and share")
    return errs


def pronunciation_problems(spec):
    """Dec 31 (Vishnu): every Indian place/local name in the narration needs a native-script respelling in `say` (or pipeline/pronounce.json).
    Fails closed: pipeline/indian_names.json lists the names; a name said without a respelling blocks the reel. `say_skip: [names]` waives one
    with a reason in `_say_skip_why`."""
    import re
    here = os.path.dirname(os.path.abspath(__file__))
    known = json.load(open(os.path.join(here, "indian_names.json"), encoding="utf-8"))["names"]
    lx = json.load(open(os.path.join(here, "pronounce.json"), encoding="utf-8"))
    lx.update(spec.get("say") or {})
    norm = lambda t: re.sub(r"[^a-z0-9 ]", "", t.lower().replace("-", " ")).strip()
    have = {norm(k) for k in lx if not k.startswith("_")}
    skip = {norm(k) for k in spec.get("say_skip") or []}
    if skip and len(str(spec.get("_say_skip_why", ""))) < 15:
        return ["pronunciation: `say_skip` needs `_say_skip_why` (15+ chars)"]
    text = " " + norm(" ".join(re.sub(r"\{([^|}]*)\|[^}]*\}", r"\1", l) for l in spec.get("lines", []))) + " "
    text = re.sub(r"\b(\w+) s\b", r"\1", text)  # possessive 's
    errs = []
    for n in known:
        n = norm(n)
        if f" {n} " in text and n not in have and n not in skip:
            errs.append(f"pronunciation: the narration says {n!r} but `say` has no native-script respelling for it (add it to `say`, in the place's own language script)")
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
        "gutter_end": 1230,                         # Remotion captions start at y 1250: the strip 1190-1230 must hold no picture
        "content_band": (230, 1180),               # where explainer content lives: below the handle/hook, above the captions
    },
}


LAYOUTS["landscape"] = {  # 16:9 long form (Dec 28). CONSERVATIVE default: the long-form thread owns the real numbers and should correct them
    "size": (1920, 1080),
    "handle": (0, 0, 0, 0),
    "hook": (0, 230, 1920, 700),
    "headline": (100, 200, 1820, 360),
    "captions": (160, 880, 1760, 1040),
    "show_default_y": 450,
    "content_band": (140, 880),
}


def layout_name(spec):
    return spec.get("layout") or ("landscape" if is_longform(spec) else "portrait")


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
    lay = LAYOUTS.get(layout_name(spec))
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


def gutter_ink(rgb, lay):
    """% of bright or colourful pixels in the strip between the bottom of the content band and the caption text. That strip is plain
    background in a clean frame; picture content there means it runs into the captions. Absolute thresholds (not a blur comparison, which
    mistakes the glow around caption text for picture)."""
    import numpy as np
    W, H = lay["size"]
    y0, y1 = int(H * (lay["content_band"][1] + 10) / 1920) if H == 1920 else lay["content_band"][1] + 10, lay.get("gutter_end", lay["captions"][1])
    st = rgb[y0:y1].astype(np.int16)
    luma = st.mean(2)
    ink = (luma > 85) | (((st.max(2) - st.min(2)) > 90) & (luma > 55))
    return float(100 * ink.mean())


def motion_problems(gray, rate, label="video", t0=0.0):
    """gray: list of 2-D float arrays sampled `rate` per second from the Blender footage. A run of 5 s or more that is frozen (consecutive
    samples nearly identical) or empty (no detail) is a fail: the viewer watches a still picture or a blank frame."""
    import numpy as np
    errs = []
    need = max(2, int(5 * rate))
    still = empty = 0
    for k in range(len(gray)):
        d = float((np.abs(gray[k] - gray[k - 1]) > 10).mean()) if k else 1.0   # share of changed pixels (small hopping seeds count)
        gy, gx = np.gradient(gray[k])
        det = float(np.hypot(gx, gy).mean())
        still = still + 1 if d < 0.004 else 0
        empty = empty + 1 if det < 0.9 else 0
        if still == need:
            errs.append(f"qa motion: {label} is frozen for 5+ s from {t0 + (k - need + 1) / rate:.0f} s (nothing moves or changes)")
        if empty == need:
            errs.append(f"qa detail: {label} is an empty, detail-free picture for 5+ s from {t0 + (k - need + 1) / rate:.0f} s")
    return errs


LOOK_P5 = 80.0         # washed-out = no dark tones (5th-percentile luma above this, 0-255) AND pale colours (median saturation below LOOK_SAT)
LOOK_SAT = 0.20
LOOK_FLAT = 0.60       # share of the frame within LOOK_FLAT_TOL of its median colour above this = one-colour frame
LOOK_FLAT_TOL = 24
LOOK_NOISE = 1.05      # mean speckle (pixel minus its 3x3 average, on flat areas, 0-255, at 270x480) above this = visible grain
# calibrated Jan 1 2027 on the train reel: Vishnu's phone frame 1.2 (ground 2.3), clean renders 0.2-0.8; first grey-green renders p5 94-111, sat 0.14-0.16


def look_metrics(rgb):
    """rgb: HxWx3 uint8 at about 270x480. -> (p5 luma, median saturation, flat share, grain)."""
    import numpy as np
    a = rgb.astype(np.float32)
    luma = a @ np.array([0.299, 0.587, 0.114], np.float32)
    mx, mn = a.max(2), a.min(2)
    sat = float(np.median(np.where(mx > 0, (mx - mn) / np.maximum(mx, 1), 0)))
    med = np.median(a.reshape(-1, 3), axis=0)
    flat = float((np.abs(a - med).max(2) < LOOK_FLAT_TOL).mean())
    k = np.ones(3, np.float32) / 3
    blur = np.apply_along_axis(lambda r: np.convolve(r, k, "same"), 1, luma)
    blur = np.apply_along_axis(lambda c: np.convolve(c, k, "same"), 0, blur)
    gy, gx = np.gradient(blur)
    calm = (np.abs(gx) + np.abs(gy)) < 1.2
    calm[:2], calm[-2:], calm[:, :2], calm[:, -2:] = False, False, False, False
    noise = float(np.abs(luma - blur)[calm].mean()) if calm.sum() > 400 else 0.0
    return float(np.percentile(luma, 5)), sat, flat, noise


def look_problems(frames, rate, label="video", t0=0.0):
    """frames: list of HxWx3 uint8 sampled `rate` per second from the Blender footage. A run of 1.5 s that is washed-out, one flat colour
    or visibly grainy is a fail (Jan 1 2027, train reel: pale colours, pixel noise, almost-all-green frames)."""
    errs, runs = [], {"washed": 0, "flat": 0, "noise": 0}
    need = max(2, int(1.5 * rate))
    names = {"washed": "washed out (no dark tones, pale colours)", "flat": "one flat colour (nearly the whole frame is the same green/blue/grey)",
             "noise": "grainy (visible pixel noise)"}
    for k, fr in enumerate(frames):
        p5, sat, flat, noise = look_metrics(fr)
        for key, bad in (("washed", p5 > LOOK_P5 and sat < LOOK_SAT), ("flat", flat > LOOK_FLAT), ("noise", noise > LOOK_NOISE)):
            runs[key] = runs[key] + 1 if bad else 0
            if runs[key] == need:
                errs.append(f"qa look: {label} is {names[key]} from {t0 + (k - need + 1) / rate:.1f} s (dark tones p5 {p5:.0f}, saturation {sat:.2f}, flat {flat:.0%}, grain {noise:.2f})")
    return errs


def blender_video_problems(work, spec, timing):
    """Video-level motion and detail pass on the assembled Blender footage (bl_base.mp4), only on the seconds that are actually shown."""
    import subprocess, numpy as np
    path = os.path.join(work, "bl_base.mp4")
    if not os.path.exists(path):
        return []
    w, h, rate = 90, 160, 2
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"fps={rate},scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True).stdout
    n = len(raw) // (w * h)
    if not n:
        return []
    fr = np.frombuffer(raw[: n * w * h], np.uint8).reshape(n, h, w).astype(np.float32)
    cw, ch = 270, 480
    craw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"fps={rate},scale={cw}:{ch}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                          capture_output=True).stdout
    cn = len(craw) // (cw * ch * 3)
    cfr = np.frombuffer(craw[: cn * cw * ch * 3], np.uint8).reshape(cn, ch, cw, 3) if cn else []
    import check as bcheck
    shown = sorted(bcheck.mixed_scenes(spec)) if not (spec.get("blender") or {}).get("pure") else list(range(len(timing["lines"])))
    errs, run = [], []
    for ln in shown + [None]:
        if run and (ln is None or ln != run[-1] + 1):
            a, b = timing["lines"][run[0]]["start"], timing["lines"][run[-1]]["end"]
            seg = [fr[k] for k in range(int(a * rate), min(n, int(b * rate) + 1))]
            if len(seg) > 1:
                errs += motion_problems(seg, rate, f"the 3D footage of lines {run[0]}-{run[-1]}", a)
                errs += look_problems([cfr[k] for k in range(int(a * rate), min(cn, int(b * rate) + 1))], rate,
                                      f"the 3D footage of lines {run[0]}-{run[-1]}", a)
            run = []
        if ln is not None:
            run.append(ln)
    return errs


def qa_video(work, spec):
    """Samples each explainer scene (studio, pictograms, cards; not 3D, not map) twice in the finished reel and returns the scenes whose
    frames are empty, lopsided or tiny in BOTH samples. Used by make_reel before the reel can be delivered or posted. Skip lines with `qa_skip`."""
    import subprocess, numpy as np
    lay = LAYOUTS.get(layout_name(spec))
    if lay is None:
        return [f"qa: no layout {spec.get('layout')!r}"]
    tm = json.load(open(os.path.join(work, "timing.json"), encoding="utf-8"))
    L = tm["lines"]
    sc = sorted(spec.get("scenes", []), key=lambda x: x.get("from_line", 0))
    W, H = lay["size"]
    skip = set(spec.get("qa_skip") or [])
    errs = []
    gaps = [L[k + 1]["start"] - L[k]["end"] for k in range(len(L) - 1)]
    if gaps and sorted(gaps)[len(gaps) // 2] < 0.12:
        errs.append(f"qa voice: the median gap between lines is {sorted(gaps)[len(gaps) // 2]:.2f}s; sentences run into each other (needs a clear pause after every sentence)")
    if gaps and max(gaps) > 1.8:
        errs.append(f"qa voice: a {max(gaps):.1f}s silence between lines (dead air); trim it")
    try:  # Dec 28: voice and picture must be the same length (Great Hedge: pictures drifted 26 s)
        import avsync
        p = avsync.length_problem(avsync.duration(os.path.join(work, "reel.mp4")), tm["duration"], 0.6, 4.0)
        if p:
            errs.append("qa av sync: " + p)
        errs += blender_video_problems(work, spec, tm)
    except Exception as e:
        print("qa av/motion skipped:", e)
    cap_bad = 0
    for tt in [tm["duration"] * f for f in (0.15, 0.3, 0.45, 0.6, 0.75, 0.9)]:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{tt:.2f}", "-i", os.path.join(work, "reel.mp4"), "-frames:v", "1",
                              "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        if len(raw) == W * H * 3:
            fr = np.frombuffer(raw, np.uint8).reshape(H, W, 3)[lay["captions"][1]:lay["captions"][3]]
            luma = fr.astype(np.float32).mean(2)
            bgl = luma[luma < 215]                      # everything that is not the white caption text
            if len(bgl) and np.median(bgl) > 150:
                cap_bad += 1
    if cap_bad >= 2:
        errs.append(f"qa captions: the area behind the captions is too bright in {cap_bad} of 6 samples; white text will not read (darken or move the picture)")
    for i, s in enumerate(sc):
        a = int(s.get("from_line", 0))
        if a in skip or s.get("bg") == "blender" or not (s.get("studio") or s.get("graphic") or s.get("show")):
            continue
        t0 = L[min(a, len(L) - 1)]["start"]
        t1 = L[min(int(sc[i + 1]["from_line"]), len(L) - 1)]["start"] if i + 1 < len(sc) else tm["duration"]
        if t1 - t0 < 1.8 or (s.get("graphic") or {}).get("type") in ("quiz", "cta"):
            continue
        bad, gut = [], []
        for f in (0.5, 0.85):
            t = t0 + f * (t1 - t0)
            raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", os.path.join(work, "reel.mp4"), "-frames:v", "1",
                                  "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
            if len(raw) != W * H * 3:
                continue
            fr_ = np.frombuffer(raw, np.uint8).reshape(H, W, 3)
            gut.append((t, fr_))
            bad.append((t, frame_issues(fr_, lay["content_band"], lay["size"])))
        # Dec 31 (Vishnu: pictures overlap the text): nothing but background may sit in the gutter between the content band and the captions
        for t, raw in gut:
            g = gutter_ink(raw, lay)
            if g > 3.0:
                errs.append(f"qa overlap: scene at line {a} at {t:.1f}s has picture content ({g:.0f}% ink) in the gutter above the captions (y {lay['content_band'][1] + 10}-{lay.get('gutter_end')}); it overlaps the caption text")
                break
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
    errs, _ = blender_check.run(tmp, spec.get("_path"))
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
    for fn in ("props_extra.py", "props_hsr.py", "props_hsr2.py", "props_world.py", "props_structures.py", "props_hill.py"):
        extra = os.path.join(ROOT, "blender3d", fn)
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
        spec["_path"] = os.path.basename(path)
        spec["_dir"] = os.path.basename(os.path.dirname(os.path.abspath(path)))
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
