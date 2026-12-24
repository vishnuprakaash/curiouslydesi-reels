# Blender reels from a spec (free, procedural, no downloaded assets)

`blender3d/engine.py` builds the whole 3D reel from the spec's `blender` block, so no scene is hand-built per topic.
`compose.py` adds the cards, captions, music and cover; `.github/workflows/blender-reel.yml` runs everything on free
runners (voice, about 15 parallel render jobs, compose, Telegram). To run a spec: put its path on line 1 of
`blender3d/reel_spec.txt` and push (this branch only for now). `blender3d/navapur.json` is the worked example.

## The `blender` block
- `sky`: day | dusk | night. `sun_rot`: sun direction in degrees (200 = sun behind the camera). `exposure`: default -2.4.
- `ground`: `{"kind": "plain|hills|gorge|coast|city", "size": 400}`.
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

## What a new topic still needs
Anything not in the list above (a specific machine, a food, an animal, a temple) is missing: add a `p_<kind>` function in
engine.py (15 to 60 minutes each, built from boxes and cylinders), or show the idea with a sign, coin, bars or arrow.
