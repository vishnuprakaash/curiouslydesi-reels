"""Frame QA for one render chunk: deletes black/blank/wrong-size frames so the render step can redo just those.
  python blender3d/framecheck.py DIR/bl START END ASPECT RES      prints the bad frame numbers; exit 1 if any were removed
"""
import os, sys
import numpy as np
from PIL import Image

d, s, e = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
asp, res = sys.argv[4], int(sys.argv[5])
want = (int(round(res * 16 / 9 / 2)) * 2, res) if asp == "landscape" else (res, int(round(res * 16 / 9 / 2)) * 2)
bad = []
for f in range(s, e):
    p = os.path.join(d, f"{f:05d}.png")
    ok = os.path.exists(p)
    if ok:
        try:
            im = Image.open(p).convert("RGB")
            a = np.asarray(im.resize((160, 90)), dtype=np.float32)
            ok = im.size == want and a.mean() > 6 and a.std() > 3
        except Exception:
            ok = False
    if not ok:
        bad.append(f)
        if os.path.exists(p):
            os.remove(p)
print("bad frames:", bad)
sys.exit(1 if bad else 0)
