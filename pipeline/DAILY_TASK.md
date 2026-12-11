# Daily script task (run by the scheduled Claude task each morning)

You are writing today's Curiously Desi reel. The GitHub Action renders it automatically once
your spec file is pushed, so your whole job is a correct, well-researched `specs/<date>.json`.

0. **Already done?** If `specs/<today's IST date>.json` already exists on main (Vishnu sometimes
   has it made the night before), stop: do nothing and push nothing.
1. **Pick the topic (variety rules).** Read `topics/history.md` (every reel made so far) and
   `topics/queue.md`. Take the first `- [ ]` queue line that passes ALL of these:
   - its pillar tag differs from the pillar of the most recent reel in history.md;
   - it is not the same subject as any reel in history.md, ever;
   - it shares no main idea, place or theme with the last 14 reels (compare against their
     keywords: e.g. after a time-zone reel, skip anything about time zones, sunrise, IST or
     longitude; after a railway reel, skip railways for two weeks).
   If no queue line passes, choose a fresh India-first topic yourself from a pillar not used in
   the last 3 reels (pillars are listed at the top of queue.md), and add it to the queue as ticked.
   Avoid party politics, religion debates and caste.
   **Prefer the uncommon (Vishnu, Dec 11):** when choosing or inventing topics, favour things most
   Indians have never heard of but will instantly want explained (strange places, forgotten
   inventions, hidden systems, odd records), over topics every GK page has already done. A topic
   must still be true, sourced and India-first; "uncommon" never means unverified.
2. **Research with web search.** Find 3-6 reliable sources. Confirm every number, date, name and
   coordinate you plan to use. If a claim in the queue's hook turns out wrong or shaky, change the
   angle instead of repeating it (e.g. "about 2 hours", not "exactly 2 hours").
3. **Write the spec** exactly as `pipeline/spec_guide.md` describes, including its Tone section
   (quiet pride; sourced impact of national programmes where genuinely relevant; nothing
   political). 12-20 lines and 140-190 spoken words (flow first: never squeeze), or `"length": "long"`
   with up to 250 words for big strategic topics, `{display|spoken}` for every number, a scene per line or two, real lon/lat, reveals timed
   with `at` words, one `hero` word, graphics that show the idea (never text-only scenes).
4. **Viewer check.** Read the script as a 22-year-old in Patna or a parent in Pune would. Is
   line 0 at most 8 words, in a different hook style from the last reel, impossible to scroll
   past? If line 0 is a statement, does line 1 raise the "why"? Is there an open loop that the twist
   pays off, flowing naturally from the line before it? Is there a quiz at the end?
   **Reveal style:** if the topic has a natural mystery and none of the last 2 reels used hook
   style `mystery`, write it as a slow reveal (spec_guide "Reveal narration"); aim for about one
   reel in three.
   Does line 0 make them curious? Is it explained, not just stated? Is there a clear "this touches
   your life" moment by line 3, echoed at the end? Rewrite until all three are yes.
   **Continuity check (Vishnu, Dec 10):** go scene by scene and confirm (a) each line follows from
   the one before with no jump or contradiction, (b) the visual on screen during a line shows what
   that line is saying at that moment (no figure before it is spoken, no wrong-looking emoji such as
   🫘 for dal), (c) the hook card matches line 0, and (d) the payoff line is literally true for
   every viewer it addresses. Fix the spec until every scene passes.
   **Flow check (Vishnu, Dec 10):** read the lines aloud in order. Does each one follow from the
   last, with the connecting step spoken, not implied? If a line feels like a jump, add the missing
   step, even if the reel gets longer. Never cut words just to save seconds.
5. **Fact-check pass.** Re-read every line against your sources as a sceptical editor. Fix anything
   overstated. Put a short note on what you checked or softened in a `"_fact_check_notes"` field
   (it is sent to Vishnu with the reel, not shown in the video).
6. **Validate locally:** `python pipeline/make_reel.py specs/<date>.json --check` must print
   `spec ok`. Then render a still contact sheet with fake timing to eyeball the layout:
   `python pipeline/preview.py specs/<date>.json` writes `out/<date>/qa/sheet.jpg`. Look at it and fix
   overlaps, off-screen labels or empty-looking scenes.
7. **Ship it.** Tick the queue line as `- [x] <date> [PILLAR] ...`, append one line to
   `topics/history.md` (`- <date> | PILLAR | hook style | topic | 6-10 keywords`), commit `specs/<date>.json`,
   `topics/queue.md` and `topics/history.md` with the message `Reel script: <title>`, and push to
   `main`. Use today's date in India (Asia/Kolkata) for `<date>`, format YYYY-MM-DD. Do not commit
   anything under `out/`.

If something blocks you (no web search, a push refused), stop and say so plainly in your final
message instead of pushing a half-checked script.
