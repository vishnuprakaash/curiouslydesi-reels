"""Archival photo footage for the reel pipeline (Dec 28 2026).   python archival/render.py WORK [SPEC_PATH]

WORK has spec.json + timing.json (the voice job's files). Writes WORK/ar_base.mp4: 720x1280, 24 fps, exactly round((voice + 1 s) * 24) frames, black
where no archival scene is on screen (pipeline/render.py lays it under the same captions, hook and overlays as the Blender footage, scene by scene).

It never decides anything the gate has not: it calls gate.require() on the spec first (same standing rules as every renderer), downloads the photos
from Wikimedia Commons with retries and REFUSES any that is not public domain / CC0 / CC BY(-SA), re-checks the real photo sizes against the spec,
then films each shot as a slow camera move (archival/geometry.py, the same maths the gate used to check the subject is in frame).
Free tools only: PIL + numpy + ffmpeg."""
import glob, json, os, re, subprocess, sys, time, urllib.error, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps
from archival import geometry
from archival.geometry import OUT_W as W, OUT_H as H

FPS = 24
API = "https://commons.wikimedia.org/w/api.php"
UA = "curiouslydesi-reels/1.0 (public-domain archival photos for educational short videos)"
DISSOLVE = 0.22        # seconds of cross-dissolve at a cut between shots
MAX_SHOT_S = 10.0      # a single photo move longer than this is a still image in disguise: add another shot


def _get(url, tries=6, binary=False):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read() if binary else json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and k < tries - 1:
                time.sleep(4 * (k + 1)); continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if k < tries - 1:
                time.sleep(4 * (k + 1)); continue
            raise


def _text(v):
    import html
    return html.unescape(re.sub(r"<[^>]+>", "", v or "")).strip()


def fetch(spec, work):
    """Download every photo of the spec; returns {id: meta}. Photos already in WORK/photos with a meta entry are kept (re-runs, tests)."""
    d = os.path.join(work, "photos")
    os.makedirs(d, exist_ok=True)
    mp = os.path.join(work, "archival_meta.json")
    meta = json.load(open(mp)) if os.path.exists(mp) else {}
    for p in spec["archival"]["photos"]:
        pid = p["id"]
        if pid in meta and os.path.exists(os.path.join(d, meta[pid]["file"])):
            continue
        if p.get("commons"):
            title = p["commons"]
            q = urllib.parse.urlencode({"action": "query", "titles": title, "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata",
                                        "iiurlwidth": 3200, "format": "json", "formatversion": "2"})
            pages = (_get(API + "?" + q).get("query") or {}).get("pages", [])
            if not pages or pages[0].get("missing"):
                raise SystemExit(f"photo {pid}: {title} not found on Commons")
            ii = pages[0]["imageinfo"][0]
            md = ii.get("extmetadata", {})
            g = lambda k: _text(md.get(k, {}).get("value", ""))
            url = ii["thumburl"] if (ii.get("width") or 0) > 3200 and ii.get("thumburl") else ii["url"]
            m = {"license": g("LicenseShortName") or g("UsageTerms"), "credit": g("Artist") or g("Credit"), "source": ii.get("descriptionurl"),
                 "date": g("DateTimeOriginal") or g("DateTime")}
        else:
            url = p["url"]
            m = {"license": p["license"], "credit": p["credit"], "source": p.get("source") or p["url"], "date": ""}
        fn = f"{pid}.jpg"
        raw = _get(url, binary=True)
        im = ImageOps.exif_transpose(Image.open(__import__("io").BytesIO(raw))).convert("RGB")
        # the declared size is the ORIGINAL's; a 3200 px render keeps the same shape, so compare by shape and scale
        full = (ii["width"], ii["height"]) if p.get("commons") else im.size
        im.save(os.path.join(d, fn), quality=93)
        meta[pid] = dict(m, file=fn, size=list(full), declared=p.get("size"), got=list(im.size))
        print(f"photo {pid}: {meta[pid]['license']!r}, {full[0]}x{full[1]}, fetched {im.size[0]}x{im.size[1]}", flush=True)
    json.dump(meta, open(mp, "w"), indent=1)
    return meta


