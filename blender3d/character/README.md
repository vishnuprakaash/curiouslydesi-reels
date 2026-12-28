Character test (Dec 28 2026, not in the daily pipeline): kitchen set plus a free rigged character (three.js example Michelle.glb, Mixamo rig),
acted procedurally by aiming arm/spine/head bones at target points (acting.py). 72 frames at 12 fps, 540x960, Cycles 20 samples, ~18 s/frame on 4 cores,
interpolated to 24 fps with ffmpeg minterpolate + vignette/grain. Run: python scene.py -- OUTDIR 1 72 20 540 (needs /tmp/Michelle.glb).
