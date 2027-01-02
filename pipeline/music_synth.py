"""Two synthesised music beds (Jan 2 2027) so music can follow the topic: 90 s loops, our own work, no licence.

  python pipeline/music_synth.py   -> assets/music/tense-drone.mp3 (history with a dark turn, danger, mystery)
                                       assets/music/bright-mallet.mp3 (light, curious, everyday wonders)
The four earlier beds (soft-pad calm, docu-pluck neutral explainer, lofi-warm everyday, cinematic-min epic) stay as they were.
Mood -> track map: pipeline/mix.py MOODS.
"""
import os, subprocess, sys, tempfile, wave
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sfx_synth as S

SR, SEC = S.SR, 90
OUT = os.path.join(S.ROOT, "assets", "music")


def note(f, sec, a=0.01, d=1.2):
    t = np.arange(int(sec * SR)) / SR
    y = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t) + 0.12 * np.sin(2 * np.pi * 3 * f * t)
    return y * np.minimum(t / a, 1.0) * np.exp(-t / d)


def tense():
    n = SEC * SR
    t = np.arange(n) / SR
    x = np.sin(2 * np.pi * 73.4 * t) * 0.5 + np.sin(2 * np.pi * 110.0 * t) * 0.3 + np.sin(2 * np.pi * 146.8 * t * (1 + 0.002 * np.sin(t / 3))) * 0.2
    x *= 0.6 + 0.4 * np.sin(2 * np.pi * t / 15.0) ** 2
    x += S.band(S.noise(SEC), 200, 1200) * 0.06 * S.slow(SEC, 0.3, 0.8, 21)
    for k in range(0, SEC, 3):   # slow low pulse, one every three seconds
        S.hit(x, k + 0.0, np.sin(2 * np.pi * 55 * np.arange(SR) / SR), 0.5, 0.35)
    return x


def bright():
    n = SEC * SR
    x = np.zeros(n)
    scale = [261.6, 293.7, 329.6, 392.0, 440.0, 523.3, 587.3]   # C major pentatonic-ish
    r = np.random.RandomState(22)
    beat = 0.5
    for k in range(int(SEC / beat)):
        if r.rand() < 0.62:
            f = scale[r.randint(len(scale))] * (1 if r.rand() < 0.7 else 0.5)
            S.hit(x, k * beat, note(f, 1.5), 1e9, 0.32)
    for k in range(0, SEC, 6):    # soft bass on the bar
        S.hit(x, k, note(130.8 if (k // 6) % 2 == 0 else 98.0, 3.0, 0.05, 1.5), 1e9, 0.3)
    return x


def write(name, x):
    x = x - x.mean()
    x = x / (np.sqrt((x ** 2).mean()) or 1) * 0.1
    x = x * min(1.0, 0.9 / (np.abs(x).max() or 1))
    with tempfile.TemporaryDirectory() as d:
        wav = os.path.join(d, name + ".wav")
        with wave.open(wav, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((x * 32767).astype("<i2").tobytes())
        os.makedirs(OUT, exist_ok=True)
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", wav, "-ac", "1", "-b:a", "96k", os.path.join(OUT, name + ".mp3")], check=True)
    print("wrote", name)


if __name__ == "__main__":
    write("tense-drone", tense())
    write("bright-mallet", bright())
