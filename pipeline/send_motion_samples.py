"""One-off: send every video in motion-samples/ to Telegram with the caption from motion-samples/<name>.txt."""
import os, glob, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deliver
token = os.environ["TELEGRAM_BOT_TOKEN"].strip(); cid = deliver.chat_id(token)
for f in sorted(glob.glob("motion-samples/*.mp4")):
    cap = open(f[:-4] + ".txt", encoding="utf-8").read() if os.path.exists(f[:-4] + ".txt") else os.path.basename(f)
    deliver.call(token, "sendVideo", {"chat_id": cid, "caption": cap[:1000], "supports_streaming": "true"},
                 {"video": (os.path.basename(f), open(f, "rb").read(), "video/mp4")})
print("sent")
