"""Send a long-form episode's review package to Telegram: note, contact sheet, 480p preview (the full file is an Actions artifact).
  python blender3d/longform_deliver.py WORK "message text"
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pipeline"))
import deliver as D

work, msg = sys.argv[1], sys.argv[2]
tok = os.environ["TELEGRAM_BOT_TOKEN"]
chat = D.chat_id(tok)
D.call(tok, "sendMessage", {"chat_id": chat, "text": msg[:4000]})
for fn, method, field, ctype in (("contact.jpg", "sendPhoto", "photo", "image/jpeg"), ("preview.mp4", "sendVideo", "video", "video/mp4")):
    p = os.path.join(work, fn)
    if os.path.exists(p) and os.path.getsize(p) < 49_000_000:
        D.call(tok, method, {"chat_id": chat, "caption": fn}, {field: (fn, open(p, "rb").read(), ctype)})
    elif os.path.exists(p):
        D.call(tok, "sendMessage", {"chat_id": chat, "text": f"{fn} is over Telegram's 50 MB limit; download it from the Actions artifact."})
