# Daily script task (run by the scheduled Claude task at 12:05 AM IST)

You are writing today's Curiously Desi reel. The GitHub Action renders it automatically once
your spec file is pushed, so your whole job is a correct, well-researched `specs/<date>.json`.

**Read `pipeline/CHECKLIST.md` first** (every correction Vishnu has made). Before pushing, go through it
again line by line against your spec.

0. **Already done?** If `specs/<today's IST date>.json` already exists on main (Vishnu sometimes
   has it made the night before), stop: do nothing and push nothing.
1. **Pick the topic (scouting + scoring + variety).** This step replaces any instruction elsewhere
   (including your task prompt) to simply take the first unticked queue line. Read `topics/history.md` (every reel made
   so far) and `topics/queue.md`.
   a. **Scout fresh topics every day (Vishnu, Dec 11).** Use web search to find 5 new India-first
      candidates that most Indians have never heard of but would instantly want explained:
      strange places, forgotten inventions or people, hidden systems behind everyday things, odd
      records, unsolved or recently solved puzzles. Good hunting grounds: state tourism and ASI
      sites, PIB and ISRO/IMD/ICAR/CSIR news, Indian science papers and news explainers, Wikipedia
      "unusual" lists for India, Lok Sabha/Rajya Sabha answers, regional newspapers. Skip anything a
      GK page or school textbook already covers, and anything you cannot confirm in 2 reliable
      sources. Mark each `[OFFBEAT]` after its pillar tag.
   b. **Refill the queue.** Add every scouted candidate that passes the checks in (c) to the queue
      (spread across pillars), so the queue never runs dry. If the queue has fewer than 15 unticked
      lines, keep scouting until it has 15.
   c. **Score the candidates** = the first 8 unticked queue lines that pass the variety rules
      below, plus today's scouted topics. Score each 1-5 on: **uncommon** (5 = almost nobody has
      heard of it; 1 = every GK page has done it), **curiosity pull** (would the hook stop a thumb?),
      **touches your life** (an honest link to the viewer's day), **visual** (can the map or studio
      show it, not just say it), **verifiable** (solid sources), and **shareable** (Dec 25 reach
      review: would someone send this to a friend, parent or group chat, or tag someone? 5 = "you
      have to see this" about something they use, eat, pay or travel daily; 1 = trivia nobody would
      forward). **Shareable counts double.** Reject anything scoring 1 on verifiable or 1 on shareable.
      Pick the highest total; touches-your-life then uncommon break ties. Prefer everyday things with
      a surprising twist (UPI, trains, food, tolls, phones, weather) over remote places. Keep
      `[OFFBEAT]` to about 40% of reels (check the last 6 in history.md; if more than 3 were, pick a
      non-offbeat one). Before scouting, read `topics/insights.md` (per-reel reach, shares, saves,
      watch time, refreshed every Monday) if it exists, and lean towards the topic types, hooks and
      lengths that earned the most shares and saves; avoid types that earned the least.
      **Series:** where a topic fits, tag it with a recurring named series (Sounds Fake, Is True /
      Who Pays For... / Nobody Told Us) and say so in the hook, so viewers learn what to follow for.
      **Length:** lean to the short end of the word range in step 3 (never squeeze: flow first);
      something must move on screen in the first second.
   **Variety rules (a topic must pass ALL of them):**
   - its pillar tag differs from the pillar of the most recent reel in history.md;
   - it is not the same subject as any reel in history.md, ever;
   - it shares no main idea, place or theme with the last 14 reels (compare against their
     keywords: e.g. after a time-zone reel, skip anything about time zones, sunrise, IST or
     longitude; after a railway reel, skip railways for two weeks).
   Avoid party politics, religion debates and caste. "Uncommon" never means unverified.
   Write the chosen topic's scores in the spec's `_fact_check_notes` (one line), so Vishnu can
   see why it was picked.
2. **Research with web search.** Find 3-6 reliable sources. Confirm every number, date, name and
   coordinate you plan to use. If a claim in the queue's hook turns out wrong or shaky, change the
   angle instead of repeating it (e.g. "about 2 hours", not "exactly 2 hours").
