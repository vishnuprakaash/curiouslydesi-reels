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


def blender_cover(work, spec, plan, c):
    """Dec 27: when the cover scene is a Blender (bg: blender) scene, the cover is a frame of that 3D footage (bl_base.mp4) with the big hook
    text, not an unrelated studio scene. Returns the path, or None when the cover scene is not a Blender one."""
    import footage
    sc = sorted(spec["scenes"], key=lambda s: s.get("from_line", 0))
    want = c.get("scene_line")
    cand = [s for s in sc if footage.kind(s) and (want is None or int(s["from_line"]) == int(want))]
    if want is None or not cand:
        return None
    base = os.path.join(work, footage.file_of(footage.kind(cand[0])))   # Dec 28: archival photos can be the cover too
    if not os.path.exists(base):
        return None
    hit = next((x for x in plan["scenes"] if spec["scenes"][x["i"]].get("from_line") == cand[0]["from_line"]), None)
    if hit is None:
        return None
    t = hit["t0"] + max(0.0, (hit["t1"] - hit["t0"]) * float(c.get("at", 0.6)))
    png = os.path.join(work, "cover_bl.png")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", base, "-frames:v", "1", png], check=True)
    from PIL import Image, ImageDraw, ImageFont
    im = Image.open(png).convert("RGB").resize((1080, 1920))
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for y in range(900, 1920):  # dark gradient under the text, inside the 3:4 profile crop (y 240-1680)
        d.line([(0, y), (1080, y)], fill=(0, 0, 0, int(190 * min(1, (y - 900) / 350))))
    im = Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB")
    d = ImageDraw.Draw(im)
    fp = next(iter(sorted(glob.glob(os.path.join(ROOT, "assets", "fonts", "Montserrat*Black*")))), None) or \
        next(iter(sorted(glob.glob(os.path.join(ROOT, "assets", "fonts", "Montserrat*")))), None)
    font = ImageFont.truetype(fp, 118) if fp else ImageFont.load_default()
    hl = str(c.get("highlight", "")).upper()
    words, lines, cur = c["text"].upper().split(), [], []
    for w in words:
        trial = " ".join(cur + [w])
        if cur and d.textlength(trial, font=font) > 940:
            lines.append(cur); cur = [w]
        else:
            cur.append(w)
    lines.append(cur)
    y = 1330 - 70 * len(lines)
    for ln in lines:
        wlen = [d.textlength(w + " ", font=font) for w in ln]
        x = 540 - sum(wlen) / 2
        for w, wl in zip(ln, wlen):
            col = (255, 153, 31) if w.strip(".,!?") in hl.split() else (255, 255, 255)
            d.text((x + 4, y + 4), w, font=font, fill=(0, 0, 0)); d.text((x, y), w, font=font, fill=col)
            x += wl
        y += 140
    out = os.path.join(work, "cover.jpg")
    im.save(out, quality=93)
    os.remove(png)
    print("cover (3D frame):", out)
    return out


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
    done = blender_cover(work, spec, plan, c)
    if done:
        return done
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
