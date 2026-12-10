"""Send 20-second clips of the music tracks listed in tests/music_test.txt to Telegram (to pick one)."""
import os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deliver  # noqa: E402
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rows = [l.split("|", 1) for l in open(os.path.join(ROOT, "tests", "music_test.txt"), encoding="utf-8")
        if "|" in l and not l.startswith("#")]
tok = os.environ["TELEGRAM_BOT_TOKEN"]; cid = deliver.chat_id(tok)
deliver.call(tok, "sendMessage", {"chat_id": cid, "text": "🎵 Background music options (20 s each, played louder than in a reel). Reply with the letter you like."})
for label, track in rows:
    src = os.path.join(ROOT, "assets", "music", track.strip() + ".mp3")
    out = f"/tmp/{track.strip()}.mp3"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "4", "-t", "20", "-i", src, "-af", "loudnorm=I=-16,afade=t=out:st=18.5:d=1.5",
                    "-b:a", "160k", out], check=True)
    deliver.call(tok, "sendAudio", {"chat_id": cid, "title": label.strip(), "caption": label.strip()},
                 files={"audio": (track.strip() + ".mp3", open(out, "rb").read(), "audio/mpeg")})
    print("sent", label.strip())
