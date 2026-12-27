"""Finds framing fixes for shots that fail blender3d/check.py and writes them to tune.json (read by great_hedge.py).
  python blender3d/longform/tune.py   (run great_hedge.py first; repeat until check.py is clean)"""
import copy, itertools, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "blender3d")); import check
spec = json.load(open(os.path.join(ROOT, "specs", "longform", "great-hedge-ep1.json"), encoding="utf-8"))
tp = os.path.join(HERE, "tune.json"); tune = json.load(open(tp)) if os.path.exists(tp) else {}
src = open(os.path.join(HERE, "great_hedge.py"), encoding="utf-8").read()
import re
LB = {}  # label -> line, by script order
labs = re.findall(r'^ \("(\w+)", \d+,', src, re.M)
for i, l in enumerate(labs): LB[i] = l

def errs_for(sh_idx, sh):
    s2 = copy.deepcopy(spec); s2["blender"]["shots"][sh_idx] = sh
    e = []; check.framing(s2, e)
    ln = check.line_of(sh)
    return [x for x in e if re.search(rf"line {ln}\b", x)]

for idx, sh in enumerate(spec["blender"]["shots"]):
    if sh["cam"] in ("map", "painted") or not errs_for(idx, sh): continue
    ln = check.line_of(sh); lab = sh['_lab']; best = None
    kind = sh["cam"]
    for dm, dh, da in itertools.product((1.0, 0.8, 0.65, 1.25, 1.5, 0.5), (1.0, 0.7, 1.3), (0, 20, -20, 40, -40, 70, -70)):
        v = copy.deepcopy(sh)
        if kind == "fly":
            v["points"] = [[p[0], p[1] if False else p[1], p[2] * dh] for p in v["points"]]
            # pull the path toward/away from the stage by scaling its y offset from the look point
            t = v["target"] if isinstance(v["target"], list) else None
            if t:
                v["points"] = [[t[0] + (p[0] - t[0]) * (1.0 if dm >= 1 else 1.0), t[1] + (p[1] - t[1]) * dm, p[2]] for p in v["points"]]
            if da: continue
        else:
            v["dist"] = round(sh["dist"] * dm, 1); v["height"] = round(sh["height"] * dh, 1)
            a = sh["angle"]; v["angle"] = [x + da for x in a] if isinstance(a, list) else a + da
        if not errs_for(idx, v):
            cost = abs(dm - 1) + abs(dh - 1) * .5 + abs(da) / 100
            if best is None or cost < best[0]: best = (cost, v)
    if best:
        v = best[1]; tune[lab] = {k: v[k] for k in ("dist", "height", "angle", "points") if k in v}
        print("fixed", lab, tune[lab])
    else:
        print("UNFIXED", lab, errs_for(idx, sh)[0][:140])
json.dump(tune, open(tp, "w"), indent=0)
