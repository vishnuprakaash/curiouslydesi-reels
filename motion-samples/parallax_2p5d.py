import cv2, numpy as np, onnxruntime as ort, sys, subprocess, math
S="/mnt/project-files/samples/everest-film/source/"
sess=ort.InferenceSession("/tmp/dp/da2s.onnx",providers=["CPUExecutionProvider"])
def depth(img):
    h,w=img.shape[:2]
    x=cv2.resize(img[:,:,::-1],(518,518)).astype(np.float32)/255
    x=(x-[0.485,0.456,0.406])/[0.229,0.224,0.225]
    x=x.transpose(2,0,1)[None].astype(np.float32)
    d=sess.run(None,{sess.get_inputs()[0].name:x})[0][0]
    d=cv2.resize(d,(w,h)); d=(d-d.min())/(d.max()-d.min()+1e-6)
    return cv2.GaussianBlur(d,(0,0),3)
W,H,FPS=720,1280,24
SH=[("A",5,0),("C",5,1),("D",5,0),("E",5,1)]  # per-shot: image, secs (15 total w/ crossfade), direction
rng=np.random.default_rng(1)
fog=cv2.GaussianBlur(rng.random((H//8,W*2//8)).astype(np.float32),(0,0),3); fog=cv2.resize((fog-fog.min())/(fog.max()-fog.min()),(W*2,H))
def birds(t,n=5):
    L=np.zeros((H,W),np.float32)
    for i in range(n):
        x=(i*170+t*60*(1+i%2*.3))%(W+200)-100; y=H*.22+i*38+18*math.sin(t*2+i)
        f=math.sin(t*9+i)*9
        cv2.line(L,(int(x-16),int(y-f)),(int(x),int(y)),1,2,cv2.LINE_AA); cv2.line(L,(int(x),int(y)),(int(x+16),int(y-f)),1,2,cv2.LINE_AA)
    return L
frames=[]
gx,gy=np.meshgrid(np.arange(W,dtype=np.float32),np.arange(H,dtype=np.float32))
shots=[]
for n,sec,dr in SH:
    im=cv2.imread(S+n+".png"); im=cv2.resize(im,(int(W*1.25),int(H*1.25)),interpolation=cv2.INTER_CUBIC)
    shots.append((im,depth(im),sec,dr))
def render(sh,p,t):
    im,d,sec,dr=sh; ih,iw=d.shape
    z=1.08+0.10*p; tx=(p-.5)*2*(1 if dr else -1)*34; ty=-p*14
    sx=(iw-W/z)/2; 
    # per-pixel parallax: near (d high) moves more
    par=(d-0.45)*tx*1.6
    mx=cv2.resize(gx,(W,H))/z+ (iw-W/z)/2 + 0
    # sample coordinates in big image: depth sampled at roughly same place
    cx=gx/z+(iw-W/z)/2; cy=gy/z+(ih-H/z)/2
    dd=cv2.remap(d,cx.astype(np.float32),cy.astype(np.float32),cv2.INTER_LINEAR)
    cx2=cx+(dd-0.45)*tx*1.6*-1+tx*0.0; cy2=cy+(dd-0.45)*ty*-1
    out=cv2.remap(im,cx2.astype(np.float32),cy2.astype(np.float32),cv2.INTER_CUBIC,borderMode=cv2.BORDER_REFLECT).astype(np.float32)
    # drifting mist in the far/mid depth band
    ox=int((t*28)%W); f=fog[:,ox:ox+W]
    a=(0.30*f*(1-dd)**.7)[...,None]
    out=out*(1-a)+np.array([235,232,225],np.float32)*a
    b=birds(t)[...,None]*0.55*(sh is shots[0] or sh is shots[2])
    out=out*(1-b)+np.array([30,28,30],np.float32)*b
    return out
tot=sum(s[2] for s in shots); xf=0.5
w=subprocess.Popen(["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","bgr24","-s",f"{W}x{H}","-r",str(FPS),"-i","-","-c:v","libx264","-preset","fast","-crf","20","-pix_fmt","yuv420p","/tmp/dp/out/par.mp4"],stdin=subprocess.PIPE)
t0=0
for k,sh in enumerate(shots):
    sec=sh[2]; nf=int(sec*FPS)
    for f in range(nf):
        p=f/nf; t=t0+f/FPS
        o=render(sh,p,t)
        left=sec-f/FPS
        if k+1<len(shots) and left<xf:
            a=1-left/xf; o=o*(1-a)+render(shots[k+1],0,t)*a
        w.stdin.write(np.clip(o,0,255).astype(np.uint8).tobytes())
    t0+=sec
w.stdin.close(); w.wait()
