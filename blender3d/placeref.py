"""Reference pack for a REAL place (Dec 27 2026): free, openly licensed, automatic. Runs on the GitHub runner (needs internet).

  python blender3d/placeref.py --name "Chenab Bridge" --lat 33.1495 --lon 74.8978 --out out/place [--radius 3500]
        [--query "Chenab Bridge" --query "Chenab railway bridge"] [--max-photos 8]

Writes into --out:
  dem.npy + place.json   real elevation (metres) on a north-up square grid, AWS Terrain Tiles (SRTM/ASTER/etc, public data)
  sat.jpg                Sentinel-2 cloudless colour of the same square (EOX, CC BY 4.0), same extent as dem.npy
  photos/*.jpg           up to N real photographs from Wikimedia Commons near the place (only CC0 / public domain / CC BY / CC BY-SA)
  credits.txt            one attribution line per photo used (author, licence, link): put it in the caption when a photo is visible
  palette.json           sky / haze / ground / rock / vegetation colours measured from the photos
  backdrop.png           the best landscape photo, horizon strip with a soft top, for a far backdrop in Blender
Every step fails soft: a missing source gives a smaller pack and place.json says what is there.
"""
import argparse, io, json, math, os, re, sys, time, urllib.parse, urllib.request
import numpy as np
from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = None
UA = {"User-Agent": "CuriouslyDesiReelBot/1.0 (educational reels; open data)"}
OK_LICENCE = [("cc0", 3), ("public domain", 3), ("pd", 3), ("cc by-sa", 1), ("cc by", 2)]  # (prefix, preference); ShareAlike needs the credit and the same licence
BAD_TITLE = re.compile(r"map|logo|flag|svg|diagram|chart|stamp|coat|poster|screenshot|plan|drawing|interior|portrait|train no|ticket|view of earth|iss\d|sts\d|satellite|nasa|astronaut|landsat", re.I)


def get(url, timeout=40, tries=3):
    last = None
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read()
        except Exception as e:
            last = e
            time.sleep(2 + 3 * k)
    raise last


def tile_xy(lat, lon, z):
    n = 2 ** z
    x = (lon + 180) / 360 * n
    y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    return x, y


def stitch(lat, lon, half_m, z, url, size=256):
    """Web-mercator tiles covering a square of side 2*half_m around the point -> (image array, metres per pixel)."""
    mpp_lat = 156543.03392 * math.cos(math.radians(lat)) / 2 ** z * 256 / size
    half_px = half_m / (156543.03392 * math.cos(math.radians(lat)) / 2 ** z)
    cx, cy = tile_xy(lat, lon, z)
    h_t = half_px / 256
    x0, x1, y0, y1 = int(math.floor(cx - h_t)), int(math.floor(cx + h_t)), int(math.floor(cy - h_t)), int(math.floor(cy + h_t))
    canvas = np.zeros(((y1 - y0 + 1) * size, (x1 - x0 + 1) * size, 3), np.uint8)
    for ty in range(y0, y1 + 1):
        for tx in range(x0, x1 + 1):
            im = Image.open(io.BytesIO(get(url.format(z=z, x=tx, y=ty)))).convert("RGB")
            canvas[(ty - y0) * size:(ty - y0 + 1) * size, (tx - x0) * size:(tx - x0 + 1) * size] = np.asarray(im)
    px = lambda v, o: (v - o) * size
    a, b = int(px(cx - h_t, x0)), int(px(cx + h_t, x0))
    c, d = int(px(cy - h_t, y0)), int(px(cy + h_t, y0))
    return canvas[c:d, a:b], half_m * 2 / max(b - a, 1)


def fetch_dem(lat, lon, half_m, out):
    z = 13
    img, mpp = stitch(lat, lon, half_m, z, "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png")
    a = img.astype(np.float32)
    elev = a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768  # Terrarium encoding
    np.save(os.path.join(out, "dem.npy"), elev.astype(np.float32))
    print(f"dem {elev.shape} {mpp:.1f} m/px, {elev.min():.0f}..{elev.max():.0f} m", flush=True)
    return {"dem": "dem.npy", "dem_shape": list(elev.shape), "dem_m_per_px": mpp, "dem_min": float(elev.min()), "dem_max": float(elev.max())}


