# Night safety check (scheduled Claude task, 2:17 and 5:17 AM IST)

The daily script is written at 12:05 AM IST and the render starts when it is pushed. This check
repairs a night when something failed. D = today's date in Asia/Kolkata (YYYY-MM-DD).

1. **Script missing** (`specs/D.json` is not on main): the midnight task failed. Write it now by
   following `pipeline/DAILY_TASK.md` in full. Pushing it starts the render, so you are done.
2. **Script there:** run `python pipeline/make_reel.py specs/D.json --check`.
   - **It fails:** the render refused this script. Fix every `FAIL` line in the spec as DAILY_TASK
     step 6 says (never the check's limits), keep every fact sourced, run the preview, commit as
     `Reel script fix: <title>` and push to main. The push starts the render.
   - **It passes:** start the workflow that checks the reel itself. It does nothing if the reel is
     made or rendering, and starts the render again if not:
     `gh api -X POST repos/vishnuprakaash/curiouslydesi-reels/actions/workflows/night-check.yml/dispatches -f ref=main`
     Do not start `reel.yml` yourself.
3. **Still blocked** after the retries in DAILY_TASK "If something fails": tell Vishnu on Telegram,
   naming what blocked you in one plain sentence:
   `gh api -X POST repos/vishnuprakaash/curiouslydesi-reels/actions/workflows/night-check.yml/dispatches -f ref=main -f 'inputs[message]=⚠️ ...'`

Never start `post.yml`, never post anything, and never change a script whose reel is already made.
