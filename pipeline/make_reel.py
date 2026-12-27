"""Spec -> finished reel. Every step is free and runs on the GitHub runner.

  python pipeline/make_reel.py specs/2026-12-09.json [--no-deliver]

Steps: validate spec -> visual check (blocks a spec that breaks the visual rules) -> Supertonic voice + Whisper timings -> sound cues -> render frames ->
mix audio -> mux (fits Telegram's 50 MB limit) -> QA contact sheet -> cover image -> Telegram.
Output folder: out/<spec name>/ (reel.mp4, cover.jpg, qa/sheet.jpg, spec.json, timing.json ...).
"""
import json, os, re, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable


def run(*args):
    print("+", " ".join(args), flush=True)
    subprocess.run(list(args), check=True, cwd=ROOT)


def validate(spec):
    """Fix what can be fixed, fail loudly on what can't."""
    for k in ("lines", "scenes", "hook"):
        if not spec.get(k):
            raise SystemExit(f"spec is missing '{k}'")
    n = len(spec["lines"])
    for s in spec["scenes"]:
        s["from_line"] = max(0, min(n - 1, int(s.get("from_line", 0))))
        if s.get("graphic") and not isinstance(s["graphic"], dict):
            s["graphic"] = None
        s["map"] = [m for m in (s.get("map") or []) if isinstance(m, dict) and m.get("type")]
    spec["scenes"].sort(key=lambda s: s["from_line"])
    for i, ln in enumerate(spec["lines"]):
        bare = re.sub(r"\{[^}]*\}", "", ln)
        if re.search(r"\d", bare):
            print(f"warning: line {i} has digits outside {{display|spoken}}: {ln}")
    words = sum(len(re.sub(r"\{([^|}]*)\|([^}]*)\}", r"\2", l).split()) for l in spec["lines"])
    print(f"spec ok: {n} lines, {words} words, {len(spec['scenes'])} scenes")
    return spec


PLACE_TYPES = ("place", "region", "zone")


def place_rule(spec):
    """RULE (Vishnu, Dec 18): lines whose POINT is the location get our satellite map: the opening
    frame, and the line where the story first moves to a place. Later lines about what happens there
    (a process, an event, an activity) may use any style. Checked mechanically: the first scene that
    speaks a place marked on the reel's map must be a map scene."""
    names = set()
    for sc in spec["scenes"]:
        for m in sc.get("map") or []:
            if m.get("type") in PLACE_TYPES:
                for k in ("name", "label"):
                    if m.get(k):
                        names.add(str(m[k]).lower())
    n, bad, seen = len(spec["lines"]), [], set()
    starts = [sc["from_line"] for sc in spec["scenes"]] + [n]
    if spec["scenes"] and spec["scenes"][0].get("studio"):
        bad.append("line 0: the opening scene must be the satellite map")
    for k, sc in enumerate(spec["scenes"]):
        said = " ".join(re.sub(r"\{([^|}]*)\|([^}]*)\}", r"\2", spec["lines"][i]).lower()
                        for i in range(sc["from_line"], max(sc["from_line"] + 1, starts[k + 1])))
        new = [nm for nm in names - seen if re.search(r"\b" + re.escape(nm) + r"\b", said)]
        if new and sc.get("studio"):
            bad.append(f"line {sc['from_line']}: first mention of {', '.join(sorted(new)).upper()} uses studio "
                       f"'{sc['studio'].get('kind')}'; show the place on the satellite map first")
        seen |= set(new)
    return ["place rule: " + b for b in bad]


ROUTE_ZOOM = 4.0  # camera width may be at most this many times a route's own extent


