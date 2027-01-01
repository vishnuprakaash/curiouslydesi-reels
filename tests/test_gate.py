"""CI test for the standing-rules gate. Run: python tests/test_gate.py   (or pytest tests/test_gate.py)

Fails when:
 - any workflow runs a renderer without calling pipeline/gate.py, unless tests/gate_exempt.json lists it with a reason;
 - REEL_GATE_EXEMPT appears in a workflow that is not in that list (never reel.yml / post.yml);
 - a render job in reel.yml is not behind the route gate;
 - a route has no adapter, an unknown route is not blocked, a crash inside the gate is not blocked;
 - the planning docs lose the route-agnostic rules.
So a new renderer / route / workflow cannot go in without the gate: CI is red until it is gated or explicitly exempted with a reason.
"""
import copy, glob, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
sys.path.insert(0, os.path.join(ROOT, "blender3d"))
import yaml  # noqa: E402
import gate  # noqa: E402

RENDERER = re.compile(r"make_reel\.py(?! +\S+ +--check)|blender3d/(engine|scene|compose|hybrid)\.py|pipeline/(render|film|make_mixed|studio_mix|anim_clips)\.py|"
                      r"remotion render|film_paint\.py +paint|hyperframes|ffmpeg.*reel\.mp4")
EXEMPT = json.load(open(os.path.join(ROOT, "tests", "gate_exempt.json")))
failures = []


def fail(msg):
    failures.append(msg)
    print("FAIL:", msg)


def workflows():
    for p in sorted(glob.glob(os.path.join(ROOT, ".github", "workflows", "*.yml"))):
        yield os.path.basename(p), open(p, encoding="utf-8").read()


def code_lines(text):
    return "\n".join(l for l in text.splitlines() if not l.strip().startswith("#"))


def test_every_renderer_workflow_is_gated():
    for name, text in workflows():
        body = code_lines(text)
        if not RENDERER.search(body):
            continue
        gated = "pipeline/gate.py" in body
        if not gated and name not in EXEMPT:
            fail(f"{name} runs a renderer but never calls pipeline/gate.py (add the gate, or list it in tests/gate_exempt.json with a reason)")
        if name in EXEMPT and "REEL_GATE_EXEMPT" not in body:
            fail(f"{name} is listed as exempt but does not set REEL_GATE_EXEMPT, so the renderer would block itself")
        if name in EXEMPT and not str(EXEMPT[name]).strip():
            fail(f"{name}: exemption needs a reason")


def test_exempt_variable_is_confined():
    for name, text in workflows():
        if "REEL_GATE_EXEMPT" in code_lines(text) and name not in EXEMPT:
            fail(f"{name} sets REEL_GATE_EXEMPT but is not in tests/gate_exempt.json")
    for name in ("reel.yml", "post.yml"):
        if name in EXEMPT:
            fail(f"{name} must never be exempt")


def test_reel_yml_render_jobs_are_behind_the_route_gate():
    d = yaml.safe_load(open(os.path.join(ROOT, ".github", "workflows", "reel.yml"), encoding="utf-8"))
    jobs = d["jobs"]
    assert "plan" in jobs
    plan = json.dumps(jobs["plan"])
    if "pipeline/gate.py" not in plan or "blocked" not in plan:
        fail("reel.yml `plan` job must run pipeline/gate.py and map anything unknown to blocked")
    memo = {}

    def gated(j):
        if j in memo:
            return memo[j]
        memo[j] = False
        job = jobs[j]
        needs = job.get("needs") or []
        needs = [needs] if isinstance(needs, str) else needs
        iff = str(job.get("if", ""))
        ok = "outputs.route" in iff and ("blocked" in iff or "'mixed'" in iff or "'pure'" in iff or "'film'" in iff)
        memo[j] = ok or any(n != "plan" and gated(n) for n in needs)
        return memo[j]

    for j, job in jobs.items():
        if j == "plan":
            continue
        if RENDERER.search(code_lines(json.dumps(job).replace("\\n", "\n"))) and not gated(j):
            fail(f"reel.yml job `{j}` renders but is not behind the route gate (its `if` must test needs.plan.outputs.route, or it must need a job that does)")


