"""Post today's reel to Instagram, unless Vishnu replied "skip" to the Telegram bot.

  python pipeline/post_instagram.py WORKDIR

WORKDIR holds reel.mp4 and spec.json (downloaded from the render run). Uses the official
Instagram Graph API with Facebook Login (resumable upload, so no public video URL is needed).
Env: IG_ACCESS_TOKEN (non-expiring Page token), IG_USER_ID, TELEGRAM_BOT_TOKEN,
optional META_API_VERSION (default v25.0), FORCE_POST=1 to ignore the veto.
"""
import datetime as dt
import json, os, sys, time, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deliver  # noqa: E402  (Telegram helpers)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V = os.environ.get("META_API_VERSION", "v25.0")
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


def graph(method, path, params=None, headers=None, data=None, host="https://graph.facebook.com"):
    url = f"{host}/{V}/{path}" if not path.startswith("http") else path
    body = data
    if params and method == "POST" and data is None:
        body = urllib.parse.urlencode(params).encode()
    elif params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{method} {path}: {e.code} {e.read().decode()[:800]}")


def vetoed(token, since):
    """True if the chat sent the bot 'skip' / 'stop' / 'don't post' since `since`."""
    cid = str(deliver.chat_id(token))
    for u in deliver.call(token, "getUpdates", {"limit": 100}):
        m = u.get("message") or {}
        if str(m.get("chat", {}).get("id")) != cid or m.get("date", 0) < since.timestamp():
            continue
        t = (m.get("text") or "").lower()
        if any(w in t for w in ("skip", "stop", "don't post", "dont post", "no post", "hold")):
            return True
    return False


def ig_user(token, auth):
    """IG_USER_ID if it looks right, else the Instagram account linked to the token's Page."""
    ig = os.environ.get("IG_USER_ID", "").strip()
    if ig.isdigit():
        return ig
    return graph("GET", "me", {"fields": "instagram_business_account"}, auth)["instagram_business_account"]["id"]


def check():
    """Dry run: confirm the token and account work, post nothing. Prints diagnostics."""
    token = os.environ["IG_ACCESS_TOKEN"].strip()
    auth = {"Authorization": f"OAuth {token}"}
    ig = ig_user(token, auth)
    for label, fn in (
        ("token", lambda: graph("GET", "debug_token", {"input_token": token, "access_token": token}).get("data", {})),
        ("me", lambda: graph("GET", "me", {"fields": "id,name,instagram_business_account"}, auth)),
        ("instagram", lambda: graph("GET", ig, {"fields": "username,media_count"}, auth)),
        ("limit", lambda: graph("GET", f"{ig}/content_publishing_limit", {"fields": "quota_usage"}, auth)),
    ):
        try:
            r = fn()
            if label == "token":
                r = {k: r.get(k) for k in ("type", "is_valid", "expires_at", "scopes", "profile_id")}
            print(f"{label}: {json.dumps(r)}")
        except Exception as e:
            print(f"{label}: FAILED {str(e)[:300]}")
    print("IG_USER_ID secret usable:", os.environ.get("IG_USER_ID", "").strip().isdigit())


