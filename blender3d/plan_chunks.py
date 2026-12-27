"""Which Blender frames does a reel need?  python blender3d/plan_chunks.py WORK   (WORK has spec.json + timing.json)
Prints the chunk list (JSON) for the render matrix and writes WORK/chunks.json.
Mixed reels: only the frames of scenes marked `"bg": "blender"` (+ half a second each side for the cross-over), in 48-frame chunks.
Pure reels (`blender.pure`): every frame. Same scene windows as pipeline/render.py's Plan, so the footage lines up."""
import json, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pipeline"))
work = os.path.abspath(sys.argv[1])
spec = json.load(open(os.path.join(work, "spec.json"), encoding="utf-8"))
tm = json.load(open(os.path.join(work, "timing.json"), encoding="utf-8"))
FPS, SIZE = 24, 48
total = round((tm["duration"] + 1.0) * FPS)
if (spec.get("blender") or {}).get("pure"):
    frames = list(range(total))
else:
    import render
    plan = render.Plan(work)
    frames = set()
    for x in plan.scenes:
        if x["s"].get("bg") == "blender":
            a, b = int((x["t0"] - 0.5) * FPS), int((x["t1"] + 0.5) * FPS) + 1
            frames |= set(range(max(0, a), min(total, b)))
    frames = sorted(frames)
chunks, cur = [], None
for f in frames:
    if cur is None or f != cur["e"] or cur["e"] - cur["s"] >= SIZE:
        cur = {"i": len(chunks), "s": f, "e": f + 1}
        chunks.append(cur)
    else:
        cur["e"] = f + 1
json.dump({"total": total, "chunks": chunks}, open(os.path.join(work, "chunks.json"), "w"))
print(json.dumps(chunks))
print(f"{len(frames)} of {total} frames, {len(chunks)} chunks", file=sys.stderr)
