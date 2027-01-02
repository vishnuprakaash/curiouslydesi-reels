"""A map is never zoomed into a blur (Jan 2 2027: the Peru close-up was fully blurred after one dropped connection).
Run: python tests/test_map_sharp.py   (no network: a fake tile service)"""
import io, os, sys, tempfile, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["HOME"] = tempfile.mkdtemp()   # empty tile cache
for d in ("pipeline", "blender3d"):
    sys.path.insert(0, os.path.join(ROOT, d))
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
import render as R, compose  # noqa: E402

fails, calls = [], [0]
R.TILE_WAITS = (0, 0, 0)
rng = np.random.default_rng(1)
TILE = io.BytesIO()
Image.fromarray(rng.integers(0, 255, (256, 256, 3), np.uint8)).save(TILE, "JPEG")


def expect(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ("" if cond else f"  {extra}"))
    if not cond:
        fails.append(name)


def service(broken):
    """Fresh state, and a tile service for which broken(n) says whether call n drops."""
    R._TILES.clear(); R._DETAIL_OFF[0] = False; R._MISSED[0] = 0; calls[0] = 0
    os.environ["HOME"] = tempfile.mkdtemp()

    def fake(req, timeout=0):
        calls[0] += 1
        if broken(calls[0], req.full_url):
            raise OSError("Connection reset by peer")
        return io.BytesIO(TILE.getvalue())
    urllib.request.urlopen = fake


R.load_levels()
PERU = {"lon": -76.27, "lat": -11.71, "from_lon": -72, "from_lat": -9, "from_width": 26, "to_width": 1.3, "zoom_s": 1.6}
cams = [compose.map_cam(PERU, 0, 3.1, 3.1 * k / 24)[0] for k in range(25)]


def enlarged(cam):
    """How many times the built-in picture is blown up in this view (1 = the close-up tiles are used)."""
    pr = R.Proj(R.sharp_cam(cam))
    R.USED_DETAIL[0] = False
    R.base_map(pr)
    return 1.0 if R.USED_DETAIL[0] else pr.ppd / R._level(pr)[0]


service(lambda n, u: False)
expect("tiles up: every frame of the Peru zoom is sharp", R.check_detail(cams) and max(map(enlarged, cams)) <= R.MAX_UPSCALE)
expect("tiles up: the zoom reaches the place", R.sharp_cam(cams[-1])[2] < 1.4)
service(lambda n, u: n % 5 == 1)
expect("dropped connections are retried, the close-up stays", R.check_detail(cams) and max(map(enlarged, cams)) <= R.MAX_UPSCALE and not R._DETAIL_OFF[0])
one = [None]


def one_bad(n, u):
    one[0] = one[0] or u
    return u == one[0]


service(one_bad)
expect("a tile that never loads is filled from a coarser one", R.check_detail(cams) and not R._DETAIL_OFF[0])
service(lambda n, u: True)
expect("service down: noticed before the first frame", not R.check_detail(cams))
expect("service down: it gives up quickly", calls[0] <= 12, calls[0])
for name, lon, lat, lo in (("Peru", -76.27, -11.71, 10), ("Darjeeling", 88.27, 27.04, 3)):
    c = R.sharp_cam((lon, lat, 0.5))
    expect(f"service down: {name} stops zooming while still sharp", lo < c[2] < 20 and enlarged((lon, lat, 0.5)) <= R.MAX_UPSCALE + 0.01, c)
print("map sharpness tests:", "ok" if not fails else f"FAILED {fails}")
sys.exit(1 if fails else 0)