def fetch_sat(lat, lon, half_m, out, shape):
    z = 14
    img, mpp = stitch(lat, lon, half_m, z, "https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless-2020_3857/default/g/{z}/{y}/{x}.jpg")
    Image.fromarray(img).resize((shape[1] * 2, shape[0] * 2), Image.LANCZOS).save(os.path.join(out, "sat.jpg"), quality=90)
    print("sat ok", img.shape, flush=True)
    return {"sat": "sat.jpg"}


def licence_pref(short):
    s = (short or "").lower().strip()
    for pre, v in OK_LICENCE:
        if s.startswith(pre):
            return v
    return 0


def clean(s):
    return re.sub(r"<[^>]+>", "", s or "").strip()


def commons(params):
    q = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({**params, "format": "json", "formatversion": "2"})
    return json.loads(get(q))


def find_photos(name, lat, lon, queries, limit):
    base = {"action": "query", "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": "1600", "iiextmetadatafilter": "LicenseShortName|Artist|Credit|ImageDescription"}
    cands = {}
    try:
        r = commons({**base, "generator": "geosearch", "ggscoord": f"{lat}|{lon}", "ggsradius": "10000", "ggsnamespace": "6", "ggslimit": "80"})
        for p in r.get("query", {}).get("pages", []):
            cands[p["title"]] = p
    except Exception as e:
        print("geosearch failed:", e, flush=True)
    for q in queries or [name]:
        try:
            r = commons({**base, "generator": "search", "gsrsearch": q + " filetype:bitmap", "gsrnamespace": "6", "gsrlimit": "40"})
            for p in r.get("query", {}).get("pages", []):
                cands.setdefault(p["title"], p)
        except Exception as e:
            print("search failed:", q, e, flush=True)
    toks = [t.lower() for t in re.findall(r"\w+", name) if len(t) > 3]
    rows = []
    for t, p in cands.items():
        ii = (p.get("imageinfo") or [None])[0]
        if not ii or not ii.get("mime", "").startswith("image/jpeg") or BAD_TITLE.search(t):
            continue
        w, h = ii.get("width", 0), ii.get("height", 0)
        md = ii.get("extmetadata", {})
        lic = (md.get("LicenseShortName") or {}).get("value", "")
        pref = licence_pref(lic)
        if pref == 0 or w < 1200 or w < 1.3 * h:
            continue
        hits = sum(tk in t.lower() for tk in toks)
        if toks and hits == 0:  # a geosearch hit that never names the place (orbit photos, neighbours) is not this place
            continue
        score = pref + 2 * hits + min(w, 4000) / 4000 - (1.5 if "aerial" in t.lower() else 0)
        rows.append((score, t, ii, lic, clean((md.get("Artist") or {}).get("value", "")) or "unknown author"))
    rows.sort(key=lambda r: -r[0])
    return rows[:limit]


