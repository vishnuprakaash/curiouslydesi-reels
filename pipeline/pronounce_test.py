"""Dec 31: how should Indian names be given to Gemini TTS? Two requests only (free quota is 10/day), each reading the same sentence in
four spellings, sent to Telegram so the ear picks the winner.   A = our normal style note;  B = the same plus an Indian-English accent note."""
import io, os, sys
import soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deliver, gemini_tts  # noqa: E402

S = "{a} needed about three and a half lakh vials, and {b} needed just one hundred and twenty five."
V = [
    ("Version one, plain English spelling.", dict(a="Uttar Pradesh", b="Lakshadweep")),
    ("Version two, native script.", dict(a="उत्तर प्रदेश", b="ലക്ഷദ്വീപ്")),
    ("Version three, spelled as it sounds.", dict(a="Uttar Pruh-daysh", b="Luck-shuh-dweep")),
    ("Version four, English then native script.", dict(a="Uttar Pradesh, उत्तर प्रदेश,", b="Lakshadweep, ലക്ഷദ്വീപ്,")),
]
text = "\n".join(h + " " + S.format(**d) for h, d in V)
ACC = " Speak with a natural Indian English accent, and pronounce Indian place names exactly as local people do."
bot = os.environ.get("TELEGRAM_BOT_TOKEN"); cid = deliver.chat_id(bot) if bot else None
for tag, style in (("A normal style", gemini_tts.STYLE), ("B Indian-English accent style", gemini_tts.STYLE + ACC)):
    wav, sr = gemini_tts.synth(text, os.environ.get("GEMINI_VOICE") or "Charon", style=style)
    print(tag, len(wav) / sr, "s", flush=True)
    if bot:
        buf = io.BytesIO(); sf.write(buf, wav, sr, format="OGG", subtype="VORBIS")
        deliver.call(bot, "sendAudio", {"chat_id": cid, "title": f"Name test {tag}",
                     "caption": f"Name pronunciation test, {tag}. Four spellings of Uttar Pradesh and Lakshadweep, in order: 1 English, 2 native script, 3 phonetic, 4 English + native. Which sounds right?"},
                     files={"audio": ("names.ogg", buf.getvalue(), "audio/ogg")})
