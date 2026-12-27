"""Voiceover: Supertonic TTS (free, local) + faster-whisper word timings.

  python pipeline/voice.py WORKDIR [--voice M1] [--speed 1.2]

Reads WORKDIR/spec.json "lines" (`{display|spoken}` markup), writes WORKDIR/voice.wav and
WORKDIR/timing.json ({duration, lines:[{text,start,end,words:[{w,start,end}]}]}).
If the voice runs past 59 s it is re-made a little faster (up to speed 1.4).
Ported from shorts-creator/tools/gen_voice_local.py on Vishnu's PC.
"""
import argparse, difflib, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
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



SYMBOLIC = re.compile(r"[0-9°%₹$€£/+=×]")


def line_text(raw, engine):
    """(tokens, text to speak). The Indic voice says Indian names right on its own, so it gets the
    real spelling; respellings are kept only where the display has digits or symbols."""
    toks = []
    for m in TOKEN.finditer(raw):
        if m.group(4) is not None:
            toks.append((m.group(4), [p for p in m.group(4).split("-") if p] or [m.group(4)]))
        else:
            disp, spoken = m.group(1) + (m.group(3) or ""), m.group(2)
            if engine in ("indic", "gemini") and not SYMBOLIC.search(m.group(1)):
                spoken = m.group(1)
            toks.append((disp, spoken.replace("-", " ").split()))
    # keep punctuation in the spoken text so the voice phrases it naturally
    text = " ".join((" ".join(sp) + (d[-1] if d[-1:] in ".,?!:;" and sp[-1][-1:] not in ".,?!:;" else "")) for d, sp in toks)
    return toks, text


def pause_after(raw, i, scene_starts):
    """Natural gap after line i: longer after a full stop or question, short after a comma,
    plus a breath before a new scene."""
    end = raw.rstrip()[-1:]
    g = {".": 0.5, "?": 0.6, "!": 0.5, ":": 0.4, ";": 0.4, ",": 0.25}.get(end, 0.3)
    if (i + 1) in scene_starts:
        g += 0.2
    return g


def trim(wav, sr, pad=0.06):
    """Cut the silence the model leaves at the ends, so our own pauses are the ones you hear."""
    env = np.convolve(np.abs(wav), np.ones(int(0.02 * sr)) / (0.02 * sr), "same")
    thr = max(1e-4, env.max() * 0.03)
    idx = np.where(env > thr)[0]
    if not len(idx):
        return wav
    a, b = max(0, idx[0] - int(pad * sr)), min(len(wav), idx[-1] + int(pad * sr))
    return fade_edges(wav[a:b], sr, 10)


class Supertonic:
    def __init__(self, voice, speed, steps):
        from supertonic import TTS
        self.tts = TTS(); self.style = self.tts.get_voice_style(voice); self.speed = speed; self.steps = steps
        self.sr = int(getattr(self.tts, "sample_rate", 0) or 44100)

    def say(self, text, i):
        wav, _ = self.tts.synthesize(text, voice_style=self.style, total_steps=self.steps, speed=self.speed, lang="en")
        return np.asarray(wav, np.float32).reshape(-1)


class Edge:
    """Microsoft Edge neural voices (edge-tts, free, needs internet): Vishnu picked this for long-form (Dec 27 2026).
    Voice from EDGE_VOICE (default en-IN-PrabhatNeural, Indian English male), rate from EDGE_RATE (default +0%)."""
    sr = 24000

    def __init__(self, voice=None):
        self.voice = voice or os.environ.get("EDGE_VOICE") or "en-IN-PrabhatNeural"
        self.rate = os.environ.get("EDGE_RATE") or "+0%"

    def say(self, text, i):
        import asyncio, subprocess, tempfile, time
        import edge_tts

        async def go(path):
            await edge_tts.Communicate(text, self.voice, rate=self.rate).save(path)

        with tempfile.TemporaryDirectory() as d:
            mp3 = os.path.join(d, "a.mp3")
            for k in range(5):
                try:
                    asyncio.run(go(mp3))
                    if os.path.getsize(mp3) > 1000:
                        break
                except Exception as e:  # noqa: BLE001  the service is unofficial: retry, then give up
                    print(f"edge line {i} try {k}: {e}", flush=True)
                    time.sleep(2 + 3 * k)
            else:
                raise RuntimeError(f"edge-tts failed for line {i}")
            wav = os.path.join(d, "a.wav")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", mp3, "-ar", str(self.sr), "-ac", "1", wav], check=True)
            return sf.read(wav, dtype="float32")[0].astype(np.float32)


