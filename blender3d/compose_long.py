"""16:9 long-form compose (Dec 27 2026): rendered chunks + voice + spec -> episode.mp4 (1920x1080), preview, thumbnail.

  python blender3d/compose_long.py WORK [--workers 4] [--only SECONDS]

WORK holds spec.json, timing.json, voice.wav and chunks/NNN.mp4. Each chunk is a 4 s piece of the 3D render (48 frames at 12 fps,
already interpolated to 24 fps by the render job), so chunk i covers [4i, 4i+4) seconds and chunks are composed in parallel.
Overlays: chapter title cards, stat cards, subtitles (the spoken word in saffron), the satellite map windows from the spec's
map shots (zooming into the 3D camera pose), the closing quiz card. Reuses compose.py (map, fonts, easing); every layout is landscape.
"""
import glob, json, math, os, re, subprocess, sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from PIL import Image, ImageDraw

W, H, FPS = 1920, 1080, 24
CHUNK_S = 4.0
import compose as C

C.W, C.H, C.FPS = W, H, FPS
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "pipeline"))
import render as R

R.W, R.H = W, H  # the satellite map renderer draws at the new size
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
R.TOPSHADE = (1 - 0.35 * np.clip(1 - _yy / 260, 0, 1))[..., None]
R.VIGNETTE = R.TOPSHADE * (1 - 0.35 * (((_xx - W / 2) / (W * 0.75)) ** 2 + ((_yy - H / 2) / (H * 0.7)) ** 2)).clip(0.5, 1)[..., None]
R.XCOL = np.arange(W, dtype=np.float32)[None, :, None]
del _yy, _xx
text, panel, ease, pop, font = C.text, C.panel, C.ease, C.pop, C.font
COL, BLACK, XBOLD = C.COL, C.BLACK, C.XBOLD


class Long(C.Reel):
    def _chunks(self):  # subtitles: up to 9 words, broken at punctuation
        out = []
        for ln in self.L:
            cur = []
            for w in ln["words"]:
                cur.append(w)
                if len(cur) >= 9 or (len(cur) >= 4 and re.search(r"[.,!?:;]$", w["w"])):
                    out.append(cur)
                    cur = []
            if cur:
                out.append(cur)
        return out

    def captions(self, dr, t):
        if t > self.T - 0.8:
            return
        ch = None
        for i, c in enumerate(self.chunks):
            nxt = self.chunks[i + 1][0]["start"] if i + 1 < len(self.chunks) else self.T
            if c[0]["start"] - 0.02 <= t < min(c[-1]["end"] + 0.3, nxt):
                ch = c
                break
        if not ch:
            return
        e = ease((t - ch[0]["start"]) / 0.15)
        sz = 50
        f = font(BLACK, sz)
        rows, cur = [], []
        for w in ch:
            trial = " ".join(v["w"] for v in cur + [w])
            if cur and f.getlength(trial) > W - 360:
                rows.append(cur)
                cur = [w]
            else:
                cur.append(w)
        rows.append(cur)
        y = H - 118 - (len(rows) - 1) * 32 + (1 - e) * 10
        for row in rows:
            s_row = " ".join(v["w"] for v in row)
            x0 = W / 2 - f.getlength(s_row) / 2
            for v in row:
                active = v["start"] - 0.03 <= t < v["end"] + 0.06
                text(dr, (x0, y), v["w"], sz, COL["saffron"] if active else COL["white"], BLACK, "lm", 0.35 + 0.65 * e, 5)
                x0 += f.getlength(v["w"] + " ")
            y += 64

    def overlay(self, t):
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dr = ImageDraw.Draw(im)
        text(dr, (56, 52), "@curiouslydesi", 28, COL["white"], XBOLD, "lm", 0.65, 2)
        for c in self.cards:
            k = c.get("kind")
            t0 = c["t0"]
            t1 = min(c["t1"], t0 + (3.6 if k == "title" else 4.2)) if k in ("title", "stat") else c["t1"]
            if not (t0 - 0.05 <= t <= t1):
                continue
            a = min(ease((t - t0) / 0.35), ease((t1 - t) / 0.35))
            col = COL.get(c.get("color", "saffron"), COL["saffron"])
            if k == "title":
                big = c["text"]
                sz = 76
                while font(BLACK, sz).getlength(big) > W - 420 and sz > 40:
                    sz -= 4
                slide = (1 - ease((t - t0) / 0.5)) * 80
                x0, y0 = 90 - slide, H - 330
                panel(dr, (x0, y0, x0 + font(BLACK, sz).getlength(big) + 90, y0 + 150), a, edge=col)
                text(dr, (x0 + 45, y0 + 38), str(c.get("sub", "")), 26, col, XBOLD, "lm", a)
                text(dr, (x0 + 45, y0 + 98), big, sz, COL["white"], BLACK, "lm", a)
            elif k == "stat":
                p = pop(t, t0)
                if p <= 0:
                    continue
                w_, h_ = 640, 230
                x0 = 80 if c.get("side") == "l" else W - 80 - w_
                y0 = 150
                cx, cy = x0 + w_ / 2, y0 + h_ / 2
                panel(dr, (cx - w_ / 2 * p, cy - h_ / 2 * p, cx + w_ / 2 * p, cy + h_ / 2 * p), min(1, a * 1.5), edge=col)
                sz = 84
                while font(BLACK, sz).getlength(c["text"]) > w_ - 60 and sz > 34:
                    sz -= 4
                text(dr, (cx, cy - 30), c["text"], int(sz * min(1, p)), col, BLACK, "mm", a)
                subs = str(c.get("sub", ""))
                ssz = 26
                while font(XBOLD, ssz).getlength(subs) > w_ - 50 and ssz > 16:
                    ssz -= 2
                text(dr, (cx, cy + 62), subs, int(ssz * min(1, p)), COL["white"], XBOLD, "mm", a)
        self.quiz_card(dr, t)
        self.captions(dr, t)
        return im

    def quiz_card(self, dr, t):
        q = self.spec.get("quiz")
        if not q:
            return
        ln = self.L[-1]
        ts = ln["start"] + 5.0
        if t < ts or t > self.T - 0.2:
            return
        a = ease((t - ts) / 0.4)
        panel(dr, (330, 150, W - 330, 560), a, edge=COL["saffron"])
        text(dr, (W / 2, 205), "QUICK QUIZ", 34, COL["saffron"], BLACK, "mm", a)
        text(dr, (W / 2, 275), str(q["question"]), 46, COL["white"], XBOLD, "mm", a)
        for i, o in enumerate(q["options"]):
            ox = ease((t - ts - 0.3 - 0.2 * i) / 0.3)
            yy = 360 + i * 70
            dr.rounded_rectangle((420, yy - 28, W - 420, yy + 28), 20, fill=(255, 255, 255, int(40 * ox)), outline=(255, 153, 51, int(255 * ox)), width=3)
            text(dr, (470, yy), "ABC"[i], 34, COL["saffron"], BLACK, "lm", ox)
            text(dr, (550, yy), o, 34, COL["white"], XBOLD, "lm", ox)
        text(dr, (W / 2, 532), "TEST YOURSELF ON DAILYQUIZ.IN", 26, COL["white"], XBOLD, "mm", ease((t - ts - 1.2) / 0.4))


