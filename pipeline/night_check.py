"""Overnight safety net for the daily reel. Runs inside GitHub Actions (needs `gh` and GH_TOKEN).

  python pipeline/night_check.py after-failure   reel.yml's render failed: alert Telegram, start another try
  python pipeline/night_check.py check           night-check.yml: is today's reel made? start the render if not
  python pipeline/night_check.py alert           send $MESSAGE to Telegram

Everything is free: it only uses Actions minutes, and MAX_TRIES / MAX_RUNS_A_DAY cap those.
"""
import datetime as dt, json, os, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deliver  # noqa: E402  (Telegram helpers)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
MAX_TRIES = 3         # renders in one chain: the first plus two automatic retries
MAX_RUNS_A_DAY = 6    # past this the night check stops starting renders and only alerts
RETRY_WAIT = 300      # seconds before a retry, so a short network outage can pass
FINISHED = "completed"


def tell(msg):
    """Telegram message; a Telegram problem must never stop a retry."""
    print(msg, flush=True)
    try:
        tok = os.environ["TELEGRAM_BOT_TOKEN"].strip()
        deliver.call(tok, "sendMessage", {"chat_id": deliver.chat_id(tok), "text": msg[:3900],
                                          "disable_web_page_preview": True})
    except (Exception, SystemExit) as e:
        print("telegram alert failed:", type(e).__name__, e)


def gh(*args, waits=(10, 60, 180)):
    """`gh api ...`, retried because it runs when the connection is already suspect."""
    for wait in (*waits, None):
        r = subprocess.run(["gh", "api", *args], capture_output=True, text=True)
        if r.returncode == 0:
            return json.loads(r.stdout) if r.stdout.strip() else {}
        print("gh api failed:", r.stderr.strip()[:300], flush=True)
        if wait is None:
            raise RuntimeError(r.stderr.strip()[:300])
        time.sleep(wait)


def render(spec, attempt, send="true", ref="main"):
    gh("-X", "POST", f"repos/{os.environ['GITHUB_REPOSITORY']}/actions/workflows/reel.yml/dispatches",
       "-f", f"ref={ref}", "-f", f"inputs[spec]={spec}", "-f", f"inputs[deliver]={send}",
       "-f", f"inputs[attempt]={attempt}")


def after_failure():
    env = os.environ
    spec, url = env.get("SPEC", ""), env.get("RUN_URL", "")
    name = os.path.splitext(os.path.basename(spec))[0] or "today"
    attempt = int(env.get("ATTEMPT") or 1)
    if env.get("SAVED") == "yes":
        tell(f"⚠️ Reel {name} is made, but a later step (usually sending it here) failed. "
             f"Download it from the bottom of this page: {url}")
    elif env.get("GATE") == "yes":
        print("the visual check refused this script; trying the same script again cannot help")
    elif attempt >= MAX_TRIES:
        tell(f"⛔ Reel {name}: the render failed {attempt} times, no more automatic tries from this run. Log: {url}")
    else:
        tell(f"⚠️ Reel {name}: render try {attempt} of {MAX_TRIES} failed. "
             f"Trying again in {RETRY_WAIT // 60} minutes. Log: {url}")
        time.sleep(RETRY_WAIT)
        try:
            render(spec, attempt + 1, env.get("SEND") or "true", env.get("REF") or "main")
        except RuntimeError as e:
            tell(f"⛔ Reel {name}: could not start the retry ({e}). The next night check will try again.")
            raise


def decide(posted, has_spec, has_reel, active, runs):
    """What today's reel needs: ok | wait | no-script | give-up | render."""
    if posted or has_reel:
        return "ok"
    if not has_spec:
        return "no-script"
    if active:
        return "wait"
    return "give-up" if runs >= MAX_RUNS_A_DAY else "render"


def check():
    now = dt.datetime.now(IST)
    # GitHub starts scheduled runs hours late; one that arrives after 6:30 PM is too late to help.
    if os.environ.get("GITHUB_EVENT_NAME") == "schedule" and not 400 <= now.hour * 100 + now.minute <= 1830:
        print(f"scheduled run started at {now:%H:%M} IST, outside 04:00-18:30; nothing to do")
        return
    day, repo = f"{now:%Y-%m-%d}", os.environ["GITHUB_REPOSITORY"]
    spec = f"specs/{day}.json"
    try:
        posted = any(line.startswith(f"- {day} ") for line in open(os.path.join(ROOT, "topics", "posted.md"), encoding="utf-8"))
    except FileNotFoundError:
        posted = False
    arts = gh(f"repos/{repo}/actions/artifacts?name=reel-{day}&per_page=20")["artifacts"]
    has_reel = any(not a["expired"] and a["size_in_bytes"] > 1_000_000 for a in arts)
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(dt.timezone.utc)
    runs = gh(f"repos/{repo}/actions/workflows/reel.yml/runs?branch=main&per_page=50"
              f"&created=%3E%3D{midnight:%Y-%m-%dT%H:%M:%SZ}")["workflow_runs"]
    active = any(r["status"] != FINISHED for r in runs)
    todo = decide(posted, os.path.exists(os.path.join(ROOT, spec)), has_reel, active, len(runs))
    print(f"{day}: {todo} (posted={posted} reel={has_reel} active={active} runs today={len(runs)})")
    if todo == "no-script":
        tell(f"⚠️ No reel script for {day} yet, so there is nothing to render. "
             "Ask Claude to write today's script if you want a reel at 7:05 PM.")
    elif todo == "give-up":
        tell(f"⛔ Reel {day} is still missing after {len(runs)} renders. It needs a person to look: "
             f"https://github.com/{repo}/actions/workflows/reel.yml")
    elif todo == "render":
        tell(f"🔁 Reel {day} was missing, so the night check is starting the render again.")
        render(spec, 2)  # counts as try 2: one more automatic retry if this one fails too


if __name__ == "__main__":
    {"after-failure": after_failure, "check": check,
     "alert": lambda: tell(os.environ["MESSAGE"])}[sys.argv[1]]()
