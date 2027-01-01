"""Emphasis captions and pill labels must stay inside the frame (Jan 1 2027: text ran out of the display). Run: python tests/test_text_fit.py"""
import json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "blender3d"))
from PIL import Image, ImageDraw  # noqa: E402
import compose  # noqa: E402

d = ImageDraw.Draw(Image.new("RGBA", (compose.W, 400)))
fails = []
spec = json.load(open(os.path.join(ROOT, "blender3d", "hsr_fastcut.json")))
words = [re.sub(r"\{([^|}]*)\|[^}]*\}", r"\1", l).split() for l in spec["lines"]]
cases = [["kilometres", "Ahmedabad,", "308"], ["Infrastructure", "Transportation"], ["nine", "in", "ten"]] + [w[i:i + 3] for w in words for i in range(0, len(w), 3)]
for ws in cases:
    items = [(w, compose.font(compose.BLACK, 142 if re.search(r"\d", w) else 128), (255, 255, 255)) for w in ws]
    rows, its = compose.fit_rows(d, items)
    widest = max(sum(d.textlength(a, font=f) for a, f, _ in r) + compose.FAST_SP * (len(r) - 1) for r in rows)
    if widest * 1.1 + 24 > compose.W:
        fails.append((ws, widest))
print("text fit:", "ok" if not fails else f"FAILED {fails[:3]}")
sys.exit(1 if fails else 0)
