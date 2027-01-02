"""Cinematic rules tests (Jan 2 2027): sound plan, music, 3D picture rules, test-frame look checks. No Blender needed."""
import copy, json, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ("pipeline", "blender3d"):
    sys.path.insert(0, os.path.join(ROOT, d))
import numpy as np
import cinema_rules, gate, mix, sfx_plan, sfx_synth, shotcheck
import realism_layers as RL

fails = []


def expect(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ("" if cond else f"  {extra}"))
    if not cond:
        fails.append(name)


def has(errs, *words):
    return any(all(w in e for w in words) for e in errs)


# ---------------------------------------------------------------- sound
kinds = gate.engine_kinds()
missing = sorted(k for k in kinds if k not in sfx_plan.PROP_SOUND and k not in sfx_plan.NO_SOUND)
expect("every prop kind the engine can build has a sound class (or is a graphic aid)", not missing, missing)
clips = set(sfx_plan.clips())
used = {c for v in sfx_plan.PROP_SOUND.values() for c, _, _ in v} | {c for _, c, _ in sfx_plan.WORDS} | set(sfx_plan.RUN_LOOP.values())
expect("every clip the plan can use exists in assets/sfx/world", used <= clips, sorted(used - clips))
expect("sfx_synth builds exactly the clips on disk", clips == set(sfx_synth.LIBRARY), sorted(clips ^ set(sfx_synth.LIBRARY)))

TIMING = {"duration": 30.0, "lines": [{"start": 0, "end": 9, "words": []}, {"start": 10, "end": 19, "words": []}, {"start": 20, "end": 29, "words": []}]}
SPEC = {"lines": ["a train crosses the bridge", "it rains on the river", "quiet village"], "music": "explainer", "music_why": "fact-led explainer, steady bed",
        "blender": {"pure": True, "sky": "day", "ground": {"kind": "plain"}, "props": [
            {"id": "t", "kind": "train", "pos": [0, 0], "run": {"from": {"line": 0}, "until": {"line": 1}}},
            {"id": "w", "kind": "water", "pos": [0, 20]}, {"id": "c", "kind": "coin", "pos": [0, 40]}]}}
pl = sfx_plan.plan(SPEC, TIMING)
names = {(x["clip"], x["role"]) for x in pl}
expect("a moving train gets a running sound for exactly its window", any(x["why"].startswith("train `t` moves") and x["t0"] < 1 and 17 < x["t1"] < 20 for x in pl), pl)
expect("water in view gets a water bed", ("water", "bed") in names)
expect("the word 'rain' adds a rain bed for that line only", any(x["clip"] == "rain" and 9 < x["t0"] < 11 and x["t1"] < 21 for x in pl), pl)
expect("a graphic aid (coin) makes no sound", not any("coin" in x["why"] for x in pl))
expect("no more than 4 beds at once", sum(x["role"] == "bed" for x in pl) <= 4)
expect("a clean spec has no sound problems", not sfx_plan.problems(SPEC), sfx_plan.problems(SPEC))
bad = copy.deepcopy(SPEC)
bad["blender"]["props"].append({"id": "z", "kind": "zeppelin", "pos": [0, 0]})
expect("a prop kind with no sound class is blocked", has(sfx_plan.problems(bad), "zeppelin"))
bad = copy.deepcopy(SPEC)
bad["sound"] = {"skip": {"birds": "no"}}
expect("a sound skip needs a reason", has(sfx_plan.problems(bad), "needs a reason"))
bad = copy.deepcopy(SPEC)
bad["sound"] = {"skip": {"train-pass": "this is a silent archive film, 1900"}, "add": [{"clip": "nope", "at": {"line": 0}}]}
expect("an unknown clip in sound.add is blocked", has(sfx_plan.problems(bad), "nope"))
mixed = copy.deepcopy(SPEC)
mixed["blender"].pop("pure")
mixed["scenes"] = [{"from_line": 0}, {"from_line": 1, "bg": "blender"}, {"from_line": 2}]
mp = sfx_plan.plan(mixed, TIMING)
expect("in a mixed reel a 3D sound plays only over the 3D scenes", all(x["t0"] >= 9.5 and x["t1"] <= 20.5 for x in mp if "in view" in x["why"] or "moves" in x["why"] or x["why"] == "outdoor scene"), mp)
old = {"lines": ["the river floods", "x"], "scenes": []}
expect("a painted/studio reel gets a bed from its words, with no blender block", any(x["clip"] == "water" for x in sfx_plan.plan(old, {"duration": 10, "lines": [{"start": 0, "end": 4, "words": []}, {"start": 5, "end": 9, "words": []}]})))