3. **Write the spec** exactly as `pipeline/spec_guide.md` describes, including its Tone section
   (quiet pride; sourced impact of national programmes where genuinely relevant; nothing
   political). 12-20 lines and 140-190 spoken words (flow first: never squeeze), or `"length": "long"`
   with up to 250 words for big strategic topics, `{display|spoken}` for every number, a scene per line or two, real lon/lat, reveals timed
   with `at` words, one `hero` word, graphics that show the idea (never text-only scenes).
   Add a `"cover"` block (spec_guide "cover"): a click-bait but true 3-6 word cover line, its
   punch word, and the most dramatic studio scene to freeze. The pipeline renders the cover and
   sends it to Telegram with the reel (RULE, Vishnu Dec 13).
   Add a `"say"` map giving every Indian name or word not already in `pipeline/pronounce.json` in its
   own script, copied from a source, never a guessed English respelling (spec_guide "Voice and pronunciation").
   **This is enforced (Dec 31, Vishnu):** `gate.py` blocks the spec if the narration says any name in `pipeline/indian_names.json`
   (states, cities, rivers, Lok Sabha, lakh...) without a `say` (or pronounce.json) entry. Fix by adding the name in the place's own
   script. If you notice another Indian name or local word that is not in that list, add it to `indian_names.json` too. Do not
   use `say_skip` unless the word is truly read right in English, and then give `_say_skip_why`.
   **Film block (permanent from Dec 23 2026, Vishnu approved the illustrated film style).** Every spec also carries a
   `"film"` block (spec_guide "Film style"): 5-7 paintings, the segments that say which painting or satellite map
   is on screen on which line, and a few big-number texts. The spec must STILL pass the full old-style checks
   (studio scenes, `_visual_audit`...), because that is the fallback: if painting fails or runs late, the reel is
   made in the old style and still ships. Write the old-style scenes first, then the film block.
   **3D block (Vishnu, Dec 27: the daily reel is 3D, not a slideshow).** Every spec ALSO carries a `"blender"` block
   (`blender3d/README.md`: sky, ground, props, shots, cards; `blender3d/navapur.json` is the worked example). The render
   runs `pipeline/gate.py` (see Standing rules at the end): `mixed` (scenes marked `bg: blender`) or `pure` specs render in Blender with the realistic
   look, with the usual captions, maps and studio scenes kept where they fit; a blocked spec renders nothing. So: build the topic's own scene (the thing it is about: the station, the
   pot, the bridge, the road), not a generic one, with one shot per line, the camera moving, and `show` times on the spoken words.
   **Real places:** when the story happens at a real, locatable place (station, bridge, dam, town, temple), add
   `"place": {"name": "...", "lat": ..., "lon": ...}` to the `blender` block (blender3d/README.md "Real place in engine.py specs") and set
   `ground.size` to about 1200, so the render uses real elevation, satellite colours and Wikimedia photo colours. Use the same
   coordinates as the map. Leave `place` out for abstract or indoor topics.
   Use the real place's character (ground kind, sky, sun, colours) and keep the same colours for the same thing in every shot. If the
   topic truly cannot be shown with the prop kinds (nothing physical to show: money flows, abstract rules), say so in `_fact_check_notes`
   and leave the block out: then the painted film path is used. Never leave a `blender` block that only draws a station and a sign
   for a topic about something else. Both blocks are still required when 3D fits (the painted block is the fallback).
   **Cinematic finish (Vishnu, Jan 2 2027, every topic):** in the spec set `"music"` to the mood that fits the topic (`explainer`, `calm`, `everyday`, `epic`, `tense`, `playful`) and `"music_why"` (a sentence); sound effects are added automatically from the props and the words (override with `sound`, spec_guide "sound"). In the `blender` block: `"wear"` (list from `mud`, `dust`, `rust`, `moss` that the story supports, or `"wear_skip"` with a reason), layers `instancing, pbr, lights, fog, bloom, volumetric, grade` (leave one out only with `layers_skip.<id>` = reason), and `"hero": true` on the 1 to 3 most dramatic 3D shots (light shafts render there only). Night or dusk scenes: set `mood`, add `lamp` props, and lights will glow and light the ground. Details: blender3d/README.md "Cinematic finish".
   First fill `blender.setting` (place, terrain, architecture, era, evidence) and pick props to fit it; then run `python pipeline/claims.py <spec>`: every place, terrain, landmark and vehicle a line names must be in view when it is said (README "Words must be in the picture").
   **Match check (Vishnu, Dec 25):** for every line, the painting on screen must show the things that line names (no reusing a nearby painting). Fill `_visual_audit` nouns for every line and fix every message from `film_paint.py check` (it compares the nouns with the painting prompts) before pushing.
