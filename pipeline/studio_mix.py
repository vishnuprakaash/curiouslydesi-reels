"""Composite Remotion "studio" scenes (studio/) over the map footage.

  composite(work) -> path of an mp4 with picture + mix.wav audio, or None if the spec has no studio scene.

Needs WORKDIR/{spec.json,timing.json,video_noaudio.mp4,mix.wav}. Used by make_reel.py (daily reels)
and make_mixed.py (samples).
"""
import json, os, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable


def has_studio(spec):
    return any(s.get("studio") for s in spec.get("scenes", []))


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
