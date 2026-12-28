import json, os, sys
sys.path.insert(0, "archival"); sys.path.insert(0, ".")
import importlib.util
spec = importlib.util.spec_from_file_location("ar", "archival/render.py"); ar = importlib.util.module_from_spec(spec); spec.loader.exec_module(ar)
from PIL import Image
sp = {"archival": {"photos": [{"id": f"P0{i+1}", "commons": c} for i, c in enumerate(sys.argv[1:])]}}
os.makedirs("tmp_archival/out", exist_ok=True)
meta = ar.fetch(sp, "tmp_archival/out")
for k, m in meta.items():
    im = Image.open(f"tmp_archival/out/photos/{m['file']}"); im.thumbnail((1100, 1100)); im.save(f"tmp_archival/out/{k}_small.jpg", quality=80)
    print(k, m["size"], m["license"], "|", m["credit"][:60], "|", m["date"])
