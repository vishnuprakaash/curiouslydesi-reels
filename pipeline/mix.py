"""Voice + music bed + sound cues -> WORKDIR/mix.wav (loudness-normalised for Instagram, -14 LUFS).

  python pipeline/mix.py WORKDIR
Needs WORKDIR/voice.wav, spec.json, timing.json, cues.json (from render.py cues).
"""
import json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SFX = os.path.join(ROOT, "assets", "sfx")
MUS = os.path.join(ROOT, "assets", "music")
# Vishnu (Dec 10): the frequent pop/click/chime "bells" sounded like a constant beating. Keep only
# soft whooshes on scene changes, stamp hits and the hero riser + impact.
KEEP = {"whoosh-soft": -15, "stamp-hit": -8}
BED_LU = 14  # music sits this many LU under the voice (voice -16 LUFS -> music -30 LUFS). Was -42 LUFS on Dec 10: inaudible.


def dur(p):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p]))


def main(work):
    spec = json.load(open(os.path.join(work, "spec.json"), encoding="utf-8"))
    T = json.load(open(os.path.join(work, "timing.json"), encoding="utf-8"))["duration"] + 1.0
    music = spec.get("music", "lofi-warm")
    music = os.environ.get("REEL_MUSIC", "docu-pluck")  # Vishnu picked documentary pluck for every reel (Dec 10)
    mpath = os.path.join(MUS, music + ".mp3")
    if not os.path.exists(mpath):
        mpath = os.path.join(MUS, "lofi-warm.mp3")
    cues = []
    for c in json.load(open(os.path.join(work, "cues.json"))):
        if c["clip"] == "HERO":
            r = os.path.join(SFX, "riser-soft.mp3")
            cues.append((max(0.0, c["t"] - dur(r)), "riser-soft", -6))
            cues.append((c["t"], "impact-soft", -3))
        elif c["clip"] in KEEP and os.path.exists(os.path.join(SFX, c["clip"] + ".mp3")):
            cues.append((c["t"], c["clip"], KEEP[c["clip"]]))
    inputs = ["-i", os.path.join(work, "voice.wav"), "-stream_loop", "-1", "-i", mpath]
    parts = ["[0:a]aresample=48000,loudnorm=I=-16:TP=-2:LRA=11[v]",
             f"[1:a]aresample=48000,atrim=0:{T},loudnorm=I={-16 - BED_LU}:TP=-6:LRA=7,afade=t=in:d=1.0,afade=t=out:st={T - 1.5}:d=1.5[m]"]
    labels = ["[v]", "[m]"]
    for i, (t, name, g) in enumerate(cues):
        inputs += ["-i", os.path.join(SFX, name + ".mp3")]
        ms = int(max(0, t) * 1000)
        parts.append(f"[{i + 2}:a]aresample=48000,volume={g}dB,adelay={ms}|{ms}[s{i}]")
        labels.append(f"[s{i}]")
    parts.append("".join(labels) + f"amix=inputs={len(labels)}:normalize=0:duration=longest,atrim=0:{T},"
                 "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[out]")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *inputs, "-filter_complex", ";".join(parts),
                    "-map", "[out]", "-ac", "2", os.path.join(work, "mix.wav")], check=True)
    print("mix.wav", f"{T:.2f}s", len(cues), "cues, music", os.path.basename(mpath))


if __name__ == "__main__":
    main(os.path.abspath(sys.argv[1]))
