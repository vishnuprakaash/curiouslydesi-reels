#!/bin/sh
# Builds every prop kind once in Blender and fails if any material is a flat colour (blender3d/detail.py audit). Needs: pip install bpy.
set -e
W=$(mktemp -d)
python3 - "$W" <<'PY'
import json, sys
s = json.load(open("blender3d/hsr_fastcut.json"))
json.dump({"duration": 60, "lines": [{"start": 5 * i, "end": 5 * i + 4.5, "words": []} for i in range(len(s["lines"]))]}, open(sys.argv[1] + "/timing.json", "w"))
PY
KIND_AUDIT=1 python3 blender3d/engine.py -- --work "$W" --spec blender3d/hsr_fastcut.json --res 100
