"""Shot plan + shot check tests (Dec 28 2026). Pure python/numpy: no Blender needed."""
import json, os, sys, copy
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "blender3d"))
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
import numpy as np
import check, shotcheck

fails = []


def expect(name, cond):
    if not cond:
        fails.append(name)
        print("FAIL:", name)


# ---- pixel analysis on synthetic frames
def img(v=128, noise=30, seed=1):
    r = np.random.RandomState(seed)
    return np.clip(v + r.randn(100, 56, 3) * noise, 0, 255).astype(np.uint8)


bg = np.full((100, 56, 3), 120, np.uint8)
with_subject = bg.copy()
with_subject[30:70, 10:46] = (200, 60, 40)
a = [with_subject] * 3
e, w, cov = shotcheck.analyse(a, [bg] * 3, 5.0)
expect("subject visible passes the coverage check", not any("fills under" in x for x in e))
e, w, cov = shotcheck.analyse([bg] * 3, [bg] * 3, 5.0)
expect("no subject pixels -> orbit around nothing", any("fills under 3%" in x for x in e))
expect("flat frame is empty", any("empty" in x for x in e))
expect("identical frames in a 5 s shot -> nothing changes", any("nothing changes" in x for x in e))
moving = [img(seed=1), img(seed=2), img(seed=3)]
e, w, cov = shotcheck.analyse(moving, [bg] * 3, 5.0)
expect("changing detailed frames pass the change and empty checks", not any(("nothing changes" in x or "empty" in x) for x in e))
e, w, cov = shotcheck.analyse([bg] * 3, [bg] * 3, 1.5)
expect("a 1.5 s shot is not asked to change", not any("nothing changes" in x for x in e))

# ---- static shot plan checks
spec = json.load(open(os.path.join(ROOT, "specs", "2026-12-28.json")))
timing = {"duration": 60.0, "lines": [{"start": 4.5 * i, "end": 4.5 * i + 4.0, "words": []} for i in range(len(spec["lines"]))]}


def plan(sp, path):
    return check.plan_problems(sp, path, timing)


e, w = plan(spec, "2026-12-28.json")
expect("older specs only get warnings for a missing plan", not e and any("plan.scene" in x for x in w))
e, w = plan(spec, "2026-12-29.json")
expect("new specs are blocked for a missing plan", any("plan.scene" in x for x in e))

full = copy.deepcopy(spec)
for sh in full["blender"]["shots"]:
    sh["plan"] = {"scene": "kadhai with oil and seeds in the middle of a flat counter", "camera": "slow dolly in on the pan",
                  "change": "seeds hop and pop as the oil heats", "complete": "pan and oil fully built before the shot"}
e, w = plan(full, "2026-12-29.json")
expect("a full plan on a good spec passes", not e)

far = copy.deepcopy(full)
for sh in far["blender"]["shots"]:
    if sh.get("line") == 7:
        sh["target"] = [400, 400, 3]
e, w = plan(far, "2026-12-29.json")
expect("camera aimed at nothing is blocked", any("orbit around nothing" in x for x in e))

still = copy.deepcopy(full)
still["blender"]["props"] = [p for p in still["blender"]["props"] if p.get("kind") not in ("seeds", "vapour")]
for sh in still["blender"]["shots"]:
    if sh.get("line") == 10:
        sh.update({"cam": "static", "subject": ["panB"]})
        sh.pop("angle", None)
for p in still["blender"]["props"]:
    if p.get("id") == "panB":
        p.pop("show", None)
        p.pop("flame", None)
e, w = plan(still, "2026-12-29.json")
expect("static camera with no change is blocked", any("nothing changes" in x for x in e))

late = copy.deepcopy(full)
late["blender"]["props"].append({"kind": "line", "id": "wall", "pos": [0, 0], "show": {"line": 1}, "grow": 30})
for sh in late["blender"]["shots"]:
    if sh.get("line") == 2:
        sh["subject"] = ["wall"]
        sh["target"] = "wall"
e, w = plan(late, "2026-12-29.json")
expect("a subject still growing when the shot starts is blocked", any("still building" in x for x in e))

skip = copy.deepcopy(far)
skip["shot_skip"] = [7]
e, w = plan(skip, "2026-12-29.json")
expect("shot_skip is the explicit escape", not any("line 7" in x for x in e))

print("shot tests:", "ok (0 failures)" if not fails else f"{len(fails)} FAILED")
sys.exit(1 if fails else 0)
