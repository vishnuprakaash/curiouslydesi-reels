from role2d import *
from PIL import Image,ImageFilter,ImageDraw
import glob
N=len(glob.glob('bgf/*.png')); sc=0.46
frames={}
def ch(role,t):
    k=(role,round(t*24)%22)   # walk cycle repeats every 0.9 s ~ 22 frames
    if k not in frames: frames[k]=draw(ROLES[role],k[1]/24).resize((int(W*sc),int(H*sc)),Image.LANCZOS)
    return frames[k]
def place(bg,role,t,x,y):
    im=ch(role,t); w,h=im.size
    sh=Image.new('RGBA',bg.size,(0,0,0,0)); d=ImageDraw.Draw(sh); d.ellipse([x-w*0.32,y-14,x+w*0.32,y+16],fill=(40,25,15,110)); sh=sh.filter(ImageFilter.GaussianBlur(7))
    bg.alpha_composite(sh); bg.alpha_composite(im,(int(x-w/2),int(y-h*0.93)))
for i in range(N):
    t=i/24; bg=Image.open(f'bgf/{i+1:03d}.png').convert('RGBA'); u=min(1,t/4.6); u=u*u*(3-2*u)
    items=[('mughal',140+u*300,1640),('british_king',960-u*300,1640)]
    for r,x,y in sorted(items,key=lambda a:a[2]): place(bg,r,t,x,y)
    bg.convert('RGB').save(f'out/{i+1:03d}.png')