# ---------------------------------------------------------------- mixer smoke test (ffmpeg only)
with tempfile.TemporaryDirectory() as w:
    import wave
    sr = 48000
    t = np.arange(sr * 12) / sr
    v = np.random.RandomState(1).randn(len(t)) * 0.1 * (np.sin(2 * np.pi * t / 3) > 0)
    with wave.open(os.path.join(w, "voice.wav"), "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(sr); f.writeframes((v * 32767).astype("<i2").tobytes())
    json.dump(SPEC, open(os.path.join(w, "spec.json"), "w"))
    json.dump({"duration": 11, "lines": [{"start": 0, "end": 4, "words": []}, {"start": 4.5, "end": 8, "words": []}, {"start": 8.5, "end": 11, "words": []}]}, open(os.path.join(w, "timing.json"), "w"))
    json.dump([{"t": 2, "clip": "whoosh-soft"}], open(os.path.join(w, "cues.json"), "w"))
    r = subprocess.run([sys.executable, os.path.join(ROOT, "pipeline", "mix.py"), w], capture_output=True, text=True)
    expect("mix.py mixes voice, music, world sounds and cues", r.returncode == 0 and os.path.getsize(os.path.join(w, "mix.wav")) > 100000 and os.path.exists(os.path.join(w, "sfx_plan.json")), r.stderr[-400:])
expect("music: a mood maps to a track", mix.pick_music({"music": "tense"}) == "tense-drone" and mix.pick_music({}) == "docu-pluck" and mix.pick_music({"music": "nope"}) == "docu-pluck")
expect("every mood has a track on disk", all(os.path.exists(os.path.join(mix.MUS, t + ".mp3")) for t in mix.MOODS.values()))

# ---------------------------------------------------------------- music rule
expect("a new reel without music or a reason is blocked", has(cinema_rules.music_problems({}, None), "music") and has(cinema_rules.music_problems({"music": "calm"}, None), "music_why"))
expect("a finished (older) reel is left alone", not cinema_rules.music_problems({}, "2026-12-30"))
expect("a finished reel (claims.LEGACY name, no date) is left alone", not cinema_rules.music_problems({"music": "docu-pluck"}, None, "hsr_fastcut.json"))
expect("a reel with mood and reason passes", not cinema_rules.music_problems({"music": "epic", "music_why": "a war story needs weight"}, "2027-01-05"))

# ---------------------------------------------------------------- 3D picture rules
def spec3d():
    return {"music": "calm", "music_why": "slow wonder about a lake",
            "blender": {"wear": ["mud", "dust"], "layers": ["instancing", "pbr", "lights", "fog", "bloom", {"id": "volumetric", "hero": True}, "grade"],
                        "props": [{"id": "a", "kind": "house", "pos": [0, 0]}], "shots": [{"at": {"line": 0}, "cam": "orbit", "hero": True}, {"at": {"line": 1}, "cam": "orbit"}]}}


expect("a complete 3D reel passes the picture rules", not cinema_rules.blender_problems(spec3d()), cinema_rules.blender_problems(spec3d()))
s = spec3d(); del s["blender"]["wear"]
expect("no wear and no reason is blocked", has(cinema_rules.blender_problems(s), "surface wear"))
s = spec3d(); s["blender"]["wear_skip"] = "a clean studio table, nothing has aged"; del s["blender"]["wear"]
expect("wear_skip with a reason is accepted", not cinema_rules.blender_problems(s))
s = spec3d(); s["blender"]["shots"][0].pop("hero")
expect("volumetric on but no hero shot is blocked", has(cinema_rules.blender_problems(s), "hero"))
s = spec3d(); s["blender"]["layers"][5] = {"id": "volumetric", "skip": True}; s["blender"]["shots"][0].pop("hero")
expect("a skipped volumetric layer needs no hero shot (claims.finish asks for the reason)", not has(cinema_rules.blender_problems(s), "hero"))
s = spec3d(); s["blender"]["layers"][0] = {"id": "instancing", "density": 0.8}
expect("a sparse background (density under 1.5) is blocked", has(cinema_rules.blender_problems(s), "density"))
s = spec3d(); s["blender"]["props"].append({"id": "a", "kind": "house", "pos": [9, 9]})
expect("two props with one id are blocked (continuity)", has(cinema_rules.blender_problems(s), "used twice"))
s = spec3d(); s["blender"]["wear"] = ["glitter"]
expect("an unknown wear is blocked", has(cinema_rules.blender_problems(s), "wear"))

# ---------------------------------------------------------------- layers
expect("`lights` is a layer and runs after pbr and before fog", RL.ORDER.index("pbr") < RL.ORDER.index("lights") < RL.ORDER.index("fog"))
expect("fog follows the mood: dark haze at night, light haze by day", dict(RL.parse(["fog"], "night"))["fog"]["preset"] == "night" and dict(RL.parse(["fog"], "day"))["fog"]["preset"] == "haze")
expect("instancing density defaults to 1.8", dict(RL.parse(["instancing"]))["instancing"]["density"] == 1.8)

# ---------------------------------------------------------------- test-frame look checks (synthetic)
def frame(disc_halo):
    im = np.full((160, 90, 3), 25, np.uint8)
    yy, xx = np.mgrid[:160, :90]
    d = np.hypot(yy - 60, xx - 45)
    if disc_halo:
        im = np.clip(im.astype(float) + np.exp(-d / 7.0)[..., None] * 200, 0, 255).astype(np.uint8)   # soft falloff around the core
    im[d < 3] = 255                                                                                # the core
    return im


n, halo = shotcheck.bloom_halo(frame(True))
n2, flat = shotcheck.bloom_halo(frame(False))
expect("a glowing light has a halo", halo is not None and halo >= shotcheck.MIN_HALO, halo)
expect("a flat white disc has none", flat is not None and flat < shotcheck.MIN_HALO, flat)
plain = np.full((160, 90, 3), 25, np.uint8)
e, w = shotcheck.look_checks([frame(False)] * 3, [plain] * 3, {"emitters": True})
expect("flat white discs are flagged (warning) when the scene has lights", has(w, "flat white discs") and not e, (e, w))
e, w = shotcheck.look_checks([frame(True)] * 3, [plain] * 3, {"emitters": True})
expect("soft glows pass", not has(w, "flat white discs") and not e, (e, w))
e, w = shotcheck.look_checks([frame(False)] * 3, [plain] * 3, {"emitters": False})
expect("no lights expected, no disc rule", not has(w, "flat white discs"))
dark_sub = np.full((160, 90, 3), 6, np.uint8)
e, w = shotcheck.look_checks([dark_sub] * 3, [np.zeros((160, 90, 3), np.uint8)] * 3, {})
expect("a subject too dark to judge is not called flat", not has(e, "flat colour"), e)
rs = np.random.RandomState(3)
flat_sub = np.full((160, 90, 3), 120, np.uint8)
tex_sub = np.clip(120 + rs.randn(160, 90, 3) * 25, 0, 255).astype(np.uint8)
bg = np.zeros((160, 90, 3), np.uint8)
e, w = shotcheck.look_checks([flat_sub] * 3, [bg] * 3, {})
expect("a flat-colour subject blocks", has(e, "flat colour"), e)
e, w = shotcheck.look_checks([tex_sub] * 3, [bg] * 3, {})
expect("a textured subject passes", not has(e, "flat colour"), e)
e, w = shotcheck.continuity({1: (90, 0.9), 2: (95, 0.9), 3: (92, 0.95), 4: (6, 0.9)})
expect("a shot far darker than the reel (day/night jump) blocks", has(e, "brightness"), e)
e, w = shotcheck.continuity({1: (4, 0.9), 2: (6, 0.9), 3: (5, 0.95), 4: (9, 0.92)})
expect("dark night shots of different darkness are one mood", not e and not w, (e, w))
e, w = shotcheck.continuity({1: (90, 0.9), 2: (95, 0.9), 3: (92, 0.95), 4: (100, 0.92)})
expect("a consistent grade passes", not e and not w, (e, w))
e, w = shotcheck.look_checks([tex_sub] * 3, [bg] * 3, {}, hero=np.full((160, 90, 3), 2, np.uint8))
expect("a hero shot with no atmosphere warns", has(w, "no atmosphere"), w)

print("cinema tests:", "ok" if not fails else f"FAILED ({len(fails)})")
sys.exit(1 if fails else 0)
