"""Pre-render check for a Blender reel spec (Vishnu, Dec 24): 3D is the default treatment, other treatments are
used with judgement, and no hard cuts between different treatments.
  python blender3d/check.py blender3d/navapur.json
Treatments: 3d (Blender shot), map (satellite map shot, cam "map"), painted (cam "painted"), card (overlay cards).
Rules:
 1. 3D share of the reel's lines >= 60% for a 3D-led reel (below 30% = topic does not suit Blender, stop).
 2. (painted stills are planned, not built yet) Every map/painted shot touches a 3D shot at its end (map zooms into the 3D camera pose, painted dissolves),
    so a treatment change is never a hard cut: compose.py blends them (map zoom 0.8 s, painted dissolve 0.6 s).
 3. No non-3D treatment fills more than 40% of the reel, nor runs longer than 6 s without a 3D shot.
 4. Cards are overlays on the live 3D frame (fade/scale in), never a full-frame swap; a card line must also have a shot.
"""
import json, sys

d = json.load(open(sys.argv[1], encoding="utf-8"))
B = d.get("blender", {})
shots = B.get("shots", [])
n = len(d["lines"])
errs, warns = [], []

def line_of(s):
    a = s.get("at", {})
    return s["line"] if "line" in s else a.get("line", 0)

kinds = [("map" if s.get("cam") == "map" else "painted" if s.get("cam") == "painted" else "3d") for s in shots]
span = {}
for i, s in enumerate(shots):
    a = line_of(s)
    b = line_of(shots[i + 1]) if i + 1 < len(shots) else n
    span[i] = max(1, b - a)
tot = sum(span.values())
share3 = sum(span[i] for i, k in enumerate(kinds) if k == "3d") / tot
print(f"{n} lines, {len(shots)} shots, 3D share {share3:.0%}")
if share3 < 0.30:
    errs.append("under 30% of the reel is physical/3D: this topic does not suit Blender, use the painted or map style")
elif share3 < 0.60:
    warns.append("3D share under 60%: treat as a mix reel (fine only if the other beats are map/painted/graphic by design)")
for k in ("map", "painted"):
    f = sum(span[i] for i, kk in enumerate(kinds) if kk == k) / tot
    if f > 0.40:
        errs.append(f"{k} fills {f:.0%} of the reel (max 40%)")
for i, k in enumerate(kinds):
    if k != "3d":
        nxt = kinds[i + 1] if i + 1 < len(kinds) else None
        if nxt != "3d":
            errs.append(f"shot {i} ({k}) is not followed by a 3D shot, so it would end in a hard cut or the end of the reel")
        if i > 0 and kinds[i - 1] != "3d":
            errs.append(f"shot {i} ({k}) follows another non-3D shot")
for c in B.get("cards", []):
    if c.get("kind") not in ("title", "stat", "route", "none", None):
        warns.append(f"unknown card kind {c.get('kind')}")
for w in warns: print("warn:", w)
for e in errs: print("ERROR:", e)
sys.exit(1 if errs else 0)