def main(work):
    tg = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    token = os.environ["IG_ACCESS_TOKEN"].strip()
    ig = ig_user(token, {"Authorization": f"OAuth {token}"})
    spec = json.load(open(os.path.join(work, "spec.json"), encoding="utf-8"))
    today = dt.datetime.now(IST).replace(hour=0, minute=0, second=0, microsecond=0)

    def tell(msg):
        print(msg)
        if tg:
            deliver.call(tg, "sendMessage", {"chat_id": deliver.chat_id(tg), "text": msg, "disable_web_page_preview": True})

    if tg and os.environ.get("FORCE_POST") != "1" and vetoed(tg, today):
        tell("⏸️ Not posted: you said skip. Run the 'Post reel' workflow by hand if you change your mind.")
        return

    tags = " ".join(spec.get("hashtags", [])[:5])
    src = "\n".join(f"• {s.get('title', '')}" for s in spec.get("sources", []))
    caption = f"{spec.get('caption', '')}\n\nSources:\n{src}\n\n{tags}"[:2150]

    video = os.path.join(work, "reel.mp4")
    size = os.path.getsize(video)
    auth = {"Authorization": f"OAuth {token}"}
    blob = open(video, "rb").read()
    up, errs, cid = None, [], None
    # Dec 11: the upload uri Meta returned (v27) failed with FILE_NOT_FOUND; try our API version
    # first, then Meta's uri, each on a fresh container (a failed upload poisons its container).
    resume = os.environ.get("RESUME_CID", "").strip()
    if resume:  # publish a container that an earlier run already uploaded
        cid, up = resume, {"resumed": resume}
    for attempt in range(0 if resume else 4):
        c = graph("POST", f"{ig}/media", {"media_type": "REELS", "upload_type": "resumable", "caption": caption,
                                          "share_to_feed": "true", "thumb_offset": "0"}, auth)
        cid = c["id"]
        mine = f"https://rupload.facebook.com/ig-api-upload/{V}/{cid}"
        u = mine if attempt % 2 == 0 else (c.get("uri") or mine)
        kind = "Bearer" if attempt < 2 else "OAuth"
        print(f"attempt {attempt + 1}: container {cid} {kind} {u}")
        try:
            up = graph("POST", u, data=blob, headers={"Authorization": f"{kind} {token}", "offset": "0",
                                                      "file_size": str(size), "Content-Type": "application/octet-stream"})
            break
        except RuntimeError as e:
            errs.append(f"{kind} {u.split('/')[-2]}: {str(e)[:200]}")
            print("upload attempt failed:", e)
            try:
                st = graph("GET", cid, {"fields": "status_code,status,video_status"}, auth)
                print("container status:", st)
                # Dec 11: rupload answered 400 although all bytes arrived; trust the container
                if (st.get("video_status", {}).get("uploading_phase", {}).get("status") == "complete"
                        and st.get("status_code") != "ERROR"):
                    print("upload actually complete; continuing")
                    up = {"success": True, "note": "400 from rupload but bytes received"}
                    break
            except Exception as e2:
                print("status check failed:", e2)
    if up is None:
        raise RuntimeError("Upload to Instagram failed: " + " | ".join(errs))
    print("upload:", up)
    for n in range(150):  # Instagram processes the video; wait up to ~25 min
        st = graph("GET", cid, {"fields": "status_code,status" + (",video_status" if n % 12 == 0 else "")}, auth)
        print("status:", st)
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram could not process the video: {st}")
        time.sleep(10)
    else:
        raise RuntimeError("Timed out waiting for Instagram to process the video")
    if os.environ.get("TEST_UPLOAD") == "1":
        tell(f"🧪 Instagram test upload OK: {spec.get('title', '')} processed and ready (not published).")
        sys.exit(3)  # stops the job so nothing is recorded as posted
    at = os.environ.get("POST_AT", "").strip()  # e.g. "19:05": upload early, publish on the minute
    if at:
        hh, mm = map(int, at.split(":"))
        target = dt.datetime.now(IST).replace(hour=hh, minute=mm, second=0, microsecond=0)
        wait = (target - dt.datetime.now(IST)).total_seconds()
        if 0 < wait < 3600:
            print(f"ready; waiting {wait:.0f}s to publish at {at} IST")
            time.sleep(wait)
    if tg and os.environ.get("FORCE_POST") != "1" and vetoed(tg, today):  # a last-minute "skip"
        tell("⏸️ Not posted: you said skip. Run the 'Post reel' workflow by hand if you change your mind.")
        return
    media_id = graph("POST", f"{ig}/media_publish", {"creation_id": cid}, auth)["id"]
    link = graph("GET", media_id, {"fields": "permalink"}, auth).get("permalink", "")

    q = spec.get("quiz") or {}
    if q.get("options"):
        try:
            ans = q["options"][int(q.get("answer", 0))]
            graph("POST", f"{media_id}/comments", {"message": f"Answer: {ans} ✅ Practise questions like this every day, free, at DailyQuiz.in"}, auth)
        except Exception as e:  # a missing comment must not undo the post
            print("comment failed:", e)

    with open(os.path.join(ROOT, "topics", "posted.md"), "a", encoding="utf-8") as fh:
        fh.write(f"- {today:%Y-%m-%d} | {spec.get('title', '')} | {link}\n")
    tell(f"✅ Posted to Instagram: {spec.get('title', '')}\n{link}\nPin the quiz-answer comment if you like.")


if __name__ == "__main__":
    if sys.argv[1] == "--check":
        check()
    else:
        try:
            main(os.path.abspath(sys.argv[1]))
        except Exception as e:  # tell Vishnu on Telegram instead of failing silently
            tg = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
            what = "test upload" if os.environ.get("TEST_UPLOAD") == "1" else "post"
            if tg:
                try:
                    deliver.call(tg, "sendMessage", {"chat_id": deliver.chat_id(tg),
                                 "text": f"❌ Instagram {what} failed: {str(e)[:300]}\nPost it by hand from the Telegram video if needed."})
                except Exception:
                    pass
            raise
