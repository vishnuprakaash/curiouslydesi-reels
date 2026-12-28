"""Hard check that a reel spec follows the visual rules in spec_guide.md ("Show the crux", variety,
no text-only scenes). Written rules alone were not followed (Vishnu, Dec 17: "for a lot of time you
show nothing, just narration over the map"), so this check BLOCKS a spec that breaks them:

  python pipeline/visual_check.py specs/<date>.json           # report; exit 1 on any failure
  python pipeline/visual_check.py specs/<date>.json timing.json   # same, with real word timings

make_reel.py runs it before the voice is made (so a failing spec costs no TTS quota) and refuses to
render. The daily task must make it pass before pushing.

What counts as "showing something":
- a studio scene (animated, drawn by Remotion) - the whole scene;
- a map/graphic scene: a graphic that moves (number, bars, gauge, clock, equation, icons, compare,
  timeline, quiz) - the whole scene; each map item (place, route, region, zone, sweep ...) for
  REVEAL_HOLD seconds after it appears on its `at` word.
Not counted: the camera gliding over the map, headlines, captions, `stamp`/`strike` (text only).
The hook card (line 0) is exempt.
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import footage  # real footage behind a scene (blender, archival)

# Limits. Each comes from a written rule; the numbers make it measurable.
STUDIO_MIN, STUDIO_MAX = 4, 8        # "4 to 8 studio scenes per reel"
KINDS_MIN = 3                        # "at least 3 different studio kinds"
ICON_CARDS_MAX = 3                   # "icon cards ... at most 3 per reel"
REVEAL_HOLD = 2.5                    # a map item counts as "something new on screen" this long
BARE_MAX_S = 4.0                     # "a new scene or a new reveal every 2-4 seconds"
BARE_SHARE_MAX = 0.15                # share of the reel (after the hook) with nothing new on screen
STUDIO_SHARE_MIN = 0.40              # crux shown animated, not told over the map
TEXT_ONLY_GRAPHICS = {"stamp", "strike"}
ICON_CARDS = {"icons", "compare"}
WORDS_PER_S = 1 / 0.34               # same estimate as preview.py


def _spoken(line):
    return re.sub(r"\{([^|}]*)\|([^}]*)\}", r"\2", line)


def estimate_timing(spec):
    """Fake word timings (as preview.py): ~2.9 words/s, 0.3 s between lines."""
    t, lines = 0.25, []
    for raw in spec["lines"]:
        st, ws = t, []
        for d, sp, tail, pl in re.findall(r"\{([^|}]*)\|([^}]*)\}([^\s{]*)|(\S+)", raw):
            n = len((sp or pl).split())
            ws.append({"w": pl or d + tail, "start": t, "end": t + 0.34 * n - 0.05})
            t += 0.34 * n
        lines.append({"text": raw, "start": st, "end": t, "words": ws})
        t += 0.3
    return {"duration": t, "lines": lines}


def _norm(w):
    return re.sub(r"[^a-z0-9]", "", str(w).lower())


def _word_time(words, word, default):
    if not word:
        return default
    key = _norm(str(word).split()[0]) if str(word).split() else ""
    for w in words:
        n = _norm(w["w"])
        if key and (n == key or (len(key) >= 3 and n.startswith(key))):
            return w["start"]
    return default


def _kinds(st):
    """Studio kinds used by a studio block (a wipe also counts its before/after kinds)."""
    k = st.get("kind", "?")
    if k == "wipe":
        return {"wipe"} | {(st.get(x) or {}).get("kind", "?") for x in ("before", "after")}
    return {k}


def _shot(st):
    """What the viewer sees: kind + framing + the drawn things (labels and arrows don't change the picture)."""
    if st.get("kind") == "wipe":
        return ("wipe", _shot(st.get("before") or {}), _shot(st.get("after") or {}))
    els = sorted(json.dumps({k: v for k, v in e.items() if k not in ("at", "label", "color")}, sort_keys=True)
                 for e in st.get("elements") or [] if e.get("type") not in ("label", "arrow", "level", "measure"))
    return (st.get("kind"), json.dumps(st.get("frame"), sort_keys=True), st.get("sky"), bool(st.get("rain")),
            tuple(els), json.dumps(st.get("grid")), json.dumps(st.get("items")))


def _moves(st):
    """Does the studio scene animate something on a spoken word (not only a text label popping in)?"""
    k = st.get("kind")
    if k == "wipe":
        return True  # the before/after sweep itself is the change
    if k in ("timeline", "pot"):
        return True
    if k in ("iso", "aerial"):
        return any(st.get(x) for x in ("drain_at", "walls_at", "pumps_at", "salt_at", "gate_at"))
    if k == "diorama":
        if (st.get("frame") or {}).get("to"):
            return True
        for e in st.get("elements") or []:
            if e.get("type") in ("label",):
                continue
            if e.get("at") or e.get("to") is not None or e.get("type") in ("pump", "wheel", "boat", "plume", "magma", "slab"):
                return True
        return bool(st.get("rain"))
    return True


def check(spec, timing=None):
    """Returns (errors, report_lines, stats)."""
    tm = timing or estimate_timing(spec)
    L = tm["lines"]
    n = len(L)
    end = tm["duration"]
    errors, rep = [], []
    scenes = sorted(spec.get("scenes") or [], key=lambda s: s.get("from_line", 0))
    spans = []
    for i, s in enumerate(scenes):
        li = max(0, min(n - 1, int(s.get("from_line", 0))))
        nxt = scenes[i + 1].get("from_line", n) if i + 1 < len(scenes) else n
        t0 = L[li]["start"]
        t1 = L[min(int(nxt), n - 1)]["start"] if int(nxt) < n else end
        words = [w for l in L[li:max(li + 1, int(nxt))] for w in l["words"]]
        spans.append((s, li, max(li, int(nxt) - 1), t0, max(t1, t0 + 0.1), words))

    hook_end = L[1]["start"] if n > 1 else 0
    studio = [x for x in spans if x[0].get("studio")]
    # Dec 27: a scene with `"bg": "blender"` has real 3D footage moving behind it. A reel whose spec says `blender.pure` (with a reason)
    # is 3D from start to end: the studio count/kind/share rules are replaced by the 3D rules in blender3d/check.py.
    pure = bool((spec.get("blender") or {}).get("pure"))
    # Dec 27 (Vishnu): explainer styles are never forced. The count/kind/share quotas below only apply to reels that opt into the
    # old studio style (no `blender` block and no `"fit_only": true`). Fit and relevance (below) always apply.
    pure = pure or bool(spec.get("blender")) or bool(spec.get("archival")) or bool(spec.get("fit_only"))
    # 1. how many studio scenes, how many kinds, repeats
    if not pure and not STUDIO_MIN <= len(studio) <= STUDIO_MAX:
        errors.append(f"{len(studio)} studio scenes; the rule is {STUDIO_MIN}-{STUDIO_MAX}")
    kinds = set().union(*[_kinds(x[0]["studio"]) for x in studio]) if studio else set()
    if not pure and len(kinds) < KINDS_MIN:
        errors.append(f"studio kinds used: {sorted(kinds) or 'none'}; the rule is at least {KINDS_MIN}")
    seen = {}
    for s, li, lj, *_ in studio:
        sig = _shot(s["studio"])
        if sig in seen:
            errors.append(f"line {li}: same studio shot as line {seen[sig]} (vary kind, frame, sky or what's drawn)")
        seen.setdefault(sig, li)
        if not _moves(s["studio"]):
            errors.append(f"line {li}: studio scene only pops text labels in; animate the thing the line names "
                          f"(an element with `at`, a water level change, a camera move, *_at on iso/aerial)")
        if s.get("graphic"):
            errors.append(f"line {li}: studio scene also has a graphic (drop one)")
    prev = None
    for s, li, *_ in spans:
        st = s.get("studio")
        if st and prev and prev.get("kind") == st.get("kind") and (prev.get("frame") == st.get("frame")) and st.get("kind") != "wipe":
            errors.append(f"line {li}: same studio kind and framing as the scene right before it")
        prev = st
    cards = [x for x in spans if (x[0].get("graphic") or {}).get("type") in ICON_CARDS]
    if len(cards) > ICON_CARDS_MAX:
        errors.append(f"{len(cards)} icon/compare cards; the rule is at most {ICON_CARDS_MAX}")

    # 2. time with nothing on screen but the map (+ text)
    covered = []  # intervals with a real visual
    for s, li, lj, t0, t1, words in spans:
        g = (s.get("graphic") or {}).get("type")
        if s.get("studio") or footage.kind(s) or pure or (g and g not in TEXT_ONLY_GRAPHICS):
            covered.append((t0, t1))
            continue
        for it in s.get("map") or []:
            ta = _word_time(words, it.get("at"), t0 + 0.35)
            covered.append((ta, min(t1, ta + REVEAL_HOLD)))
    covered.sort()
    bare, cur = [], max(hook_end, 0.0)
    for a, b in covered:
        if a > cur:
            bare.append((cur, a))
        cur = max(cur, b)
    if cur < end:
        bare.append((cur, end))
    bare = [(a, b) for a, b in bare if b - a > 0.05]
    body = max(0.1, end - hook_end)
    bare_total = sum(b - a for a, b in bare)
    studio_total = sum(x[4] - x[3] for x in studio)

    def lines_at(a, b):
        return [i for i, l in enumerate(L) if l["start"] < b and l["end"] > a]

    for a, b in bare:
        if b - a > BARE_MAX_S:
            ls = lines_at(a, b)
            errors.append(f"{b - a:.1f}s with nothing new on screen ({a:.1f}-{b:.1f}s, line(s) {ls}: "
                          f"\"{_spoken(L[ls[0]]['text'])[:60]}\"); max {BARE_MAX_S}s. Show what the line says.")
    if bare_total / body > BARE_SHARE_MAX:
        errors.append(f"{100 * bare_total / body:.0f}% of the reel shows nothing new (map/text only); max {100 * BARE_SHARE_MAX:.0f}%")
    if not pure and studio_total / body < STUDIO_SHARE_MIN:
        errors.append(f"studio scenes fill {100 * studio_total / body:.0f}% of the reel; min {100 * STUDIO_SHARE_MIN:.0f}% "
                      f"(the crux must be shown animated, not told over the map)")

    # per-line report
    for s, li, lj, t0, t1, words in spans:
        g = (s.get("graphic") or {}).get("type")
        what = ("STUDIO " + "+".join(sorted(_kinds(s["studio"])))) if s.get("studio") else \
               ({"blender": "3D (Blender)", "archival": "archival photo"}.get(footage.kind(s)) or ("3D (Blender)" if pure else None)) or \
               (f"graphic {g}" if g and g not in TEXT_ONLY_GRAPHICS else
                (f"map, {len(s.get('map') or [])} item(s)" + (f" + {g} (text)" if g else "")))
        b = sum(max(0, min(t1, y) - max(t0, x)) for x, y in bare)
        rep.append(f"  lines {li:>2}-{lj:<2} {t0:5.1f}-{t1:5.1f}s  {what:<26} {'bare %.1fs' % b if b > 0.05 else ''}")
    stats = {"studio_scenes": len(studio), "kinds": sorted(kinds), "studio_share": round(studio_total / body, 2),
             "bare_share": round(bare_total / body, 2), "longest_bare": round(max([b - a for a, b in bare] or [0]), 1)}
    return errors, rep, stats


def summary(stats):
    return (f"{stats['studio_scenes']} studio scenes ({', '.join(stats['kinds'])}), studio {100 * stats['studio_share']:.0f}% of the reel, "
            f"nothing-new {100 * stats['bare_share']:.0f}%, longest bare stretch {stats['longest_bare']}s")


def run(spec, timing=None, quiet=False):
    errors, rep, stats = check(spec, timing)
    if not quiet:
        print("visual check:", summary(stats))
        print("\n".join(rep))
        for e in errors:
            print("  FAIL:", e)
        print("visual check:", "FAILED" if errors else "ok")
    return errors, stats


if __name__ == "__main__":
    sp = json.load(open(sys.argv[1], encoding="utf-8"))
    tmg = json.load(open(sys.argv[2])) if len(sys.argv) > 2 else None
    errs, _ = run(sp, tmg)
    sys.exit(1 if errs else 0)
