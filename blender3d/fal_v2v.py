"""Convert a short Blender clip to a painted/realistic video on fal.ai (Wan VACE 14B depth, video-to-video).

  python fal_v2v.py IN.mp4 OUT.mp4 "prompt"      needs FAL_KEY; prints what fal answers so failures are readable.
"""
import base64, json, os, sys, time, urllib.request, urllib.error

EP = "fal-ai/wan-vace-14b/depth"
KEY = os.environ.get("FAL_KEY") or sys.exit("FAL_KEY missing")
H = {"Authorization": "Key " + KEY, "Content-Type": "application/json"}


def call(url, body=None):
    req = urllib.request.Request(url, json.dumps(body).encode() if body is not None else None, H)
    try:
        return json.load(urllib.request.urlopen(req, timeout=300))
    except urllib.error.HTTPError as e:
        raise SystemExit(f"HTTP {e.code} from {url}: {e.read().decode()[:600]}")


src, out, prompt = sys.argv[1:4]
uri = "data:video/mp4;base64," + base64.b64encode(open(src, "rb").read()).decode()
body = {"prompt": prompt, "video_url": uri, "num_frames": 81, "frames_per_second": 16, "resolution": "720p",
        "aspect_ratio": "9:16", "num_inference_steps": 30, "enable_safety_checker": False}
t = time.time()
sub = call("https://queue.fal.run/" + EP, body)
print("submitted", sub.get("request_id"), flush=True)
while True:
    st = call(sub["status_url"])
    if st.get("status") == "COMPLETED":
        break
    if time.time() - t > 1500:
        raise SystemExit("timeout waiting for fal")
    time.sleep(10)
res = call(sub["response_url"])
print(json.dumps({k: v for k, v in res.items() if k != "video"})[:500])
v = res["video"]["url"]
open(out, "wb").write(urllib.request.urlopen(v, timeout=300).read())
print(f"done in {time.time() - t:.0f} s")
json.dump({"seconds": round(time.time() - t), "frames": body["num_frames"], "fps": body["frames_per_second"]}, open(out + ".json", "w"))
