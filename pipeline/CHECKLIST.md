# Vishnu's corrections checklist (every reel, every style)

Everything Vishnu has corrected since the first reel (Dec 8 to Dec 22, 2026), so no new style brings an old
mistake back. Read it before writing a spec, and check the finished frames and audio against it.
The detail lives in `spec_guide.md` and `DAILY_TASK.md`. "[auto]" marks rules `make_reel --check` enforces.
A newer correction replaces an older one: edit the line, do not add a second one.

## Story and script
- Hook of at most 8 words, spoken first. A statement hook is followed at once by the "why".
- The opening card says the same as line 0 and shows no number that has not been spoken.
- Flow over length: every line follows from the one before. Never cram or cut connecting steps.
- Explain with curiosity; show by line 3 how it touches the viewer's own life. Anecdotes and humour only where natural.
- Quiet pride where it fits; sourced impact of national programmes where relevant. No party politics, religion or caste.
- Uncommon topics, never repeated, pillars rotate. A slow-reveal story about 1 reel in 3, never twice running.
- Check every claim in 2 reliable sources. If the queued hook is shaky, change the angle and say so.
- Ends with a quiz question, comment prompt. **Never name DailyQuiz.in or any website, URL or plug** in spoken lines, captions, cover, hashtags, on-screen text or posted comments (Vishnu, asked repeatedly; [auto] gate `plug_problems`). Sources go with every reel.

## Voice and sound
- Gemini **Charon**, brisk Instagram pace (tempo 0.95). No slow suspense delivery.
- A clear pause after every sentence; lines must not sound pasted together.
- Indian names and places in the script of their **own** language (Kerala = കേരളം, never Hindi for a non-Hindi
  place). Never invent English phonetic or CAPS respellings.
- Gemini allows about 10 voice requests a day. Do not spend them on tests.
- Music: documentary pluck, clearly audible (14 LU under the voice). No bell, pop, click or beating sounds.

## Pictures
- [auto] Every showable noun and action is drawn while it is spoken, line 0 included. Labels do not count.
- Never a bare map or a still screen while something is being said. Never plain text on slides.
- Show the crux animated (the field, the wall, the lake), not icons over a map.
- [auto] Real variety: 4 to 8 studio scenes of at least 3 kinds, never the same frame again from another angle.
- Mix styles to suit each line, with soft transitions, one palette and one type style. No jarring breaks.
- [auto] The satellite map for the opening and the first move to a place. Never replace it with another map style.
- Zoom until movement is obvious. Nothing mismatched (no boat for "fish move in", no kidney beans for dal).
- A graphic for a scientific or physical idea must literally DEPICT the mechanism (Vishnu, Dec 22: stacked labelled slabs for "air bends light, Earth curves" showed nothing): a light ray visibly bending through the layers, a curved horizon hiding the base. Never a generic stand-in with labels.
- Amounts of things are pictograms of those things, not bare graphs.
- Per-reel visual analysis (Vishnu, Dec 26): for every story ask what the viewer cannot picture yet (where, how big/long, when, compared with what, how it works, what changes) and add that visual, e.g. a zoomed-out locator with both states and the border highlighted for a border-area topic. Feedback is specific to each reel, so the analysis is too (`_visual_brief`, DAILY_TASK).
- No overlapping text. Look at the stills yourself before sending anything.
- C++ cutaways (`cpp3d/`) only where a shot literally shows what the line says, never to use the tool or fill a quota (Vishnu, Dec 31); several joints in one script get several cutaways; dissolve in and out, never a hard cut; subject, era and signs match the story; never re-render an already posted topic to try one.

## Painted or AI-made scenes
- Illustrated, never photo-real (no Instagram AI label needed, and no fake "real" footage).
- Check each image: the named thing is clearly there, dress and tools fit the year, no garbled lettering,
  no broken hands or faces. Never present a painted face as a real person's likeness.
- A painted scene for a physical idea paints the mechanism itself (ray refracting, horizon curving over the base), with a drawn addition animating it.
- A painted scene must move: camera, depth, light, weather or drawn additions. A still picture is a slide.
- Free tools and licences that allow commercial use only.

- Film style is the daily style from Dec 23 2026: `film` block in every spec (spec_guide "Film style"), old-style scenes kept as the fallback.

