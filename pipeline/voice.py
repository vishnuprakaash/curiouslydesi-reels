"""Voiceover: Supertonic TTS (free, local) + faster-whisper word timings.

  python pipeline/voice.py WORKDIR [--voice M1] [--speed 1.2]

Reads WORKDIR/spec.json "lines" (`{display|spoken}` markup), writes WORKDIR/voice.wav and
WORKDIR/timing.json ({duration, lines:[{text,start,end,words:[{w,start,end}]}]}).
If the voice runs past 59 s it is re-made a little faster (up to speed 1.4).
Ported from shorts-creator/tools/gen_voice_local.py on Vishnu's PC.
"""
import argparse, difflib, json, os, re
import numpy as np
import soundfile as sf

TOKEN = re.compile(r"\{([^|}]*)\|([^}]*)\}([^\s{]*)|(\S+)")


def parse_line(raw):
    """-> list of (display_word, [spoken_words])"""
    out = []
    for m in TOKEN.finditer(raw):
        if m.group(4) is not None:
            out.append((m.group(4), [p for p in m.group(4).split("-") if p] or [m.group(4)]))
        else:  # trailing punctuation after the braces sticks to the displayed word
            disp, spoken = m.group(1) + (m.group(3) or ""), m.group(2).replace("-", " ").split()
            out.append((disp, spoken))
    return out


def norm(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def align(spoken, ww, clip_dur):
    """Give each spoken token a (start,end) from whisper words; interpolate the gaps."""
    n = len(spoken)
    times = [None] * n
    a = [norm(s) for s in spoken]
    b = [norm(w.word) for w in ww]
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            w = ww[blk.b + k]
            times[blk.a + k] = (w.start, w.end)
    # interpolate unmatched runs (e.g. whisper wrote "82.5" for "eighty-two point five")
    i = 0
    while i < n:
        if times[i] is not None:
            i += 1
            continue
        j = i
        while j < n and times[j] is None:
            j += 1
        lo = times[i - 1][1] if i > 0 else (ww[0].start if ww else 0.0)
        hi = times[j][0] if j < n else (ww[-1].end if ww else clip_dur)
        hi = max(hi, lo + 0.05 * (j - i))
        weights = [max(2, len(norm(spoken[k]))) for k in range(i, j)]
        tot = sum(weights)
        t = lo
        for k, wgt in zip(range(i, j), weights):
            d = (hi - lo) * wgt / tot
            times[k] = (t, t + d)
            t += d
        i = j
    return times



def synth_all(lines, tts, style, wm, speed, steps, lead, gap, vdir):
    sr = int(getattr(tts, "sample_rate", 0) or 44100)
    t = lead
    pieces = [np.zeros(int(lead * sr), np.float32)]
    out = []
    for i, raw in enumerate(lines):
        toks = parse_line(raw)
        spoken_text = re.sub(r"\{[^|}]*\|([^}]*)\}", r"\1", raw)
        wav, _ = tts.synthesize(spoken_text, voice_style=style, total_steps=steps, speed=speed, lang="en")
        wav = np.asarray(wav, np.float32).reshape(-1)
        p = os.path.join(vdir, f"line_{i:02d}.wav")
        sf.write(p, wav, sr)
        dur = len(wav) / sr
        n16 = int(len(wav) * 16000 / sr)  # hand Whisper 16 kHz samples directly (no PyAV decode)
        a16 = np.interp(np.linspace(0, len(wav) - 1, n16), np.arange(len(wav)), wav).astype(np.float32)
        segs, _ = wm.transcribe(a16, language="en", word_timestamps=True, beam_size=5, vad_filter=False,
                                condition_on_previous_text=False)
        ww = [w for s in segs for w in (s.words or [])]
        spoken = [w for _, s in toks for w in s]
        st = align(spoken, ww, dur)
        words, k = [], 0
        for disp, s in toks:
            s0, e0 = st[k][0], st[k + len(s) - 1][1]
            k += len(s)
            words.append({"w": disp, "start": round(t + s0, 3), "end": round(t + e0, 3)})
        out.append({"text": " ".join(d for d, _ in toks), "spoken": spoken_text,
                    "start": round(t, 3), "end": round(t + dur, 3), "words": words})
        print(f"{i:2d} {t:6.2f} {dur:5.2f}s  {spoken_text}\n      whisper: {' '.join(w.word.strip() for w in ww)}")
        pieces += [wav, np.zeros(int(gap * sr), np.float32)]
        t += dur + gap
    return np.concatenate(pieces), sr, out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("work")
    ap.add_argument("--voice", default="M1")
    ap.add_argument("--speed", type=float, default=1.2)
    ap.add_argument("--steps", type=int, default=10)
    ap.add_argument("--lead", type=float, default=0.25)
    ap.add_argument("--gap", type=float, default=0.3)
    ap.add_argument("--max", type=float, default=59.0)
    ap.add_argument("--whisper", default="base.en")
    a = ap.parse_args()

    from supertonic import TTS
    from faster_whisper import WhisperModel

    lines = [l.strip() for l in json.load(open(os.path.join(a.work, "spec.json"), encoding="utf-8"))["lines"] if l.strip()]
    vdir = os.path.join(a.work, "voice")
    os.makedirs(vdir, exist_ok=True)
    tts = TTS()
    style = tts.get_voice_style(a.voice)
    wm = WhisperModel(a.whisper, device="cpu", compute_type="int8")
    speed = a.speed
    while True:
        full, sr, vo = synth_all(lines, tts, style, wm, speed, a.steps, a.lead, a.gap, vdir)
        total = len(full) / sr
        print(f"voice {total:.2f}s at speed {speed:.2f}")
        if total <= a.max or speed >= 1.4:
            break
        speed = min(1.4, round(speed * total / (a.max - 1.5), 2))
    sf.write(os.path.join(a.work, "voice.wav"), full, sr)
    json.dump({"duration": round(total, 3), "voice": a.voice, "speed": speed, "lines": vo},
              open(os.path.join(a.work, "timing.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
