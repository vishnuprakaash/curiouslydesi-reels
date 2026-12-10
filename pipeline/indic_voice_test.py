"""Indic Parler-TTS (ai4bharat, Apache-2.0) samples from tests/indic_voice_test.txt -> Telegram."""
import io, os, sys, time
import soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deliver  # noqa: E402
import torch
from parler_tts import ParlerTTSForConditionalGeneration
from transformers import AutoTokenizer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
lines = [l.strip() for l in open(os.path.join(ROOT, "tests", "indic_voice_test.txt"), encoding="utf-8") if l.strip() and not l.startswith("#")]
text = next(l[5:].strip() for l in lines if l.startswith("TEXT:"))
rows = [l.split("|", 1) for l in lines if "|" in l]
torch.set_num_threads(os.cpu_count() or 2)
name = "ai4bharat/indic-parler-tts"
model = ParlerTTSForConditionalGeneration.from_pretrained(name).eval()
tok = AutoTokenizer.from_pretrained(name)
dtok = AutoTokenizer.from_pretrained(model.config.text_encoder._name_or_path)
sr = model.config.sampling_rate
bot = os.environ.get("TELEGRAM_BOT_TOKEN"); cid = deliver.chat_id(bot) if bot else None
if bot:
    deliver.call(bot, "sendMessage", {"chat_id": cid, "text": "🇮🇳 Indian-accent voice samples (Indic Parler-TTS, free). Reply with the name you like."})
for spk, desc in rows:
    t0 = time.time()
    d = dtok(desc.strip(), return_tensors="pt"); p = tok(text, return_tensors="pt")
    with torch.no_grad():
        g = model.generate(input_ids=d.input_ids, attention_mask=d.attention_mask,
                           prompt_input_ids=p.input_ids, prompt_attention_mask=p.attention_mask)
    a = g.cpu().numpy().squeeze()
    took = time.time() - t0
    print(f"{spk.strip()}: {len(a) / sr:.1f}s of audio in {took:.0f}s", flush=True)
    if bot:
        buf = io.BytesIO(); sf.write(buf, a, sr, format="OGG", subtype="VORBIS")
        deliver.call(bot, "sendAudio", {"chat_id": cid, "title": spk.strip(), "caption": spk.strip()},
                     files={"audio": (spk.strip() + ".ogg", buf.getvalue(), "audio/ogg")})
