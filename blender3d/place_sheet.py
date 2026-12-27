"""Contact sheet for a place test: row 1 the real photos, row 2 the plain render, row 3 the render with the real-place pack.
  python place_sheet.py PACK_DIR PLAIN_DIR PLACE_DIR OUT.jpg"""
import glob, sys
from PIL import Image
pack, plain, placed, out = sys.argv[1:5]
a, b = sorted(glob.glob(plain + "/*.png")), sorted(glob.glob(placed + "/*.png"))
ph = sorted(glob.glob(pack + "/photos/*.jpg"))[:len(a)]
w, h = 405, 720
rows = [[Image.open(f).convert("RGB") for f in ph], [Image.open(f).convert("RGB") for f in a], [Image.open(f).convert("RGB") for f in b]]
n = len(a)
s = Image.new("RGB", (w * n, h * 3), (20, 20, 20))
for r, ims in enumerate(rows):
    for i, im in enumerate(ims):
        im.thumbnail((w, h))
        s.paste(im, (i * w + (w - im.width) // 2, r * h + (h - im.height) // 2))
s.save(out, quality=88)
print(out, s.size)