def show_rule(spec):
    """STANDING RULE (Vishnu, Dec 18): what each line says must be visible on screen.
    1. `_visual_audit` has one entry per line: {"line": i, "nouns": [...], "shows": "..."} naming every
       showable noun/action in the line and the scene element that draws it (or "none showable").
    2. A map scene that draws a route must be zoomed in enough for the movement to be clearly seen."""
    bad = []
    lines = spec["lines"]
    audit = spec.get("_visual_audit")
    if not isinstance(audit, list):
        bad.append("_visual_audit is missing: audit every line (see spec_guide 'Show what you say')")
        audit = []
    got = {}
    for a in audit:
        if isinstance(a, dict) and isinstance(a.get("line"), int):
            got[a["line"]] = a
    if audit:
        for i in range(len(lines)):
            a = got.get(i)
            if not a or not str(a.get("shows", "")).strip():
                bad.append(f"line {i}: no _visual_audit entry saying what shows it")
            elif a.get("nouns") and str(a.get("shows")).strip().lower().startswith("none"):
                bad.append(f"line {i}: names {', '.join(map(str, a['nouns']))} but shows none of it")
    for sc in spec["scenes"]:
        cam = sc.get("camera") or {}
        if sc.get("studio") or not cam.get("width"):
            continue
        for m in sc.get("map") or []:
            pts = m.get("points") if m.get("type") == "route" else None
            if not pts or len(pts) < 2:
                continue
            ext = max(max(p[0] for p in pts) - min(p[0] for p in pts),
                      max(p[1] for p in pts) - min(p[1] for p in pts), 1e-6)
            if cam["width"] > ROUTE_ZOOM * ext:
                bad.append(f"line {sc['from_line']}: route spans {ext:.2f} deg but camera width is "
                           f"{cam['width']} (max {ROUTE_ZOOM * ext:.2f}): zoom in so the movement is visible")
    return ["show what you say: " + b for b in bad]


GATE_EXIT = 3  # reel.yml reads this: the script was refused, so an automatic retry cannot help


def visual_gate(spec, name, notify=False):
    """Hard stop (Vishnu, Dec 17): a spec that breaks the visual rules is not rendered, so a reel that
    is mostly narration over a bare map can never ship. Runs before the voice, so it costs no TTS quota."""
    import visual_check
    import named_check
    errors, stats = visual_check.run(spec)
    more = place_rule(spec) + show_rule(spec) + named_check.check(spec)
    for e in more:
        print("  FAIL:", e)
    errors += more
    if not errors:
        return
    if notify and os.environ.get("TELEGRAM_BOT_TOKEN"):
        try:
            import deliver
            tok = os.environ["TELEGRAM_BOT_TOKEN"].strip()
            deliver.call(tok, "sendMessage", {"chat_id": deliver.chat_id(tok), "disable_web_page_preview": True,
                "text": (f"⛔ Reel {name} NOT rendered: its scenes break the visual rules.\n"
                         + visual_check.summary(stats) + "\n\n" + "\n".join("• " + e for e in errors))[:3900]})
        except Exception as e:
            print("telegram alert failed:", e)
    print("visual check FAILED: fix the scenes in the spec (see FAIL lines above); nothing was rendered", file=sys.stderr)
    raise SystemExit(GATE_EXIT)


def film_video(spec, work):
    """Film style (Vishnu, Dec 22): painted scenes with camera moves. Returns True when it rendered.
    Any problem (no film block, a painting missing because generation failed or ran out of time, a bad
    spec, a render error) returns False and the reel is made in the old style instead, so one ships."""
    import film_paint
    if not film_paint.film(spec):
        return False
    img = os.environ.get("FILM_IMG") or os.path.join(work, "film_img")
    try:
        errs = film_paint.check(spec)
        miss = [i for i in film_paint.ids(spec) if not os.path.exists(os.path.join(img, f"{i}.png"))]
        if errs or miss:
            raise RuntimeError("; ".join(errs) or "paintings missing: " + ", ".join(miss))
        env = dict(os.environ, FILM_IMG=img)
        subprocess.run([PY, "pipeline/film.py", work, "video"], check=True, cwd=ROOT, env=env)
        subprocess.run([PY, "pipeline/film.py", work, "stills"], check=True, cwd=ROOT, env=env)
        open(os.path.join(work, "film_used"), "w").write("film")
        return True
    except Exception as e:
        print(f"FILM STYLE FAILED, making the reel in the old style: {type(e).__name__}: {e}", flush=True)
        for f in ("video_noaudio.mp4", "list.txt"):
            try:
                os.remove(os.path.join(work, f))
            except OSError:
                pass
        open(os.path.join(work, "film_failed"), "w").write(str(e)[:500])
        return False


