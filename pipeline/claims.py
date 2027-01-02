"""What a line names must be what the camera shows (Jan 1 2027).

The Ghum reel said Himalayan, zigzag, Batasia loop and steam engine over a flat plain with city towers, straight track and a modern train, and every
check passed, because each one read labels: a ground called "hills" (but flat), a sign saying BATASIA LOOP, an audit sentence written by the script
itself. This check works from geometry instead. For every line shown in Blender it takes the time the word is spoken, the camera at that time, and
asks whether a prop that IS that thing is shown, in frame, big enough to read and not behind a hill.

  1. CLAIMS    a word in LEXICON ("zigzag", "loop", "steam engine", "Himalayan", "town"...) needs a matching prop in view. Signs never count.
  2. NAMES     any other proper name in the line needs `_visual_audit[i].draws[name] = prop id | "map" | "terrain"` (and that must be in view), or
               `not_drawn[name]` = why it cannot be shown. An unknown name with neither blocks: the check fails closed.
  3. SETTING   `blender.setting` {place, terrain, architecture, era, evidence} is decided before the scene; terrain, buildings and vehicles must fit it,
               and it must agree with GAZETTEER for places the script names (Darjeeling is mountains and hill town, not plains and towers).
  4. FINISH    the standard render layers are on (scanned textures, instancing, haze, bloom, colour grade), or `layers_skip` says why not.

Limit: an ordinary noun that is not in LEXICON and not listed in `draws` is not caught here; add it to LEXICON when one slips through.
"""
import json, math, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "blender3d"))

RAIL = ("train", "bullet", "steamtrain", "tracks", "railpath", "viaduct", "gauge")
# thing -> (words, what may show it, smallest share of the frame height). "kind:param=value" narrows a kind; "map" = a satellite map shot;
# "slope" = mountain terrain in view; "snow" = the snow range in view.
LEXICON = {
    "zigzag": (r"zig-?zag\w*|switchbacks?|z-reverse\w*", {"railpath:shape=zigzag"}, 0.10),
    "loop": (r"loops?|spirals?", {"railpath:shape=loop"}, 0.08),
    "steam engine": (r"steam (?:engines?|locomotives?|trains?)", {"steamtrain"}, 0.10),
    "bullet train": (r"bullet trains?|high-speed (?:trains?|rail)|shinkansen", {"bullet"}, 0.08),
    "train": (r"trains?|locomotives?", {"train", "bullet", "steamtrain"}, 0.03),
    "railway": (r"railways?|rail lines?|tracks?", set(RAIL), 0.03),
    "station": (r"stations?", {"station", "hillstation", "map"}, 0.08),
    "the Himalaya": (r"himalaya\w*|snow peaks?|snow-capped", {"snow", "map"}, 0.0),
    "hills": (r"mountains?|hills?|hillsides?|slopes?|peaks?|ghats?", {"slope", "snow", "map"}, 0.0),
    "clouds": (r"clouds?", {"cloudsea", "rain"}, 0.0),
    "town": (r"towns?|villages?", {"hilltown", "house", "building", "map"}, 0.03),
    "city": (r"skyscrapers?|high-rises?|skyline", {"skyline"}, 0.08),
    "tea garden": (r"tea (?:gardens?|estates?|bushes|plantations?)", {"teagarden"}, 0.05),
    "river or sea": (r"rivers?|lakes?|seas?|oceans?|creeks?", {"water", "section", "map"}, 0.05),
    "bridge": (r"bridges?", {"bridge", "viaduct", "railpath:shape=loop"}, 0.05),
    "tunnel": (r"tunnels?", {"tunnel", "section"}, 0.05),
    "road": (r"roads?|highways?", {"road", "map"}, 0.03),
    "house": (r"houses?|homes?", {"house", "building", "hilltown"}, 0.05),
    "boat": (r"boats?|ships?|ferries|ferry", {"boat"}, 0.05),
    "fields": (r"fields?|farms?|paddy", {"fields", "teagarden", "map"}, 0.03),
    "cow": (r"cows?|cattle", {"cow"}, 0.05),
}
NOT_A_CLAIM = re.compile(r"sea level|world'?s|in the loop", re.I)     # phrases that only look like one