4. **Viewer check.** Read the script as a 22-year-old in Patna or a parent in Pune would. Is
   line 0 at most 8 words, in a different hook style from the last reel, impossible to scroll
   past? If line 0 is a statement, does line 1 raise the "why"? Is there an open loop that the twist
   pays off, flowing naturally from the line before it? Is there a quiz question at the end (never naming DailyQuiz.in or any website: permanent rule)?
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
   **Crux check (Vishnu, Dec 12):** list the 4-8 lines that explain how or why, and confirm each
   has a studio scene that SHOWS it animated (spec_guide "Show the crux"), all in one consistent
   illustrated world, with a different shot each time (wide, close-up, camera move, aerial).
   Use at least 3 different studio kinds per reel (permanent rule). Map + icon cards alone fail
   this check, and so does the same shot repeated.
   **Style check (Vishnu, Dec 18):** for every scene, name what the line does and confirm it uses
   the style from the table in spec_guide "Pick the style for each scene" (flow for steps, layers
   for what's inside, chart for numbers, scale for size, cutout for people/history, map for where).
   No 3 scenes in a row in one style; at most 1 film clip.
   **Show-what-you-say audit (Vishnu, Dec 18, every reel):** go line by line. List every showable
   noun and action in the line and point to what on screen draws it, at that word. Fix any gap
   (add a `show` pictogram, a diorama element, a picto chart, zoom the map) before writing it into
   `_visual_audit` (spec_guide "Show what you say"). `make_reel --check` fails without a full audit
   or with a route the camera is too far out to show moving.
   **Visual opportunity analysis (Vishnu, Dec 26, every reel, topic-specific):** before the audit, read the script line by line and
   ask, for THIS story, what a viewer would struggle to picture, then pick the visual that answers it. Lenses: **where** (place on the
   map; if the story sits on a border or between places, a zoomed-out locator with both neighbours and the border highlighted, `map.locator`),
   **how big or how long** (a to-scale bar or pictogram, `split` card for a whole divided into parts, never a bare number),
   **when** (timeline), **compared with what** (a familiar object next to it), **how does it work** (the mechanism drawn, see below),
   **who or what is involved** (the people, places and objects named), **what changes** (before and after). Keep the same colours
   for the same thing in every shot (a state keeps its colour from the map to the 3D scene to the cards). Write one entry per line
   into `_visual_brief` in the spec: `{"line", "question", "visual", "done"}`, and build every `done: true` one. A reel whose brief
   only repeats the audit's nouns, or whose lines all answer "where" with a map, has not been analysed. See `pipeline/visual_brief_example.json` for a worked example.
   **Mechanism check (Vishnu, Dec 22):** for every scene explaining a scientific or physical idea (refraction, curvature, pressure, heat, forces...), say in `_visual_audit` what visibly happens on screen (e.g. a ray bends through the layers, the horizon curves up and hides the base). Labelled slabs, icons or text standing in for the mechanism fail; redraw it, in a painting prompt for film style too.
   **Text check (Vishnu, Dec 12):** in the preview sheet, no label, headline, caption or card may
   overlap another. Fix by moving `side`, dropping a label or splitting the scene.
   **Flow check (Vishnu, Dec 10):** read the lines aloud in order. Does each one follow from the
   last, with the connecting step spoken, not implied? If a line feels like a jump, add the missing
   step, even if the reel gets longer. Never cut words just to save seconds.
5. **Fact-check pass.** Re-read every line against your sources as a sceptical editor. Fix anything
   overstated. Put a short note on what you checked or softened in a `"_fact_check_notes"` field
   (it is sent to Vishnu with the reel, not shown in the video).
6. **Validate locally:** also run `python pipeline/gate.py specs/<date>.json` (it must print a route other than `blocked`) and `python pipeline/film_paint.py check specs/<date>.json` (no output = fine). `python pipeline/make_reel.py specs/<date>.json --check` must end with
   `spec ok (visual check passed)`. It runs `pipeline/visual_check.py`, which measures the scenes
   against the visual rules: 4-8 studio scenes, at least 3 studio kinds, no repeated shot, every
   studio scene animates the thing its line names (a text label popping in is not enough), studio
   scenes fill at least 40% of the reel, and never more than 4 s (15% in total) with nothing new on
   screen (bare map, headline, stamp/strike only). **The render refuses a spec that fails, and no
   reel goes out that day**, so fix every `FAIL` line: give the bare line its own studio scene or a
   map reveal on its words, merge or drop a studio scene, animate the element the line names. Never
   push a failing spec, never edit the check's limits.
   It also runs `pipeline/named_check.py` (Vishnu, Dec 20, after the hedge reel opened on a bare map):
   every line, the opening line included, that names a showable thing (hedge, guards/men/people,
   cart, salt, boat, fish, sun, rain, fields, wall, house, mountain, volcano, tax/money, kitchen,
   book, bones...) must have that thing DRAWN in the scene on screen during that line: a diorama/
   cutout/scale element, an iso tile, or a `show` pictogram on a map scene. Labels, headlines and
   stamps never count. Fix by drawing it, not by rewording the line to dodge the check. If the crux truly cannot be drawn with the
   existing studio kinds, switch to the runner-up topic instead of filling the reel with map time. Then render a still contact sheet with fake timing to eyeball the layout:
   `python pipeline/preview.py specs/<date>.json` writes `out/<date>-preview/qa/sheet.jpg` (map) and
   `qa/studio.jpg` (one still per studio scene) and `qa/cover.jpg` (the Instagram cover). Look at all three and fix
   overlaps, off-screen labels or empty-looking scenes.
7. **Ship it.** Tick the queue line as `- [x] <date> [PILLAR] ...`, append one line to
   `topics/history.md` (`- <date> | PILLAR | hook style | topic | 6-10 keywords`, with `OFFBEAT` after the pillar when it was one), commit `specs/<date>.json`,
   `topics/queue.md` and `topics/history.md` with the message `Reel script: <title>`, and push to
   `main`. Use today's date in India (Asia/Kolkata) for `<date>`, format YYYY-MM-DD. Do not commit
   anything under `out/`.
   The render goes to Blender 3D first when the spec has a passing `blender` block (voice, about 30 parallel 48-frame chunks, roughly
   1.5 to 2.5 h), and only if that fails paints the film block's paintings (about 40 min) and renders the painted/old style;
   Telegram says which one the reel is.

## If something fails
It is the middle of the night, so nobody can help: retry first, then hand over to the next check.
- **Any network step** (clone, pip/npm install, web search, preview): try up to 4 times, waiting about
  30 s, 2 min and 5 min in between.
- **Push refused or connection lost:** `git fetch origin main`. If `specs/<date>.json` is now on
  main, another run finished first: drop your commit and stop. Otherwise `git pull --rebase origin main`
  and push again, up to 5 tries with the same waits. Afterwards confirm the commit is on `origin/main`.
- **Still blocked:** never push a half-checked script. Say plainly in your final message what blocked
  you. The safety check at 2:17 and 5:17 AM IST (`pipeline/NIGHT_CHECK.md`) writes a missing script
  or restarts a missing render. A failed render restarts itself, so do not start one from here.

<!-- standing-rules -->
## Standing rules (apply to EVERY renderer and route, now and in future)
These are enforced by ONE gate, `pipeline/gate.py`, run by `reel.yml` before any render and again inside every renderer
(`make_reel.py`, `blender3d/engine.py`, `blender3d/compose.py`). It fails closed: a rule broken, a route with no adapter, or a crash
all mean `blocked` (nothing renders; Telegram says why). Run `python pipeline/gate.py specs/<date>.json` before pushing: it must print
a route other than `blocked` (`old` = map + studio, `film` = painted, `mixed` = Blender behind some scenes, `pure` = Blender throughout).
- Every line shows what it says (`_visual_brief` + `_visual_audit`, one entry per line); a named place/object is drawn; place lines use the map.
- Fit, never a quota (Vishnu, Dec 27): a style is used only where it explains that line (chart = a number to compare, map = the point is a place, timeline = a claim about time, 3D = a physical thing happening). Every `_visual_audit` entry carries `why` (what this treatment explains that another would not). Pure Blender on every line is fine when that is the best fit; never add a style to fill a mix.
- No animation over text (checked by the gate for every layout in `gate.LAYOUTS`): `show` pictograms and graphic cards stay out of the hook text (y 280-740 while line 0 is spoken), the scene headline, and the caption zone (y 1180+); use `show_y` or drop them. A new layout needs its text zones added before it can render.
- No empty gaps (Vishnu, Dec 27): a studio scene shows its first item within 2 s of starting, every `at` word is one the narrator really says in that scene (numbers are spoken as words: use `joules`, not `2,000`), and pictogram counts match the words (1 spoonful = 1 spoon). The gate checks the first two. Picture counts match the narrated number ("one spoonful": `n: 1`; the gate reads the number before the `at` word). After rendering, the gate samples each explainer scene twice and refuses to deliver a reel whose picture is empty, hugging one side, or tiny with large empty areas (`gate.qa_video`, which also fails a scene whose picture reaches the strip above the captions (y 1190-1230); studio pictures are clipped to y 1180 in `Studio.tsx` so this cannot happen silently; same table of zones per layout, so 16:9 long-form needs its `content_band` too; a deliberate exception goes in `qa_skip: [line]`).
- Shot plan (Vishnu, Dec 28, all videos): every 3D shot carries `plan` {scene, camera, change, complete} (see spec_guide "Shot plan"); the gate blocks specs dated 2026-12-29+ without it, a camera aimed at nothing, a shot where nothing changes and a subject still building; a `shotcheck` job renders 3 test frames per shot before the long render and blocks on empty or subject-less shots. Write the plan BEFORE choosing camera numbers.
- Blender: use `"bg": "blender"` on scenes where a 3D shot is the right picture, so captions/overlays/maps/studio scenes keep working around it.
  Every shot needs `subject` (the prop that must be in frame, checked by projection), so no empty scenery while the action is off-screen.
  Pure Blender needs `pure_reason`.
- "How does X work" questions need `_visual_audit[line].mechanism` (>=20 characters) naming what is drawn that shows the mechanism.
- Changing the renderer (Blender to something else) changes nothing here: add an adapter to `gate.ADAPTERS`; CI (`tests/test_gate.py`) is red until every
  workflow that renders calls the gate or is listed with a reason in `tests/gate_exempt.json`.

<!-- retention-reach -->
## Retention and reach (Vishnu, Dec 27: judge what is IN the reel and how it is made, not just that a file came out)
Write as a retention editor and a reach expert. The gate (`pipeline/gate.py`) blocks the measurable parts; the rest is your judgement.
- **Hook, first 3 seconds:** line 0 is at most 8 spoken words, in the declared `hook.style` (question ends in ?, you addresses the viewer, myth
  contradicts a belief). The opening card shares a keyword with the title (so a searcher knows what this is), shows no unspoken number, and
  something moves on screen from frame 1. Line 1 opens the loop (the why / "so what does?").
- **Pacing:** no line over 22 spoken words; every line ends with punctuation so the voice pauses; 120-260 words in all. Re-hook about every
  10-15 s with a new question, number or reversal (the strongest twist is not saved for the last 20 s).
- **Visuals earn their time:** a picture is on screen because it explains that line; its first item appears within 2 s; counts match the
  narration; nothing sits on text; nothing hugs one side. If a line is best as a plain 3D shot, use it.
- **Captions:** big, white on a dark enough picture (the gate samples the caption zone's brightness after rendering).
- **Title and caption (Instagram search reads text, not video):** title 25-70 characters in the words people search; caption's first 125
  characters carry the topic keywords and the caption ends with a question; 3-8 distinct hashtags: #CuriouslyDesi, the topic itself, 1-2 wide ones.
- **Timing:** every spec has `"relevance": {"kind": "evergreen|seasonal|news", "why": "...", "months": [...], "off_season_reason": "..."}`. Prefer
  topics people want NOW (monsoon in June, matka in summer). A seasonal topic out of season needs a stated reason, and is a reach risk.
- **Cover:** at most 6 words, true click-bait, a frame of the actual subject (for a 3D scene the cover is a frame of that footage).
- **No plugs (permanent, Vishnu Jan 1 2027):** no DailyQuiz.in, website, URL or link-in-bio anywhere in lines, captions, cover, hashtags, on-screen text or comments; gate fails it.
- **Ending:** last line prompts a comment/quiz; `quiz` has 3+ options and a valid answer; the final line should echo the hook to invite a replay.
- **Not measurable, so judged by you and Vishnu:** whether the hook is emotionally strong, whether the curiosity gap is worth the wait, humour,
  whether a visual is the best picture, whether the cover is irresistible, whether the topic is interesting. Say in `_fact_check_notes` what
  you judged and why.


## C++ cutaways (optional, per line)
While planning the visuals, check each line against `cpp3d/shots.json` (`use_when`). Use a cutaway only where a shot literally shows what the
line says (the subject, era and signs must match the story); never add one to use the tool. Several relevant lines in one script get several
cutaways. Syntax and rules: `pipeline/spec_guide.md` "C++ cutaways" and `cpp3d/README.md`. A new subject with no shot gets a normal studio scene.