class Indic:
    """Indic Parler-TTS (ai4bharat, Apache-2.0): natural Indian English. Speaker comes from REEL_SPEAKER (Thoma picked Dec 10; Mary on trial Dec 12)."""
    def __init__(self, speaker):
        import torch
        from parler_tts import ParlerTTSForConditionalGeneration
        from transformers import AutoTokenizer
        torch.set_num_threads(os.cpu_count() or 2)
        self.torch = torch
        name = "ai4bharat/indic-parler-tts"
        self.model = ParlerTTSForConditionalGeneration.from_pretrained(name).eval()
        self.tok = AutoTokenizer.from_pretrained(name)
        self.dtok = AutoTokenizer.from_pretrained(self.model.config.text_encoder._name_or_path)
        self.sr = self.model.config.sampling_rate
        self.desc = (f"{speaker} speaks in a clear, friendly, moderately paced voice with a natural Indian English "
                     "accent, like a storyteller explaining something interesting. Very close recording, no background noise.")

    def say(self, text, i):
        self.torch.manual_seed(1000 + i)  # same script -> same delivery on a re-render
        d = self.dtok(self.desc, return_tensors="pt"); p = self.tok(text, return_tensors="pt")
        with self.torch.no_grad():
            g = self.model.generate(input_ids=d.input_ids, attention_mask=d.attention_mask,
                                    prompt_input_ids=p.input_ids, prompt_attention_mask=p.attention_mask)
        return np.asarray(g.cpu().numpy().squeeze(), np.float32)


def tempo(wav, sr, f):
    """Speed up without changing pitch (ffmpeg atempo)."""
    if abs(f - 1.0) < 0.01:
        return wav
    import subprocess, tempfile
    with tempfile.TemporaryDirectory() as d:
        a, b = os.path.join(d, "a.wav"), os.path.join(d, "b.wav")
        sf.write(a, wav, sr)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a, "-af", f"atempo={f:.3f}", b], check=True)
        return sf.read(b, dtype="float32")[0]


def assemble(lines, clips, sr, wm, lead, scene_starts, f, engine):
    t = lead
    pieces = [np.zeros(int(lead * sr), np.float32)]
    out = []
    for i, raw in enumerate(lines):
        toks, spoken_text = line_text(raw, engine)
        wav = tempo(clips[i], sr, f)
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
        g = pause_after(raw, i, scene_starts) / f
        pieces += [wav, np.zeros(int(g * sr), np.float32)]
        t += dur + g
    return np.concatenate(pieces), out


def hero_stress(spec, n):
    """{line_index: hero word} for the line where the hero scene's hero word is first spoken."""
    sc = sorted(spec.get("scenes", []), key=lambda s: int(s.get("from_line", 0)))
    for j, s in enumerate(sc):
        if s.get("hero"):
            a = int(s.get("from_line", 0)); b = int(sc[j + 1]["from_line"]) if j + 1 < len(sc) else n
            h = s["hero"].strip(".,?!:;").lower()
            for i in range(a, min(b, n)):
                if h in [w.strip(".,?!:;'").lower() for w in spec["lines"][i].split()]:
                    return {i: s["hero"]}
    return {}


def lexicon(spec):
    """Spoken-only respellings: pipeline/pronounce.json plus the spec's own "say" map."""
    lx = {}
    try:
        lx = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "pronounce.json"), encoding="utf-8"))
    except FileNotFoundError:
        pass
    lx.update(spec.get("say") or {})
    # multi-word names ("Sri Vijaya Puram") are kept as space-joined keys and matched across words
    return {(" ".join(norm(p) for p in k.split()) if " " in k.strip() else norm(k)): v
            for k, v in lx.items() if not k.startswith("_")}


def respell(toks, lx):
    """Swap spoken words for respellings (keeps a trailing 's or punctuation)."""
    out = []
    for disp, spoken in toks:
        new = []
        for w in spoken:
            core = re.sub(r"[.,?!:;]+$", "", w); tail = w[len(core):]
            poss = "'s" if core.lower().endswith("'s") else ""
            key = norm(core[:-2] if poss else core)
            new.append(lx[key] + poss + tail if key in lx else w)
        out.append((disp, new))
    phrases = sorted((k for k in lx if " " in k), key=lambda k: -len(k.split()))
    if phrases:  # swap multi-word names: the first word takes the respelling, the rest go quiet
        flat = [(ti, wi) for ti, (_, sp) in enumerate(out) for wi in range(len(sp))]
        get = lambda q: out[q[0]][1][q[1]]
        k = 0
        while k < len(flat):
            for ph in phrases:
                n = len(ph.split())
                if k + n <= len(flat) and " ".join(norm(get(q)) for q in flat[k:k + n]) == ph:
                    last = get(flat[k + n - 1]); tail = last[len(re.sub(r"[.,?!:;]+$", "", last)):]
                    for j, q in enumerate(flat[k:k + n]):
                        out[q[0]][1][q[1]] = lx[ph] + tail if j == 0 else ""
                    k += n - 1
                    break
            k += 1
        out = [(d, [w for w in sp if w]) for d, sp in out]
    return out