def palette_of(arrs):
    def med(rows):
        return [round(float(v) / 255, 3) for v in np.median(np.concatenate(rows), axis=0)]
    sky, haze, ground, rock, greens = [], [], [], [], []
    for a in arrs:
        h = a.shape[0]
        sky.append(a[: int(h * 0.12)].reshape(-1, 3))
        haze.append(a[int(h * 0.32): int(h * 0.48)].reshape(-1, 3))
        low = a[int(h * 0.60):].reshape(-1, 3).astype(np.int32)
        ground.append(low)
        mid = a[int(h * 0.35): int(h * 0.75)].reshape(-1, 3).astype(np.int32)
        gr = (mid[:, 1] > mid[:, 0] + 6) & (mid[:, 1] > mid[:, 2] + 6)
        greens.append(gr.mean())
        warm = mid[(~gr) & (mid.sum(1) > 150) & (mid.sum(1) < 600)]
        if len(warm):
            rock.append(warm)
    return {"sky": med(sky), "haze": med(haze), "ground": med(ground), "rock": med(rock) if rock else med(ground),
            "vegetation": round(float(np.mean(greens)), 3)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", help="reel spec json: reads blender.place = {name, lat, lon, radius, queries}; does nothing when there is none")
    ap.add_argument("--name")
    ap.add_argument("--lat", type=float)
    ap.add_argument("--lon", type=float)
    ap.add_argument("--out", required=True)
    ap.add_argument("--radius", type=float, default=3500, help="half side of the square, metres")
    ap.add_argument("--query", action="append")
    ap.add_argument("--max-photos", type=int, default=8)
    A = ap.parse_args()
    if A.spec:
        pl = (json.load(open(A.spec, encoding="utf-8")).get("blender") or {}).get("place")
        if not pl or "lat" not in pl:
            print("no blender.place in the spec: no place pack", flush=True)
            return
        A.name, A.lat, A.lon = pl.get("name") or json.load(open(A.spec, encoding="utf-8")).get("topic", "place"), float(pl["lat"]), float(pl["lon"])
        A.radius = float(pl.get("radius", A.radius))
        A.query = pl.get("queries") or A.query
    if not (A.name and A.lat is not None and A.lon is not None):
        ap.error("give --spec, or --name --lat --lon")
    os.makedirs(os.path.join(A.out, "photos"), exist_ok=True)
    info = {"name": A.name, "lat": A.lat, "lon": A.lon, "half_m": A.radius}
    try:
        info.update(fetch_dem(A.lat, A.lon, A.radius, A.out))
    except Exception as e:
        print("DEM failed:", e, flush=True)
    if "dem_shape" in info:
        try:
            info.update(fetch_sat(A.lat, A.lon, A.radius, A.out, info["dem_shape"]))
        except Exception as e:
            print("satellite failed:", e, flush=True)
    arrs, credits = [], []
    try:
        for score, title, ii, lic, artist in find_photos(A.name, A.lat, A.lon, A.query, A.max_photos):
            try:
                im = ImageOps.exif_transpose(Image.open(io.BytesIO(get(ii.get("thumburl") or ii["url"]))))
                im = im.convert("RGB")
            except Exception as e:
                print("photo failed:", title, e, flush=True)
                continue
            fn = f"p{len(arrs):02d}.jpg"
            im.save(os.path.join(A.out, "photos", fn), quality=92)
            arrs.append(np.asarray(im.resize((400, int(400 * im.height / im.width)))))
            credits.append(f"{fn}: {title.replace('File:', '')} by {artist} ({lic}), {ii.get('descriptionurl', '')}")
            print("photo", fn, lic, title, flush=True)
    except Exception as e:
        print("photos failed:", e, flush=True)
    info["photos"] = len(arrs)
    if arrs:
        pal = palette_of(arrs)
        json.dump(pal, open(os.path.join(A.out, "palette.json"), "w"), indent=1)
        open(os.path.join(A.out, "credits.txt"), "w", encoding="utf-8").write("\n".join(credits) + "\n")
        def skyness(a):  # share of bright, blue-ish pixels in the top third: a photo with open sky and a real horizon makes the best backdrop
            t = a[: a.shape[0] // 3].astype(np.int32)
            return float(((t[..., 2] > t[..., 0] + 5) & (t.sum(2) > 330)).mean())
        k = max(range(len(arrs)), key=lambda i: skyness(arrs[i]) - (0.3 if "construction" in credits[i].lower() else 0))
        Image.open(os.path.join(A.out, "photos", f"p{k:02d}.jpg")).save(os.path.join(A.out, "backdrop.png"))
        credits.append(f"backdrop used: p{k:02d}.jpg")
        open(os.path.join(A.out, "credits.txt"), "w", encoding="utf-8").write("\n".join(credits) + "\n")
        info["palette"] = pal
    json.dump(info, open(os.path.join(A.out, "place.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in info.items() if k != "palette"}), flush=True)


if __name__ == "__main__":
    main()