# the place decides the kit. Places grouped by what they look like; any other place relies on `setting` with `evidence`.
GAZETTEER = {
    "mountains": r"darjeeling|ghum|ghoom|batasia|kurseong|kalimpong|gangtok|sikkim|shimla|manali|kullu|spiti|leh|ladakh|kargil|srinagar|kashmir|mussoorie|nainital|"
                 r"almora|kedarnath|badrinath|tawang|himalaya\w*|ooty|nilgiri\w*|munnar|kodaikanal|coorg|everest|roopkund|dharamshala|dalhousie|matheran|mahabaleshwar",
    "coast": r"goa|kanyakumari|rameswaram|puducherry|lakshadweep|andaman\w*|alappuzha|kuttanad|diu",
    "desert": r"thar|jaisalmer|rann|kutch|bikaner",
}
METRO = r"mumbai|bombay|delhi|bengaluru|bangalore|chennai|madras|kolkata|calcutta|hyderabad|pune|ahmedabad|gurugram|noida|dubai|singapore|new york|london|tokyo|shanghai|hong kong"
TERRAIN_KINDS = {"mountains": ("mountains", "gorge"), "hills": ("mountains", "hills"), "plains": ("plain",), "coast": ("coast", "plain"),
                 "city": ("city", "plain"), "desert": ("plain",), "indoor": ("plain", "city")}
BUILDINGS = {"skyline": ("city",), "station": ("city", "town", "village"), "building": ("city", "town"),
             "hilltown": ("hill town",), "hillstation": ("hill town",), "house": ("town", "village", "hill town", "city")}
STEAM = re.compile(r"\bsteam\b|\bheritage\b|toy train|\b18\d\d\b|\b19[0-4]\d\b", re.I)
FAST = re.compile(r"bullet|high.speed|shinkansen|vande bharat|maglev", re.I)
LAYERS = ("instancing", "pbr", "lights", "fog", "bloom", "volumetric", "grade")   # lights, volumetric added Jan 2 2027 (pipeline/cinema.py)
# reels finished before this rule; everything else, dated or not, is held to it
LEGACY = ("hsr_fastcut", "navapur", "chenab", "coin", "place_test_spec", "mini-3d-test")
FROM = "2027-01-02"


def applies(spec, path=""):
    p = str(path or spec.get("_path") or "")
    if any(k in p for k in LEGACY):
        return False
    m = re.search(r"(20\d\d-\d\d-\d\d)", p)
    return not m or m.group(1) >= FROM


def _shown(s):
    return re.sub(r"\{([^|}]*)\|[^}]*\}", r"\1", s)


def _spoken(s):
    return re.sub(r"\{[^|}]*\|([^}]*)\}", r"\1", s)


