"""Quick layout check without voice: fake word timings (~2.9 words/s) + contact sheet.

  python pipeline/preview.py specs/2026-12-09.json   -> out/2026-12-09-preview/qa/sheet.jpg
"""
import json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec_path = os.path.abspath(sys.argv[1])
work = os.path.join(ROOT, "out", os.path.splitext(os.path.basename(spec_path))[0] + "-preview")
os.makedirs(work, exist_ok=True)
spec = json.load(open(spec_path, encoding="utf-8"))
json.dump(spec, open(os.path.join(work, "spec.json"), "w", encoding="utf-8"), ensure_ascii=False)
t, lines = 0.25, []
for raw in spec["lines"]:
    st, ws = t, []
    for d, sp, tail, pl in re.findall(r"\{([^|}]*)\|([^}]*)\}([^\s{]*)|(\S+)", raw):
        n = len((sp or pl).split())
        ws.append({"w": pl or d + tail, "start": round(t, 3), "end": round(t + 0.34 * n - 0.05, 3)})
        t += 0.34 * n
    lines.append({"text": raw, "start": round(st, 3), "end": round(t, 3), "words": ws})
    t += 0.3
json.dump({"duration": round(t, 3), "lines": lines}, open(os.path.join(work, "timing.json"), "w"))
print(f"estimated length {t:.1f}s (target 45-59)")
subprocess.run([sys.executable, os.path.join(ROOT, "pipeline", "render.py"), work, "sheet"], check=True)
print("sheet:", os.path.join(work, "qa", "sheet.jpg"))
