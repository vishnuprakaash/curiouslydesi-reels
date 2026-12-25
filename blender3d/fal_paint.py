"""Paint Blender keyframes with FLUX on fal.ai (pay per image).

  python fal_paint.py KEYS_DIR OUT_DIR [--mode depth|kontext] [--max N] [--budget USD]

KEYS_DIR has key_KK.png, depth_KK.png (near = white) and keys_times.json. Writes OUT_DIR/KK.png.
mode depth: FLUX.1 [dev] Control LoRA Depth image-to-image, Blender's exact depth as the control image ($0.04 per megapixel, rounded up).
mode kontext: FLUX.1 Kontext [pro] edit of the Blender frame ($0.04 per image).
Needs FAL_KEY in the environment. Stops before the budget is passed. Writes OUT_DIR/cost.json.
"""
import argparse, base64, io, json, os, sys, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from PIL import Image

EP = {"depth": ("fal-ai/flux-control-lora-depth/image-to-image", 0.04), "kontext": ("fal-ai/flux-pro/kontext", 0.04)}


def uri(path, size=(720, 1280), gray=False):
    im = Image.open(path)
    if im.mode in ("I;16", "I", "F"):
        import numpy as np
        a = np.asarray(im, dtype="float32"); a = (a - a.min()) / max(1e-6, a.max() - a.min())
        im = Image.fromarray((a * 255).astype("uint8"))
    im = im.convert("RGB").resize(size, Image.LANCZOS)
    b = io.BytesIO(); im.save(b, "PNG")
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()


def post(ep, body, key):
    for attempt in range(4):
        req = urllib.request.Request("https://fal.run/" + ep, json.dumps(body).encode(),
                                     {"Authorization": "Key " + key, "Content-Type": "application/json"})
        try:
            return json.load(urllib.request.urlopen(req, timeout=300))
        except urllib.error.HTTPError as e:
            msg = e.read().decode()[:400]
            if e.code in (401, 402, 403):
                raise SystemExit(f"fal refused ({e.code}): {msg}")
            print("HTTP", e.code, msg, flush=True)
            if e.code == 422 and attempt == 0:  # unknown optional field: retry with only the basics
                for k in ("image_size", "aspect_ratio", "enable_safety_checker"):
                    body.pop(k, None)
        except Exception as e:
            print("error", e, flush=True)
        time.sleep(5 * (attempt + 1))
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("keys"); ap.add_argument("out")
    ap.add_argument("--mode", default="depth"); ap.add_argument("--max", type=int, default=999)
    ap.add_argument("--budget", type=float, default=2.0); ap.add_argument("--workers", type=int, default=6)
    A = ap.parse_args()
    key = os.environ.get("FAL_KEY")
    if not key:
        sys.exit("FAL_KEY missing")
    ep, price = EP[A.mode]
    h = json.load(open("blender3d/chenab.json"))["hybrid"]
    sc = json.load(open(os.path.join(A.keys, "keys_times.json")))["scene"]
    n = min(len(sc), A.max)
    os.makedirs(A.out, exist_ok=True)
    cap = int(A.budget / price)
    if n > cap:
        print(f"budget {A.budget} allows {cap} images; painting {cap} of {n}", flush=True); n = cap
    stats = {"mode": A.mode, "endpoint": ep, "price_each": price, "images": 0, "seconds": []}

    def one(k):
        p = h["prompt"] + h["keys"][sc[k]]
        body = {"prompt": p, "seed": 11}
        img = uri(os.path.join(A.keys, f"key_{k:02d}.png"))
        if A.mode == "depth":
            body.update(image_url=img, control_lora_image_url=uri(os.path.join(A.keys, f"depth_{k:02d}.png")),
                        strength=0.85, control_lora_strength=1.0, num_inference_steps=28, guidance_scale=3.5,
                        image_size={"width": 720, "height": 1280}, output_format="png")
        else:
            body.update(image_url=img, aspect_ratio="9:16", output_format="png", safety_tolerance="5")
        t = time.time()
        r = post(ep, body, key)
        if not r or not r.get("images"):
            print("key", k, "failed", flush=True); return
        data = urllib.request.urlopen(r["images"][0]["url"], timeout=120).read()
        Image.open(io.BytesIO(data)).convert("RGB").save(os.path.join(A.out, f"{k:02d}.png"))
        stats["images"] += 1; stats["seconds"].append(round(time.time() - t, 1))
        print(f"key {k} done in {stats['seconds'][-1]} s", flush=True)

    t0 = time.time()
    with ThreadPoolExecutor(A.workers) as ex:
        list(ex.map(one, range(n)))
    stats["wall_seconds"] = round(time.time() - t0, 1)
    stats["est_cost_usd"] = round(stats["images"] * price, 2)
    json.dump(stats, open(os.path.join(A.out, "cost.json"), "w"), indent=1)
    print(json.dumps(stats))


main()
