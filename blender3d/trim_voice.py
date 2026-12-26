"""Cut the narration after a word (used when a closing sentence is removed from a script whose voice is being reused,
so no new Gemini call is needed).  python trim_voice.py WORK   (reads spec.json key "trim_after_word", e.g. "answer,")
Trims voice.wav and timing.json at the end of the last line's word that contains that text."""
import json, os, re, subprocess, sys

work = sys.argv[1]
spec = json.load(open(os.path.join(work, "spec.json"), encoding="utf-8"))
key = spec.get("trim_after_word")
if not key:
    sys.exit(0)
tp = os.path.join(work, "timing.json")
tm = json.load(open(tp, encoding="utf-8"))
norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
ln = tm["lines"][-1]
hit = [i for i, w in enumerate(ln["words"]) if norm(key) in norm(w["w"])]
if not hit:
    sys.exit("trim word not found: " + key)
i = hit[-1]
cut = ln["words"][i]["end"] + 0.35
ln["words"] = ln["words"][: i + 1]
ln["end"] = ln["words"][-1]["end"]
ln["text"] = " ".join(w["w"] for w in ln["words"])
tm["duration"] = min(tm["duration"], cut)
json.dump(tm, open(tp, "w", encoding="utf-8"), ensure_ascii=False)
wav = os.path.join(work, "voice.wav")
subprocess.check_call(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", wav, "-t", f"{cut:.3f}",
                       "-af", f"afade=t=out:st={cut - 0.25:.3f}:d=0.25", wav + ".t.wav"])
os.replace(wav + ".t.wav", wav)
print(f"voice trimmed after '{ln['words'][-1]['w']}' at {cut:.2f}s")
