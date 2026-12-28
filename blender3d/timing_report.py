import json, subprocess
t = json.load(open("vo/timing.json"))
L = t["lines"]
print("lines", len(L), "last line start/end", L[-1]["start"], L[-1]["end"], "| line 77 end", L[77]["end"], "| line 78 start", L[78]["start"])
for k in t:
    if k != "lines":
        print(k, t[k] if not isinstance(t[k], (list, dict)) else "...")
for f in ("vo/voice.wav", "ep/episode.mp4"):
    print(f, subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]).decode().strip())
print("line starts:", [round(l["start"], 1) for l in L])
