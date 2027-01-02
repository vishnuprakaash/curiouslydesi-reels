# Blender reels from a spec (free, procedural, no downloaded assets)

`blender3d/engine.py` builds the whole 3D reel from the spec's `blender` block, so no scene is hand-built per topic.
`compose.py` adds the cards, captions, music and cover; `.github/workflows/blender-reel.yml` runs everything on free
runners (voice, about 15 parallel render jobs, compose, Telegram). To run a spec: put its path on line 1 of
`blender3d/reel_spec.txt` and push (this branch only for now). `blender3d/navapur.json` is the worked example.

## The `blender` block
- `sky`: day | dusk | night. `sun_rot`: sun direction in degrees (200 = sun behind the camera). `exposure`: default -2.4.
- `ground`: `{"kind": "plain|hills|gorge|coast|city|mountains", "size": 400}`. `mountains` = a steep hillside up to a ridge with a valley either side and
  (`"snow": true`) a snow range behind (`terrain.py`; size about 3600, crest 150). Use it for any Himalayan, Ghats or hill-station place.
- `setting` (required, decided BEFORE the scene): `{"place", "terrain": "mountains|hills|plains|coast|city|desert|indoor", "architecture": "hill town|town|village|city", "era", "evidence"}`.
  `evidence` = what sources say the real place looks like. Ground, buildings and vehicles must fit it. See "Words must be in the picture".
- `props`: list of `{"id", "kind", "pos": [x, y], "rot": degrees, "scale", "lift": z offset, "show": T, "hide": T, "move": {...}}`.
  Units are metres. Time `T` = `{"line": n, "word": "spoken word", "offset": seconds}`; the prop pops in when it is spoken.
  `move`: `{"to": [x, y], "from": T, "until": T}` moves a prop (train, person, car, boat) linearly; a `person` also walks.
- `shots`: one per line (or `{"at": T}`), `cam`: orbit (angle [from, to]) | dolly (angle, in) | fly (points) | follow (prop id) | static;
  `target` = prop id or [x, y, z]; `dist`, `height`.
- `cards`: drawn over the video by compose.py: `title`, `stat` (big number), `route`.

## Prop kinds (v1)
station, tracks, train (cars, color), sign (text, board, ink), building (w, d, h, color), house, tree (n), tower (h), coin
(symbol, r), bars (values, labels), arrow (from, to), line (points: glowing line that draws itself), bench, road, car, boat,
water, bridge (span, rise), person (vest, pants, helmet, point).