def test_every_route_has_an_adapter_and_unknown_is_blocked():
    spec = json.load(open(os.path.join(ROOT, "specs", "2026-12-27.json"), encoding="utf-8"))
    for r in ("old", "film", "mixed", "pure"):
        if r not in gate.ADAPTERS:
            fail(f"route {r} has no adapter in pipeline/gate.py")
    tmp = os.path.join(ROOT, "out", ".gate_test-2026-12-27.json")
    os.makedirs(os.path.dirname(tmp), exist_ok=True)

    def run(sp):
        json.dump(sp, open(tmp, "w", encoding="utf-8"))
        return gate.decide(tmp)

    s = copy.deepcopy(spec)
    s["route"] = "hologram"
    r, why = run(s)
    if r != "blocked" or "no gate adapter" not in " ".join(why):
        fail("a spec with a route that has no adapter must be blocked")
    r, why = run(spec)
    if r != "mixed":
        fail(f"the Matka fixture should pass as mixed, got {r}: {why[:2]}")
    # a crash inside the gate blocks
    saved = gate.common_problems
    gate.common_problems = lambda *a, **k: 1 / 0
    try:
        r, why = run(spec)
    finally:
        gate.common_problems = saved
    if r != "blocked":
        fail("a crash inside the gate must block, not pass")
    # renderer entry points refuse blocked specs
    json.dump(dict(spec, route="hologram"), open(tmp, "w", encoding="utf-8"))
    os.environ.pop("REEL_GATE_EXEMPT", None)
    try:
        gate.require(tmp)
        fail("gate.require must raise SystemExit on a blocked spec")
    except SystemExit as e:
        if e.code != 3:
            fail("gate.require must exit with code 3")


def test_rules_catch_the_known_failures():
    spec = json.load(open(os.path.join(ROOT, "specs", "2026-12-27.json"), encoding="utf-8"))
    tmp = os.path.join(ROOT, "out", ".gate_test.json")

    def verdict(sp):
        json.dump(sp, open(tmp, "w", encoding="utf-8"))
        return gate.decide(tmp)

    s = copy.deepcopy(spec)   # empty scenery: camera aimed far from the subject
    s["blender"]["shots"][0]["target"] = [500, 500, 3]
    r, why = verdict(s)
    if r != "blocked" or not any("not in frame" in w for w in why):
        fail("a shot that does not show its subject must be blocked")
    s = copy.deepcopy(spec)   # animation on top of the hook text (what the Dec 27 Matka render did)
    s["scenes"][0]["show"] = [{"icon": "x", "label": "CLAY", "at": "clay"}, {"icon": "y", "label": "MATKA", "at": "matka"}, {"icon": "z", "label": "WATER", "at": "water"}]
    s["scenes"][0]["show_y"] = 560
    r, why = verdict(s)
    if r != "blocked" or not any("hook text" in w for w in why):
        fail("a pictogram over the hook text must be blocked")
    s = copy.deepcopy(spec)   # empty gap: a studio scene whose first item comes late, or waits for a word that is never spoken
    for sc in s["scenes"]:
        if (sc.get("studio") or {}).get("kind") == "chart":
            sc["studio"]["items"][0]["at"] = "spoonful"
        if (sc.get("studio") or {}).get("kind") == "flow":
            sc["studio"]["stages"][-1]["at"] = "2,000"
    r, why = verdict(s)
    if r != "blocked" or not any("shows nothing for" in w for w in why) or not any("not spoken" in w for w in why):
        fail("late reveals and never-spoken trigger words must be blocked")
    s = copy.deepcopy(spec)   # "one spoonful" drawn as the renderer default instead of 1
    for sc in s["scenes"]:
        if (sc.get("studio") or {}).get("kind") == "chart":
            sc["studio"]["items"][0].pop("n", None)
    r, why = verdict(s)
    if r != "blocked" or not any("count check" in w for w in why):
        fail("a picture count that contradicts the narration must be blocked")
    s = copy.deepcopy(spec)   # reach rules: long hook, no relevance, weak tags/caption
    s["lines"][0] = "Clay is not what really makes the water in a matka so cold today."
    s.pop("relevance"); s["hashtags"] = ["#a", "#b"]; s["caption"] = "Nice pot."
    r, why = verdict(s)
    j = " ".join(why)
    for needle in ("hook: line 0 has", "`relevance`", "hashtags:", "caption:"):
        if needle not in j:
            fail(f"reach rule not enforced: {needle}")
    s = copy.deepcopy(spec)   # seasonal topic out of season needs a stated reason
    s["relevance"].pop("off_season_reason")
    json.dump(dict(s, _x=1), open(tmp, "w", encoding="utf-8"))
    tmp2 = os.path.join(ROOT, "out", "2026-12-27.json"); json.dump(s, open(tmp2, "w", encoding="utf-8"))
    r, why = gate.decide(tmp2)
    if r != "blocked" or not any("out of season" in w for w in why):
        fail("a seasonal topic out of season without a reason must be blocked")
    s = copy.deepcopy(spec)   # a layout with no text-zone map fails closed
    s["layout"] = "landscape_16x9"
    r, why = verdict(s)
    if r != "blocked" or not any("text-zone map" in w for w in why):
        fail("a layout without text zones must be blocked")
    s = copy.deepcopy(spec)   # pure Blender without a reason
    s["blender"]["pure"] = True
    for sc in s["scenes"]:
        sc.pop("bg", None)
    r, why = verdict(s)
    if r != "blocked":
        fail("pure Blender without a reason must be blocked")
    s = copy.deepcopy(spec)   # no audit
    s.pop("_visual_audit")
    r, why = verdict(s)
    if r != "blocked":
        fail("a spec without _visual_audit must be blocked")
    s = copy.deepcopy(spec)   # only maps
    s["scenes"] = [{"from_line": 0, "map": [{"type": "place", "name": "x", "lon": 77, "lat": 28}]}]
    s.pop("blender")
    r, why = verdict(s)
    if r != "blocked":
        fail("a bare-map reel must be blocked")


