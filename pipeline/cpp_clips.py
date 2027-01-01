"""C++ cutaway clips for studio scenes of kind "cpp" (see cpp3d/ and spec_guide.md "C++ cutaways").

  render_all(work, plan) -> {scene index: clip length in s}; writes studio/public/clips/s<i>.mp4

A cutaway is a short software-rendered 3D shot (plain C++17, no assets, no network) that replaces an abstract graphic only where the
narration describes something the shot literally shows. The shot is built once with g++, rendered to raw frames at 720x1280, 30 fps, and
encoded to 1080x1920 H.264. The spec binds the shot's cue names to spoken words (`cues: [{"name": "light", "at": "light"}]`) so the action
lands on the word; the compositor dissolves it in and out of the neighbouring scenes (studio/src/scenes/Studio.tsx).
A shot that fails to build or render is dropped: the scene's `fallback` studio block is shown instead, so a reel always ships.
"""
import json, os, re, shutil, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CPP = os.path.join(ROOT, "cpp3d")
FPS = 30
RW, RH = int(os.environ.get("CPP_W", "720")), int(os.environ.get("CPP_H", "1280"))
TAIL = 0.6          # seconds rendered past the scene end: the dissolve out and the next scene's overlap
MAX_CLIPS = int(os.environ.get("CPP_MAX_CLIPS", "4"))
TIMEOUT = int(os.environ.get("CPP_TIMEOUT", "900"))


def library():
    return {k: v for k, v in json.load(open(os.path.join(CPP, "shots.json"), encoding="utf-8")).items() if not k.startswith("_")}


def is_cpp(st):
    return bool(st) and st.get("kind") == "cpp"


def _norm(w):
    return re.sub(r"[^a-z0-9]", "", str(w).lower())


def cue_seconds(st, scene, chunks):
    """{cue name: seconds from the scene start} from the words the narrator says inside the scene (first match, like Studio.tsx)."""
    words = [w for c in chunks for w in c["words"] if scene["t0"] - 0.05 <= w["start"] < scene["t1"]]
    out = {}
    for c in st.get("cues") or []:
        target = _norm(str(c.get("at", "")).split()[0]) if c.get("at") else ""
        hit = next((w for w in words if _norm(w["w"]) == target), None) or next((w for w in words if target and _norm(w["w"]).startswith(target)), None)
        if hit is not None:
            out[c["name"]] = round(max(0.0, hit["start"] - scene["t0"]), 3)
    return out


def build():
    subprocess.run(["bash", os.path.join(CPP, "build.sh")], check=True, cwd=CPP)


def render_one(st, scene, chunks, out):
    name = st["shot"]
    if name not in library():
        raise RuntimeError(f"unknown cutaway shot {name!r}")
    dur = scene["t1"] - scene["t0"] + TAIL
    n = int(round(dur * FPS))
    cues = cue_seconds(st, scene, chunks)
    cmd = [os.path.join(CPP, "build", name), str(RW), str(RH), str(FPS), str(n)]
    for k, v in {**cues, **{k: v for k, v in (st.get("params") or {}).items() if isinstance(v, (int, float))}}.items():
        cmd += ["--cue", f"{k}={v}"]
    enc = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{RW}x{RH}", "-r", str(FPS),
           "-i", "-", "-vf", "scale=1080:1920:flags=lanczos", "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", out]
    print(f"+ cpp cutaway {name} {n} frames, cues {cues}", flush=True)
    t = time.time()
    r = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    e = subprocess.Popen(enc, stdin=r.stdout)
    r.stdout.close()
    e.wait(timeout=TIMEOUT)
    r.wait(timeout=60)
    if r.returncode or e.returncode:
        raise RuntimeError(f"render exit {r.returncode}/{e.returncode}")
    print(f"  cutaway done in {time.time() - t:.0f}s", flush=True)
    return dur


def render_all(work, plan):
    clips = [s for s in plan["scenes"] if is_cpp(s.get("studio"))]
    if not clips:
        return {}
    pub = os.path.join(ROOT, "studio", "public", "clips")
    os.makedirs(pub, exist_ok=True)
    done, notes = {}, []
    try:
        build()
    except Exception as e:
        notes.append(f"cutaway build failed: {e}")
        clips = []
    for s in clips[MAX_CLIPS:]:
        notes.append(f"scene {s['i']}: over the {MAX_CLIPS}-cutaway limit, dropped")
    for s in clips[:MAX_CLIPS]:
        try:
            done[s["i"]] = render_one(s["studio"], s, plan["chunks"], os.path.join(pub, f"s{s['i']}.mp4"))
        except Exception as e:
            notes.append(f"scene {s['i']} (cpp {s['studio'].get('shot')}) failed: {type(e).__name__} {e}")
    for n in notes:
        print("cpp:", n, flush=True)
    if notes:
        with open(os.path.join(work, "cpp_notes.txt"), "w") as f:
            f.write("\n".join(notes))
    return done


def apply(plan, lens):
    """Rendered cutaways stay; failed ones are replaced by their `fallback` studio block (or the map when there is none)."""
    for s in plan["scenes"]:
        st = s.get("studio")
        if is_cpp(st) and s["i"] not in lens:
            s["studio"] = st.get("fallback") or None
    return plan