def frame_gen(path, w, h):
    pr = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    while True:
        buf = pr.stdout.read(w * h * 3)
        if len(buf) < w * h * 3:
            break
        yield Image.frombytes("RGB", (w, h), buf)
    pr.wait()


_R = [None]


def _stem(c):
    return int(os.path.splitext(os.path.basename(c))[0])


def reel(work):
    if _R[0] is None:
        _R[0] = Long(work)
    return _R[0]


def do_chunk(args):
    work, i, path = args
    seg = os.path.join(work, "seg", f"{i:03d}.mp4")
    if os.path.exists(seg):
        return seg
    import faulthandler
    faulthandler.dump_traceback_later(240, repeat=True)  # a chunk should take about a minute: if not, the log shows where it is stuck
    print("start chunk", i, path, flush=True)
    r = reel(work)
    probe = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", path]).decode().strip().split(",")
    if not probe[0]:
        raise RuntimeError(f"chunk {path} has no video stream (size {os.path.getsize(path)})")
    w, h = int(probe[0]), int(probe[1])
    grad = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    shade = 1 - 0.5 * np.clip((grad - 0.70) / 0.30, 0, 1)  # darker toward the bottom so subtitles read
    os.makedirs(os.path.dirname(seg), exist_ok=True)
    enc = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p", seg + ".part.mp4"], stdin=subprocess.PIPE)
    for k, raw in enumerate(frame_gen(path, w, h)):
        if k >= int(CHUNK_S * FPS):  # a render chunk can carry a few extra frames (101, not 96): they would push every later picture late
            break
        t = i * CHUNK_S + k / FPS
        im = raw.resize((W, H), Image.LANCZOS) if (w, h) != (W, H) else raw
        im = r.zoom_blend(im, t)
        arr = (np.asarray(im, dtype=np.float32) * shade).astype(np.uint8)
        base = Image.fromarray(arr).convert("RGBA")
        base.alpha_composite(r.overlay(t))
        enc.stdin.write(base.convert("RGB").tobytes())
    enc.stdin.close()
    if enc.wait():
        raise SystemExit(f"ffmpeg failed on chunk {i}")
    os.replace(seg + ".part.mp4", seg)
    faulthandler.cancel_dump_traceback_later()
    return seg


