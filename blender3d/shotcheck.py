"""Pre-render shot check (Dec 28 2026): three small test frames per 3D shot, rendered BEFORE the full render, with automatic flags.
  python blender3d/shotcheck.py WORKDIR SPEC [--alert]      (WORKDIR holds timing.json, as for engine.py)

Why: the Great Hedge long video had shots orbiting an unfinished wall, and nonsense frames, that only showed up after hours of rendering.
For each shot: stills at 15%, 50%, 85% of the shot (270 px, 4 samples, about 2 s each), plus the same stills with the subject prop hidden.
The pixels that change when the subject is hidden are the subject; so we know, without any model, how much of the frame it fills.
Flags (ERRORS block the render, like pipeline/gate.py):
  - subject barely visible (under 4% of the frame in 2+ of 3 frames): orbit around nothing, or subject too small / off screen
  - frame is empty (no detail in the middle of the frame)
  - nothing changes between the 15% and the 85% frame in a shot longer than 2.5 s
  - subject fills the whole frame in 2+ frames  [warning]
Escape for a deliberate shot: spec `shot_skip: [line, ...]`. Writes WORKDIR/shotcheck/sheet.jpg (contact sheet) and sends it to Telegram.
"""
import json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
import check as bcheck  # noqa: E402

FRACS = (0.15, 0.5, 0.85)
RES, SAMPLES = 270, 4
MIN_COVER, FULL_COVER, EMPTY_STD, MIN_CHANGE, MAX_PLAIN = 0.04, 0.92, 6.0, 2.0, 0.60


