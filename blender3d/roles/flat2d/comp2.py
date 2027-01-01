import sys; sys.path.insert(0,'/home/user/r/blender3d/roles/flat2d')
from role2d import *
import place
from PIL import Image,ImageFilter,ImageDraw
import glob
N=len(glob.glob('bgf/*.png')); sc=0.36
cache={}
def ch(role,pose,t):
    k=(role,pose,round(t*24)%48)
    if k not in cache: cache[k]=draw(ROLES[role],k[2]/24,pose).resize((int(W*sc),int(H*sc)),Image.LANCZOS)
    return cache[k]
def put(bg,role,pose,t,x,y):
    im=ch(role,pose,t); w,h=im.size
    box=(x-w//2,int(y-h*0.93),x+w//2,y+int(h*0.07)); bad=place.hits(box); assert not bad,(role,box,bad)
    sh=Image.new('RGBA',bg.size,(0,0,0,0)); d=ImageDraw.Draw(sh); d.ellipse([x-w*0.3,y-12,x+w*0.3,y+12],fill=(40,25,15,110)); sh=sh.filter(ImageFilter.GaussianBlur(6))
    bg.alpha_composite(sh); bg.alpha_composite(im,(box[0],box[1]))
for i in range(N):
    t=i/24; bg=Image.open(f'bgf/{i+1:03d}.png').convert('RGBA')
    put(bg,'doctor','point',t,280,1790); put(bg,'farmer','talk',t,800,1790)
    bg.convert('RGB').save(f'out/{i+1:03d}.png')
