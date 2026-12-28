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
expect("no subject pixels -> orbit around nothing", any("fills under 4%" in x for x in e))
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
                  "change": "seeds hop and pop as the oil heats", "complete": "pan and oil fully built before the shot",
                  "reads_as": "a pan of hot oil with seeds hopping reads as a tadka popping"}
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

# ---- round 2 (Great Hedge findings, Dec 28)
# plain ground/sky share (outside the subject)
r = np.random.RandomState(5)
busy = np.clip(100 + r.randn(100, 56, 3) * 40, 0, 255).astype(np.uint8)
e, w, cov = shotcheck.analyse([bg] * 3, [bg] * 3, 1.0)
expect("a frame that is all plain ground is flagged", any("plain ground or sky" in x for x in e))
sub = busy.copy()
e, w, cov = shotcheck.analyse([busy, busy, busy], [bg, bg, bg], 1.0)
expect("a detailed frame is not plain", not any("plain ground or sky" in x for x in e))

# AV sync helpers
import avsync
expect("96 frames expected, 101 found is a fail", avsync.frame_problem(101, 96) is not None)
expect("96 of 96 passes", avsync.frame_problem(96, 96) is None)
expect("video 26 s shorter than the voice is a fail", avsync.length_problem(60.0, 86.0) is not None)
expect("video equal to the voice passes", avsync.length_problem(86.2, 86.0) is None)
expect("video 10 s longer than the voice is a fail", avsync.length_problem(96.0, 86.0) is not None)
import shutil, subprocess, tempfile
if shutil.which("ffmpeg") and shutil.which("ffprobe"):
    d = tempfile.mkdtemp()
    f = os.path.join(d, "t.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=64x64:rate=24", "-frames:v", "96", "-pix_fmt", "yuv420p", f], check=True)
    expect("ffprobe counts exactly 96 frames", avsync.frame_count(f) == 96)
else:
    print("note: ffmpeg missing, skipped the real-file frame count test")

# video-level motion and detail pass (pipeline/gate.py)
import gate
still = [np.full((160, 90), 120, np.float32)] * 14
expect("a frozen, empty 7 s run is flagged for motion and detail", len(gate.motion_problems(still, 2)) == 2)
mov = [(np.random.RandomState(i).rand(160, 90) * 200).astype(np.float32) for i in range(14)]
expect("a moving, detailed run passes", not gate.motion_problems(mov, 2))
base = (np.random.RandomState(1).rand(160, 90) * 200).astype(np.float32)
hop = [base.copy() for _ in range(14)]
for k in range(14):
    hop[k][20 + 6 * k:30 + 6 * k, 30:42] += 80  # a few small hopping pixels still count as motion
expect("small moving objects count as motion", not any("frozen" in x for x in gate.motion_problems(hop, 2)))

# plan: reads_as, same subject 3x, open wall ends, 16:9 projection
nor = copy.deepcopy(full)
for sh in nor["blender"]["shots"]:
    sh["plan"].pop("reads_as", None)
e, w = plan(nor, "2026-12-29.json")
expect("a missing `reads_as` is blocked", any("plan.reads_as" in x for x in e))
same = copy.deepcopy(full)
for sh in same["blender"]["shots"]:
    if sh.get("line") in (0, 1, 2):
        sh["subject"] = ["panA"]
        sh["target"] = "panA"
e, w = plan(same, "2026-12-29.json")
expect("the same subject in 3 consecutive shots is blocked", any("3 shots in a row" in x for x in e))
walls = copy.deepcopy(full)
walls["blender"]["props"].append({"kind": "wall", "id": "w1", "pos": [500, 0], "length": 10, "rot": 90, "show": {"line": 0}})
for sh in walls["blender"]["shots"]:
    if sh.get("line") == 6:
        sh.update({"subject": ["w1"], "target": [500, 0, 3], "dist": 30, "height": 8, "cam": "static", "angle": [180]})
e, w = plan(walls, "2026-12-29.json")
expect("an open wall end in frame is blocked", any("open end" in x for x in e))
walls["blender"]["props"][-1]["closed"] = True
e, w = plan(walls, "2026-12-29.json")
expect("a closed ring passes the open-end check", not any("open end" in x for x in e))
lo, lk = [0, -30, 8], [0, 0, 3]
p169 = check.project(lo, lk, [20, 0, 3], 30, True)
p916 = check.project(lo, lk, [20, 0, 3], 30, False)
expect("the same point is nearer the centre in 16:9 than in portrait", abs(p169[0]) < abs(p916[0]))

