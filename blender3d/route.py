"""Which treatment does a daily spec get, and is it allowed to render?  (Dec 27 2026)

  python blender3d/route.py specs/2026-12-27.json     -> prints  mixed | pure | film | blocked   (reasons on stderr)
  add --alert to send the reasons to Telegram when blocked (needs TELEGRAM_BOT_TOKEN)

 - film:    the spec has no `blender` block (the topic cannot be done in 3D): the painted/old style runs, behind its own gate.
 - blocked: the spec has a `blender` block but breaks a standing rule. NOTHING renders, same as the old visual gate. The rules are the
            old gate (pipeline/make_reel.py --check: visual_check studio mix, place_rule map for place lines, show_rule and `_visual_audit`,
            named_check) PLUS blender3d/check.py (subject in frame, shots only on Blender scenes, pure reels need a reason).
 - mixed:   Blender footage behind the scenes marked `"bg": "blender"`, studio scenes, maps and graphics elsewhere (the default).
 - pure:    `blender.pure` with a reason: 3D from first to last line.
REEL_FORCE_FILM=1 forces film. The 3D route used to skip the old gate completely; this is the structural fix.
"""
import json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def engine_kinds():
    src = open(os.path.join(HERE, "engine.py"), encoding="utf-8").read()
    kinds = set(re.findall(r'"(\w+)":\s*p_\w+', src))
    kinds |= set(re.findall(r'KINDS\["(\w+)"\]\s*=', src))
    extra = os.path.join(HERE, "props_extra.py")
    if os.path.exists(extra):
        m = re.search(r"KINDS\.update\(\{(.*?)\}\)", open(extra, encoding="utf-8").read(), re.S)
        kinds |= set(re.findall(r'"(\w+)":', m.group(1))) if m else set()
    return kinds


def _run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
    out = (r.stdout + r.stderr)
    return r.returncode, [l.strip() for l in out.splitlines() if "FAIL" in l or "ERROR" in l or "failed" in l.lower() or "refused" in l.lower()]


def decide(path):
    """-> (route, [reasons])"""
    if os.environ.get("REEL_FORCE_FILM") == "1":
        return "film", ["REEL_FORCE_FILM=1"]
    d = json.load(open(path, encoding="utf-8"))
    B = d.get("blender")
    if not B:
        return "film", ["no `blender` block in the spec (topic marked not suited to 3D)"]
    why = []
    if not B.get("shots") or not (B.get("props") or B.get("legacy_scene")):
        why.append("`blender` block has no props or no shots")
    if not B.get("legacy_scene"):
        bad = sorted({p.get("kind") for p in B.get("props", []) if p.get("kind") not in engine_kinds()})
        if bad:
            why.append(f"engine.py cannot build: {bad}")
    rc, lines = _run([sys.executable, os.path.join(ROOT, "pipeline", "make_reel.py"), path, "--check"])
    if rc != 0:
        why += ["old visual gate: " + l for l in (lines or ["failed (see the log)"])]
    rc, lines = _run([sys.executable, os.path.join(HERE, "check.py"), path])
    if rc != 0:
        why += ["3D check: " + l for l in lines]
    if why:
        return "blocked", why
    return ("pure" if B.get("pure") else "mixed"), ["ok"]


def alert(path, why):
    tok = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not tok:
        return
    sys.path.insert(0, os.path.join(ROOT, "pipeline"))
    import deliver
    name = os.path.splitext(os.path.basename(path))[0]
    deliver.call(tok, "sendMessage", {"chat_id": deliver.chat_id(tok), "disable_web_page_preview": True,
                 "text": (f"⛔ Reel {name} NOT rendered: the 3D scene plan breaks the standing rules.\n\n" + "\n".join("• " + w for w in why))[:3900]})


if __name__ == "__main__":
    route, why = decide(sys.argv[1])
    for w in why:
        print(f"route {route}: {w}", file=sys.stderr)
    if route == "blocked" and "--alert" in sys.argv:
        try:
            alert(sys.argv[1], why)
        except Exception as e:
            print("telegram alert failed:", e, file=sys.stderr)
    print(route)