def quiet_point(wav, sr, lo, hi):
    """Sample index of the quietest ~10 ms between times lo and hi (seconds). Whisper's word ends
    are only good to a few tens of ms, so cutting exactly at one can slice into a word's tail or the
    next word's onset, which is heard as a jerk. Cutting in the quietest spot avoids that."""
    a, b = max(0, int(lo * sr)), min(len(wav), int(hi * sr))
    w = max(8, int(0.01 * sr))
    if b - a <= w:
        return min(len(wav), max(0, (a + b) // 2))
    e = np.convolve(wav[a:b] ** 2, np.ones(w) / w, "valid")
    return a + int(np.argmin(e)) + w // 2


def fade_edges(x, sr, ms=8):
    """Short fade in/out so a cut never lands on a non-zero sample (that is a click)."""
    n = min(int(ms / 1000 * sr), len(x) // 2)
    if n > 1:
        x = x.copy()
        x[:n] *= np.linspace(0, 1, n, dtype=np.float32)
        x[-n:] *= np.linspace(1, 0, n, dtype=np.float32)
    return x


def splice_pauses(wav, sr, words, lines, scene_starts):
    """Gemini reads the script in one take and runs sentences together. Cut the audio at each
    sentence end (between the last word and the next one) and insert a real pause there."""
    cuts = []  # (sample index, pause seconds)
    flat = [(i, j, w) for i, ln in enumerate(words) for j, w in enumerate(ln)]
    for k in range(len(flat) - 1):
        i, j, w = flat[k]
        nxt = flat[k + 1][2]
        end = w["w"].rstrip("\"')")[-1:]
        last_in_line = j == len(words[i]) - 1
        if last_in_line:
            g = pause_after(lines[i], i, scene_starts)
        elif end in ".?!":
            g = 0.35
        else:
            continue
        gap = max(0.0, nxt["start"] - w["end"])
        g = max(0.0, g - gap)  # count the silence the model already left
        if g > 0.02:
            # cut in the quietest spot of the gap (or just after the word if there is no gap)
            idx = quiet_point(wav, sr, w["end"] - 0.02, max(w["end"] + 0.06, nxt["start"] - 0.01))
            cuts.append((idx, g, w["end"]))
    pieces, prev, shift_at = [], 0, []
    for idx, g, t in cuts:
        pieces += [fade_edges(wav[prev:idx], sr, 8), np.zeros(int(g * sr), np.float32)]
        prev = idx; shift_at.append((t, g))
    pieces.append(fade_edges(wav[prev:], sr, 8))

    def sh(t):
        return t + sum(g for t0, g in shift_at if t > t0 + 1e-6)
    for ln in words:
        for w in ln:
            w["start"], w["end"] = round(sh(w["start"]), 3), round(sh(w["end"]), 3)
    return np.concatenate(pieces)


def gemini_voice(a, spec, lines, wm):
    """Whole script in one Gemini request (natural flow), then real pauses spliced in at sentence
    ends and a gentle slow-down (GEMINI_TEMPO, default 0.95). Whisper aligns every word."""
    import gemini_tts
    lx = lexicon(spec)
    toks_all, texts, said = [], [], []
    for raw in lines:
        toks, text = line_text(raw, "gemini")
        toks_all.append(toks); texts.append(text)
        rs = respell(toks, lx)
        said.append(" ".join((" ".join(sp) + (d[-1] if d[-1:] in ".,?!:;" and sp[-1][-1:] not in ".,?!:;" else "")) for d, sp in rs if sp))
    voice = os.environ.get("GEMINI_VOICE") or "Charon"
    script = gemini_tts.script_text(said, hero_stress(spec, len(lines)))
    print("sent to Gemini:\n" + script, flush=True)
    wav, sr = gemini_tts.synth(script, voice)
    f = float(os.environ.get("GEMINI_TEMPO") or 0.95)
    wav = tempo(trim(wav, sr), sr, f)
    wav = np.concatenate([np.zeros(int(a.lead * sr), np.float32), wav])

    def whisper_words(w):
        n16 = int(len(w) * 16000 / sr)
        a16 = np.interp(np.linspace(0, len(w) - 1, n16), np.arange(len(w)), w).astype(np.float32)
        segs, _ = wm.transcribe(a16, language="en", word_timestamps=True, beam_size=5, vad_filter=False,
                                condition_on_previous_text=False)
        return [x for s in segs for x in (s.words or [])]

    ww = whisper_words(wav)
    # align against what Whisper will hear: the real words (it writes Kuttanad, not KOOT-tuh-naad)
    spoken = [x for toks in toks_all for _, s in toks for x in s]
    st = align(spoken, ww, len(wav) / sr)
    words, k = [], 0
    for toks in toks_all:
        ln = []
        for disp, s in toks:
            ln.append({"w": disp, "start": st[k][0], "end": st[k + len(s) - 1][1]})
            k += len(s)
        words.append(ln)
    scene_starts = {int(s.get("from_line", 0)) for s in spec.get("scenes", [])}
    wav = splice_pauses(wav, sr, words, lines, scene_starts)
    total = len(wav) / sr + 0.4
    if total > a.max:  # too long: speed the whole thing back up a little (pauses included)
        g = min(1.15, round(total / (a.max - 0.5), 3))
        wav = tempo(wav, sr, g); f = round(f * g, 3)
        for ln in words:
            for w in ln:
                w["start"], w["end"] = round(w["start"] / g, 3), round(w["end"] / g, 3)
    wav = np.concatenate([wav, np.zeros(int(0.4 * sr), np.float32)])
    dur = len(wav) / sr
    out = []
    for ln, toks, text in zip(words, toks_all, texts):
        out.append({"text": " ".join(d for d, _ in toks), "spoken": text,
                    "start": ln[0]["start"], "end": ln[-1]["end"], "words": ln})
        print(f"{out[-1]['start']:6.2f}-{out[-1]['end']:6.2f}  {text}")
    sf.write(os.path.join(a.work, "voice.wav"), wav, sr)
    json.dump({"duration": round(dur, 3), "engine": "gemini", "voice": voice, "model": gemini_tts.MODEL,
               "tempo": f, "lines": out},
              open(os.path.join(a.work, "timing.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(f"voice {dur:.2f}s (gemini {gemini_tts.MODEL}, {voice}, tempo {f:.2f})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("work")
    ap.add_argument("--engine", default=os.environ.get("REEL_ENGINE", "indic"))
    ap.add_argument("--voice", default="M1")
    ap.add_argument("--speaker", default=os.environ.get("REEL_SPEAKER", "Thoma"))
    ap.add_argument("--speed", type=float, default=1.05)
    ap.add_argument("--steps", type=int, default=10)
    ap.add_argument("--lead", type=float, default=0.25)
    ap.add_argument("--max", type=float, default=90.0)
    ap.add_argument("--whisper", default="base.en")
    a = ap.parse_args()

    from faster_whisper import WhisperModel
    spec = json.load(open(os.path.join(a.work, "spec.json"), encoding="utf-8"))
    lines = [l.strip() for l in spec["lines"] if l.strip()]
    scene_starts = {int(s.get("from_line", 0)) for s in spec.get("scenes", [])}
    if a.engine == "gemini":
        import gemini_tts
        if gemini_tts.key():
            try:
                return gemini_voice(a, spec, lines, WhisperModel(a.whisper, device="cpu", compute_type="int8"))
            except Exception as e:  # noqa: BLE001  never lose a day's reel to the API
                print(f"Gemini voice failed, falling back to the Indic voice: {e}", flush=True)
        else:
            print("GEMINI_API_KEY not set, using the Indic voice", flush=True)
        a.engine = "indic"
    vdir = os.path.join(a.work, "voice")
    os.makedirs(vdir, exist_ok=True)
    if a.engine == "edge":
        try:
            tts = Edge()
            tts.say("Test.", 0)  # fail early (service blocked or changed) and fall back to the free local voice
        except Exception as e:  # noqa: BLE001
            print(f"Edge voice unavailable, falling back to Supertonic: {e}", flush=True)
            a.engine = "supertonic"
    if a.engine == "edge":
        pass
    elif a.engine == "indic":
        tts = Indic(a.speaker)
    else:
        tts = Supertonic(a.voice, a.speed, a.steps)
    wm = WhisperModel(a.whisper, device="cpu", compute_type="int8")
    clips = []
    for i, raw in enumerate(lines):  # synthesise once (the Indic model is slow); timing passes reuse it
        _, text = line_text(raw, a.engine)
        clips.append(trim(tts.say(text, i), tts.sr))
        sf.write(os.path.join(vdir, f"line_{i:02d}.wav"), clips[-1], tts.sr)
        print(f"voiced line {i}: {text}", flush=True)
    f = 1.0
    while True:
        full, vo = assemble(lines, clips, tts.sr, wm, a.lead, scene_starts, f, a.engine)
        total = len(full) / tts.sr
        print(f"voice {total:.2f}s (tempo {f:.2f}, engine {a.engine})")
        if total <= a.max or f >= 1.15:
            break
        f = min(1.15, round(f * total / (a.max - 1.0), 3))
    sf.write(os.path.join(a.work, "voice.wav"), full, tts.sr)
    json.dump({"duration": round(total, 3), "engine": a.engine, "voice": a.speaker if a.engine == "indic" else a.voice,
               "tempo": f, "lines": vo},
              open(os.path.join(a.work, "timing.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
