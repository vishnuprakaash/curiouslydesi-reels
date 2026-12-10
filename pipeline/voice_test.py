"""Read tests/voice_test.txt with the reel voice and send the samples to Telegram (one clip each)."""
import io, os, sys
import numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deliver  # noqa: E402
from supertonic import TTS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rows = [l.split("|", 1) for l in open(os.path.join(ROOT, "tests", "voice_test.txt"), encoding="utf-8")
        if "|" in l and not l.startswith("#")]
tts = TTS(); style = tts.get_voice_style(os.environ.get("VOICE", "M1"))
sr = int(getattr(tts, "sample_rate", 0) or 44100)
tok = os.environ["TELEGRAM_BOT_TOKEN"]; cid = deliver.chat_id(tok)
deliver.call(tok, "sendMessage", {"chat_id": cid, "text": "🔊 Pronunciation test: reply with the number that sounds right."})
for label, text in rows:
    wav, _ = tts.synthesize(text.strip(), voice_style=style, total_steps=10, speed=1.2, lang="en")
    wav = np.concatenate([np.zeros(int(0.2 * sr), np.float32), np.asarray(wav, np.float32).reshape(-1)])
    buf = io.BytesIO(); sf.write(buf, wav, sr, format="OGG", subtype="VORBIS")
    deliver.call(tok, "sendAudio", {"chat_id": cid, "title": label.strip(), "caption": label.strip()},
                 files={"audio": (label.strip().split()[0] + ".ogg", buf.getvalue(), "audio/ogg")})
    print("sent", label.strip())
