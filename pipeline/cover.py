"""Click-bait Instagram cover for a reel (RULE, Vishnu Dec 13): one frozen studio scene of the reel
with big hook text, 1080x1920, readable in the profile grid's 3:4 crop. Free: Remotion still.

  python pipeline/cover.py WORKDIR        -> WORKDIR/cover.jpg

Needs WORKDIR/spec.json + timing.json. Spec field (optional, falls back to the hook):
  "cover": {"text": "INDIA HAS A LIVE VOLCANO", "highlight": "VOLCANO", "kicker": "NOT A JOKE",
            "scene_line": 14, "at": 0.85, "focus": [540, 820]}
scene_line = from_line of the studio scene to freeze (default: the hero scene if it is a studio
scene, else the studio scene with the most elements); at = how far into that scene (0-1).
"""
import glob, json, os, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable


def cover_text(spec):
    c = spec.get("cover") or {}
    if c.get("text"):
        return c
    h = spec.get("hook") or {}
    txt = " ".join(x for x in (h.get("kicker"), h.get("big"), h.get("small")) if x)
    return {**c, "text": txt, "highlight": c.get("highlight") or h.get("big", "")}


def pick_scene(spec, plan, c):
    # film-style clips carry their own titles: only use one for the cover when scene_line names it
    clip = lambda s: s["studio"].get("kind") in ("horizon", "vox", "breakdown3d", "route", "game")
    studio = [s for s in plan["scenes"] if s.get("studio") and (not clip(s) or c.get("scene_line") is not None)]
    if not studio:
        return None
    by_line = {i: sc.get("from_line", 0) for i, sc in enumerate(spec["scenes"])}
    if c.get("scene_line") is not None:
        hit = [s for s in studio if by_line.get(s["i"]) == int(c["scene_line"])]
        if hit:
            return hit[0]
    hero = [s for s in studio if spec["scenes"][s["i"]].get("hero")]
    if hero:
        return hero[0]
    return max(studio, key=lambda s: len(json.dumps(s["studio"])))


def make(work):
    spec = json.load(open(os.path.join(work, "spec.json"), encoding="utf-8"))
    sdir = os.path.join(ROOT, "studio")
    if not os.path.isdir(os.path.join(sdir, "node_modules")):
        subprocess.run(["npm", "ci", "--no-audit", "--no-fund"], check=True, cwd=sdir)
    if not os.path.exists(os.path.join(work, "plan.json")):
        subprocess.run([PY, os.path.join(ROOT, "pipeline", "export_plan.py"), work], check=True)
    plan = json.load(open(os.path.join(work, "plan.json")))
    pub = os.path.join(sdir, "public")
    os.makedirs(os.path.join(pub, "fonts"), exist_ok=True)
    for f in glob.glob(os.path.join(ROOT, "assets", "fonts", "Montserrat*")):
        shutil.copy(f, os.path.join(pub, "fonts"))
    c = cover_text(spec)
    sc = pick_scene(spec, plan, c)
    frame = 0
    if sc:
        frame = int(max(0.0, (sc["t1"] - sc["t0"]) * float(c.get("at", 0.85))) * 30)
    json.dump({"text": c["text"], "highlight": c.get("highlight", ""), "kicker": c.get("kicker", ""), "focus": c.get("focus"),
               "scene": sc, "chunks": plan["chunks"], "frame": frame}, open(os.path.join(pub, "cover.json"), "w"), ensure_ascii=False)
    png = os.path.join(work, "cover.png")
    cmd = ["npx", "remotion", "still", "src/index.ts", "Cover", png, f"--frame={frame}", "--log=error"]
    browser = os.environ.get("REMOTION_BROWSER") or next(iter(glob.glob("/opt/pw-browsers/chromium-*/chrome-linux*/chrome")), "")
    if browser:
        cmd.append(f"--browser-executable={browser}")
    subprocess.run(cmd, check=True, cwd=sdir)
    from PIL import Image
    out = os.path.join(work, "cover.jpg")
    Image.open(png).convert("RGB").save(out, quality=93)
    os.remove(png)
    print("cover:", out)
    return out


if __name__ == "__main__":
    make(os.path.abspath(sys.argv[1]))
