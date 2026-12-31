"""Composite Remotion "studio" scenes (studio/) over the map footage.

  composite(work) -> path of an mp4 with picture + mix.wav audio, or None if the spec has no studio scene.

Needs WORKDIR/{spec.json,timing.json,video_noaudio.mp4,mix.wav}. Used by make_reel.py (daily reels)
and make_mixed.py (samples).
"""
import json, os, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable


def has_studio(spec):
    return any(s.get("studio") or s.get("show") for s in spec.get("scenes", []))


def composite(work):
    spec = json.load(open(os.path.join(work, "spec.json"), encoding="utf-8"))
    if not has_studio(spec):
        return None
    sdir = os.path.join(ROOT, "studio")
    if not os.path.isdir(os.path.join(sdir, "node_modules")):
        subprocess.run(["npm", "ci", "--no-audit", "--no-fund"], check=True, cwd=sdir)
    subprocess.run([PY, os.path.join(ROOT, "pipeline", "export_plan.py"), work], check=True)
    pub = os.path.join(sdir, "public")
    os.makedirs(os.path.join(pub, "fonts"), exist_ok=True)
    for f in os.listdir(os.path.join(ROOT, "assets", "fonts")):
        if f.startswith("Montserrat"):
            shutil.copy(os.path.join(ROOT, "assets", "fonts", f), os.path.join(pub, "fonts", f))
    shutil.copy(os.path.join(work, "video_noaudio.mp4"), os.path.join(pub, "map.mp4"))
    # film-style clips (anim/, HyperFrames): rendered first, played full-frame by the compositor
    import anim_clips, cpp_clips
    plan_path = os.path.join(work, "plan.json")
    plan = json.load(open(plan_path, encoding="utf-8"))
    shutil.rmtree(os.path.join(pub, "clips"), ignore_errors=True)
    cpp_lens = cpp_clips.render_all(work, plan)   # C++ cutaways (cpp3d/); a failed one falls back to its `fallback` studio block
    cpp_clips.apply(plan, cpp_lens)
    for s in plan["scenes"]:
        if s["i"] in cpp_lens and cpp_clips.is_cpp(s.get("studio")):
            s["studio"]["_clip_len"] = cpp_lens[s["i"]]
    lens = anim_clips.render_all(work, plan)
    for s in plan["scenes"]:
        if anim_clips.is_clip(s.get("studio")):
            if s["i"] in lens:
                s["studio"]["_clip_len"] = lens[s["i"]]
            else:
                s["studio"] = None  # clip failed or over the limit: the map shows instead
    json.dump(plan, open(plan_path, "w", encoding="utf-8"), ensure_ascii=False)
    for f in ("mix.wav", "plan.json"):
        shutil.copy(os.path.join(work, f), os.path.join(pub, f))
    raw = os.path.join(work, "studio_raw.mp4")
    cmd = ["npx", "remotion", "render", "src/index.ts", "Reel", raw, "--codec=h264", "--crf=18",
           f"--concurrency={os.cpu_count() or 2}", "--log=info"]
    if os.environ.get("REMOTION_BROWSER"):
        cmd.append(f"--browser-executable={os.environ['REMOTION_BROWSER']}")
    print("+ remotion render", flush=True)
    subprocess.run(cmd, check=True, cwd=sdir)
    return raw
