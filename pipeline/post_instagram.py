"""Post today's reel to Instagram, unless Vishnu replied "skip" to the Telegram bot.

  python pipeline/post_instagram.py WORKDIR

WORKDIR holds reel.mp4 and spec.json (downloaded from the render run). Uses the official
Instagram Graph API with Facebook Login. Main route: the reel goes to a free 12 h litterbox.catbox.moe
link and Meta fetches it (video_url); if that fails, a resumable upload straight to Meta.
Env: IG_ACCESS_TOKEN (non-expiring Page token), IG_USER_ID, TELEGRAM_BOT_TOKEN,
optional META_API_VERSION (default v25.0), FORCE_POST=1 to ignore the veto.
"""
import datetime as dt
import json, os, sys, time, urllib.parse, urllib.request, uuid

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


def litterbox(video):
    """Upload the reel to litterbox.catbox.moe (free, no account, auto-deletes after 12 h).
    Returns the public https link Meta fetches the video from."""
    boundary = uuid.uuid4().hex
    parts = []
    for k, v in (("reqtype", "fileupload"), ("time", "12h")):
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="fileToUpload"; filename="reel.mp4"\r\n'
                 f'Content-Type: video/mp4\r\n\r\n'.encode())
    body = b"".join(parts) + open(video, "rb").read() + f"\r\n--{boundary}--\r\n".encode()
    last = ""
    for attempt in range(3):
        req = urllib.request.Request("https://litterbox.catbox.moe/resources/internals/api.php", data=body,
                                     method="POST", headers={"Content-Type": f"multipart/form-data; boundary={boundary}",
                                                             "User-Agent": "reel-bot/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                last = r.read().decode(errors="replace").strip()
            if last.startswith("https://"):
                return last
        except Exception as e:
            last = str(e)
        print(f"litterbox attempt {attempt + 1} failed: {last[:200]}")
        time.sleep(15)
    raise RuntimeError(f"litterbox upload failed: {last[:200]}")


def wait_ready(cid, auth, every, limit):
    """Poll the container every `every` s until FINISHED; fail on ERROR/EXPIRED or after `limit` s."""
    end = time.time() + limit
    n = 0
    while True:
        st = graph("GET", cid, {"fields": "status_code,status" + (",video_status" if n % 6 == 0 else "")}, auth)
        print("status:", st)
        if st.get("status_code") == "FINISHED":
            return
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram could not process container {cid}: {st}")
        if time.time() + every > end:
            raise RuntimeError(f"Instagram still processing container {cid} after {limit // 60} min")
        time.sleep(every)
        n += 1


def direct_upload(ig, token, auth, reel, video, errs):
    """Fallback: resumable upload straight to rupload.facebook.com. Returns a FINISHED container id.
    A refused upload (400 although the bytes arrived) leaves its container IN_PROGRESS forever,
    so such a container gets ~3 min before the next attempt starts on a fresh one."""
    size = os.path.getsize(video)
    blob = open(video, "rb").read()
    for attempt in range(4):
        c = graph("POST", f"{ig}/media", {**reel, "upload_type": "resumable"}, auth)
        cid = c["id"]
        mine = f"https://rupload.facebook.com/ig-api-upload/{V}/{cid}"
        # Dec 9-10 worked with the uri Meta returns + Bearer; our hand-built uri got FILE_NOT_FOUND.
        u = (c.get("uri") or mine) if attempt % 2 == 0 else mine
        kind = "Bearer" if attempt < 2 else "OAuth"
        print(f"direct attempt {attempt + 1}: container {cid} {kind}")
        try:
            print("upload:", graph("POST", u, data=blob, headers={"Authorization": f"{kind} {token}", "offset": "0",
                               "file_size": str(size), "Content-Type": "application/octet-stream"}))
            limit = 12 * 60
        except RuntimeError as e:
            errs.append(f"direct {kind}: {str(e)[:200]}")
            print("upload attempt failed:", e)
            try:
                st = graph("GET", cid, {"fields": "status_code,status,video_status"}, auth)
                print("container status:", st)
                if not (st.get("video_status", {}).get("uploading_phase", {}).get("status") == "complete"
                        and st.get("status_code") != "ERROR"):
                    continue
            except Exception as e2:
                print("status check failed:", e2)
                continue
            print("refused upload but bytes received; giving it ~3 min")
            limit = 180
        try:
            wait_ready(cid, auth, 20, limit)
            return cid
        except RuntimeError as e:
            errs.append(str(e)[:200])
            print(e)
    raise RuntimeError("Instagram upload failed: " + " | ".join(errs[-5:]))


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
    auth = {"Authorization": f"OAuth {token}"}
    reel = {"media_type": "REELS", "caption": caption, "share_to_feed": "true", "thumb_offset": "0"}
    cid, how, errs = None, "", []
    resume = os.environ.get("RESUME_CID", "").strip()
    if resume:  # publish a container that an earlier run already uploaded
        cid, how = resume, "resumed container"
        wait_ready(cid, auth, 10, 25 * 60)
    if not cid:
        # Main route: Meta fetches the reel from a free 12 h litterbox link. Direct uploads to
        # rupload sometimes answer 400 ProcessingFailedError (often for reels over ~40 s).
        try:
            url = litterbox(video)
            cid = graph("POST", f"{ig}/media", {**reel, "video_url": url}, auth)["id"]
            how = "litterbox link"
            print(f"container {cid} from {url}")
        except Exception as e:
            errs.append(f"link route: {str(e)[:300]}")
            print("link route failed, falling back to direct upload:", e)
        if cid:
            try:
                wait_ready(cid, auth, 20, 15 * 60)
            except RuntimeError as e:  # Meta could not fetch/process the link: try direct upload
                errs.append(str(e)[:300])
                print("link container failed, falling back to direct upload:", e)
                cid = None
    if not cid:
        cid = direct_upload(ig, token, auth, reel, video, errs)
        how = "direct upload"
    print(f"ready via {how}: container {cid}")
    if os.environ.get("TEST_UPLOAD") == "1":
        tell(f"🧪 Instagram test upload OK via {how}: {spec.get('title', '')} processed and ready (not published).")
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
