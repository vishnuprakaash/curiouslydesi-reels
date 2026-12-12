"""Mixed-style reel (SAMPLE): map footage from render.py + studio scenes and captions from Remotion.

  python pipeline/make_mixed.py studio/samples/<name>.json

Scenes with a "studio" block are drawn by studio/ (Remotion) over the map footage. Sends the result
to Telegram marked as a sample; it is never uploaded as a reel-* artifact, so it is never auto-posted.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_reel import ROOT, PY, run, validate  # noqa: E402
import deliver  # noqa: E402


def main():
    spec_path = os.path.abspath(sys.argv[1])
    name = os.path.splitext(os.path.basename(spec_path))[0]
    work = os.path.join(ROOT, "out", name)
    os.makedirs(work, exist_ok=True)
    spec = validate(json.load(open(spec_path, encoding="utf-8")))
    json.dump(spec, open(os.path.join(work, "spec.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    run(PY, "pipeline/voice.py", work, "--voice", os.environ.get("REEL_VOICE", "M1"), "--speed", "1.05", "--max", "110" if spec.get("length") == "long" else "90")
    run(PY, "pipeline/render.py", work, "cues")
    run(PY, "pipeline/render.py", work, "video")
    run(PY, "pipeline/mix.py", work)
    import studio_mix as studio
    raw = studio.composite(work)
    dur = json.load(open(os.path.join(work, "plan.json")))["T"]
    kbps = int(min(5000, 40 * 8000 / dur))
    out = os.path.join(work, "reel.mp4")
    run("ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", raw, "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-maxrate", f"{kbps}k", "-bufsize", f"{2 * kbps}k", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart", out)
    print(f"reel.mp4 {os.path.getsize(out) / 1e6:.1f} MB")
    tok = os.environ.get("TELEGRAM_BOT_TOKEN")
    if tok:
        cid = deliver.chat_id(tok)
        deliver.call(tok, "sendVideo", {"chat_id": cid, "supports_streaming": "true",
                                        "caption": f"🧪 SAMPLE (map + studio mix): {spec.get('title', '')}\nNot scheduled for posting."[:1000]},
                     files={"video": ("sample.mp4", open(out, "rb").read(), "video/mp4")})
        print("sent sample to Telegram")


if __name__ == "__main__":
    main()