class View:
    """The camera and the props at any moment, from the spec alone."""
    def __init__(self, spec, timing):
        import check, terrain
        self.c, self.t, self.B, self.timing = check, terrain, spec["blender"], timing
        self.raw = {P.get("id", f"{P['kind']}{i}"): P for i, P in enumerate(self.B.get("props", []))}
        self.T = terrain.Terrain(self.B.get("ground"), self.B.get("props", []))
        self.props = check.prop_map(self.B)
        self.lens = float(self.B.get("lens", 30))
        self.wide = self.B.get("aspect") in ("16:9", "landscape")
        self.spans = check.shot_spans(spec, timing)

    def shot(self, t):
        for s, a, b in self.spans:
            if a - 0.06 <= t < b + 0.13:
                return s, max(0.0, min(1.0, (t - a) / max(0.01, b - a)))
        return None, 0.0

    def camera(self, s, f, t):
        loc, look = self.c.cam_pose(s, f, self.props)
        tg = s.get("target")
        if s.get("cam") == "follow" and isinstance(tg, str) and self.raw[tg].get("run"):
            p = self.train(tg, t)
            d = [p[0] - look[0], p[1] - look[1], p[2] + float(self.raw[tg].get("look_h", 3)) - look[2]]
            loc, look = [a + b for a, b in zip(loc, d)], [a + b for a, b in zip(look, d)]
        if self.T.on:
            loc[2] = max(loc[2], self.T.height(loc[0], loc[1]) + 1.5)
        return loc, look

    def on(self, P, t):
        a = self.c._when(self.timing, P["show"]) if isinstance(P.get("show"), dict) else -1
        b = self.c._when(self.timing, P["hide"]) if isinstance(P.get("hide"), dict) else 9e9
        return a - 0.1 <= t < b

    def train(self, i, t):
        P = self.raw[i]
        a = self.c._when(self.timing, P["run"].get("from"))
        b = self.c._when(self.timing, P["run"]["until"], True) if P["run"].get("until") else self.timing["duration"]
        return list(self.t.train_pos(P, self.T.paths[P["path"]], (t - a) / max(0.01, b - a)))

    def seen(self, cam, pts, size):
        """Share of the points in frame and not behind a hill; the biggest apparent size (share of frame height) among them."""
        loc, look = cam
        ok, big = 0, 0.0
        for p in pts:
            pr = self.c.project(loc, look, p, self.lens, self.wide)
            if pr and abs(pr[0]) < 0.97 and abs(pr[1]) < 0.97 and not self.T.hidden(loc, p):
                ok += 1
                big = max(big, size / pr[2] / (2 * pr[3]))
        return ok / max(1, len(pts)), big

    def visible(self, i, t, cam):
        """(in view?, size) for prop i at time t."""
        P = self.raw[i]
        if not self.on(P, t):
            return False, 0.0
        k = P["kind"]
        if k in ("railpath", "gauge", "steamtrain"):
            path = self.T.paths.get(P["id"] if k == "railpath" else P.get("path"))
            if path is None:
                return False, 0.0
            if k == "railpath":
                if path["shape"] == "zigzag":     # two legs and the switchback that joins them, or it is just a track across a hill
                    legs = path["legs"]
                    part = [self.seen(cam, leg[::4], 1.0)[0] for leg in legs]
                    for a, b in zip(range(len(legs)), range(1, len(legs))):
                        join = min(legs[a], key=lambda p: min(math.dist(p, q) for q in legs[b]))
                        if part[a] >= 0.25 and part[b] >= 0.25 and self.seen(cam, [join], 1.0)[0]:
                            pts = [p for leg in (legs[a], legs[b]) for p in leg[::4] if self.seen(cam, [p], 1.0)[0]]
                            ys = [self.c.project(*cam, p, self.lens, self.wide)[1] for p in pts]
                            return True, (max(ys) - min(ys)) / 2
                    return False, 0.0
                if path["shape"] == "line":       # 15 m of it, no further than it can be made out
                    pts = [p for leg in path["legs"] for p in leg if math.dist(p, cam[0]) < 250]
                    share, _ = self.seen(cam, pts[::2], 1.0) if pts else (0, 0)
                    return share * len(pts) * 2 >= 15, 1.0
                if path["shape"] == "loop":       # the ring itself, not its approach lines
                    pts = [p for p in path["legs"][0] if math.dist(p[:2], path["centre"][:2]) < path["r"] + 1]
                else:
                    pts = [p for leg in path["legs"] for p in leg]
                share, _ = self.seen(cam, pts[::4], 1.0)
                pr = [self.c.project(*cam, p, self.lens, self.wide) for p in pts[::4]]
                xs, ys = [q[0] for q in pr if q], [q[1] for q in pr if q]
                tall = (min(1, max(ys)) - max(-1, min(ys))) / 2 if ys else 0.0       # seen edge-on, a loop is just a line
                return share >= 0.75, tall
            if k == "gauge":
                p = self.t.at(path["legs"][int(P.get("leg", 0))], float(P.get("d", 40)))[0]
                s, b = self.seen(cam, [[p[0], p[1], p[2] + 0.4]], 0.8)
                return s > 0, b
            p = self.train(i, t)
            s, b = self.seen(cam, [[p[0], p[1], p[2] + 1.6]], 3.2)
            return s > 0, b
        x, y = P.get("pos", [0, 0])[:2]
        if k in ("hilltown", "teagarden", "cloudsea", "fields"):
            w, d = float(P.get("w", 120)), float(P.get("d", 60))
            z0 = P["pos"][2] if len(P["pos"]) > 2 else None
            if k == "cloudsea":                   # huge and far: look on a fine grid
                pts = [[x + w * (a / 30 - .48), y + d * (b / 12 - .45), P["pos"][2] + 8 if len(P["pos"]) > 2 else 8] for a in range(30) for b in range(12)]
                n = sum(self.seen(cam, [p], 1.0)[0] for p in pts)
                return n >= 4, 1.0
            pts = [[x + w * a, y + d * b, z0 if z0 is not None else self.T.height(x + w * a, y + d * b) + 3] for a in (-.42, -.3, -.18, -.06, .06, .18, .3, .42)
                   for b in (-.4, -.25, 0, .25, .4)]
            s, b = self.seen(cam, pts, 6.0)
            return s >= 0.2, b
        hh, rad = self.c.SIZE.get(k, (3.0, 4.0))
        sc = float(P.get("scale", 1.0))
        pos = self.props[i]["pos"]
        mv = P.get("move")
        if mv:
            a, b = self.c._when(self.timing, mv.get("from")), self.c._when(self.timing, mv["until"], True) if mv.get("until") else self.timing["duration"]
            f = max(0.0, min(1.0, (t - a) / max(0.01, b - a)))
            pos = [pos[0] + (mv["to"][0] - pos[0]) * f, pos[1] + (mv["to"][1] - pos[1]) * f] + list(pos[2:])
        s, b = self.seen(cam, [[pos[0], pos[1], (pos[2] if len(pos) > 2 else 0.0) + hh * sc]], 2 * rad * sc)
        return s > 0, b

    def land(self, what, cam):
        if not self.T.on:
            return False
        if what == "snow":
            if not self.T.g.get("snow", True):
                return False
            pts = [[x, y, self.t.snow_range(x, y) * 0.95 - 20] for x in range(-1600, 1601, 160) for y in (1700, 2000, 2300)]
            pts = [p for p in pts if p[2] > 420]
            n = sum(1 for p in pts if self.seen(cam, [p], 1.0)[0])
            return n >= 4
        zs = [[x, y, self.T.height(x, y) + 1] for x in range(-200, 201, 40) for y in range(-160, 241, 40)]
        got = [p[2] for p in zs if self.seen(cam, [p], 1.0)[0]]
        return len(got) >= 4 and max(got) - min(got) >= 12


