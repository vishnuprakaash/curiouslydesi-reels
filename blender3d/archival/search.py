"""Archival prototype step A (Dec 28 2026, test only): search Wikimedia Commons for candidate photos and write a labelled contact sheet.
  python search.py OUTDIR "query one" "query two" ...
Runs on a GitHub runner (Commons is blocked in the Claude sandbox). Writes OUTDIR/candidates.txt and OUTDIR/sheet_N.jpg."""
import io, json, os, sys, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor", "scripts"))
import fetch_commons as fc
from PIL import Image, ImageDraw

out = sys.argv[1]; os.makedirs(out, exist_ok=True)
rows = []
for q in sys.argv[2:]:
    r = fc.api(action="query", generator="search", gsrsearch=q, gsrnamespace=6, gsrlimit=8, prop="imageinfo", iiprop="url|size|mime|extmetadata", iiurlwidth=360)
    for p in sorted((r.get("query") or {}).get("pages", []), key=lambda p: p.get("index", 0)):
        d = fc.info(p)
        if d["mime"] and d["mime"].startswith("image/") and d["thumb"]:
            rows.append((q, d))
seen, uniq = set(), []
for q, d in rows:
    if d["title"] not in seen:
        seen.add(d["title"]); uniq.append((q, d))
with open(os.path.join(out, "candidates.txt"), "w", encoding="utf-8") as f:
    for i, (q, d) in enumerate(uniq):
        ok = "free" if fc.FREE.search(d["license"] or "") else "CHECK"
        f.write(f"{i:02d} [{ok}] {d['title']} | {d['w']}x{d['h']} | {d['license']} | {d['date'][:20]} | {d['desc'][:100]} | q={q}\n")
cell_w, cell_h, cols = 360, 330, 4
for sheet, chunk in enumerate([uniq[i:i + 16] for i in range(0, len(uniq), 16)]):
    rows_n = (len(chunk) + cols - 1) // cols
    S = Image.new("RGB", (cols * cell_w, rows_n * cell_h), "white")
    for i, (q, d) in enumerate(chunk):
        try:
            req = urllib.request.Request(d["thumb"], headers={"User-Agent": fc.UA})
            im = Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=60).read())).convert("RGB")
            im.thumbnail((cell_w - 6, cell_h - 40))
            S.paste(im, ((i % cols) * cell_w + 3, (i // cols) * cell_h + 3))
        except Exception as e:
            print("thumb failed", d["title"], e)
        ImageDraw.Draw(S).text(((i % cols) * cell_w + 6, (i // cols) * cell_h + cell_h - 34), f"{sheet * 16 + i:02d} {d['title'][5:45]}\n{(d['license'] or '')[:40]}", fill="black")
    S.save(os.path.join(out, f"sheet_{sheet}.jpg"), quality=85)
print(len(uniq), "candidates")
