"""Named-subject check (Vishnu, Dec 20): when a line names a showable thing, that thing must be DRAWN
in the scene on screen during that line, including the opening line. Text labels, headlines, stamps
and captions do not count: "A thorn hedge once split India in two" over a bare map fails, and so does
a brown mud wall labelled "THORN HEDGE".

Unlike `_visual_audit` (which the script writes about itself), this reads the scenes: for every line
it collects what is actually drawn (diorama/cutout/scale elements, iso tiles, pot, map items, emoji in
`show` pictograms, icon cards, charts, timelines, flow stages) and checks each subject the line names
against it.

  python pipeline/named_check.py specs/<date>.json      # report; exit 1 on any miss

Escape hatch for a figurative use ("a sea of people"): in that line's `_visual_audit` entry add
`"figurative": ["sea"]`. It is printed in the report, so it is visible.
"""
import json, re, sys

# subject -> (words that name it in a line, tokens that count as drawing it).
# Tokens are diorama/cutout/scale element names, iso tile names, map item types and emoji.
SUBJECTS = {
    "hedge":    (r"hedges?|thorn\w*|bush\w*|shrubs?|ber|babool|prickly pears?",
                 {"hedge", "🌵", "🌳", "🌿", "🌲"}),
    "person":   (r"men|man|women|woman|people|guards?|guarded|soldiers?|sepoys?|villagers?|farmers?|"
                 r"fishermen|fishers?|workers?|labou?rers?|travell?ers?|smugglers?|officers?|"
                 r"pilgrims?|traders?|merchants?|kings?|queens?|families|family|children|kids?|crowds?",
                 {"person", "people", "crowd", "👮", "💂", "🪖", "🧍", "🚶", "👨", "👩", "🧑", "👥", "👨‍🌾",
                  "👪", "🧒", "👑", "🤴", "👷", "🧔", "👳", "🧕", "wheel"}),
    "cart":     (r"carts?|bullocks?|wagons?|caravans?", {"cart", "🛒", "🐂", "🛞", "🐫"}),
    "salt":     (r"salt\w*", {"salt", "🧂"}),
    "boat":     (r"boats?|ships?|vessels?|ferr(y|ies)|canoes?", {"boat", "ship", "🚢", "⛵", "🛶", "🚤", "⛴️"}),
    "fish":     (r"fish\b|fishes", {"fish", "🐟", "🐠", "🐡"}),
    "sun":      (r"sun|sunlight|sunshine|sunny", {"sun", "☀️", "🌞", "🌅"}),
    "rain":     (r"rain\w*|monsoons?|downpours?", {"rain", "🌧️", "☔", "⛈️", "💧"}),
    "water":    (r"rivers?|lakes?|seas?|ocean|ponds?|backwaters?|canals?|sewage", {"water", "lake", "sea", "river",
                 "pond", "canal", "route", "map_geo", "🌊", "💧", "🏞️"}),
    "field":    (r"fields?|paddy|paddies|rice|wheat|crops?|farms?|farmland", {"field", "farm", "fields", "🌾", "🍚"}),
    "wall":     (r"walls?|embankments?|dykes?|dams?|bunds?", {"wall", "🧱"}),
    "house":    (r"houses?|homes?|huts?|villages?", {"house", "hut", "🏠", "🏡", "🛖", "🏘️"}),
    "mountain": (r"mountains?|hills?|peaks?|himalaya\w*", {"mountain", "hills", "map_geo", "⛰️", "🏔️", "🗻"}),
    "volcano":  (r"volcano\w*|lava|magma|erupt\w*", {"plume", "magma", "🌋"}),
    "palm":     (r"palms?|coconuts?", {"palm", "🌴", "🥥"}),
    "tree":     (r"trees?|forests?|jungles?", {"tree", "palm", "hedge", "🌳", "🌲", "🌴"}),
    "pump":     (r"pumps?|pumped|pumping", {"pump", "wheel"}),
    "train":    (r"trains?|railways?|locomotives?", {"🚂", "🚆", "🚃", "🚞"}),
    "road":     (r"roads?|highways?", {"road", "concrete", "🛣️", "route"}),
    "money":    (r"tax\w*|rupees?|money|coins?|paid|pays?|wages?|price\w*", {"💰", "💸", "🪙", "💵", "💴", "₹", "rupee"}),
    "kitchen":  (r"kitchens?|cooking|cook|pots?|dal", {"pot", "🍳", "🥘", "🍲"}),
    "book":     (r"books?|memoirs?|diar(y|ies)|manuscripts?", {"📖", "📚", "📜", "📕", "✉️"}),
    "zigzag track": (r"zig-?zags?|switchbacks?", {"zigzag"}),
    "rail loop": (r"(?:rail|railway|track|batasia) loops?|spirals?", {"rail_loop"}),
    "steam engine": (r"steam (?:engines?|locomotives?|trains?)", {"steam_engine", "🚂"}),
    "skyscraper": (r"skyscrapers?|high-rises?", {"skyline", "🏙️"}),
    "bones":    (r"skeletons?|bones?|skulls?", {"💀", "🦴", "☠️"}),
    "ice":      (r"ice|snow\w*|glaciers?|hail", {"❄️", "🧊", "🌨️", "snow"}),
    "fire":     (r"fire|flames?|burn\w*", {"🔥", "flame", "plume"}),
}