def _accept(view, want, size, t):
    """Is any of `want` in view at t? -> (yes, what nearly was)"""
    s, f = view.shot(t)
    if s is None:
        return True, ""              # not a Blender moment
    if s.get("cam") in ("map", "painted"):
        return "map" in want, "a satellite map" if s.get("cam") == "map" else "a painted frame"
    cam = view.camera(s, f, t)
    if "slope" in want and view.land("slope", cam) or "snow" in want and view.land("snow", cam):
        return True, ""
    near = ""
    for i, P in view.raw.items():
        for w in want:
            kind, _, cond = w.partition(":")
            if P["kind"] != kind or cond and str(P.get(cond.split("=")[0])) != cond.split("=")[1]:
                continue
            ok, big = view.visible(i, t, cam)
            if ok and big >= size:
                return True, ""
            near = f"{i} is {'too small to read (%.0f%% of the frame)' % (big * 100) if ok else 'outside the picture, hidden or not shown yet'}"
    return False, near


def _times(timing, i, m_start, text):
    """Moments to look at: from the word to a little after it, inside the line."""
    L = timing["lines"][i]
    a = L["start"] + (L["end"] - L["start"]) * m_start / max(1, len(text))
    return [min(L["end"], a + d) for d in (-0.3, 0.3, 0.9, 1.6)]


