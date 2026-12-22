# Curiously Desi daily reels

A new Instagram reel for **@curiouslydesi** every day, made overnight and delivered to Telegram. Free to run.

```
00:05 IST  scheduled Claude task   picks a topic from topics/queue.md, researches + fact-checks,
                                    writes specs/<date>.json, pushes
           GitHub Action           Supertonic voice (M1) -> Whisper word timings -> satellite-map
           (.github/workflows/      animation + motion graphics -> music + sound effects -> reel.mp4
            reel.yml)               -> Telegram (video + caption + sources)
02:17 and  safety check             writes a missing script, restarts a missing render
05:17 IST
19:05 IST  Instagram post           (.github/workflows/post.yml)
```

## When something fails overnight
- Downloads and Telegram messages are retried on the spot.
- A failed render alerts Telegram and starts again after 5 minutes, up to 3 tries.
- The safety check (`pipeline/NIGHT_CHECK.md`, `night-check.yml`) repairs what is still missing at
  2:17 and 5:17 AM IST. GitHub's own timer runs the same check as a backup if Claude is unreachable.
- At most 6 renders a day are started automatically, to stay inside GitHub's free minutes.

## Day to day
- **Change what's coming:** edit `topics/queue.md` (one topic per line, top first).
- **Re-render a script:** Actions tab -> *Make reel* -> *Run workflow*, give the spec path.
- **Edit a script before it renders:** change `specs/<date>.json` and push; the push re-renders it.
- **Every reel is also kept** as a download on its Actions run for 30 days.

## Secrets (Settings -> Secrets and variables -> Actions)
- `TELEGRAM_BOT_TOKEN`: from @BotFather. Press Start on your bot once so it can message you.
- `TELEGRAM_CHAT_ID`: optional, found automatically.

## Files
- `pipeline/spec_guide.md` the scene-plan format the script writer follows
- `pipeline/DAILY_TASK.md` the midnight task's instructions
- `pipeline/render.py` renderer (Pillow + numpy + ffmpeg), `voice.py`, `mix.py`, `deliver.py`, `make_reel.py`
- `pipeline/preview.py` quick layout check without voice

## Credits
NASA Blue Marble (public domain) · Natural Earth boundaries (public domain; India's official
boundary view) · Montserrat (SIL OFL) · Noto Color Emoji (SIL OFL) · sound effects and music beds
from hassancs91/claude-faceless-shorts-creator (MIT) · Supertonic TTS · faster-whisper.