def grade(im, mode):
    """One look for every photo: archival black-and-white (default) or natural. Darkened a little so the white captions read on top."""
    if mode == "natural":
        out = ImageOps.autocontrast(im, cutoff=0.5)
    else:
        g = ImageOps.autocontrast(ImageOps.grayscale(im), cutoff=0.8)
        out = ImageOps.colorize(g, (8, 7, 6), (246, 240, 228))   # faint warm paper tone, not pure grey
    return out


def prepare(spec, work, meta):
    """-> {photo id: {img: graded PIL image (<= 2600 px), bg: blurred full-frame backdrop, credit text}}"""
    mode = (spec["archival"].get("grade") or "bw")
    out = {}
    for pid, m in meta.items():
        im = Image.open(os.path.join(work, "photos", m["file"])).convert("RGB")
        if max(im.size) > 2600:
            s = 2600 / max(im.size)
            im = im.resize((round(im.size[0] * s), round(im.size[1] * s)), Image.LANCZOS)
        im = grade(im, mode)
        pw, ph = im.size
        x0, y0, x1, y1 = geometry.view_rect(pw, ph, "cover", [0.5, 0.5], 1.0)
        bg = im.resize((W, H), Image.BILINEAR, box=(x0, y0, x1, y1)).filter(ImageFilter.GaussianBlur(26))
        bg = Image.eval(bg, lambda v: int(v * 0.42))
        who = re.sub(r"\s+", " ", (m.get("credit") or "").strip())
        half = len(who) // 2
        if half and who[:half].strip() == who[half:].strip():
            who = who[:half].strip()          # Commons sometimes repeats the author ("Unknown authorUnknown author")
        who = who[:28] or "unknown"
        out[pid] = {"img": im, "bg": bg, "credit": f"Photo: {who} · Wikimedia Commons · {m.get('license', '')}"[:64]
                    if "commons" in (m.get("source") or "commons") else f"Photo: {who} · {m.get('license', '')}"[:64]}
    return out


def shot_frame(ph, shot, u):
    img = ph["img"]
    pw, phh = img.size
    mode = shot.get("mode", "cover")
    f, z = geometry.pose(shot, u)
    x0, y0, x1, y1 = geometry.view_rect(pw, phh, mode, f, z)
    if mode == "cover":
        return img.resize((W, H), Image.LANCZOS, box=(x0, y0, x1, y1))
    sc = W / (x1 - x0)
    ix0, iy0, ix1, iy1 = max(x0, 0), max(y0, 0), min(x1, pw), min(y1, phh)
    dw, dh = max(1, round((ix1 - ix0) * sc)), max(1, round((iy1 - iy0) * sc))
    fg = img.resize((dw, dh), Image.LANCZOS, box=(ix0, iy0, ix1, iy1))
    out = ph["bg"].copy()
    out.paste(fg, (round((ix0 - x0) * sc), round((iy0 - y0) * sc)))
    return out


def font(size):
    fp = next(iter(sorted(glob.glob(os.path.join(ROOT, "assets", "fonts", "Montserrat*Medium*")) + glob.glob(os.path.join(ROOT, "assets", "fonts", "Montserrat*")))), None)
    return ImageFont.truetype(fp, size) if fp else ImageFont.load_default()


def finish(arr, credit, rng):
    """Vignette, a darker lower third for the captions, faint film grain, and the photo credit (kept in the clear band between captions and the phone UI)."""
    a = arr.astype(np.float32)
    a *= FINISH[0]
    a += rng.standard_normal(a.shape[:2], dtype=np.float32)[..., None] * 3.2
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(im, "RGBA")
    d.text((26, int(H * 0.775)), credit, font=font(15), fill=(255, 255, 255, 165))
    return np.asarray(im)


def _finish_mask():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    vig = 1 - 0.42 * (((xx - W / 2) / (W / 2)) ** 2 * 0.6 + ((yy - H / 2) / (H / 2)) ** 2 * 0.4)
    low = 1 - 0.34 * np.clip((yy / H - 0.50) / 0.2, 0, 1) * np.clip((0.80 - yy / H) / 0.1, 0, 1) - 0.34 * np.clip((yy / H - 0.80) / 0.1, 0, 1)
    return (vig * low * 0.92)[..., None]


