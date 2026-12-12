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
text = gemini_tts.script_text([voice.line_text(r, "gemini")[1] for r in lines], voice.hero_stress(spec, len(lines)))

if not gemini_tts.key():
    sys.exit("GEMINI_API_KEY secret is missing: add it in the repo's Settings > Secrets and variables > Actions.")
voices = []
for l in cfg:
    if l.startswith("SPEC:"):
        continue
    if l.startswith("AUTO-IN"):
        n = int((l.split()[1:] or ["3"])[0])
        lib = gemini_tts.list_voices(language_code="en-IN") or [v for v in gemini_tts.list_voices(region_code="IN")]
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
        "Whole script in one go, so the pauses and stress are the model's own. Reply with the name you like."})
for vid, desc in voices:
    try:
        wav, sr = gemini_tts.synth(text, vid)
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
