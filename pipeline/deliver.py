"""Send the finished reel + cover image + caption + sources to Vishnu on Telegram (free Bot API).

  python pipeline/deliver.py WORKDIR
Env: TELEGRAM_BOT_TOKEN (required), TELEGRAM_CHAT_ID (optional: if missing, the chat of the most
recent message sent to the bot is used, so just press Start on the bot once).
"""
import http.client, json, os, sys, time, urllib.error, urllib.request, uuid

API = "https://api.telegram.org/bot{}/{}"


def call(token, method, fields=None, files=None):
    url = API.format(token, method)
    if files:
        b = uuid.uuid4().hex
        body = bytearray()
        for k, v in (fields or {}).items():
            body += f"--{b}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
        for k, (fn, data, ctype) in files.items():
            body += f"--{b}\r\nContent-Disposition: form-data; name=\"{k}\"; filename=\"{fn}\"\r\nContent-Type: {ctype}\r\n\r\n".encode()
            body += data + b"\r\n"
        body += f"--{b}--\r\n".encode()
        req = urllib.request.Request(url, data=bytes(body), headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    else:
        req = urllib.request.Request(url, data=json.dumps(fields or {}).encode(), headers={"Content-Type": "application/json"})
    # Network drops, rate limits and Telegram's own errors are retried; a refused request is not.
    waits = [int(w) for w in os.environ.get("TELEGRAM_RETRY_WAITS", "5,20,60").split(",") if w.strip()]
    for wait in (*waits, None):
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                res = json.load(r)
            break
        except (OSError, http.client.HTTPException) as e:
            refused = isinstance(e, urllib.error.HTTPError) and e.code != 429 and e.code < 500
            if refused or wait is None:
                raise
            print(f"Telegram {method}: {type(e).__name__} {e}; again in {wait}s", flush=True)
            time.sleep(wait)
    if not res.get("ok"):
        raise RuntimeError(f"Telegram {method} failed: {res}")
    return res["result"]


SAVED = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "topics", "telegram_chat.txt")


def chat_id(token):
    cid = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if cid:
        return cid
    if os.path.exists(SAVED) and open(SAVED).read().strip():
        return open(SAVED).read().strip()
    # Telegram only keeps updates for 24 h, so remember the chat once found (the workflow commits it).
    ups = call(token, "getUpdates", {"limit": 100})
    for u in reversed(ups):
        m = u.get("message") or u.get("my_chat_member") or {}
        if m.get("chat", {}).get("id"):
            open(SAVED, "w").write(str(m["chat"]["id"]))
            return m["chat"]["id"]
    raise SystemExit("No chat found. Open your bot in Telegram and press Start (or send it any message), then re-run.")


def main(work):
    token = os.environ["TELEGRAM_BOT_TOKEN"].strip()
    cid = chat_id(token)
    spec = json.load(open(os.path.join(work, "spec.json"), encoding="utf-8"))
    title = spec.get("title", "Today's reel")
    caption = spec.get("caption", "")
    tags = " ".join(spec.get("hashtags", [])[:5])
    src = "\n".join(f"• {s.get('title', '')}: {s.get('url', '')}" for s in spec.get("sources", []))
    with open(os.path.join(work, "reel.mp4"), "rb") as fh:
        call(token, "sendVideo", {"chat_id": cid, "caption": f"🎬 {title}{' (film style)' if os.path.exists(os.path.join(work, 'film_used')) else ' (3D)' if os.path.exists(os.path.join(work, 'blender_used')) else ''}"[:1000], "supports_streaming": "true",
                                  "width": "1080", "height": "1920"},
             {"video": ("curiouslydesi-reel.mp4", fh.read(), "video/mp4")})
    cov = os.path.join(work, "cover.jpg")
    if os.path.exists(cov):  # click-bait cover (RULE, Vishnu Dec 13): preview photo + full-quality file
        data = open(cov, "rb").read()
        call(token, "sendPhoto", {"chat_id": cid, "caption": "🖼️ Cover image for this reel (Edit cover > Add from camera roll)"},
             {"photo": ("cover.jpg", data, "image/jpeg")})
        call(token, "sendDocument", {"chat_id": cid, "caption": "🖼️ Cover, full quality 1080x1920"},
             {"document": ("curiouslydesi-cover.jpg", data, "image/jpeg")})
    post = f"{caption}\n\nSources:\n{src}\n\n{tags}"
    call(token, "sendMessage", {"chat_id": cid, "text": "📋 Caption to paste:\n\n" + post[:3900], "disable_web_page_preview": True})
    extra = []
    alts = (spec.get("hook") or {}).get("alternates") or []
    if alts:
        extra.append("🪝 Other hook options (for cover text or caption opener):\n" + "\n".join(
            f"• [{a.get('style', '')}] \"{a.get('line', '')}\" (cover: {a.get('cover', '')})" for a in alts))
    q = spec.get("quiz") or {}
    if q.get("question") and q.get("options"):
        try:
            ans = q["options"][int(q.get("answer", 0))]
        except (ValueError, IndexError, TypeError):
            ans = str(q.get("answer", ""))
        extra.append("📌 Pinned comment:\n" + f"Answer: {ans} ✅\n" + "Practise more questions like this every day, free, at DailyQuiz.in")
    if os.environ.get("IG_AUTOPOST") == "1" and not os.path.basename(os.path.abspath(sys.argv[1])).startswith(("cpp-test", "test-")):
        extra.append("⏰ This reel posts to Instagram automatically at 7:05 PM IST. "
                     "Reply \"skip\" here before then to stop it.")
    if extra:
        call(token, "sendMessage", {"chat_id": cid, "text": "\n\n".join(extra)[:3900], "disable_web_page_preview": True})
    vc = os.path.join(work, "visual_check.json")
    if os.path.exists(vc):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import visual_check
        extra_vc = "🎞️ Visual check (real timings): " + visual_check.summary(json.load(open(vc)))
        call(token, "sendMessage", {"chat_id": cid, "text": extra_vc, "disable_web_page_preview": True})
    bf = os.path.join(work, "blender_failed")
    if os.path.exists(bf):
        call(token, "sendMessage", {"chat_id": cid, "text": "⚠️ The 3D (Blender) render did not finish today, so this reel is the painted fallback. " + open(bf).read()[:400]})
    ff = os.path.join(work, "film_failed")
    if os.path.exists(ff):
        call(token, "sendMessage", {"chat_id": cid, "text": "⚠️ Film style did not work today, so this reel is in the old style: "
                                    + open(ff).read()[:600]})
    notes = spec.get("_fact_check_notes")
    if notes:
        call(token, "sendMessage", {"chat_id": cid, "text": "🔎 Fact-check notes:\n" + str(notes)[:3900], "disable_web_page_preview": True})
    print("sent to Telegram chat", cid)


if __name__ == "__main__":
    main(os.path.abspath(sys.argv[1]))
