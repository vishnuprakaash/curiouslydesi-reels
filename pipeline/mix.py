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


# topic mood -> music bed (Jan 2 2027, Vishnu: music per topic). `music` in the spec may be a track name or one of these moods.
MOODS = {"explainer": "docu-pluck", "calm": "soft-pad", "everyday": "lofi-warm", "epic": "cinematic-min",
         "tense": "tense-drone", "playful": "bright-mallet"}
DEFAULT_MUSIC = "docu-pluck"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def pick_music(spec):
    """Track name: env REEL_MUSIC (a test or a one-off) > the spec's `music` (track or mood) > the documentary pluck."""
    want = os.environ.get("REEL_MUSIC") or spec.get("music") or DEFAULT_MUSIC
    want = MOODS.get(want, want)
    return want if os.path.exists(os.path.join(MUS, want + ".mp3")) else DEFAULT_MUSIC


def main(work):
    import sfx_plan
    spec = json.load(open(os.path.join(work, "spec.json"), encoding="utf-8"))
    timing = json.load(open(os.path.join(work, "timing.json"), encoding="utf-8"))
    T = timing["duration"] + 1.0
    music = pick_music(spec)
    mpath = os.path.join(MUS, music + ".mp3")
    cues = []
    for c in json.load(open(os.path.join(work, "cues.json"))):
        if c["clip"] == "HERO":
            r = os.path.join(SFX, "riser-soft.mp3")
            cues.append((max(0.0, c["t"] - dur(r)), "riser-soft", -6))
            cues.append((c["t"], "impact-soft", -3))
        elif c["clip"] in KEEP and os.path.exists(os.path.join(SFX, c["clip"] + ".mp3")):
            cues.append((c["t"], c["clip"], KEEP[c["clip"]]))
    world = sfx_plan.plan(spec, timing)            # ambience and action sounds for what the reel shows and says
    json.dump(world, open(os.path.join(work, "sfx_plan.json"), "w"), indent=1)
    inputs = ["-i", os.path.join(work, "voice.wav"), "-stream_loop", "-1", "-i", mpath]
    parts = ["[0:a]aresample=48000,loudnorm=I=-16:TP=-2:LRA=11,asplit=2[v][vsc]",
             f"[1:a]aresample=48000,atrim=0:{T},loudnorm=I={-16 - BED_LU}:TP=-6:LRA=7,afade=t=in:d=1.0,afade=t=out:st={T - 1.5}:d=1.5[m]"]
    under = ["[m]"]          # everything that sits UNDER the voice and ducks for it: music and the world sounds
    labels = ["[v]"]
    n = 2
    for it in world:
        d = it["t1"] - it["t0"]
        fade = min(1.2 if it["role"] == "bed" else 0.4, d / 3)
        ms = int(it["t0"] * 1000)
        inputs += ["-stream_loop", "-1", "-i", os.path.join(sfx_plan.WORLD, it["clip"] + ".mp3")]
        parts.append(f"[{n}:a]aresample=48000,atrim=0:{d:.2f},asetpts=PTS-STARTPTS,afade=t=in:d={fade:.2f},afade=t=out:st={d - fade:.2f}:d={fade:.2f},"
                     f"volume={it['gain']}dB,adelay={ms}|{ms}[w{n}]")
        under.append(f"[w{n}]")
        n += 1
    parts.append("".join(under) + f"amix=inputs={len(under)}:normalize=0:duration=longest[ub]")
    # subtle under dialogue: the bed eases down about 4 dB while the voice speaks, and comes back in the pauses
    parts.append("[ub][vsc]sidechaincompress=threshold=0.03:ratio=2.5:attack=30:release=500:makeup=1[ud]")
    labels.append("[ud]")
    for i, (t, name, g) in enumerate(cues):
        inputs += ["-i", os.path.join(SFX, name + ".mp3")]
        ms = int(max(0, t) * 1000)
        parts.append(f"[{n}:a]aresample=48000,volume={g}dB,adelay={ms}|{ms}[s{i}]")
        labels.append(f"[s{i}]")
        n += 1
    parts.append("".join(labels) + f"amix=inputs={len(labels)}:normalize=0:duration=longest,atrim=0:{T},"
                 "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[out]")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *inputs, "-filter_complex", ";".join(parts),
                    "-map", "[out]", "-ac", "2", os.path.join(work, "mix.wav")], check=True)
    print("mix.wav", f"{T:.2f}s", len(cues), "cues,", len(world), "world sounds, music", music)


if __name__ == "__main__":
    main(os.path.abspath(sys.argv[1]))
