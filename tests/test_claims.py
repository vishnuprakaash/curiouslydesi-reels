"""The words must be in the picture (pipeline/claims.py). Replays Vishnu's Jan 1 2027 complaints about the first Ghum reel one by one.
Run: python tests/test_claims.py"""
import copy, json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ("pipeline", "blender3d"):
    sys.path.insert(0, os.path.join(ROOT, d))
import claims, gate, named_check  # noqa: E402

fails = []


def expect(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ("" if cond else f"  {extra}"))
    if not cond:
        fails.append(name)


def load(*p):
    return json.load(open(os.path.join(ROOT, *p), encoding="utf-8"))


def has(ps, *words):
    return any(all(w in p for w in words) for p in ps)


old, new = load("tests", "fixtures", "ghum_rejected.json"), load("blender3d", "ghum_fastcut.json")
ps = claims.problems(old, "ghum_rejected.json")
expect("rejected reel: no Himalaya", has(ps, "no the Himalaya"))
expect("rejected reel: no zigzag", has(ps, "shows no zigzag"))
expect("rejected reel: no loop", has(ps, "shows no loop"))
expect("rejected reel: no steam engine", has(ps, "shows no steam engine"))
expect("rejected reel: no clouds", has(ps, "shows no clouds"))
o = copy.deepcopy(old)
o["blender"]["setting"] = dict(new["blender"]["setting"])
ps = claims.problems(o, "x.json")
expect("rejected reel: plains for a mountain railway", has(ps, "the ground is flat"))
expect("rejected reel: city towers at Darjeeling", has(ps, "city towers"))
expect("rejected reel: modern train for a steam line", has(ps, "modern train"))
o["blender"]["setting"]["terrain"] = "plains"
expect("calling Darjeeling plains is refused", has(claims.problems(o, "x.json"), "which is mountains"))

expect("the rebuilt reel passes", not claims.problems(new, "ghum_fastcut.json"), claims.problems(new, "ghum_fastcut.json"))
expect("the whole gate passes it", gate.decide(os.path.join(ROOT, "blender3d", "ghum_fastcut.json"))[0] != "blocked")


def change(f):
    s = copy.deepcopy(new)
    f(s, s["blender"], {p["id"]: p for p in s["blender"]["props"]})
    return claims.problems(s, "x.json")


expect("straight track instead of a zigzag is caught", has(change(lambda s, B, P: (P["zig"].update(shape="line", length=90), P["zigtrain"].update(run={"from": {"line": 3}, "until": {"line": 4}, "s": [0.2, 0.8]}))), "shows no zigzag"))
expect("a loop shown from too close to see the ring is caught",
       has(change(lambda s, B, P: [x.update(dist=14, height=3) for x in B["shots"] if x["at"]["line"] == 5]), "line 5", "shows no loop"))
expect("a camera pointing away from the subject is caught",
       has(change(lambda s, B, P: [x.update(target=[500, -250, 60]) for x in B["shots"] if x["at"]["line"] == 5]), "line 5"))
expect("no snow range is caught", has(change(lambda s, B, P: B["ground"].update(snow=False)), "no the Himalaya"))
expect("a prop that only appears later is caught", has(change(lambda s, B, P: P["steam"].update(show={"line": 10})), "line 9", "steam engine"))
expect("a sign does not count", has(change(lambda s, B, P: (B["props"].append({"id": "b", "kind": "sign", "pos": [-120, 105], "text": "BATASIA"}),
                                                            s["_visual_audit"][5]["draws"].update(batasia="b"))), "only by sign"))
expect("a name nobody accounted for is caught", has(change(lambda s, B, P: s["lines"].__setitem__(5, s["lines"][5][:-1] + " near Kurseong.")), "Kurseong"))
expect("missing setting is caught", has(change(lambda s, B, P: B.pop("setting")), "setting:"))
expect("render finish left off is caught", has(change(lambda s, B, P: B["layers"].remove("bloom")), "finish:", "bloom"))

expect("other renderers: flat ground is no hill", "mountain" not in named_check.blender_tokens({"blender": {"ground": {"kind": "hills", "flat": True}, "props": []}}, 0))
expect("undated specs are held to the rule", claims.applies({}, "blender3d/new_topic.json"))
expect("finished reels are left alone", not claims.applies({}, "blender3d/hsr_fastcut.json") and not claims.applies({}, "specs/2026-12-28.json"))
print("claims tests:", "ok" if not fails else f"FAILED {fails}")
sys.exit(1 if fails else 0)