def mix_long(work, T):
    """Voice (-16 LUFS) + the documentary-pluck bed 14 LU under it, looped a whole number of times, final -14 LUFS.
    Four small ffmpeg steps: pipeline/mix.py's single command with an endless music loop never exits on a 10-minute voice."""
    def ff(*a):
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *a], check=True, timeout=900)
    music = os.path.join(os.path.dirname(HERE), "assets", "music", "docu-pluck.mp3")
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", music]))
    v, b1, bed = (os.path.join(work, n) for n in ("v.wav", "bed1.wav", "bed.wav"))
    ff("-i", os.path.join(work, "voice.wav"), "-af", "aresample=48000,loudnorm=I=-16:TP=-2:LRA=11", "-c:a", "pcm_s16le", v)
    ff("-i", music, "-af", "aresample=48000,loudnorm=I=-30:TP=-6:LRA=7", "-c:a", "pcm_s16le", b1)
    ff("-stream_loop", str(int(T // dur) + 1), "-i", b1, "-t", f"{T:.3f}", "-af", f"afade=t=in:d=1.0,afade=t=out:st={max(0, T - 1.5):.2f}:d=1.5", "-c:a", "pcm_s16le", bed)
    ff("-i", v, "-i", bed, "-filter_complex", "[0:a][1:a]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[o]",
       "-map", "[o]", "-ac", "2", "-t", f"{T:.3f}", os.path.join(work, "mix.wav"))
    for f in (v, b1, bed):
        os.remove(f)
    print("mix.wav", round(T, 1), "s", flush=True)


def main(work, workers=4, only=None, part=None, assemble=False):
    r = Long(work)
    chunks = sorted((c for c in glob.glob(os.path.join(work, "chunks", "*.mp4")) if os.path.getsize(c) > 2000),  # numeric order; a surplus empty last chunk is skipped
                    key=lambda c: int(os.path.splitext(os.path.basename(c))[0]))
    if part:  # matrix job: compose only chunks [a, b) and stop (the assemble job joins the segments)
        a, b = part
        todo = [(work, _stem(c), c) for c in chunks if a <= _stem(c) < b]
        print(f"part {a}-{b}: {len(todo)} chunks of {len(chunks)}", flush=True)
        with Pool(workers) as p:
            for s in p.imap(do_chunk, todo):
                print("composed", s, flush=True)
        return
    mix_long(work, r.T)
    if assemble:
        segs = sorted(glob.glob(os.path.join(work, "seg", "*.mp4")))
        print(len(segs), "segments", flush=True)
        need = int(r.T // CHUNK_S)  # a last piece under 4 s is covered by the final segment's padding
        if len(segs) < need:  # never deliver a video that stops early (an earlier attempt shipped 99 of 130 segments)
            raise SystemExit(f"only {len(segs)} segments for {r.T:.0f} s of voice (need {need}); not assembling")
    else:
        if only:
            chunks = chunks[: max(1, int(only / CHUNK_S))]
        print(len(chunks), "chunks,", r.T, "s of voice", flush=True)
        with Pool(workers) as p:
            segs = []
            for s in p.imap(do_chunk, [(work, _stem(c), c) for c in chunks]):
                segs.append(s)
                if len(segs) % 10 == 0:
                    print(f"composed {len(segs)}/{len(chunks)}", flush=True)
    lst = os.path.join(work, "segs.txt")
    open(lst, "w").write("".join(f"file '{os.path.abspath(s)}'\n" for s in segs))
    out = os.path.join(work, "episode.mp4")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-i", os.path.join(work, "mix.wav"),
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], check=True)
    print("episode.mp4", round(os.path.getsize(out) / 1e6, 1), "MB", flush=True)
    # small preview for Telegram (bot upload limit is 50 MB)
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", out, "-vf", "scale=854:480", "-c:v", "libx264", "-preset", "veryfast", "-crf", "30",
                    "-maxrate", "560k", "-bufsize", "1120k", "-c:a", "aac", "-b:a", "64k", "-movflags", "+faststart", os.path.join(work, "preview.mp4")], check=True)
    # chapters for the YouTube description
    ch = []
    for c in r.spec.get("chapters", []):
        s = r.L[c["line"]]["start"]
        ch.append(f"{int(s // 60)}:{int(s % 60):02d} {c['title'].title()}")
    if ch and not ch[0].startswith("0:00"):
        ch[0] = "0:00 " + ch[0].split(" ", 1)[1]
    open(os.path.join(work, "chapters.txt"), "w").write("\n".join(ch) + "\n")
    # QA contact sheet: one still every 20 s
    n = int(r.T // 20)
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", out, "-vf", f"fps=1/20,scale=480:270,tile=6x{max(1, math.ceil(n / 6))}", "-frames:v", "1",
                    os.path.join(work, "contact.jpg")], check=True)
    # QA scans: frozen and black stretches
    with open(os.path.join(work, "qa.txt"), "w") as f:
        for flt in ("freezedetect=n=-60dB:d=2", "blackdetect=d=0.5:pix_th=0.05"):
            res = subprocess.run(["ffmpeg", "-hide_banner", "-i", out, "-vf", flt, "-an", "-f", "null", "-"], capture_output=True, text=True)
            f.write(f"== {flt}\n" + "\n".join(l for l in res.stderr.splitlines() if "freeze" in l or "black_" in l) + "\n")
    print(open(os.path.join(work, "qa.txt")).read()[:1500])


if __name__ == "__main__":
    a = sys.argv[1:]
    only = float(a[a.index("--only") + 1]) if "--only" in a else None
    wk = int(a[a.index("--workers") + 1]) if "--workers" in a else 4
    part = (int(a[a.index("--part") + 1]), int(a[a.index("--part") + 2])) if "--part" in a else None
    main(os.path.abspath(a[0]), wk, only, part, "--assemble" in a)
