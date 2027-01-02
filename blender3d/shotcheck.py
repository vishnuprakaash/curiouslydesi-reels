"""Pre-render shot check (Dec 28 2026): three small test frames per 3D shot, rendered BEFORE the full render, with automatic flags.
  python blender3d/shotcheck.py WORKDIR SPEC [--alert]      (WORKDIR holds timing.json, as for engine.py)

Why: the Great Hedge long video had shots orbiting an unfinished wall, and nonsense frames, that only showed up after hours of rendering.
For each shot: stills at 15%, 50%, 85% of the shot (270 px, 4 samples, about 2 s each), plus the same stills with the subject prop hidden.
The pixels that change when the subject is hidden are the subject; so we know, without any model, how much of the frame it fills.
Jan 2 2027 (cinematic checklist): the same frames also get the look checks in `look_checks` (bloom halo, flat subject texture, reflections
of lights on wet ground, atmosphere in hero shots) and the reel-wide `continuity` check (one grade, one mood). A hero shot also gets a
32-sample frame so the light shafts can be judged. Only the measurable ones block (flat texture in the lit part of the subject, a day shot in a night
reel); bloom halo, reflections and shafts are warnings because 270 px at 4 samples cannot prove them.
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


def _diff_thr(img):
    """Pixel difference that counts as 'the subject': 14 in a lit frame, less in a dark one (a night frame has little to difference)."""
    import numpy as np
    m = float(np.asarray(img, dtype=np.float32).mean())
    return max(4.0, min(14.0, m * 0.5))


def _plain_thr(gray):
    """Local gradient under which a pixel is 'plain': 1.2 in a lit frame, scaled down in a dark one (gradients shrink with brightness)."""
    return max(0.3, min(1.2, float(gray.mean()) / 50.0 * 1.2))


def analyse(a_imgs, b_imgs, secs, moving_ok=False):
    """a_imgs: three frames; b_imgs: the same with the subject hidden. Returns (errors, warnings, coverages). Pure numpy: unit tested."""
    import numpy as np
    errs, warns, cov = [], [], []
    low = full = 0
    for a, b in zip(a_imgs, b_imgs):
        a = np.asarray(a, dtype=np.int16)
        b = np.asarray(b, dtype=np.int16)
        c = float((np.abs(a - b).max(axis=2) > _diff_thr(a)).mean())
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
        sub = np.abs(np.asarray(y, dtype=np.int16) - np.asarray(z, dtype=np.int16)).max(axis=2) > _diff_thr(y)
        plain.append(float(((np.hypot(gx, gy) < _plain_thr(x)) & ~sub).mean()))
    if sum(p > MAX_PLAIN for p in plain) >= 2:
        errs.append(f"plain ground or sky (outside the subject) fills {max(plain) * 100:.0f}% of the test frames (limit {int(MAX_PLAIN * 100)}%): too much empty space, bring the camera closer or add scene")
    moved = float((np.abs(g[0] - g[2]) > 12).mean())  # share of pixels that differ (small hopping seeds count, a whole-frame mean would not)
    if secs > 2.5 and float(np.abs(g[0] - g[2]).mean()) < MIN_CHANGE and moved < 0.004:
        errs.append(f"nothing changes between the start and the end of this {secs:.0f} s shot")
    return errs, warns, cov


def _box(x, r):
    """Mean over a (2r+1) square window, zero-padded: numpy only (integral image)."""
    import numpy as np
    p = np.pad(x.astype(np.float64), r + 1, mode="edge")
    c = p.cumsum(0).cumsum(1)
    k = 2 * r + 1
    return (c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k])[: x.shape[0], : x.shape[1]] / (k * k)


def _lum(im):
    import numpy as np
    a = np.asarray(im, dtype=np.float32)
    return a[..., 0] * 0.2126 + a[..., 1] * 0.7152 + a[..., 2] * 0.0722


HOT = 232          # a pixel this bright is a light source (or its core)
MIN_HOT = 6        # fewer hot pixels than this: nothing to judge
MIN_HALO = 7.0     # luminance (0-255) the ring around a hot blob must be brighter than the far field, or it is a flat disc
FLAT_STD, FLAT_SHARE, LIT = 1.4, 0.80, 25.0
FLOOR = 12.0       # median luminance floor for the continuity check


def bloom_halo(im):
    """(hot pixel count, halo) where halo = mean luminance in a ring 3-9 px around the hot blobs minus the ring 10-26 px out (a bloom fades, a flat disc does not). None if no hot pixels."""
    import numpy as np
    L = _lum(im)
    hot = L >= HOT
    n = int(hot.sum())
    if n < MIN_HOT:
        return n, None
    near = _box(hot, 2) > 0.02
    mid = _box(hot, 9) > 0.004
    far = _box(hot, 26) > 0.0008
    ring = mid & ~near        # 3-9 px round the core: where a bloom is bright
    outer = far & ~mid        # 10-26 px: where it has faded
    if ring.sum() < 10 or outer.sum() < 30:
        return n, None
    return n, float(L[ring].mean() - L[outer].mean())


def flat_share(im, mask):
    """Share of the masked pixels with almost no local detail (std over 5x5 under FLAT_STD): a flat-colour surface."""
    import numpy as np
    L = _lum(im)
    mask = mask & (L >= LIT)          # texture cannot be judged in the dark: only the lit part of the subject counts
    if mask.sum() < 200:
        return None
    var = np.maximum(_box(L * L, 2) - _box(L, 2) ** 2, 0)
    flat = (np.sqrt(var) < FLAT_STD) & mask
    return float(flat.sum() / max(1, mask.sum()))


def reflection_score(im):
    """Correlation between where the lights are in the upper frame and the brightness of the ground columns under them. None if no lights."""
    import numpy as np
    L = _lum(im)
    h = L.shape[0]
    top, bot = L[: int(h * 0.6)], L[int(h * 0.6):]
    cols = (top >= HOT).sum(0).astype(np.float64)
    if cols.sum() < MIN_HOT:
        return None
    under = bot.mean(0)
    if cols.std() < 1e-6 or under.std() < 1e-6:
        return 0.0
    return float(np.corrcoef(cols, under)[0, 1])


def atmosphere_score(im):
    """(lifted-black level p2, low-frequency variation): scattering lifts the blacks and layers the distance."""
    import numpy as np
    L = _lum(im)
    h, w = L.shape
    blocks = L[: h // 16 * 16, : w // 16 * 16].reshape(h // 16, 16, w // 16, 16).mean(axis=(1, 3))
    return float(np.percentile(L, 2)), float(blocks.std())


def look_checks(a_imgs, b_imgs, ctx, hero=None):
    """-> (errors, warnings) for one shot. ctx: {"emitters": bool, "wet": bool}. hero: a hero-shot frame (or None)."""
    import numpy as np
    errs, warns = [], []
    flats, halos, refl = [], [], []
    for a, b in zip(a_imgs, b_imgs):
        A, B = np.asarray(a, dtype=np.int16), np.asarray(b, dtype=np.int16)
        sub = np.abs(A - B).max(axis=2) > 14
        if sub.mean() > 0.04:
            fs = flat_share(a, sub)
            if fs is not None:
                flats.append(fs)
        n, halo = bloom_halo(a)
        if halo is not None:
            halos.append(halo)
        r = reflection_score(a)
        if r is not None:
            refl.append(r)
    if len(flats) >= 2 and sum(f > FLAT_SHARE for f in flats) >= 2:
        errs.append(f"the subject is a flat colour ({max(flats) * 100:.0f}% of its pixels have no texture detail): add surface detail, wear or a texture")
    if ctx.get("emitters") and halos and sum(h < MIN_HALO for h in halos) >= max(2, len(halos) // 2 + 1):
        # a warning, not a block: lamp heads are 2-5 px in a 270 px, 4-sample test frame, too small to measure a bloom reliably (the synthetic-frame test pins the metric)
        warns.append(f"lights may be flat white discs (halo {max(halos):.1f} luminance over the background, wants {MIN_HALO}): they must bloom softly (lights layer, bloom layer); check the full-size frames")
    if ctx.get("wet") and refl and max(refl) < 0.10:
        warns.append(f"lights do not reflect on the ground (correlation {max(refl):.2f}): check the wet layer")
    if hero is not None:
        p2, low = atmosphere_score(hero)
        if p2 < 6.0 and low < 5.0:
            warns.append(f"hero shot shows no atmosphere (blacks {p2:.0f}, depth layering {low:.1f}): volumetric light or fog may be off")
    return errs, warns


def grade_stats(imgs):
    """(mean luminance, red/blue balance) of a shot, averaged over its test frames."""
    import numpy as np
    arr = np.stack([np.asarray(i, dtype=np.float32) for i in imgs])
    lum = float(np.median(_lum(arr.mean(0))))
    rb = float((arr[..., 0].mean() + 1.0) / (arr[..., 2].mean() + 1.0))
    return lum, rb


def continuity(stats):
    """stats: {line: (lum, rb)} -> (errors, warnings). One grade and one mood: no shot far from the rest of the reel."""
    import math
    if len(stats) < 3:
        return [], []
    lums = sorted(v[0] for v in stats.values())
    rbs = sorted(v[1] for v in stats.values())
    ml, mr = lums[len(lums) // 2], rbs[len(rbs) // 2]
    errs, warns = [], []
    for ln, (l, rb) in sorted(stats.items()):
        ratio = max(l, FLOOR) / max(ml, FLOOR)    # floor: two dark night shots are the same mood however dark
        if ratio > 5.0 or ratio < 1 / 5.0:
            errs.append(f"shot at line {ln}: brightness is {ratio:.1f}x the reel's median: a different time of day or grade (one grade, one mood for every shot)")
        elif ratio > 3.0 or ratio < 1 / 3.0:
            warns.append(f"shot at line {ln}: brightness is {ratio:.1f}x the reel's median")
        if abs(math.log(rb / mr)) > 0.6:
            warns.append(f"shot at line {ln}: colour balance differs from the rest of the reel (red/blue {rb:.2f} vs {mr:.2f}): one grade for every shot")
    return errs, warns


def render(work, spec_path, times, hide, name, res=RES, samples=SAMPLES):
    cmd = [sys.executable, os.path.join(HERE, "engine.py"), "--work", work, "--spec", spec_path, "--res", str(res),
           "--samples", str(samples), "--still", ",".join(f"{t:.2f}" for t in times), "--outname", name]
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
    import cinema_rules
    ctx = cinema_rules.frame_context(spec)
    stats = {}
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
        hero = None
        if sh.get("hero"):   # one frame with more samples so the light shafts can be judged
            hero = Image.open(render(work, spec_path, [round((t0 + t1) / 2, 2)], [], f"shotcheck/h{ln}", res, 32)[0]).convert("RGB")
        e2, w2 = look_checks(a, b, ctx, hero)
        e, w = e + e2, w + w2
        stats[ln] = grade_stats(a)
        errs += [f"shot at line {ln}: {x}" for x in e]
        warns += [f"shot at line {ln}: {x}" for x in w]
        tiles.append((ln, a, cov, bool(e)))
    ce, cw = continuity(stats)
    errs += ce
    warns += cw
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
