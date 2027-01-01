"""Gemini TTS (Google AI Studio free tier) for the reel voiceover.

The whole script goes to Gemini in ONE request, so the model hears the full story and chooses its
own pauses, stress and rhythm (that context is what makes it sound natural). Needs the GitHub
secret GEMINI_API_KEY (free key from https://aistudio.google.com/apikey, no billing needed).

  GEMINI_TTS_MODEL  default gemini-3.8-flash-tts
  GEMINI_VOICE      a prebuilt name (e.g. Charon) or a voice id from the Extended Voice Library
  GEMINI_STYLE      delivery note, kept short (long notes make the voice drift, per Google's docs)
"""
import base64, io, json, os, time, urllib.error, urllib.request
import numpy as np
import soundfile as sf

API = "https://generativelanguage.googleapis.com/v1beta"
MODEL = os.environ.get("GEMINI_TTS_MODEL") or "gemini-3.8-flash-tts"
STYLE = os.environ.get("GEMINI_STYLE") or (
    "deep, confident storyteller with a hint of intrigue; brisk, energetic social-media pace, no dragging; only a quick beat before a reveal. "
    "Speak with a natural Indian English accent, and pronounce Indian place names exactly as local people do.")


def key():
    return os.environ.get("GEMINI_API_KEY", "").strip()


def _req(method, path, body=None, timeout=300):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(f"{API}/{path}", data=data, method=method,
                               headers={"x-goog-api-key": key(), "Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=timeout) as resp:
        return json.loads(resp.read())


def list_voices(**filters):
    """Extended Voice Library, e.g. list_voices(language_code="en-IN"). Returns [] if unsupported."""
    q = "&".join(f"{k}={v}" for k, v in filters.items())
    out, token = [], ""
    for _ in range(10):
        try:
            d = _req("GET", f"voices?{q}&pageSize=100" + (f"&pageToken={token}" if token else ""))
        except urllib.error.HTTPError as e:
            print("voice list failed:", e.code, e.read()[:300].decode("utf-8", "ignore"))
            return out
        out += d.get("voices", [])
        token = d.get("nextPageToken")
        if not token:
            break
    return out


def synth(text, voice, style=STYLE, model=MODEL, tries=4):
    """-> (float32 mono samples, sample_rate). Retries on rate limits / server errors."""
    body = {
        "contents": [{"role": "user", "parts": [{"text": text, "speech_metadata": {"style": style}}]}],
        "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {"voice": voice}}},
    }
    last = None
    for t in range(tries):
        try:
            d = _req("POST", f"models/{model}:generateContent", body)
            part = d["candidates"][0]["content"]["parts"][0]["inlineData"]
            raw = base64.b64decode(part["data"])
            if raw[:4] == b"RIFF":
                wav, sr = sf.read(io.BytesIO(raw), dtype="float32")
            else:  # headerless 16-bit PCM, 24 kHz
                wav, sr = np.frombuffer(raw, "<i2").astype(np.float32) / 32768.0, 24000
            if wav.ndim > 1:
                wav = wav.mean(axis=1)
            return wav.astype(np.float32), sr
        except urllib.error.HTTPError as e:
            msg = e.read()[:400].decode("utf-8", "ignore")
            last = f"HTTP {e.code}: {msg}"
            if e.code == 400 and "voice" in msg.lower() and "prebuiltVoiceConfig" not in json.dumps(body):
                # older field name for prebuilt voices
                body["generationConfig"]["speechConfig"] = {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}
                continue
            if e.code not in (429, 500, 502, 503, 504):
                break
            if e.code == 429 and ("PerDay" in msg or "per day" in msg.lower() or "free_tier_requests" in msg):
                break  # daily free quota used up: retrying only wastes time (resets at midnight Pacific)
        except Exception as e:  # noqa: BLE001
            last = repr(e)
        time.sleep(20 * (t + 1))
    raise RuntimeError(f"Gemini TTS failed ({model}, {voice}): {last}")


def script_text(spoken_lines, stress=None):
    """One line per sentence. stress = {line_index: word}: that word (first match in the line) is
    written in CAPS, which Gemini reads as emphasis. Used for the reel's hero word."""
    out = []
    for i, s in enumerate(spoken_lines):
        h = (stress or {}).get(i)
        if h:
            h, ws = h.strip(".,?!:;").lower(), s.split()
            for k, w in enumerate(ws):
                if w.strip(".,?!:;'").lower() == h:
                    ws[k] = w.upper()
                    break
            s = " ".join(ws)
        out.append(s)
    return "\n".join(out)