def line_problems(spec, timing=None):
    import visual_check
    timing = timing or visual_check.estimate_timing(spec)
    view = View(spec, timing)
    audit = {a.get("line"): a for a in spec.get("_visual_audit") or [] if isinstance(a, dict)}
    B, out = spec["blender"], []
    pure = bool(B.get("pure"))
    import check
    bl = None if pure else check.mixed_scenes(spec)
    for i, raw in enumerate(spec["lines"]):
        if bl is not None and i not in bl:
            continue
        text = _shown(raw)
        quiz = bool(re.search(r"\bquiz\b", text, re.I))
        a = audit.get(i) or {}
        fig = {str(w).lower() for w in a.get("figurative") or []}
        draws = {str(k).lower(): v for k, v in (a.get("draws") or {}).items()}
        skip = {str(k).lower(): str(v) for k, v in (a.get("not_drawn") or {}).items()}
        taken = [m.span() for m in NOT_A_CLAIM.finditer(text)]
        for thing, (words, want, size) in LEXICON.items():
            for m in re.finditer(r"\b(?:" + words + r")\b", text, re.I):
                if m.group(0).lower() in fig or any(x <= m.start() < y for x, y in taken):
                    continue
                if thing in ("train", "railway") and any(x <= m.start() < y for x, y in taken):
                    continue
                if quiz:
                    continue
                res = [_accept(view, want, size, t) for t in _times(timing, i, m.start(), text)]
                if not any(ok for ok, _ in res):
                    why = next((w for _, w in res if w), "")
                    need = ", ".join(sorted(w.replace(":", " with ") for w in want))
                    out.append(f"claims: line {i} says \"{m.group(0)}\" and the picture shows no {thing} while it is said" + (f" ({why})" if why else "")
                               + f". Needs in view: {need}. A sign or label does not count")
                break
        # proper names: everything capitalised that does not start a sentence
        names = []
        for m in re.finditer(r"(?<![.?!:] )(?<!^)\b([A-Z][A-Za-z']{2,}(?: [A-Z][a-z']{2,})*)", text):
            names += [(w, m.start()) for w in m.group(1).split()]
        for name, at in names:
            low = name.lower().removesuffix("'s")
            if any(re.fullmatch(r"(?:" + w + r")", low) for w, _, _ in LEXICON.values()):
                continue
            key = next((k for k in draws if low in k or k in low), None)
            if key is None:
                why = next((v for k, v in skip.items() if low in k.split() or k == low), "")
                if len(why.strip()) < 20:
                    out.append(f"claims: line {i} names \"{name}\" but nothing says what shows it: set `_visual_audit` line {i} `draws` {{\"{name}\": prop id, \"map\" or \"terrain\"}}, "
                               "or `not_drawn` with the reason (20+ characters)")
                continue
            tgt = draws[key]
            if view.raw.get(tgt, {}).get("kind") == "sign":
                out.append(f"claims: line {i}: \"{name}\" is drawn only by sign `{tgt}`: a sign names a place, it does not show it")
                continue
            want = {"map"} if tgt == "map" else {"slope", "snow"} if tgt == "terrain" else None
            if want is None and tgt not in view.raw:
                out.append(f"claims: line {i}: `draws` for \"{name}\" points at `{tgt}`, which is not a prop")
                continue
            ok = False
            for t in _times(timing, i, at, text):
                if want:
                    ok |= _accept(view, want, 0, t)[0]
                else:
                    s, f = view.shot(t)
                    ok |= s is None or (s.get("cam") not in ("map", "painted") and view.visible(tgt, t, view.camera(s, f, t))[0])
            if not ok:
                out.append(f"claims: line {i}: \"{name}\" should be shown by `{tgt}`, but it is not in view while the name is said")
    return out