# regression (Dec 28): a prop `move` with from/until dicts crashed plan_problems (TypeError, blocked the spec)
mvs = copy.deepcopy(full)
mvs["blender"]["props"].append({"kind": "car", "id": "c1", "pos": [0, 0], "show": {"line": 0},
                                "move": {"to": [60, 0], "from": {"line": 1}, "until": {"line": 3}}})
mvs["blender"]["props"].append({"kind": "car", "id": "c2", "pos": [0, 5], "show": {"line": 0}, "move": {"to": [60, 5]}})
try:
    e, w = plan(mvs, "2026-12-29.json")
    expect("move with from/until dicts does not crash", True)
except TypeError as ex:
    expect(f"move with from/until dicts does not crash ({ex})", False)
# a moving subject counts as a change: static camera on the mover passes the nothing-changes check
mover = copy.deepcopy(full)
mover["blender"]["props"].append({"kind": "car", "id": "c3", "pos": [300, 0], "show": {"line": 0}, "move": {"to": [330, 0], "from": {"line": 4}, "until": {"line": 6}}})
for sh in mover["blender"]["shots"]:
    if sh.get("line") == 4 or sh.get("line") == 5:
        sh.update({"cam": "static", "subject": ["c3"], "target": "c3", "dist": 25, "height": 6, "angle": [180]})
e, w = plan(mover, "2026-12-29.json")
expect("a static camera on a moving prop is not 'nothing changes'", not any("line 5: nothing changes" in x for x in e))

# ---- long-form mode in the gate (Dec 28): replaces the reel length/caption/cover/hashtag rules, nothing else; reels cannot use it
lf = copy.deepcopy(spec)
words = (" ".join(lf["lines"]) + " ").split() * 6
lf["lines"] = [lf["lines"][0], lf["lines"][1]] + [" ".join(words[i:i + 18]) + "." for i in range(0, 1100, 18)] + [lf["lines"][-1]]
lf.update({"format": "landscape", "title": "The Great Mustard Seed: why a tadka pops and what it tells us",
           "caption": "Why do mustard seeds pop in hot oil? " + "The water inside turns to steam and the shell bursts. " * 6,
           "thumbnail": {"text": "WHY SEEDS POP"}, "chapters": [{"title": "Pop", "line": 0}, {"title": "Steam", "line": 10}, {"title": "Cook", "line": 30}],
           "hashtags": ["#CuriouslyDesi", "#MustardSeeds", "#Tadka"] + [f"#Tag{i}" for i in range(9)]})
lf.pop("cover", None)
lf["_dir"] = "longform"
e = gate.reach_problems(lf, "2026-12-29")
expect("long form: 1,000+ words, 12 hashtags, no cover and a description pass the long-form rules",
       not any(k in x for x in e for k in ("length:", "hashtags:", "cover:", "caption:", "description:", "title:", "thumbnail:", "chapters:", "longform:")))
reel_like = copy.deepcopy(lf)
reel_like["_dir"] = "specs"
e = gate.reach_problems(reel_like, "2026-12-29")
expect("a reel cannot claim long-form mode", any("only allowed for specs under specs/longform/" in x for x in e))
short = copy.deepcopy(lf)
short["lines"] = short["lines"][:20]
e = gate.reach_problems(short, "2026-12-29")
expect("long form still needs 1,000 words", any("length:" in x and "1,000-1,600" in x for x in e))
long_line = copy.deepcopy(lf)
long_line["lines"][5] = " ".join(["word"] * 30) + "."
e = gate.reach_problems(long_line, "2026-12-29")
expect("the 22-word line rule still applies to long form", any("pacing" in x for x in e))
nothumb = copy.deepcopy(lf)
nothumb.pop("thumbnail")
e = gate.reach_problems(nothumb, "2026-12-29")
expect("long form needs thumbnail text", any("thumbnail" in x for x in e))
e = gate.reach_problems(copy.deepcopy(spec), "2026-12-28")
expect("a normal reel is still judged by the reel rules", not any("longform" in x for x in e))
reel_long = copy.deepcopy(spec)
reel_long["lines"] = lf["lines"]
e = gate.reach_problems(reel_long, "2026-12-28")
expect("a reel with 1,100 words is still too long", any("120-260" in x for x in e))

print("shot tests:", "ok (0 failures)" if not fails else f"{len(fails)} FAILED")
sys.exit(1 if fails else 0)
