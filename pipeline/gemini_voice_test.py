"""Read a reel script with several Gemini voices and send each to Telegram (tests/gemini_voice_test.txt)."""
import glob, io, json, os, sys
import soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deliver, gemini_tts, voice  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
cfg = [l.strip() for l in open(os.path.join(ROOT, "tests", "gemini_voice_test.txt"), encoding="utf-8")
       if l.strip() and not l.startswith("#")]
spec_path = next((l[5:].strip() for l in cfg if l.startswith("SPEC:")), "") or sorted(glob.glob(os.path.join(ROOT, "specs", "*.json")))[-1]
spec = json.load(open(os.path.join(ROOT, spec_path) if not os.path.isabs(spec_path) else spec_path, encoding="utf-8"))
lines = [l.strip() for l in spec["lines"] if l.strip()]
style = next((l[6:].strip() for l in cfg if l.startswith("STYLE:")), "") or gemini_tts.STYLE
text = gemini_tts.script_text([voice.line_text(r, "gemini")[1] for r in lines], voice.hero_stress(spec, len(lines)))

if not gemini_tts.key():
    sys.exit("GEMINI_API_KEY secret is missing: add it in the repo's Settings > Secrets and variables > Actions.")
if "FULL" in cfg:  # run the real reel voice step (respellings, spliced pauses, tempo) and send that
    import shutil, subprocess, tempfile
    work = tempfile.mkdtemp()
    json.dump(spec, open(os.path.join(work, "spec.json"), "w", encoding="utf-8"), ensure_ascii=False)
    os.environ["GEMINI_STYLE"] = style
    subprocess.run([sys.executable, os.path.join(ROOT, "pipeline", "voice.py"), work, "--engine", "gemini",
                    "--max", "110" if spec.get("length") == "long" else "90"], check=True)
    t = json.load(open(os.path.join(work, "timing.json")))
    if t.get("engine") != "gemini":
        sys.exit("Gemini failed; the voice step fell back to the Indic voice")
    bot = os.environ.get("TELEGRAM_BOT_TOKEN"); cid = deliver.chat_id(bot) if bot else None
    if bot:
        wav, sr = sf.read(os.path.join(work, "voice.wav"), dtype="float32")
        buf = io.BytesIO(); sf.write(buf, wav, sr, format="OGG", subtype="VORBIS")
        deliver.call(bot, "sendAudio", {"chat_id": cid, "title": f"{t['voice']} (reel voice test)",
                     "caption": f"Voice test for FUTURE reels (today's reel is unchanged): {t['voice']}, "
                                f"name respellings, real pauses between sentences, tempo {t['tempo']}, {t['duration']:.0f}s"},
                     files={"audio": ("voice-test.ogg", buf.getvalue(), "audio/ogg")})
    sys.exit(0)

voices = []
for l in cfg:
    if l.startswith(("SPEC:", "STYLE:")):
        continue
    if l.startswith("AUTO-IN"):
        parts = l.split()[1:]
        n = int((parts or ["3"])[0])
        want = dict(p.split("=", 1) for p in parts[1:] if "=" in p)  # e.g. gender=male pitch=low
        lib = gemini_tts.list_voices(language_code="en-IN") or [v for v in gemini_tts.list_voices(region_code="IN")]
        if lib:
            print("voice fields:", json.dumps(lib[0], ensure_ascii=False)[:600])
            for k in ("gender", "pitch", "persona", "accent", "contexts"):
                print(f"  {k}:", sorted({json.dumps(v.get(k), ensure_ascii=False) for v in lib})[:30])
        lib = [v for v in lib if all(val.lower() in json.dumps(v.get(k, ""), ensure_ascii=False).lower() for k, val in want.items())]
        for v in lib[:n]:
            vid = v.get("id") or v.get("name", "").split("/")[-1]
            desc = ", ".join(str(v[k]) for k in ("displayName", "gender", "accent", "persona") if v.get(k))
            voices.append((vid, desc))
        print(f"library: {len(lib)} Indian-English voices found")
    else:
        voices.append((l, "prebuilt"))

bot = os.environ.get("TELEGRAM_BOT_TOKEN"); cid = deliver.chat_id(bot) if bot else None
if bot:
    deliver.call(bot, "sendMessage", {"chat_id": cid, "text":
        f"🎙️ Gemini voice samples ({gemini_tts.MODEL}, free tier) reading: {spec.get('title', '')}\n"
        f"Style: {style}\nReply with the name you like."})
for vid, desc in voices:
    try:
        wav, sr = gemini_tts.synth(text, vid, style=style)
    except Exception as e:  # noqa: BLE001
        print(f"{vid}: {e}")
        if bot:
            deliver.call(bot, "sendMessage", {"chat_id": cid, "text": f"{vid}: failed ({str(e)[:300]})"})
        continue
    print(f"{vid}: {len(wav) / sr:.1f}s ({desc})", flush=True)
    if bot:
        buf = io.BytesIO(); sf.write(buf, wav, sr, format="OGG", subtype="VORBIS")
        deliver.call(bot, "sendAudio", {"chat_id": cid, "title": vid, "caption": f"{vid} ({desc}), {len(wav) / sr:.0f}s"},
                     files={"audio": (f"{vid}.ogg".replace("/", "_"), buf.getvalue(), "audio/ogg")})
