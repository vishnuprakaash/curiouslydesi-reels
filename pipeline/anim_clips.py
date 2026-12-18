"""Film-style clips for studio scenes of kind horizon / vox / breakdown3d / route / game.

These looks (shaders, three.js, paper collage) come from github.com/artemnovitckii/claude-animation-skills
(MIT, vendored in anim/). They render with HyperFrames in headless Chrome, which is slow on a CPU
runner (minutes per clip), so a reel gets at most MAX_CLIPS of them; extra ones are dropped with a note.

  render_all(work, plan) -> {scene index: clip length in s}; writes studio/public/clips/s<i>.mp4

A clip that fails or times out is dropped: that scene then shows the map underneath, and the reel
still ships. Called by studio_mix.py after plan.json is written.
"""
import json, os, shutil, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ANIM = os.path.join(ROOT, "anim")
sys.path.insert(0, os.path.join(ANIM, "kit"))
MAX_CLIPS = int(os.environ.get("ANIM_MAX_CLIPS", "1"))
TIMEOUT = int(os.environ.get("ANIM_TIMEOUT", "1500"))   # seconds per clip
FPS = os.environ.get("ANIM_FPS", "15")                  # paper and game looks move on twos anyway

# kind -> (skill folder, base length in s, needs three.js, defaults, allowed keys)
KINDS = {
    "horizon": ("anthropic", 4.4, False, {"title": "Keep going", "worlds": ["savanna", "sea", "dune", "orbit", "moon"], "grain": 1}),
    "vox": ("vox", 4.4, True, {"title": ["", ""], "highlight": "", "label": "", "region": "", "from": "", "to": "",
                                "accent": "#ffd800", "line": "#e0261c", "center": [22.5, 88.4], "scale": 25, "inland": False,
                                "rivers": [], "area": [], "pin": [22.5, 88.0], "pop": "water"}),
    "breakdown3d": ("breakdown", 4.2, True, {"title": "Phone", "subtitle": "Exploded view", "labels": [["", ""]] * 6,
                                            "time": "9:41", "date": "", "accent": "#FF9933"}),
    "route": ("map-route", 4.0, True, {"destination": "", "minutes": 10, "distance": 1, "unit": "km",
                                       "places": ["", "", "", "", ""], "accent": "#FF9933", "seed": 7}),
    "game": ("ps2", 4.4, True, {"title": "MISSION PASSED", "sub": "", "prompt": "Press ✕ to drift", "plate": "KL 07",
                                "car": "#d8c49a", "cardigan": "#e0568c", "stars": 5}),
}
HORIZON_WORLDS = ["savanna", "steppe", "sea", "dune", "ice", "orbit", "moon", "mars"]


def is_clip(st):
    return bool(st) and st.get("kind") in KINDS


def setup():
    kit = os.path.join(ANIM, "kit")
    if not os.path.isdir(os.path.join(kit, "node_modules", "three")):
        subprocess.run(["npm", "ci", "--no-audit", "--no-fund"], check=True, cwd=kit)


def spec_for(st, dur):
    folder, base, three, defaults = KINDS[st["kind"]]
    spec = dict(defaults)
    for k in defaults:
        if k in st:
            spec[k] = st[k]
    if st["kind"] == "horizon":
        spec["worlds"] = [w for w in spec["worlds"] if w in HORIZON_WORLDS][:10] or defaults["worlds"]
        if len(spec["worlds"]) < 2:
            spec["worlds"] = defaults["worlds"]
        if spec["worlds"][-1] == "ice":
            spec["worlds"].append("orbit")
    if st["kind"] == "breakdown3d":
        spec["labels"] = ([list(x)[:2] for x in spec["labels"]] + [["", ""]] * 6)[:6]
    if st["kind"] == "route":
        spec["places"] = (list(spec["places"]) + [""] * 5)[:5]
    if st["kind"] == "vox":
        if isinstance(spec["title"], str):
            spec["title"] = [spec["title"]]
        spec["world"] = json.load(open(os.path.join(ANIM, "skills", "vox", "world.json")))
    spec["_hold"] = max(0.0, dur - base)
    return folder, base, three, spec


def render_one(st, dur, out):
    import anim
    folder, base, three, spec = spec_for(st, dur)
    hold = spec.pop("_hold")
    work = os.path.join(os.path.dirname(out), ".work-" + os.path.splitext(os.path.basename(out))[0])
    from pathlib import Path
    anim.prepare(Path(ANIM, "skills", folder, "template.html"), spec, base + hold, Path(work), three)
    cmd = ["npx", "--yes", anim.HYPERFRAMES, "render", work, "-o", out, "--fps", FPS, "-q", "high"]
    print("+ clip", st["kind"], f"{base + hold:.1f}s", flush=True)
    t = time.time()
    subprocess.run(cmd, check=True, timeout=TIMEOUT, capture_output=True, text=True)
    shutil.rmtree(work, ignore_errors=True)
    print(f"  clip done in {time.time() - t:.0f}s", flush=True)
    return base + hold


def render_all(work, plan):
    clips = [s for s in plan["scenes"] if is_clip(s.get("studio"))]
    if not clips:
        return {}
    pub = os.path.join(ROOT, "studio", "public", "clips")
    os.makedirs(pub, exist_ok=True)
    keep, done, notes = clips[:MAX_CLIPS], {}, []
    for s in clips[MAX_CLIPS:]:
        notes.append(f"scene {s['i']} ({s['studio']['kind']}): over the {MAX_CLIPS}-clip limit, dropped")
    try:
        setup()
    except Exception as e:
        notes.append(f"clip setup failed: {e}")
        keep = []
    for s in keep:
        out = os.path.join(pub, f"s{s['i']}.mp4")
        try:
            done[s["i"]] = render_one(s["studio"], s["t1"] - s["t0"], out)
        except Exception as e:
            err = getattr(e, "stderr", "") or ""
            notes.append(f"scene {s['i']} ({s['studio']['kind']}) clip failed: {type(e).__name__} {str(err)[-300:]}")
    for n in notes:
        print("anim:", n, flush=True)
    if notes:
        with open(os.path.join(work, "anim_notes.txt"), "w") as f:
            f.write("\n".join(notes))
    return done