FINISH = [None]


def timeline(spec, tm, plan):
    """-> list of (t_start, t_end, [shots with start/end seconds]) for every archival scene."""
    L = tm["lines"]
    shots = sorted(spec["archival"]["shots"], key=lambda s: s["from_line"])
    scenes = []
    for x in plan.scenes:
        if x["s"].get("bg") != "archival":
            continue
        a = int(x["s"].get("from_line", 0))
        inside = [s for s in shots if a <= s["from_line"] < _scene_end_line(spec, a)]
        ss = []
        for j, s in enumerate(inside):
            t0 = L[s["from_line"]]["start"] if s["from_line"] > a else x["t0"]
            t1 = L[inside[j + 1]["from_line"]]["start"] if j + 1 < len(inside) else x["t1"]
            ss.append(dict(s, t0=t0, t1=t1))
        scenes.append((x["t0"], x["t1"], ss))
    return scenes


def _scene_end_line(spec, a):
    n = len(spec["lines"])
    nxt = [int(s.get("from_line", 0)) for s in spec["scenes"] if int(s.get("from_line", 0)) > a]
    return min(nxt) if nxt else n


def main(work, spec_path=None):
    work = os.path.abspath(work)
    spec_file = spec_path or os.path.join(work, "spec.json")
    import gate
    gate.require(spec_file)   # the standing rules, before anything is downloaded or drawn (fails closed)
    spec = json.load(open(os.path.join(work, "spec.json"), encoding="utf-8"))
    tm = json.load(open(os.path.join(work, "timing.json"), encoding="utf-8"))
    import archival_check, render as preel, avsync
    meta = fetch(spec, work)
    bad = archival_check.fetched_problems({k: dict(v, size=v["size"]) for k, v in meta.items()})
    plan = preel.Plan(work)
    scenes = timeline(spec, tm, plan)
    for t0, t1, ss in scenes:
        for s in ss:
            if s["t1"] - s["t0"] > MAX_SHOT_S:
                bad.append(f"archival shot at line {s['from_line']} lasts {s['t1'] - s['t0']:.1f}s (max {MAX_SHOT_S:.0f}s): add a second shot, a different photo or a new angle")
    if bad:
        raise SystemExit("ARCHIVAL BLOCKED:\n" + "\n".join("  - " + b for b in bad))
    phs = prepare(spec, work, meta)
    FINISH[0] = _finish_mask()
    total = round((tm["duration"] + 1.0) * FPS)
    out = os.path.join(work, "ar_base.mp4")
    enc = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    black = bytes(W * H * 3)
    rng = np.random.default_rng(1930)
    for f in range(total):
        t = f / FPS
        win = next((w for w in scenes if w[0] - 0.5 <= t < w[1] + 0.5), None)
        if win is None or not win[2]:
            enc.stdin.write(black)
            continue
        ss = win[2]
        k = max([i for i, s in enumerate(ss) if s["t0"] <= t] or [0])
        s = ss[k]
        u = min(1.0, max(0.0, (t - s["t0"]) / max(0.1, s["t1"] - s["t0"])))
        fr = shot_frame(phs[s["photo"]], s, u)
        if k > 0 and 0 <= t - s["t0"] < DISSOLVE:   # dissolve from the end of the previous shot
            pv = ss[k - 1]
            prev = shot_frame(phs[pv["photo"]], pv, 1.0)
            a = (t - s["t0"]) / DISSOLVE
            fr = Image.blend(prev, fr, a)
        enc.stdin.write(finish(np.asarray(fr), phs[s["photo"]]["credit"], rng).tobytes())
    enc.stdin.close()
    enc.wait()
    p = avsync.frame_problem(avsync.frame_count(out), total, "ar_base.mp4")
    if p:
        raise SystemExit("AV SYNC: " + p)
    with open(os.path.join(work, "credits.md"), "w", encoding="utf-8") as fh:
        fh.write("# Photo credits\n\n" + "\n".join(f"- {k}: {v.get('credit') or 'unknown'}, {v.get('license')}, {v.get('source')}" for k, v in meta.items()) + "\n")
    print("ar_base.mp4", total, "frames")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