## Delivery and working rules
- Free only. No paid APIs, credits or subscriptions. Secrets go in GitHub secrets, never in chat.
- A click-bait but true cover with every reel; reel, cover and caption go to Telegram.
- Instagram posts at 7:05 PM IST; "skip" to the bot holds it. Dispatching post.yml by hand needs Vishnu's OK.
- Never start a render or sample Vishnu did not ask for. Do not re-render a delivered reel unless he asks.
- Merge routine fixes to this repo without asking, and report afterwards.
- Do not make him wait or repeat himself: check the work before sending it, and save new corrections here.

## Enforcement map (Dec 27 audit): "[gate]" blocks every route before render (`pipeline/gate.py`), "[qa]" blocks after render before delivery, "[CI]" is pinned by tests/test_gate.py, "[judgement]" cannot be measured
- [gate] hook <= 8 words and style fits; card keyword and numbers; line 1 opens the loop; line length; punctuation pauses; word count; quiz; caption/title/hashtags/sources; cover length; native-script `say`; relevance/season.
- [gate] every line shows what it says; named noun drawn; map for place lines; mechanism drawn; subject in frame; fit `why`; no animation over text; first reveal <= 2 s; spoken trigger words; picture counts.
- [gate] shot plan per 3D shot (scene, camera, change, complete) from 2026-12-29; orbit around nothing; nothing changes; subject still building. [shot check, before the long render] 3 test frames per shot: subject coverage >= 3%, not empty, changes over the shot, contact sheet to Telegram (`blender3d/shotcheck.py`, job `shotcheck` in reel.yml).
- [gate+qa] Dec 28 round 2: reads_as note, same subject 3 shots in a row, open wall ends, plain share, aspect-aware checks; AV sync (frames per chunk, video = voice length); motion/detail pass on the Blender footage.
- [qa] empty / lopsided / tiny explainer frames; caption contrast; dead air or run-together sentences.
- [CI] every renderer workflow gated; voice Charon + tempo; free-only secrets allow-list.
- [judgement] emotional strength of the hook, curiosity gap, humour, best picture per line, cover appeal, topic interest, palette and style harmony, emoji meaning, prop mismatch (boat for fish), illustrated not photo-real, explanations that depict the mechanism.
- [process, not code] no unrequested renders, no post.yml dispatch without OK, merge fixes without asking, save new corrections here.
- [gate+qa] Jan 1 2027 (Vishnu, train reel: "not the same issues appear in every reel, understand the principle"): 
  - place: a line that names a place needs a cue prop (skyline / sign / station / landmark whose id or text carries the name) near what the camera looks at [gate, blender3d/check.py grounding_problems];
  - order: a feature the narration introduces (noise walls) must not be on screen before that line; build it at the spoken word (`walls_at`) [gate];
  - under: "beneath the sea / underground / underwater" is a cutaway shot (`section` prop), never the surface [gate];
  - a shot's subject is fully visible when its shot starts (engine moves a subject's `show` earlier; no pop-in on an empty frame);
  - backdrops (hills, trees) follow the size of the world, never closer than 480 m to anything placed, and keep clear of water/tracks;
  - water has reflection, moving ripples, depth colour, bank foam (props_world.py); trees are leaves on limbs (foliage.py), not blobs;
  - look: no camera-following fog volume below 64 samples (grain), sample clamp, despeckle before bloom, contrast grade; [qa] washed-out / grainy / one-flat-colour runs of 1.5 s or more fail the reel (`gate.look_problems`, thresholds LOOK_*).
- [gate+shot check] Jan 2 2027 (Vishnu's cinematic checklist, for EVERY topic and renderer; `pipeline/cinema_rules.py`, `pipeline/sfx_plan.py`, `blender3d/cinema.py`):
  - sound matched to the picture and the words [gate]: every prop kind has a sound class (tests/test_cinema.py), a prop that runs/moves gets its sound for exactly its seconds, places and weather get a quiet bed, words (rain, river, market, fire, bell...) add a bed or event for their line, on any route; clips are synthesised (`pipeline/sfx_synth.py`, no licence); `sound.skip` needs a reason;
  - music for the topic [gate, specs dated 2027-01-03 or later]: `music` = mood (explainer, calm, everyday, epic, tense, playful) or track, plus `music_why`; it ducks a few dB under the voice;
  - 3D picture [gate, follows claims.applies]: layers instancing (density >= 1.5), pbr (+ `blender.wear` from mud, dust, rust, moss, or `wear_skip`), lights (emissive things glow and give real light), fog, bloom, volumetric (shafts in shots flagged `hero: true` only, 64+ samples there), grade; one id per prop (continuity);
  - test frames [shot check]: flat white discs around lights, flat-colour subjects and a shot in another brightness from the rest of the reel block; missing reflections and missing atmosphere in a hero shot warn.