def test_cli_prints_only_the_route_word():
    import subprocess
    out = subprocess.run([sys.executable, os.path.join(ROOT, "pipeline", "gate.py"), os.path.join(ROOT, "specs", "2026-12-27.json")],
                         capture_output=True, text=True).stdout.strip()
    if out not in gate.ADAPTERS:
        fail(f"gate.py stdout must be exactly the route word (reel.yml captures it), got {out!r}")


def test_video_qa_catches_empty_and_lopsided_frames():
    import numpy as np
    band, size = gate.LAYOUTS["portrait"]["content_band"], gate.LAYOUTS["portrait"]["size"]
    W, H = size
    base = np.zeros((H, W, 3), np.uint8); base[:] = (12, 24, 60)
    if not gate.frame_issues(base, band, size):
        fail("an empty frame must be flagged by the video QA")
    left = base.copy(); left[500:900, 80:480] = (250, 200, 40)
    if not any("lopsided" in x for x in gate.frame_issues(left, band, size)):
        fail("a picture hugging the left must be flagged")
    mid = base.copy(); mid[450:950, 160:920] = (250, 200, 40)
    if gate.frame_issues(mid, band, size):
        fail("a centred, large picture must pass the video QA")


def test_voice_and_cost_settings_are_pinned():
    text = open(os.path.join(ROOT, ".github", "workflows", "reel.yml"), encoding="utf-8").read()
    for need in ("REEL_ENGINE: gemini", "GEMINI_VOICE: Charon"):
        if need not in text:
            fail(f"reel.yml lost the picked voice setting {need!r} (Vishnu picked Charon, brisk)")
    if "GEMINI_TEMPO" in text and not re.search(r"GEMINI_TEMPO: *['\"]?0\.9", text):
        fail("GEMINI_TEMPO must stay at about 0.95 (Vishnu: brisk, not slow)")
    allowed = {"GITHUB_TOKEN", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "GEMINI_API_KEY", "HF_SECRET", "HF_TOKEN", "IG_ACCESS_TOKEN",
               "IG_USER_ID", "YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN", "IG_PAGE_ID"}
    for name, body in workflows():
        for sec in re.findall(r"secrets\.([A-Z0-9_]+)", body):
            if sec not in allowed:
                fail(f"{name} uses secret {sec}: free tools only, so a new paid-service key needs Vishnu's OK (add it to the allow-list in tests/test_gate.py)")


def test_cpp_cutaways_must_be_relevant_and_safe():
    """Dec 31: a C++ cutaway needs a library shot, a `why`, cues bound to spoken words and a fallback, or the spec is blocked."""
    spec = json.load(open(os.path.join(ROOT, "specs", "cpp-test", "cpp-test-election-ink.json"), encoding="utf-8"))
    if gate.cutaway_problems(spec):
        fail("the election-ink cutaway test spec must pass the cutaway rules: " + "; ".join(gate.cutaway_problems(spec)))
    cut = next(sc for sc in spec["scenes"] if (sc.get("studio") or {}).get("kind") == "cpp")
    for key, label in (("why", "no why"), ("fallback", "no fallback"), ("cues", "no cues")):
        s = copy.deepcopy(spec)
        c = next(sc for sc in s["scenes"] if sc["from_line"] == cut["from_line"])
        c["studio"].pop(key)
        if not gate.cutaway_problems(s):
            fail(f"a cutaway with {label} must be blocked")
    s = copy.deepcopy(spec)
    next(sc for sc in s["scenes"] if sc["from_line"] == cut["from_line"])["studio"]["shot"] = "tram_in_rain"
    if not any("unknown C++ shot" in e for e in gate.cutaway_problems(s)):
        fail("an unknown cutaway shot must be blocked")


