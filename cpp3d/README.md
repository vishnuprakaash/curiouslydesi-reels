# C++ cutaways

Short software-rendered 3D shots (plain C++17, no assets, no network, MIT-style home-made code in the spirit of
[petergpt/cpp-3d-styles](https://github.com/petergpt/cpp-3d-styles)) that a reel can cut to **only where the narration describes
something the shot literally shows**. They are not a quota and not a style to fill time: if no line of a script has a matching shot,
the script has none.

| shot | shows | use when the line says |
|---|---|---|
| `nail_ink` | brush paints election ink on a nail, sun turns it near black | ink / dye / silver nitrate on a nail or finger, darkening in light |
| `nail_wash` | paint washes off one fingertip, ink stays on the other, under soap lather | a stain vs a coating; soap or washing cannot remove a mark |

## In a spec

```json
{"from_line": 6, "studio": {"kind": "cpp", "shot": "nail_ink",
  "why": "40+ characters: what the line says that this shot literally shows",
  "cues": [{"name": "react", "at": "reacts"}, {"name": "light", "at": "light"}],
  "params": {"brush": 0.1},
  "labels": [{"text": "PAINT", "at": "paint", "side": "l", "color": "chili", "y": 560}],
  "fallback": { ...a normal studio block shown if the C++ build or render fails... }}}
```

- Each cutaway is its own scene, so use as many as the script has relevant joints (one per joint, never repeated footage).
- `cues` bind the shot's action names (`cpp3d/shots.json`) to spoken words; the shot is rendered to the real voice timing.
- The compositor **dissolves** in from the map or the previous studio scene and out to the next (never a hard cut or the circle reveal).
- `pipeline/gate.py` (`cutaway_problems`) blocks a cutaway with an unknown shot, no `why`, no cue, or no `fallback`.
- Signage: a shot that needs signs must take them as a texture rendered from the spec (right script for the place, right era); none of
  the current shots has signs, so none is drawn. Do not add a street shot without that.

## Add a shot

1. `cpp3d/<name>.cpp` using `common.hpp` (`shot W H FPS FRAMES [--start N] [--cue name=seconds]`, RGB24 frames to stdout).
2. A line in `cpp3d/shots.json` (what it shows, when to use it, its cue names). `build.sh` compiles every `*.cpp` listed there.
3. Check 1-2 frames before any render: `cpp3d/build.sh && cpp3d/build/<name> 360 640 30 1 --start 60 | ffmpeg -f rawvideo -pix_fmt rgb24 -s 360x640 -i - f.png`.

Cost: about 1.2 s a frame at 720x1280 on 4 cores, so a 4 s cutaway is about 2.5 minutes of an existing render job; no extra job.
