"""Which treatment does a daily spec get? Prints `blender` or `film` (the painted style, also the fallback).

  python blender3d/route.py specs/2026-12-27.json        -> blender | film   (reason on stderr)

Blender is the default (Vishnu, Dec 27 2026: daily reels are 3D, not a slideshow). A spec goes to Blender when it has a
`blender` block that passes blender3d/check.py (3D share, treatment rules) and only uses prop kinds that engine.py can build.
Everything else (no block, a failed check, an unknown prop, REEL_FORCE_FILM=1) takes the painted path.
"""
import json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))


def engine_kinds():
    src = open(os.path.join(HERE, "engine.py"), encoding="utf-8").read()
    kinds = set(re.findall(r'"(\w+)":\s*p_\w+', src))
    kinds |= set(re.findall(r'KINDS\["(\w+)"\]\s*=', src))
    extra = os.path.join(HERE, "props_extra.py")
    if os.path.exists(extra):
        m = re.search(r"KINDS\.update\(\{(.*?)\}\)", open(extra, encoding="utf-8").read(), re.S)
        kinds |= set(re.findall(r'"(\w+)":', m.group(1))) if m else set()
    return kinds


def decide(path):
    if os.environ.get("REEL_FORCE_FILM") == "1":
        return "film", "REEL_FORCE_FILM=1"
    d = json.load(open(path, encoding="utf-8"))
    B = d.get("blender")
    if not B or not B.get("shots") or not (B.get("props") or B.get("legacy_scene")):
        return "film", "no usable `blender` block in the spec"
    known = engine_kinds()
    bad = [] if B.get("legacy_scene") else sorted({p.get("kind") for p in B["props"] if p.get("kind") not in known})
    if bad:
        return "film", f"engine.py cannot build: {bad}"
    r = subprocess.run([sys.executable, os.path.join(HERE, "check.py"), path], capture_output=True, text=True)
    if r.returncode != 0:
        return "film", "blender3d/check.py failed: " + " ".join((r.stdout + r.stderr).split())[:300]
    return "blender", "ok"


if __name__ == "__main__":
    route, why = decide(sys.argv[1])
    print(f"route: {route} ({why})", file=sys.stderr)
    print(route)
