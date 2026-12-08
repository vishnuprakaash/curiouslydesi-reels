"""Post today's reel to YouTube as a Short, unless Vishnu replied "skip" to the Telegram bot.

  python pipeline/post_youtube.py WORKDIR      (WORKDIR holds reel.mp4 and spec.json)
  python pipeline/post_youtube.py --check      (test the connection, uploads nothing)

Free: official YouTube Data API v3 (default 10,000 units/day; one upload + one comment a day fits).
Env: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN (one-time Google sign-in), TELEGRAM_BOT_TOKEN,
optional YT_PRIVACY (public | unlisted | private, default public), FORCE_POST=1 to ignore the veto.
Note: until the Google Cloud project passes YouTube's free API audit, YouTube keeps API uploads private.
"""
import datetime as dt
import json, os, sys, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deliver  # noqa: E402
from post_instagram import vetoed, IST  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def http(method, url, data=None, headers=None, raw=False):
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=900) as r:
            return r if raw else json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{method} {url.split('?')[0]}: {e.code} {e.read().decode()[:800]}")


def access_token():
    body = urllib.parse.urlencode({
        "client_id": os.environ["YT_CLIENT_ID"].strip(),
        "client_secret": os.environ["YT_CLIENT_SECRET"].strip(),
        "refresh_token": os.environ["YT_REFRESH_TOKEN"].strip(),
        "grant_type": "refresh_token"}).encode()
    return http("POST", "https://oauth2.googleapis.com/token", body,
                {"Content-Type": "application/x-www-form-urlencoded"})["access_token"]


EXPECT = os.environ.get("YT_CHANNEL", "Curiously Desi")


def channel(auth):
    ch = http("GET", "https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true", headers=auth)
    items = ch.get("items", [])
    return items[0]["snippet"]["title"] if items else ""


def check():
    name = channel({"Authorization": f"Bearer {access_token()}"})
    ok = EXPECT.lower().replace(" ", "") in name.lower().replace(" ", "")
    print(("✅" if ok else "⚠️") + f" YouTube connection works. Channel: {name or '(none)'}"
          + ("" if ok else f" (not '{EXPECT}', so nothing will be posted)"))


def main(work):
    tg = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    spec = json.load(open(os.path.join(work, "spec.json"), encoding="utf-8"))
    today = dt.datetime.now(IST).replace(hour=0, minute=0, second=0, microsecond=0)

    def tell(msg):
        print(msg)
        if tg:
            deliver.call(tg, "sendMessage", {"chat_id": deliver.chat_id(tg), "text": msg, "disable_web_page_preview": True})

    if tg and os.environ.get("FORCE_POST") != "1" and vetoed(tg, today):
        tell("⏸️ Not posted to YouTube: you said skip.")
        return

    title = spec.get("title", "Curiously Desi")[:90] + " #Shorts"
    tags = " ".join(spec.get("hashtags", [])[:5])
    src = "\n".join(f"• {s.get('title', '')}" for s in spec.get("sources", []))
    desc = f"{spec.get('caption', '')}\n\nSources:\n{src}\n\nDaily practice questions, free: https://dailyquiz.in\n\n{tags}"[:4900]
    privacy = os.environ.get("YT_PRIVACY", "public").strip() or "public"
    meta = {"snippet": {"title": title, "description": desc, "categoryId": "27",  # Education
                        "tags": [t.lstrip("#") for t in spec.get("hashtags", [])], "defaultLanguage": "en"},
            "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False}}

    video = os.path.join(work, "reel.mp4")
    size = os.path.getsize(video)
    auth = {"Authorization": f"Bearer {access_token()}"}
    name = channel(auth)
    if EXPECT.lower().replace(" ", "") not in name.lower().replace(" ", ""):  # safety: never post to the wrong channel
        print(f"YouTube token is for channel '{name}', not '{EXPECT}'; not posting.")
        return
    start = http("POST", "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                 json.dumps(meta).encode(),
                 {**auth, "Content-Type": "application/json; charset=UTF-8",
                  "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)}, raw=True)
    loc = start.headers["Location"]
    with open(video, "rb") as fh:
        vid = http("PUT", loc, fh.read(), {**auth, "Content-Type": "video/mp4"})
    vid_id = vid["id"]
    link = f"https://youtube.com/shorts/{vid_id}"
    shown = vid.get("status", {}).get("privacyStatus", privacy)

    q = spec.get("quiz") or {}
    if q.get("options") and shown == "public":
        try:
            ans = q["options"][int(q.get("answer", 0))]
            http("POST", "https://www.googleapis.com/youtube/v3/commentThreads?part=snippet",
                 json.dumps({"snippet": {"videoId": vid_id, "topLevelComment": {"snippet": {
                     "textOriginal": f"Answer: {ans} ✅ Practise questions like this every day, free, at DailyQuiz.in"}}}}).encode(),
                 {**auth, "Content-Type": "application/json"})
        except Exception as e:  # a missing comment must not undo the post
            print("comment failed:", e)

    with open(os.path.join(ROOT, "topics", "posted_youtube.md"), "a", encoding="utf-8") as fh:
        fh.write(f"- {today:%Y-%m-%d} | {spec.get('title', '')} | {link} | {shown}\n")
    note = "" if shown == "public" else (f"\n(It is {shown}: YouTube keeps API uploads private until the free API audit "
                                          "is approved. Make it public in the YouTube Studio app.)")
    tell(f"✅ Posted to YouTube Shorts: {spec.get('title', '')}\n{link}{note}")


if __name__ == "__main__":
    check() if sys.argv[1] == "--check" else main(os.path.abspath(sys.argv[1]))
