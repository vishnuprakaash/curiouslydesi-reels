"""Word-timing test: faster-whisper (current) vs WhisperX forced alignment of the known script.
Ground truth: each word is synthesised alone (espeak-ng), trimmed, and concatenated, so true boundaries are known."""
import subprocess, wave, json, sys, time, os, numpy as np
SENT = [
 "The Great Hedge of India stretched for two thousand miles across the country",
 "Salt was taxed so heavily that officers patrolled it on camels near Kuttanad and Kerala",
 "In nineteen thirty Gandhi walked three hundred and eighty six kilometres to Dandi",
]
SR = 16000
def synth(w):
    subprocess.run(["espeak-ng","-v","en-us","-s","150","-w","/tmp/w.wav",w],check=True)
    subprocess.run(["ffmpeg","-y","-loglevel","error","-i","/tmp/w.wav","-ar",str(SR),"-ac","1","-af",
      "silenceremove=start_periods=1:start_threshold=-45dB:stop_periods=1:stop_threshold=-45dB:stop_duration=0.05","/tmp/w2.wav"],check=True)
    with wave.open("/tmp/w2.wav") as f: return np.frombuffer(f.readframes(f.getnframes()),dtype=np.int16)
audio=[];truth=[];t=0.0;words=[]
for s in SENT:
    for w in s.split():
        a=synth(w); d=len(a)/SR
        truth.append((t,t+d)); words.append(w); audio.append(a); t+=d
        g=np.zeros(int(.06*SR),dtype=np.int16); audio.append(g); t+=.06
    g=np.zeros(int(.35*SR),dtype=np.int16); audio.append(g); t+=.35
wav=np.concatenate(audio)
with wave.open("/tmp/test.wav","wb") as f: f.setnchannels(1);f.setsampwidth(2);f.setframerate(SR);f.writeframes(wav.tobytes())
print("audio seconds",len(wav)/SR,"words",len(words))
def stats(name,pred,secs):
    st=np.array([abs(p[0]-g[0]) for p,g in zip(pred,truth)]);en=np.array([abs(p[1]-g[1]) for p,g in zip(pred,truth)])
    msg=f"{name}: start err mean {st.mean()*1000:.0f}ms p90 {np.percentile(st,90)*1000:.0f}ms max {st.max()*1000:.0f}ms | end err mean {en.mean()*1000:.0f}ms p90 {np.percentile(en,90)*1000:.0f}ms | {secs:.1f}s"
    print(msg); print("::notice title=align::"+msg)
# A: faster-whisper base.en (what voice.py uses)
from faster_whisper import WhisperModel
t0=time.time(); wm=WhisperModel("base.en",device="cpu",compute_type="int8")
segs,_=wm.transcribe(wav.astype(np.float32)/32768,word_timestamps=True,language="en")
ww=[w for s in segs for w in s.words]; secs=time.time()-t0
print("fw words",len(ww),"vs",len(words))
if len(ww)==len(words): stats("faster-whisper base.en",[(w.start,w.end) for w in ww],secs)
else:
    # match by order after normalising; fall back to nearest start
    pred=[]
    for g in truth:
        c=min(ww,key=lambda w:abs(w.start-g[0])); pred.append((c.start,c.end))
    stats("faster-whisper base.en (nearest-match)",pred,secs)
# B: WhisperX forced alignment of the known script
import whisperx
t0=time.time()
model,meta=whisperx.load_align_model(language_code="en",device="cpu")
a=wav.astype(np.float32)/32768
res=whisperx.align([{"text":" ".join(SENT),"start":0.0,"end":len(a)/SR}],model,meta,a,"cpu",return_char_alignments=False)
wx=res["word_segments"]; secs=time.time()-t0
print("whisperx words",len(wx))
pred=[(w.get("start",0),w.get("end",0)) for w in wx]
if len(pred)==len(words): stats("whisperx align (known script)",pred,secs)
else: print("::notice title=align::whisperx word count mismatch",len(pred),len(words))
