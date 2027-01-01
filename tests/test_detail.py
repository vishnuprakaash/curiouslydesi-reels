"""Detail rule (Jan 1 2027, Vishnu: every physical item shows surface features, not a plain colour shade). No Blender needed.
The Blender half (every prop kind built once and audited) is tests/detail_audit.sh, run by the detail-audit job in ci.yml."""
import ast
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "blender3d"))
import detail

fails = []


def expect(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


src = open(os.path.join(ROOT, "blender3d", "engine.py"), encoding="utf-8").read()
pal = next(ast.literal_eval(n.value) for n in ast.parse(src).body
           if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "PAL")
missing = [c for c in pal if c not in detail.CLASS_OF]
expect(f"every palette colour has a detail class (missing: {missing})", not missing)
expect("every class points at a real recipe", all(r in detail.RECIPES or r == "none" for _, r in detail.CLASSES.values()))
expect("every class named in CLASS_OF exists", all(c in detail.CLASSES for c in detail.CLASS_OF.values()))
# a colour nobody named still gets a class from its numbers: there is no 'plain' class
for rgb, rough, metal, emit, want in (((0.3, 0.5, 0.2), 0.9, 0, 0, "grass"), ((0.7, 0.7, 0.7), 0.5, 0.9, 0, "metal"),
                                      ((0.5, 0.5, 0.5), 0.9, 0, 0, "masonry"), ((1, 1, 1), 0.5, 0, 2.0, "emissive"),
                                      ((0.05, 0.1, 0.15), 0.05, 0, 0, "glass"), ((0.6, 0.3, 0.15), 0.9, 0, 0, "soil")):
    expect(f"custom colour {rgb} -> {want}", detail.class_for(rgb, rgb, rough, metal, emit) == want)
expect("no detail class is plain", "plain" not in detail.CLASSES and "flat" not in detail.CLASSES)
# the structures that used to be blocks are built from detail classes
st = open(os.path.join(ROOT, "blender3d", "props_structures.py"), encoding="utf-8").read()
for word in ("balcon", "floor band", "footbridge", "canopy", "clock", "plinth", "setback"):
    expect(f"structures build {word}", word in st.lower())
sys.exit(1 if fails else 0)
