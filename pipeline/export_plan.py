"""WORKDIR (spec.json + timing.json) -> WORKDIR/plan.json for the Remotion compositor (studio/)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render import Plan  # noqa: E402

work = os.path.abspath(sys.argv[1])
p = Plan(work)
scenes = [{"i": x["i"], "t0": round(x["t0"], 3), "t1": round(x["t1"], 3),
           "studio": x["s"].get("studio"), "headline": x["s"].get("headline"), "show": x["s"].get("show"), "show_y": x["s"].get("show_y")} for x in p.scenes]
json.dump({"T": p.T, "scenes": scenes, "chunks": p.chunks}, open(os.path.join(work, "plan.json"), "w"), ensure_ascii=False)
print("plan.json:", len(scenes), "scenes,", sum(1 for s in scenes if s["studio"]), "studio")
