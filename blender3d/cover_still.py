"""Cover from a purpose-made 3D still (free): big hook text (<= 6 words) on a 1080x1920 Blender still, kept inside the safe area
(x 70..1010, y 260..1660 = inside the profile grid's 3:4 crop). Fits each line by shrinking the font; fails if it cannot fit.
  python blender3d/cover_still.py still.png out.jpg "KICKER" "BIG LINE|SECOND LINE" HIGHLIGHT [top|bottom]
"""
import os, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
X0, X1, Y0, Y1 = 70, 1010, 260, 1660


def font(sz): return ImageFont.truetype(os.path.join(ROOT, "assets", "fonts", "Montserrat-Black.ttf"), sz)


def make(src, out, kicker, big, hl, where="top"):
    words = (kicker + " " + big.replace("|", " ")).split()
    assert len(words) <= 6, f"cover text is {len(words)} words, max 6"
    im = Image.open(src).convert("RGB").resize((1080, 1920))
    g = Image.new("RGBA", im.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
    ya, yb = (0, 900) if where == "top" else (1000, 1700)
    for y in range(ya, yb):
        k = (y - ya) / (yb - ya); a = int(150 * (1 - k)) if where == "top" else int(170 * k)
        gd.line([(0, y), (1080, y)], fill=(0, 0, 0, a))
    im = Image.alpha_composite(im.convert("RGBA"), g).convert("RGB")
    lines = ([(kicker, 64, (255, 255, 255))] if kicker else []) + [(l, 170, None) for l in big.split("|")]
    d = ImageDraw.Draw(im)
    shadow = Image.new("RGBA", im.size, (0, 0, 0, 0)); sd = ImageDraw.Draw(shadow)
    items, total = [], 0
    for txt, sz, col in lines:
        while sz > 30 and d.textlength(txt, font=font(sz)) > X1 - X0: sz -= 4
        assert d.textlength(txt, font=font(sz)) <= X1 - X0, txt
        items.append((txt, sz, col)); total += int(sz * 1.18)
    y = Y0 + 40 if where == "top" else Y1 - total - 20
    assert Y0 <= y and y + total <= Y1, "text leaves the safe area"
    for txt, sz, col in items:
        f = font(sz); x = 540 - d.textlength(txt, font=f) / 2
        for w in txt.split(" "):
            c = col or ((255, 153, 31) if w.strip(".,!?'") in hl.upper().split() else (255, 255, 255))
            sd.text((x + 5, y + 6), w, font=f, fill=(0, 0, 0, 230))
            x += d.textlength(w + " ", font=f)
        y += int(sz * 1.18)
    im = Image.alpha_composite(im.convert("RGBA"), shadow.filter(ImageFilter.GaussianBlur(2))).convert("RGB")
    d = ImageDraw.Draw(im); y = Y0 + 40 if where == "top" else Y1 - total - 20
    for txt, sz, col in items:
        f = font(sz); x = 540 - d.textlength(txt, font=f) / 2
        for w in txt.split(" "):
            c = col or ((255, 153, 31) if w.strip(".,!?'") in hl.upper().split() else (255, 255, 255))
            d.text((x, y), w, font=f, fill=c); x += d.textlength(w + " ", font=f)
        y += int(sz * 1.18)
    im.save(out, quality=93); print("cover:", out)


if __name__ == "__main__":
    a = sys.argv; make(a[1], a[2], a[3], a[4], a[5], a[6] if len(a) > 6 else "top")
