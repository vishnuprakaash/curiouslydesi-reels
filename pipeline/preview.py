"""Quick layout check without voice: fake word timings (~2.9 words/s) + contact sheet.

  python pipeline/preview.py specs/2026-12-09.json   -> out/2026-12-09-preview/qa/sheet.jpg
"""
import json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec_path = os.path.abspath(sys.argv[1])
work = os.path.join(ROOT, "out", os.path.splitext(os.path.basename(spec_path))[0] + "-preview")
os.makedirs(work, exist_ok=True)
spec = json.load(open(spec_path, encoding="utf-8"))
json.dump(spec, open(os.path.join(work, "spec.json"), "w", encoding="utf-8"), ensure_ascii=False)
t, lines = 0.25, []
for raw in spec["lines"]:
    st, ws = t, []
    for d, sp, tail, pl in re.findall(r"\{([^|}]*)\|([^}]*)\}([^\s{]*)|(\S+)", raw):
        n = len((sp or pl).split())
        ws.append({"w": pl or d + tail, "start": round(t, 3), "end": round(t + 0.34 * n - 0.05, 3)})
        t += 0.34 * n
    lines.append({"text": raw, "start": round(st, 3), "end": round(t, 3), "words": ws})
    t += 0.3
json.dump({"duration": round(t, 3), "lines": lines}, open(os.path.join(work, "timing.json"), "w"))
print(f"estimated length {t:.1f}s (target 45-59)")
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
import visual_check  # noqa: E402  (same check make_reel.py enforces; shown here so it can be fixed while laying out)
visual_check.run(spec, json.load(open(os.path.join(work, "timing.json"))))
subprocess.run([sys.executable, os.path.join(ROOT, "pipeline", "render.py"), work, "sheet"], check=True)
print("sheet:", os.path.join(work, "qa", "sheet.jpg"))

# Studio scenes (animated diorama/pot) are drawn by Remotion: render one still per studio scene,
# near its end, into qa/studio.jpg. Needs node + a Chromium (REMOTION_BROWSER or Playwright's).
if any(s.get("studio") for s in spec.get("scenes", [])):
    import glob, shutil
    try:
        sdir = os.path.join(ROOT, "studio")
        if not os.path.isdir(os.path.join(sdir, "node_modules")):
            subprocess.run(["npm", "ci", "--no-audit", "--no-fund"], check=True, cwd=sdir)
        subprocess.run([sys.executable, os.path.join(ROOT, "pipeline", "export_plan.py"), work], check=True)
        pub = os.path.join(sdir, "public"); os.makedirs(os.path.join(pub, "fonts"), exist_ok=True)
        for f in glob.glob(os.path.join(ROOT, "assets", "fonts", "Montserrat*")):
            shutil.copy(f, os.path.join(pub, "fonts"))
        shutil.copy(os.path.join(work, "plan.json"), pub)
        T = json.load(open(os.path.join(work, "plan.json")))["T"]
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x0a1430:s=1080x1920:d={T + 1}",
                        "-r", "30", "-c:v", "libx264", "-pix_fmt", "yuv420p", os.path.join(pub, "map.mp4")], check=True)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", str(T + 1),
                        os.path.join(pub, "mix.wav")], check=True)
        browser = os.environ.get("REMOTION_BROWSER") or next(iter(glob.glob("/opt/pw-browsers/chromium-*/chrome-linux*/chrome")), "")
        from PIL import Image
        ims = []
        for sc in json.load(open(os.path.join(work, "plan.json")))["scenes"]:
            if not sc.get("studio") or sc["studio"].get("kind") in ("horizon", "vox", "breakdown3d", "route", "game"):
                continue  # film-style clips are rendered only in the real reel run
            png = os.path.join(work, "qa", f"studio_{sc['i']:02d}.png")
            cmd = ["npx", "remotion", "still", "src/index.ts", "Reel", png, f"--frame={int((sc['t1'] - 0.25) * 30)}", "--log=error"]
            if browser:
                cmd.append(f"--browser-executable={browser}")
            subprocess.run(cmd, check=True, cwd=sdir)
            ims.append(Image.open(png).convert("RGB").resize((270, 480)))
        cols = 5
        sheet = Image.new("RGB", (270 * cols, 480 * ((len(ims) + cols - 1) // cols)))
        for k, im in enumerate(ims):
            sheet.paste(im, ((k % cols) * 270, (k // cols) * 480))
        sheet.save(os.path.join(work, "qa", "studio.jpg"), quality=85)
        print("studio sheet:", os.path.join(work, "qa", "studio.jpg"))
        sys.path.insert(0, os.path.join(ROOT, "pipeline"))
        import cover  # the Instagram cover, so it can be checked with the stills
        shutil.copy(cover.make(work), os.path.join(work, "qa", "cover.jpg"))
    except Exception as e:  # preview only: never block the script on this
        print("studio preview skipped:", e)