def analyse(a_imgs, b_imgs, secs, moving_ok=False):
    """a_imgs: three frames; b_imgs: the same with the subject hidden. Returns (errors, warnings, coverages). Pure numpy: unit tested."""
    import numpy as np
    errs, warns, cov = [], [], []
    low = full = 0
    for a, b in zip(a_imgs, b_imgs):
        a = np.asarray(a, dtype=np.int16)
        b = np.asarray(b, dtype=np.int16)
        c = float((np.abs(a - b).max(axis=2) > 14).mean())
        cov.append(round(c, 3))
        low += c < MIN_COVER
        full += c > FULL_COVER
    if low >= 2:
        errs.append(f"the subject fills under 4% of the frame in {low} of 3 test frames (best {max(cov) * 100:.1f}%): orbit around nothing, subject too small, gone, or off screen")
    elif full >= 2:
        warns.append("the subject fills the whole frame: the camera may be inside it")
    g = [np.asarray(x, dtype=np.float32).mean(axis=2) for x in a_imgs]
    h, w = g[0].shape
    centre = g[1][h // 5: h * 4 // 5, w // 5: w * 4 // 5]
    if float(centre.std()) < EMPTY_STD:
        errs.append(f"the middle of the frame is empty (detail {centre.std():.1f}, needs {EMPTY_STD})")
    plain = []
    for x, y, z in zip(g, a_imgs, b_imgs):  # plain ground / sky = pixels with almost no local detail, NOT counting the subject itself
        gy, gx = np.gradient(x)
        sub = np.abs(np.asarray(y, dtype=np.int16) - np.asarray(z, dtype=np.int16)).max(axis=2) > 14
        plain.append(float(((np.hypot(gx, gy) < 1.2) & ~sub).mean()))
    if sum(p > MAX_PLAIN for p in plain) >= 2:
        errs.append(f"plain ground or sky (outside the subject) fills {max(plain) * 100:.0f}% of the test frames (limit {int(MAX_PLAIN * 100)}%): too much empty space, bring the camera closer or add scene")
    moved = float((np.abs(g[0] - g[2]) > 12).mean())  # share of pixels that differ (small hopping seeds count, a whole-frame mean would not)
    if secs > 2.5 and float(np.abs(g[0] - g[2]).mean()) < MIN_CHANGE and moved < 0.004:
        errs.append(f"nothing changes between the start and the end of this {secs:.0f} s shot")
    return errs, warns, cov


def render(work, spec_path, times, hide, name, res=RES):
    cmd = [sys.executable, os.path.join(HERE, "engine.py"), "--work", work, "--spec", spec_path, "--res", str(res),
           "--samples", str(SAMPLES), "--still", ",".join(f"{t:.2f}" for t in times), "--outname", name]
    if hide:
        cmd += ["--hide", ",".join(hide)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("engine failed:\n" + (r.stdout + r.stderr)[-1500:])
    return [os.path.join(work, name, f"still_{t:06.2f}.png") for t in times]


def run(work, spec_path, only=None):
    from PIL import Image, ImageDraw
    spec = json.load(open(spec_path, encoding="utf-8"))
    B = spec["blender"]
    timing = json.load(open(os.path.join(work, "timing.json"), encoding="utf-8"))
    props = bcheck.prop_map(B)
    skip = set(spec.get("shot_skip") or [])
    land = B.get("aspect") in ("16:9", "landscape")  # the real aspect ratio: long form is 16:9 (Dec 28)
    res = 480 if land else RES
    errs, warns, tiles = [], [], []
    for sh, t0, t1 in bcheck.shot_spans(spec, timing):
        if sh.get("cam") in ("map", "painted"):
            continue
        ln = bcheck.line_of(sh)
        if ln in skip or (only and ln not in only):
            continue
        ids = [i for i in bcheck.subject_ids(sh, props, ln) if i in props]
        times = [round(t0 + (t1 - t0) * f, 2) for f in FRACS]
        a = [Image.open(p).convert("RGB") for p in render(work, spec_path, times, [], f"shotcheck/a{ln}", res)]
        b = [Image.open(p).convert("RGB") for p in render(work, spec_path, times, ids, f"shotcheck/b{ln}", res)] if ids else a
        e, w, cov = analyse(a, b, t1 - t0)
        errs += [f"shot at line {ln}: {x}" for x in e]
        warns += [f"shot at line {ln}: {x}" for x in w]
        tiles.append((ln, a, cov, bool(e)))
    sheet = os.path.join(work, "shotcheck", "sheet.jpg")
    os.makedirs(os.path.dirname(sheet), exist_ok=True)
    if tiles:
        tw, th = (480, 270) if land else (RES * 9 // 16, RES)
        rows = (len(tiles) + 1) // 2
        im = Image.new("RGB", (tw * 6, th * rows), (20, 20, 20)) if not land else Image.new("RGB", (tw * 3, th * len(tiles)), (20, 20, 20))
        for k, (ln, a, cov, bad) in enumerate(tiles):
            ox, oy = ((k % 2) * tw * 3, (k // 2) * th) if not land else (0, k * th)
            for j, fr in enumerate(a):
                im.paste(fr.resize((tw, th)), (ox + j * tw, oy))
            d = ImageDraw.Draw(im)
            d.text((ox + 4, oy + 4), f"line {ln}  cover {cov}" + ("  BLOCKED" if bad else ""), fill=(255, 60, 60) if bad else (255, 255, 0))
        im.save(sheet, quality=82)
    return errs, warns, sheet


def telegram(sheet, errs, warns, name):
    tok = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not tok:
        return
    import deliver
    cid = deliver.chat_id(tok)
    head = f"{'⛔ Reel ' + name + ' NOT rendered: shot check failed' if errs else '🎞️ Shot check passed for ' + name}"
    body = "\n".join(["• " + e for e in errs] + ["⚠ " + w for w in warns])
    deliver.call(tok, "sendMessage", {"chat_id": cid, "text": (head + "\n\n" + body)[:3900]})
    if os.path.exists(sheet):
        deliver.call(tok, "sendPhoto", {"chat_id": cid, "caption": "Test frames per shot (start, middle, end)"},
                     files={"photo": ("shots.jpg", open(sheet, "rb").read(), "image/jpeg")})


if __name__ == "__main__":
    work, spec_path = sys.argv[1], sys.argv[2]
    only = {int(x) for x in sys.argv[sys.argv.index("--lines") + 1].split(",")} if "--lines" in sys.argv else None
    try:
        errs, warns, sheet = run(work, spec_path, only)
    except (Exception, SystemExit) as ex:  # a broken checker must not stop a daily reel: say so and carry on (check failures still block)
        print("shot check could not run, rendering anyway:", ex)
        sys.exit(0)
    for w in warns:
        print("warn:", w)
    for e in errs:
        print("ERROR:", e)
    print("shot check:", "FAILED" if errs else "ok")
    try:
        if "--alert" in sys.argv:
            telegram(sheet, errs, warns, os.path.splitext(os.path.basename(spec_path))[0])
    except Exception as ex:
        print("telegram failed:", ex)
    sys.exit(1 if errs else 0)