def test_indian_names_need_a_respelling():
    """Dec 31: Uttar Pradesh / Lakshadweep were misread. A known Indian name in the narration with no `say` entry must be blocked."""
    spec = {"lines": ["Nagaland needed a few.", "Meghalaya needed fewer."], "say": {}}
    errs = gate.pronunciation_problems(spec)
    if not any("nagaland" in e for e in errs) or not any("meghalaya" in e for e in errs):
        fail("gate.pronunciation_problems no longer flags a known place name that has no respelling")
    spec["say"] = {"Nagaland": "নাগাল্যান্ড", "Meghalaya": "মেঘালয়"}
    if gate.pronunciation_problems(spec):
        fail("gate.pronunciation_problems blocks a spec whose names all have respellings")


def test_picture_must_not_reach_captions():
    import numpy as np
    lay = gate.LAYOUTS["portrait"]
    clean = np.zeros((1920, 1080, 3), np.uint8); clean[:] = (10, 20, 48)
    dirty = clean.copy(); dirty[1195:1225, 100:900] = (230, 120, 60)
    if gate.gutter_ink(clean, lay) > 3 or gate.gutter_ink(dirty, lay) < 3:
        fail("gate.gutter_ink no longer tells a picture running into the caption area from a clean frame")
    if "CONTENT_BOTTOM" not in open(os.path.join(ROOT, "studio", "src", "scenes", "Studio.tsx"), encoding="utf-8").read():
        fail("studio/src/scenes/Studio.tsx lost the CONTENT_BOTTOM clip that keeps scene pictures above the captions")


def test_docs_state_the_rules_route_agnostically():
    for f in ("pipeline/DAILY_TASK.md", "pipeline/spec_guide.md"):
        if "<!-- standing-rules -->" not in open(os.path.join(ROOT, f), encoding="utf-8").read():
            fail(f"{f} lost its route-agnostic standing-rules section (<!-- standing-rules -->)")


def test_no_website_or_plug_anywhere():
    """Vishnu's permanent rule: no DailyQuiz.in / website / URL in lines, caption, cover, hashtags or overlays (sources may carry URLs)."""
    base = {"lines": ["Quick quiz: how long is it? Comment your answer."], "caption": "Why? Tell us?", "hashtags": ["#CuriouslyDesi"],
            "hook": {"big": "x"}, "sources": [{"title": "PIB", "url": "https://pib.gov.in/x"}], "_fact_check_notes": "see dailyquiz.in"}
    if gate.plug_problems(base):
        fail("plug check flagged a clean spec (sources URL and _notes must be ignored)")
    for key, val in (("lines", ["Take today's quiz on {DailyQuiz.in|Daily Quiz dot in}."]), ("caption", "Practise at dailyquiz.in"),
                     ("hashtags", ["#CuriouslyDesi", "#DailyQuiz"]), ("hook", {"small": "visit example.com"}),
                     ("cover", {"text": "www.site"}), ("lines", ["Link in bio."])):
        s = copy.deepcopy(base)
        s[key] = val
        if not gate.plug_problems(s):
            fail(f"plug in {key} must be blocked: {val!r}")
    for f in sorted(glob.glob(os.path.join(ROOT, "blender3d", "*fastcut*.json")) + glob.glob(os.path.join(ROOT, "specs", "*.json"))):
        sp = json.load(open(f, encoding="utf-8"))
        if isinstance(sp, dict) and gate.plug_problems(sp):
            fail(f"{os.path.relpath(f, ROOT)} names a website: {gate.plug_problems(sp)[0]}")
    for f in ("pipeline/post_instagram.py", "pipeline/post_youtube.py", "pipeline/deliver.py", "blender3d/fastcut_spec.txt"):
        if re.search(r"dailyquiz", open(os.path.join(ROOT, f), encoding="utf-8").read(), re.I):
            fail(f"{f} still names DailyQuiz")


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
    print("gate tests:", "FAILED" if failures else "ok", f"({len(failures)} failures)")
    sys.exit(1 if failures else 0)