### Hill and railway kinds (`props_hill.py`, Jan 1 2027)
`railpath` {shape: `zigzag` (w, rise_y, legs) | `loop` (r) | `line` (length), pos}: the track, cut into the terrain. `steamtrain` {path, cars, run: {from, until, s: [0.2, 0.7], leg} or
`legs: [{leg, s, reverse}]}`: small steam engine and coaches with smoke. `hilltown` {w, d, n}: tin-roofed houses on a slope. `hillstation` {name, sub, pad}. `teagarden` {w, d}.
`cloudsea` {pos: [x, y, z], w, d}: cloud lying in the valley. `gauge` {path, leg, d}: a bar across the rails. Worked example: `ghum_fastcut.json`.

## Words must be in the picture (`pipeline/claims.py`, Jan 1 2027, blocks the render)
For each line on a Blender scene the gate works out the camera and the props at the moment a word is spoken. What the word names must be in frame, large enough and not
behind a hill. Labels, signs, ids and audit sentences never count as showing a thing.
- Words in `claims.LEXICON` (Himalaya, hill, zigzag, loop, steam engine, train, station, town, clouds, river...) need a matching prop in view. Add a word there when one slips through.
- Every other proper name needs `_visual_audit[i].draws: {"Batasia": "<prop id>" | "map" | "terrain"}` or `not_drawn: {"UNESCO": "<reason, 20+ characters>"}`.
- `setting` must fit the script (`claims.GAZETTEER`), the ground, the buildings and the vehicles: no city towers outside a named big city, no modern train on a steam line, no flat "hills".
- Layers `instancing, pbr, fog, bloom, grade` must be on (`layers_skip: {"fog": "<reason>"}` to leave one out); a scene with `water` also needs `wet` or `ripples`.
Check early: `python pipeline/claims.py specs/<date>.json`. To fix a block, cut a shot to the thing at the word that names it (`"at": {"line": 4, "word": "loops"}`), use a map shot,
or change the words. Never fix it by relabelling.

## Cinematic finish (Jan 2 2027, `blender3d/cinema.py`, gate: `pipeline/cinema_rules.py`)
Every 3D reel: layers `instancing, pbr, lights, fog, bloom, volumetric, grade` (`layers_skip.<id>` = reason).
- `instancing.density` (default 1.8, minimum 1.5): x the trees, shrubs and tufts; they share mesh data so Cycles instances them; each gets its own scale, tilt, rotation and tint.
- `pbr`: CC0 scans by detail class + ambient occlusion in the creases + story wear: `blender.wear` = list from `mud` (low on things), `dust` (upward faces), `rust` (metal, roofs), `moss` (stone, timber, roofs); or `wear_skip` = reason.
- `lights`: every material that emits (lamp heads, headlights, lit windows, signs, flames) gets a warm core-to-edge gradient (never a flat white disc) and a real light, clustered when many, parented when it moves. Prop `lamp` {pos, n, spacing, h, color} is a row of street lamps. Fog follows the mood (`night` = dark haze).
- `volumetric`: light shafts are rendered in shots flagged `"hero": true` (1 to 3 per reel) at 64+ samples; every other frame is unchanged. `{"id": "volumetric", "hero": false}` restores the old whole-reel behaviour (needs 64+ samples).
Test frames (`shotcheck.py`) also check the bloom halo, texture on the subject, reflections, a hero frame at 32 samples, and one grade across shots.

## What a new topic still needs
Anything not in the list above (a specific machine, a food, an animal, a temple) is missing: add a `p_<kind>` function in
engine.py (15 to 60 minutes each, built from boxes and cylinders), or show the idea with a sign, coin, bars or arrow.

## Realistic look preset (Dec 26 2026 test, not in the daily pipeline)
The realistic look is the default for `scene.py` (since Dec 26; `--look plain` gives the old flat look). It applies `blender3d/realism.py` after the scene is built. All numbers sit in its `LOOK` dict
(override once with `REALISM_LOOK='{"exposure":-1.2}'`). Applied in the guide's order: procedural noise dirt/rust/grit, bump from the
same noise, per-material roughness, low sun (17 deg) in a physical sky, soft shadows (sun disc 2.2 deg), 5 bounces, subsurface on skin,
puddles on low ground, haze, bloom (compositor Glare "Bloom", threshold 4), motion blur 180 deg, AgX tone mapping with exposure -1.0.
Film finish is the ffmpeg filter `realism.FINISH_VF` (vignette + grain), to add at the pack/compose step.
Cost: about 1.65x per frame on 4 cores (19 s -> 32 s at 720x1280, 24 samples).
Gotchas (bpy 5.3 headless CPU): any volume with the camera inside, or a world volume, renders the whole frame black, so fog is Mist-pass
haze in the compositor, not thicker near the ground. The compositor needs libegl1. Glare node type is an input (`Type` = "Bloom"), default is Streaks.

### Scene realism (realism_scene.py, Dec 26)
Also part of the realistic look: rock strata and cracks on cliffs, flowing river with foam, shrubs and grass tufts on green ground,
a flock of birds, drifting clouds, handheld camera sway (noise on the camera and its target), gentle depth of field (f/9, focus on the
look-at point), side chords, posts, track and sleepers on the bridge, and a warm colour grade in the compositor. Cost at 720x1280, 24 samples,
4 cores: about 41 s per frame (the flat look is 19 s). Not done: CC0 Poly Haven/ambientCG materials (hosts blocked in the sandbox), tree wind sway,
truss diagonals (looked like stars at reel size).

### Locator map and split card (Dec 26)
- Map shot `map.locator`: `{"states": ["Maharashtra", "Gujarat"], "colors": ["teal", "saffron"], "width": 7.5, "lon", "lat", "delay_s", "out_s", "hold_s"}` pulls the satellite map back after the landing to show the neighbouring states with borders highlighted and named. Use it for any border-area topic (state or country: any name in assets/geo/geo.json). Keep each state's colour in later shots.
- Card kind `split`: `{"kind": "split", "text": "PLATFORM: 800 m (TO SCALE)", "at": "eight", "parts": [{"label", "value", "unit", "color"}, ...]}` a to-scale bar filled left to right.

## Real-place reference pack (Dec 27 2026, test only, not in the daily pipeline)
For a reel about an actual place, `blender3d/placeref.py --name N --lat LAT --lon LON --out DIR` (needs internet, so it runs on the runner) builds a free pack:
real elevation (AWS Terrain Tiles), Sentinel-2 cloudless colour (EOX, CC BY 4.0), up to 8 Wikimedia Commons photos (only CC0, public domain, CC BY, CC BY-SA, filtered to titles that name the place) with `credits.txt`,
a measured colour palette and a backdrop photo. `realism_place.py` uses it: real terrain away from the hero object (hand-fitted ground stays near it), per-face satellite colours (so trees land on green patches),
photo haze colour, and the photo as a soft far horizon. scene.py reads it when `PLACE_DIR` is set; unset = unchanged render. The test workflow is `.github/workflows/place-ref-test.yml` (push `blender3d/place_run.txt`: `name|lat|lon`).
Rules: put the `credits.txt` author line in the caption when a photo is visible (CC BY / BY-SA). Limits: Commons search can return other bridges, so check `photos/` once; elevation is 16 m/px so cliffs stay soft; engine.py (generic specs) is not wired yet.

### Real place in engine.py specs (Dec 27)
Add `"place": {"name": "Navapur railway station", "lat": 21.1667, "lon": 73.7833}` to the spec's `blender` block (optional: `radius` metres, default 3500; `datum`: "centre" (default, heights relative to the spot) or "river"; `near_m`/`far_m`: hand ground kept within near_m, real elevation beyond far_m, default 60/250; `queries`: extra Commons searches). No key = nothing changes.
Call order for a pipeline: `python blender3d/placeref.py --spec SPEC --out DIR` (needs internet, ~30 s, safe to fail), then set `PLACE_DIR=DIR` for every `engine.py` chunk. blender-reel.yml does this already. Credit lines are in DIR/credits.txt. Make the ground `size` large (e.g. 1200) so the real hills show.
## Daily pipeline (Dec 27 2026)
`reel.yml` now makes Blender 3D the default treatment. `pipeline/gate.py` decides per spec: a `blender` block that passes `check.py`
and only uses prop kinds in `engine.py` goes to jobs `voice3d` (same Gemini voice) -> `render3d` (48-frame chunks, realistic look,
120 min limit, fail-fast) -> `compose3d` (cards, captions, music, artifact `reel-<date>`, Telegram caption says "(3D)"). If any of
those fail, or the spec has no usable block, the painted film path (`paint` -> `render`) runs as before and Telegram says so. Set
`REEL_FORCE_FILM=1` or untick `film` when dispatching by hand to force the painted path.

## CC0 sky and textures (Dec 27 2026)
`realism_assets.py` is called from `realism.apply()` in the realistic look. It downloads (only dl.polyhaven.org, CC0, cached in `~/.cache/ph_assets` or `ASSET_DIR`)
a Poly Haven HDRI sky chosen by mood and rotates it so its sun sits where the look's sun was, and mixes Poly Haven PBR textures (colour, roughness, normal; box-projected, no UVs) into
the materials `groundmat`, `concrete`, `steel`, `wood`, `rock`. Mood = the `blender` block's `mood` (or `hdri` = any Poly Haven slug), else `sky`: day | golden | dusk | dawn | overcast | night.
Any download failure leaves the render pixel-identical to before (tested: unreachable host and `REALISM_ASSETS=0` both match the old render). Cost about +1 s per frame at 540 px.
Tuning: `REALISM_LOOK='{"hdri_strength":1.2,"hdri_exposure":0.3,"hdri":false,"textures":false}'`. ambientCG is not used (its download redirects to a host the sandbox blocks).
Optional eased camera: `"ease": true` in the `blender` block (or env `CAM_EASE=1`) uses 6 keys with smoothstep progress on orbit/dolly/fly shots. Default off.

## Matka props and scene options (Dec 27 2026, `props_extra.py`)
Kinds: `matka` (clay pot; `glazed`, `cut` cut-away with seeping droplets and pores, `sweat` {line, word} droplets pop on the wall, `stand`), `vapour` (rising wisps: `rad`, `rise`, `n`, `drift` [dx, dy] per cycle for wind, `alpha`, `size`),
`rain`, `jug`, `spoon`, `sun`. Blender block option `"station": false` leaves out the Navapur lamp posts and masts. Camera fix: a shot's last key is now 3 frames before the next shot (it used to be overwritten, so close shots drifted to the next target), and camera keys are linear.

## Physically based finish (Dec 28 2026)
`realism_materials.py` is called by `engine.M()` for every material: object-space noise gives colour and roughness variation and a small
bump, glossy things get a clear coat, and liquids/glass get measured IOR (water 1.333, oil 1.47, glass 1.52). The class (metal, liquid,
glaze, glossy, matte, rough) is guessed from `rough`/`metal`/`emit`, or set with `M(..., kind="oil")`. Glowing materials are left clean.
Off with env `REALISM_MATERIALS=0` (frames then match the old look). Never raises.