def main():
    spec_path = os.path.abspath(sys.argv[1])
    name = os.path.splitext(os.path.basename(spec_path))[0]
    work = os.path.join(ROOT, "out", name)
    os.makedirs(work, exist_ok=True)
    spec = validate(json.load(open(spec_path, encoding="utf-8")))
    visual_gate(spec, name, notify="--check" not in sys.argv)
    if "--check" not in sys.argv:  # the standing-rules gate, again at the renderer itself (see pipeline/gate.py)
        import gate
        gate.require(spec_path)
    if "--check" in sys.argv:
        print("spec ok (visual check passed)")
        return
    json.dump(spec, open(os.path.join(work, "spec.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)

    if not os.path.exists(os.path.join(work, "timing.json")) or "--revoice" in sys.argv:
        run(PY, "pipeline/voice.py", work, "--voice", os.environ.get("REEL_VOICE", "M1"),
            "--speed", os.environ.get("REEL_SPEED", "1.05"),
            "--max", "110" if spec.get("length") == "long" else "90")
    dur = json.load(open(os.path.join(work, "timing.json")))["duration"] + 1.0
    kbps = int(min(5000, 40 * 8000 / dur))  # keep the file under Telegram's 50 MB bot limit
    run(PY, "pipeline/render.py", work, "cues")
    film_done = False if os.environ.get("REEL_NO_FILM") == "1" else film_video(spec, work)  # REEL_NO_FILM: mixed 3D reels use the studio/map style
    if not film_done:  # the old studio style: the fallback that always works
        run(PY, "pipeline/render.py", work, "sheet")
        run(PY, "pipeline/render.py", work, "video")
    run(PY, "pipeline/mix.py", work)
    import studio_mix as studio  # animated scenes of the subject (Remotion), composited over the map when the spec has any
    raw = None if film_done else studio.composite(work)
    src = ["-i", raw, "-map", "0:v", "-map", "0:a"] if raw else \
        ["-i", os.path.join(work, "video_noaudio.mp4"), "-i", os.path.join(work, "mix.wav"), "-map", "0:v", "-map", "1:a"]
    run("ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *src, "-c:v", "libx264", "-preset", "medium",
        "-crf", "20", "-maxrate", f"{kbps}k", "-bufsize", f"{2 * kbps}k", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart", "-shortest", os.path.join(work, "reel.mp4"))
    os.remove(os.path.join(work, "video_noaudio.mp4"))
    if raw:
        os.remove(raw)
    shutil.rmtree(os.path.join(work, "voice"), ignore_errors=True)
    mb = os.path.getsize(os.path.join(work, "reel.mp4")) / 1e6
    print(f"reel.mp4 {mb:.1f} MB")
    try:  # standing-rules QA on the finished video (empty / lopsided / tiny explainer frames): refuses to deliver or post it
        import gate
        qa = gate.qa_video(work, spec)
    except Exception as e:
        qa = []
        print("video QA could not run:", e)
    if qa:
        print("VIDEO QA FAILED:", *["  - " + x for x in qa], sep="\n", file=sys.stderr)
        try:
            gate.alert(spec_path, qa)
        except Exception as e:
            print("telegram alert failed:", e)
        raise SystemExit(3)
    try:  # click-bait Instagram cover (RULE, Vishnu Dec 13); never blocks the reel itself
        import cover
        cover.make(work)
    except Exception as e:
        print("cover image failed:", e)
    try:  # the same check on the real voice timings, reported with the reel
        import visual_check
        _, st = visual_check.run(spec, json.load(open(os.path.join(work, "timing.json"))))
        json.dump(st, open(os.path.join(work, "visual_check.json"), "w"))
    except Exception as e:
        print("visual report failed:", e)
    if "--no-deliver" not in sys.argv and os.environ.get("TELEGRAM_BOT_TOKEN"):
        run(PY, "pipeline/deliver.py", work)


if __name__ == "__main__":
    main()