def setting_problems(spec):
    B, out = spec["blender"], []
    text = " ".join(_shown(x) for x in spec["lines"]) + " " + str(spec.get("topic", ""))
    st = B.get("setting")
    if not isinstance(st, dict) or any(len(str(st.get(k, ""))) < 3 for k in ("place", "terrain", "architecture", "era")) or len(str(st.get("evidence", ""))) < 30:
        return ["setting: `blender.setting` must say place, terrain, architecture, era and evidence (what photos or sources show the real place looks like) before the scene is built"]
    terr, arch, kind = st["terrain"], st["architecture"], (B.get("ground") or {}).get("kind", "plain")
    if terr not in TERRAIN_KINDS:
        out.append(f"setting: terrain {terr!r} unknown; one of {sorted(TERRAIN_KINDS)}")
    elif kind not in TERRAIN_KINDS[terr]:
        out.append(f"setting: the place is {terr} but the ground is {kind!r}; use {' or '.join(TERRAIN_KINDS[terr])}")
    if terr in ("mountains", "hills") and (B.get("ground") or {}).get("flat"):
        out.append("setting: the ground is flat (`flat: true`), so the hills exist in name only")
    for t, words in GAZETTEER.items():
        m = re.search(r"\b(" + words + r")\b", text, re.I)
        if m and terr != t and not (t == "mountains" and terr == "hills") and len(str(st.get("terrain_why", ""))) < 30:
            out.append(f"setting: the script is about {m.group(0)}, which is {t}, but the setting says {terr} (if the scene really is elsewhere, say so in `terrain_why`)")
            break
    for i, P in enumerate(B.get("props", [])):
        k, pid = P["kind"], P.get("id", i)
        if k in BUILDINGS and arch not in BUILDINGS[k]:
            out.append(f"setting: `{pid}` is a {k} ({'/'.join(BUILDINGS[k])} building) but the place is a {arch}")
        if k == "skyline" and not re.search(METRO, text, re.I):
            out.append(f"setting: `{pid}` draws city towers but the script names no big city")
        if k == "bullet" and not FAST.search(text):
            out.append(f"setting: `{pid}` is a bullet train but the script is not about one")
        if k in ("train", "bullet") and STEAM.search(text) and not FAST.search(text):
            out.append(f"setting: `{pid}` is a modern train but the script is about a steam or heritage line; use `steamtrain`")
        if k == "steamtrain" and not STEAM.search(text):
            out.append(f"setting: `{pid}` is a steam train but nothing in the script is from the steam age")
    return out


def finish_problems(spec):
    B = spec["blender"]
    have = {x if isinstance(x, str) else x.get("id") for x in B.get("layers") or [] if isinstance(x, str) or not x.get("skip")}
    skip = B.get("layers_skip") or {}
    miss = [k for k in LAYERS if k not in have and len(str(skip.get(k, ""))) < 15]
    out = [f"finish: render layers {miss} are off: add them to `blender.layers`, or give a reason in `layers_skip`"] if miss else []
    if any(P["kind"] == "water" for P in B.get("props", [])) and not {"wet", "ripples"} & have:
        out.append("finish: the scene has water but neither `wet` nor `ripples` is on, so it will not reflect")
    return out


def problems(spec, path="", timing=None):
    if not applies(spec, path):
        return []
    if (spec.get("blender") or {}).get("legacy_scene"):
        return ["claims: a hand-built `legacy_scene` cannot be checked against the words; build it from props"]
    import cinema_rules
    return setting_problems(spec) + finish_problems(spec) + cinema_rules.blender_problems(spec) + line_problems(spec, timing)


if __name__ == "__main__":
    sp = json.load(open(sys.argv[1], encoding="utf-8"))
    ps = problems(sp, sys.argv[1])
    print("\n".join(ps) or "claims: ok")
    sys.exit(1 if ps else 0)
