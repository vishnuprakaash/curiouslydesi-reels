"""Painting helpers for the film style (free: FLUX.2 klein 4B, Apache 2.0, via stable-diffusion.cpp on CPU).

  python pipeline/film_paint.py ids SPEC            -> JSON list of painting ids (empty list = not a film spec)
  python pipeline/film_paint.py paint SPEC ID OUT   -> OUT/<ID>.png   (needs $SD_CLI and $FILM_MODELS)
  python pipeline/film_paint.py check SPEC          -> exit 1 + messages when the film block is unusable

Budget (Dec 22: 640x1136, 4 steps = about 14 min a painting on 4 cores; GitHub's private-repo runners have 2):
at most MAX_PAINTINGS paintings, each painted by its own parallel job, so the whole set takes about one painting's time.
"""
import json, os, subprocess, sys

MAX_PAINTINGS = 7
STEPS = 4
SIZE = (640, 1136)
STYLE = ("Hand-painted gouache illustration, storybook animated film background, rich brush texture, "
         "warm cinematic light, no text, no letters.")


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


def paint(spec, pid, out):
    cfg = film(spec)["paintings"][pid]
    prompt = f"{cfg['prompt'].strip()} {film(spec).get('style') or STYLE}"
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
        errs = check(sp)
        print("\n".join(errs))
        sys.exit(1 if errs else 0)
