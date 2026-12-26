"""Painting helpers for the film style (free: FLUX.2 klein 4B, Apache 2.0, via stable-diffusion.cpp on CPU).

  python pipeline/film_paint.py ids SPEC            -> JSON list of painting ids (empty list = not a film spec)
  python pipeline/film_paint.py paint SPEC ID OUT   -> OUT/<ID>.png   (needs $SD_CLI and $FILM_MODELS)
  python pipeline/film_paint.py check SPEC          -> exit 1 + messages when the film block is unusable or a line's painting does not depict what the line says

Budget (Dec 22: 640x1136, 4 steps = about 14 min a painting on 4 cores; GitHub's private-repo runners have 2):
at most MAX_PAINTINGS paintings, each painted by its own parallel job, so the whole set takes about one painting's time.
"""
import re, json, os, subprocess, sys

MAX_PAINTINGS = 9  # Dec 25: was 7; paintings run in parallel, so 2 more cost no extra time but stop ideas sharing a shot
STEPS = 4
SIZE = (640, 1136)
# Dec 26 (Vishnu: "painted does not mean watercolour, it should still look realistic"): realistic cinematic look, no brush/gouache.
STYLE = ("Realistic cinematic film still, natural lighting, true-to-life materials and proportions, fine detail, "
         "sharp focus, shallow depth of field, subtle film grain, not a watercolour, not a cartoon, no text, no letters.")


def film(spec):
    return spec.get("film") if isinstance(spec.get("film"), dict) else None


def ids(spec):
    f = film(spec)
    return sorted(f.get("paintings", {})) if f else []


def check(spec):
    f, bad = film(spec), []
    if not f:
        return bad
    p = f.get("paintings") or {}
    if not 3 <= len(p) <= MAX_PAINTINGS:
        bad.append(f"film: needs 3 to {MAX_PAINTINGS} paintings, has {len(p)}")
    for k, v in p.items():
        if not str(v.get("prompt", "")).strip():
            bad.append(f"film: painting {k} has no prompt")
    segs = f.get("segments") or []
    if not segs:
        bad.append("film: no segments")
    used = {s.get("image") for s in segs}
    for u in used - set(p) - {"map"}:
        bad.append(f"film: segment uses painting {u} that is not defined")
    for u in set(p) - used:
        bad.append(f"film: painting {u} is never shown")
    if segs and segs[0].get("image") != "map":  # the reel opens on the satellite map until the first painting
        a = segs[0].get("at")
        if a == 0 or (isinstance(a, dict) and a.get("line") == 0 and not a.get("word") and float(a.get("offset", 0)) <= 0.5):
            bad.append("film: open on the satellite map (RULE Dec 18): the first painting must start after the opening words")
    n = len(spec.get("lines", []))
    for s in segs:
        a = s.get("at")
        line = a if isinstance(a, int) else (a or {}).get("line", -1)
        if not isinstance(line, int) or not 0 <= line < n:
            bad.append(f"film: segment at {a!r} is not a line of the script")
    return bad


def _line_of(a):
    return a if isinstance(a, int) else (a or {}).get("line", -1)


def _head(noun):
    """Head word of a noun phrase ('small animals' -> 'animal') as a loose match stem."""
    w = [x for x in "".join(c if c.isalnum() else " " for c in str(noun).lower()).split() if x]
    h = w[-1] if w else ""
    h = h[:-1] if len(h) > 4 and h.endswith("s") else h
    return h if len(h) >= 4 and not h.isdigit() else ""  # 'you', '78' etc. carry no picture


def relevance(spec):
    """Lines whose on-screen painting does not depict the nouns the script says (uses _visual_audit nouns).

    Added Dec 25 after the Noctiluca reel showed an algae-bloom boat while the line named diatoms, small
    animals and small fish. For every audited line with 2+ nouns, at least half of the nouns (head words)
    must appear in the prompt of a painting that is on screen during that line. Lines shown on the satellite
    map are skipped (the map items carry them). Returns messages; empty = fine."""
    f, bad = film(spec), []
    if not f:
        return bad
    segs = sorted((s for s in f.get("segments") or [] if isinstance(_line_of(s.get("at")), int)), key=lambda s: _line_of(s["at"]))
    paints = f.get("paintings") or {}
    for a in spec.get("_visual_audit") or []:
        i, nouns = a.get("line"), [n for n in a.get("nouns", []) if _head(n)]
        if not isinstance(i, int) or len(nouns) < 2:
            continue
        prior = [s for s in segs if _line_of(s["at"]) <= i]
        on = [s for s in prior if _line_of(s["at"]) == i] or prior[-1:]
        imgs = {s.get("image") for s in on}
        if "map" in imgs or not imgs:
            continue
        text = " ".join(paints.get(k, {}).get("prompt", "") for k in imgs).lower()
        words = ["".join(c for c in w if c.isalnum()) for w in text.split()]
        hit = [n for n in nouns if any(w in (_head(n), _head(n) + "s", _head(n) + "es") for w in words)]  # whole word: 'fish' is not 'fishing'
        if len(hit) * 2 < len(nouns):
            miss = [n for n in nouns if n not in hit]
            bad.append(f"film: line {i} says {nouns} but its painting {sorted(imgs)} only depicts {hit or 'none of them'}; "
                       f"missing {miss}. Give this idea its own painting (or add the missing things to the prompt).")
    return bad


def paint(spec, pid, out):
    cfg = film(spec)["paintings"][pid]
    body = cfg["prompt"].strip()
    if body.lower().startswith("an illustrated painting."):  # older specs open with this; it drags the look towards watercolour
        body = "A realistic cinematic photograph." + body[len("an illustrated painting."):]
    body = re.sub(r"\b[Aa]n illustration of\b", "A realistic photo of", body)
    prompt = f"{body} {film(spec).get('style') or STYLE}"
    m = os.environ["FILM_MODELS"]
    cmd = [os.environ["SD_CLI"], "--diffusion-model", f"{m}/flux-2-klein-4b-Q4_K_M.gguf",
           "--vae", f"{m}/flux2-vae.safetensors", "--llm", f"{m}/Qwen3-4B-Q8_0.gguf",
           "--cfg-scale", "1.0", "--steps", str(STEPS), "--diffusion-fa", "-t", str(os.cpu_count() or 2),
           "-W", str(SIZE[0]), "-H", str(SIZE[1]), "-s", str(int(cfg.get("seed", 7))), "-p", prompt,
           "-o", os.path.join(out, f"{pid}.png")]
    os.makedirs(out, exist_ok=True)
    print("+", " ".join(cmd[:3]), "...", flush=True)
    subprocess.run(cmd, check=True)


if __name__ == "__main__":
    cmd, sp = sys.argv[1], json.load(open(sys.argv[2], encoding="utf-8"))
    if cmd == "ids":
        print(json.dumps(ids(sp)))
    elif cmd == "paint":
        paint(sp, sys.argv[3], sys.argv[4])
    else:
        errs = check(sp) + relevance(sp)
        print("\n".join(errs))
        sys.exit(1 if errs else 0)
