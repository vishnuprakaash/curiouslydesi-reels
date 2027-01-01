"""Tests for the Jan 1 2027 grounding rules (blender3d/check.py grounding_problems) and the look QA (pipeline/gate.look_problems).
Run: python tests/test_grounding.py"""
import copy, json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ("pipeline", "blender3d"):
    sys.path.insert(0, os.path.join(ROOT, d))
import numpy as np  # noqa: E402
import check, gate, visual_check  # noqa: E402

fails = []


def expect(name, cond):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


spec = json.load(open(os.path.join(ROOT, "blender3d", "hsr_fastcut.json")))


def problems(sp):
    m, w = check.plan_problems(sp, "hsr_fastcut.json", visual_check.estimate_timing(sp))
    return [x for x in m + w if "reads_as" not in x]


good = problems(spec)
expect("fixed train spec has no grounding problems", not [x for x in good if "names" in x or "introduced" in x or "cutaway" in x])

s = copy.deepcopy(spec)
del next(p for p in s["blender"]["props"] if p["id"] == "via")["walls_at"]
expect("walls shown before the line that introduces them are flagged", any("introduced at line" in x for x in problems(s)))

s = copy.deepcopy(spec)
s["lines"][0] = s["lines"][0] + " Delhi is not on the route."
s["blender"]["emph"]["Delhi"] = "orange"
expect("a named place with no cue prop is flagged", any("names" in x for x in problems(s)))

s = copy.deepcopy(spec)
s["blender"]["shots"] = [sh for sh in s["blender"]["shots"] if sh.get("subject") != "cut"]
expect("'beneath the sea' without a cutaway shot is flagged", any("cutaway" in x for x in problems(s)))

# look QA
rng = np.random.default_rng(1)
good_fr = np.clip(np.linspace(20, 230, 480)[:, None, None] * np.ones((480, 270, 3)) + rng.normal(0, 0.8, (480, 270, 3)), 0, 255).astype(np.uint8)
pale = (110 + (good_fr * 0.1) + np.array([4, 0, 2])).clip(0, 255).astype(np.uint8)
flat = np.full((480, 270, 3), (90, 140, 100), np.uint8)
grain = np.clip(120 + rng.normal(0, 14, (480, 270, 3)), 0, 255).astype(np.uint8)
expect("a normal frame passes look QA", not gate.look_problems([good_fr] * 4, 2))
expect("a pale frame fails (washed out)", any("washed" in x for x in gate.look_problems([pale] * 4, 2)))
expect("a one-colour frame fails", any("flat" in x for x in gate.look_problems([flat] * 4, 2)))
expect("a grainy frame fails", any("grainy" in x for x in gate.look_problems([grain] * 4, 2)))
print(f"grounding tests: {'ok' if not fails else 'FAILED'} ({len(fails)} failures)")
sys.exit(1 if fails else 0)