ISO = {"S": "sea water", "C": "lake pond water", "K": "field water", "F": "field", "R": "field",
       "W": "wall", "M": "wall", "G": "wall", "U": "pump", "H": "house", "P": "palm tree"}
SCALE = {"person": "person", "tower": "tower", "building": "house", "tree": "tree", "bus": "bus",
         "wall": "wall", "ship": "ship boat", "box": "", "stack": ""}
EMOJI = re.compile(r"[\u2190-\u2BFF\u2600-\u27BF\U0001F000-\U0001FAFF₹][\uFE0F\u200D\U0001F000-\U0001FAFF\u2640-\u2642]*")


def _spoken(line):
    return re.sub(r"\{([^|}]*)\|([^}]*)\}", r"\2", line)


def _icons(obj, out):
    """Every emoji in icon-like fields anywhere in this structure (never in label/text fields)."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("icon", "icons", "emoji") and isinstance(v, str):
                out.update(m.group(0).replace("\ufe0f", "") for m in EMOJI.finditer(v))
                out.update(m.group(0) for m in EMOJI.finditer(v))
            elif k not in ("label", "text", "headline", "sub", "title", "stamp", "tag", "note", "name"):
                _icons(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _icons(v, out)


def _studio_tokens(st, out):
    k = st.get("kind")
    if k == "wipe":
        for side in ("before", "after"):
            _studio_tokens(st.get(side) or {}, out)
        return
    if k == "diorama":
        if st.get("rain"):
            out.add("rain")
        if st.get("sun") is not False and st.get("sky", "day") != "night":
            pass  # the small corner sun is scenery, not "the sun doing the work": use a `sun` element
        for e in st.get("elements") or []:
            t = e.get("type")
            if t in ("label", "arrow", "level", "measure"):
                continue
            out.add(t)
            for f in ("kind", "crop", "load"):
                if isinstance(e.get(f), str):
                    out.add(e[f])
            if t == "water" and e.get("kind") in (None, "sea"):
                out.add("sea")
            if t == "mountain" and e.get("snow"):
                out.add("snow")
            if t == "wall" and e.get("kind") == "concrete" and (e.get("height") or 20) <= 2:
                out.add("road")
            if t == "salt" or e.get("load") == "salt" or e.get("salt"):
                out.add("salt")
            if t == "wheel":
                out.add("person")
    elif k == "iso":
        for row in st.get("grid") or []:
            for ch in row:
                out.update(ISO.get(ch, "").split())
        if st.get("salt_at"):
            out.add("salt")
    elif k == "aerial":
        out.update(("field", "wall"))
        if st.get("lake"):
            out.update(("water", "lake"))
        if st.get("boats"):
            out.add("boat")
        if st.get("pumps_at"):
            out.add("pump")
        if st.get("salt_at"):
            out.add("salt")
    elif k == "pot":
        out.update(("pot", "kitchen"))
        if st.get("flame"):
            out.add("flame")
        if st.get("steam"):
            out.add("water")
    elif k == "cutout":
        for pr in st.get("props") or []:
            pk = pr.get("kind")
            out.add(pk)
            if pk in ("hut", "house", "temple", "fort", "factory", "tower"):
                out.add("house")
            if pk in ("river", "pond"):
                out.add("water")
        if st.get("people"):
            out.update(("person", "people"))
        b = st.get("backdrop")
        out.update({"hills": ["hills"], "sea": ["sea", "water"], "fields": ["field"], "city": ["house"]}.get(b, []))
    elif k == "scale":
        for it in st.get("items") or []:
            out.update(SCALE.get(it.get("shape", "box"), "").split())
    _icons(st, out)


# Blender prop kind -> tokens it draws (engine.py + props_extra.py). Only props visible on that line count (show/hide lines).
BLENDER_TOKENS = {
    "matka": {"pot", "kitchen", "water"}, "vapour": {"water"}, "rain": {"rain", "water"}, "sun": {"sun"}, "jug": {"water", "pot"},
    "spoon": {"water"}, "train": {"🚂", "🚆", "🚃", "🚞"}, "tracks": {"🚂", "road"}, "station": {"house", "🚂"}, "house": {"house"},
    "building": {"house"}, "tree": {"tree"}, "tower": {"tower"}, "bridge": {"wall", "road", "water"}, "water": {"water", "river", "lake", "sea"},
    "road": {"road"}, "car": {"road"}, "boat": {"boat", "ship", "water"}, "person": {"person", "people"}, "coin": {"money", "💰"},
    "person2": {"person", "people"}, "tree2": {"tree"}, "viaduct": {"road", "wall"}, "bullet": {"🚂", "🚆", "🚃", "🚞"}, "cow": {"cow"}, "tunnel": {"hills"}, "fields": {"field", "farm"},
    "railpath": {"🚂"}, "steamtrain": {"🚂", "🚆", "🚃", "🚞"}, "hilltown": {"house"}, "hillstation": {"house", "🚂"}, "teagarden": {"field", "farm"},
    "cloudsea": set(), "gauge": set(), "bars": set(), "stall": {"person", "house"}, "bags": {"salt"}, "bench": set(), "sign": set(), "line": set(), "arrow": set(),
}


def blender_tokens(spec, i):
    """Tokens drawn by the Blender props visible during line i (and a 'ground'/'hills' backdrop)."""
    B = spec.get("blender") or {}
    out = set()
    for P in B.get("props") or []:
        on = (P.get("show") or {}).get("line", 0) if isinstance(P.get("show"), dict) else 0
        off = (P.get("hide") or {}).get("line", 10 ** 6) if isinstance(P.get("hide"), dict) else 10 ** 6
        if on <= i < off:
            out |= BLENDER_TOKENS.get(P.get("kind"), set())
            out |= {"railpath": {{"zigzag": "zigzag", "loop": "rail_loop"}.get(P.get("shape"), "track")}, "steamtrain": {"steam_engine"}, "skyline": {"skyline"}}.get(P.get("kind"), set())
    gr = B.get("ground") or {}
    if gr.get("kind") in ("hills", "gorge", "mountains") and not gr.get("flat"):   # a flat ground called "hills" draws no hill
        out.add("mountain")
    return out


def scene_tokens(sc):
    out = set()
    if sc.get("studio"):
        _studio_tokens(sc["studio"], out)
    g = sc.get("graphic") or {}
    if g.get("type") not in (None, "stamp", "strike", "quiz"):
        _icons(g, out)
    if not sc.get("studio") and any(m.get("type") in ("place", "zone", "region", "route", "river", "sweep")
                                    for m in sc.get("map") or []):
        out.add("map_geo")  # the satellite map, pointed at the spot, shows real lakes, coasts and mountains
    for m in sc.get("map") or []:
        t = m.get("type")
        out.add(t)
        if t == "route":
            out.update(("route", "road"))
        if t in ("river", "sweep"):
            out.update(("water", "river"))
    _icons({"show": sc.get("show") or []}, out)
    return {x for x in out if x}


def check(spec, quiet=True):
    lines = spec.get("lines") or []
    scenes = sorted(spec.get("scenes") or [], key=lambda s: s.get("from_line", 0))
    audit = {a.get("line"): a for a in spec.get("_visual_audit") or [] if isinstance(a, dict)}
    errors, notes = [], []
    for i, raw in enumerate(lines):
        cur = [s for s in scenes if s.get("from_line", 0) <= i]
        if not cur:
            continue
        sc = cur[-1]
        if (sc.get("graphic") or {}).get("type") == "quiz":
            continue  # the quiz card asks about the reel; it does not need to re-draw it
        said = _spoken(raw).lower()
        have = scene_tokens(sc)
        if sc.get("bg") == "blender" or (spec.get("blender") or {}).get("pure"):
            have |= blender_tokens(spec, i)
        fig = {str(w).lower() for w in (audit.get(i) or {}).get("figurative") or []}
        for subj, (words, ok) in SUBJECTS.items():
            m = re.search(r"\b(" + words + r")\b", said)
            if not m:
                continue
            if m.group(1) in fig:
                notes.append(f"line {i}: '{m.group(1)}' marked figurative (not drawn)")
                continue
            if not (have & ok):
                where = "map" if not sc.get("studio") else f"studio '{sc['studio'].get('kind')}'"
                errors.append(f"line {i}: says \"{m.group(1)}\" but nothing on screen draws a {subj} "
                              f"({where} scene from line {sc.get('from_line', 0)}; labels/headlines don't count). "
                              f"Draw it: a diorama/cutout element or a `show` pictogram {sorted(e for e in ok if not e.isascii())[:3]}")
    if not quiet:
        for n in notes:
            print("  note:", n)
    return errors


if __name__ == "__main__":
    sp = json.load(open(sys.argv[1], encoding="utf-8"))
    errs = check(sp, quiet=False)
    for e in errs:
        print("  FAIL:", e)
    print("named-subject check:", "FAILED" if errs else "ok")
    sys.exit(1 if errs else 0)
