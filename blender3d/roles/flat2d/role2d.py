"""Flat 2D role characters (storybook cut-out style), drawn procedurally with Pillow, free and CPU-only.
Each role is a dict (skin, outfit colours, headgear, props). draw(role, t) -> RGBA frame; characters are placed small on any background."""
import math
from PIL import Image,ImageDraw,ImageFilter
SS=3; W,H=520,880            # supersample, canvas size (final px)
OUT=(58,36,28,255)

def hx(c,a=255): c=c.lstrip('#'); return tuple(int(c[i:i+2],16) for i in (0,2,4))+(a,)
def S(v): return v*SS

class Cv:
    def __init__(s): s.im=Image.new('RGBA',(W*SS,H*SS),(0,0,0,0)); s.d=ImageDraw.Draw(s.im)
    def poly(s,pts,col): s.d.polygon([(S(x),S(y)) for x,y in pts],fill=hx(col) if isinstance(col,str) else col)
    def ell(s,cx,cy,rx,ry,col): s.d.ellipse([S(cx-rx),S(cy-ry),S(cx+rx),S(cy+ry)],fill=hx(col) if isinstance(col,str) else col)
    def rrect(s,x0,y0,x1,y1,r,col): s.d.rounded_rectangle([S(x0),S(y0),S(x1),S(y1)],S(r),fill=hx(col) if isinstance(col,str) else col)
    def line(s,p,q,w,col):
        c=hx(col) if isinstance(col,str) else col
        s.d.line([(S(p[0]),S(p[1])),(S(q[0]),S(q[1]))],fill=c,width=S(w))
        for x,y in (p,q): s.ell(x,y,w/2,w/2,c)
def limb(cv,piv,ang,L,w,col,hand=None,foot=None):
    a=math.radians(ang); e=(piv[0]+L*math.sin(a),piv[1]+L*math.cos(a)); cv.line(piv,e,w,col)
    if hand: cv.ell(e[0],e[1],w*0.62,w*0.62,hand)
    return e

def draw(R,t,pose='walk'):
    """t in seconds. R = role dict. pose: walk | talk | point (standing, props lowered)."""
    cv=Cv(); p=t*2*math.pi/0.9; walk=pose=='walk'
    sw=math.sin(p) if walk else 0.12*math.sin(t*1.7); bob=abs(math.sin(p))*7 if walk else 2*math.sin(t*2.2)
    cx=W/2; hip=(cx,520-bob); sh=(cx,330-bob)
    skin=R['skin']; ol=R.get('outline')
    # --- back layers (cape/mantle)
    if R.get('mantle'):
        m=R['mantle']; cv.poly([(cx-70,sh[1]-5),(cx+70,sh[1]-5),(cx+150+sw*6,790),(cx-150+sw*6,790)],m['col'])
        cv.poly([(cx-150+sw*6,775),(cx+150+sw*6,775),(cx+156+sw*6,800),(cx-156+sw*6,800)],m['trim'])
    # --- back arm
    limb(cv,(sh[0]-62,sh[1]+10),-sw*24+6,150,34,R['sleeve'],hand=skin)
    # --- legs / lower garment
    if R.get('long_robe'):
        z=sw*7
        cv.poly([(cx-62,hip[1]-20),(cx+62,hip[1]-20),(cx+112+z,800),(cx-112+z,800)],R['robe'])
        cv.poly([(cx-112+z,782),(cx+112+z,782),(cx+114+z,806),(cx-114+z,806)],R['hem'])
        cv.ell(cx-45+max(0,sw)*30,812,32,13,R['shoes']); cv.ell(cx+45-max(0,-sw)*30,812,32,13,R['shoes'])
    else:
        for side,sgn in ((-1,1),(1,-1)):
            lp=(cx+side*28,hip[1]-5); ang=sgn*sw*22
            e=limb(cv,lp,ang,255,40,R['legs'])
            cv.ell(e[0]+side*4,e[1]+6,34,16,R['shoes'])
    # --- torso
    tw=R.get('torso_w',66)
    cv.poly([(sh[0]-tw,sh[1]-8),(sh[0]+tw,sh[1]-8),(hip[0]+tw+14,hip[1]+10),(hip[0]-tw-14,hip[1]+10)],R['coat'])
    if R.get('coat_open'): cv.poly([(cx-18,sh[1]-8),(cx+18,sh[1]-8),(cx+10,hip[1]+10),(cx-10,hip[1]+10)],R['coat_open'])
    if R.get('sash'): cv.poly([(hip[0]-tw-16,hip[1]-22),(hip[0]+tw+16,hip[1]-22),(hip[0]+tw+16,hip[1]+8),(hip[0]-tw-16,hip[1]+8)],R['sash']); cv.poly([(cx+30,hip[1]+5),(cx+60,hip[1]+70),(cx+36,hip[1]+72),(cx+14,hip[1]+8)],R['sash'])
    if R.get('ribbon'): cv.poly([(cx-tw+6,sh[1]-8),(cx-tw+34,sh[1]-8),(cx+tw-2,hip[1]+10),(cx+tw-30,hip[1]+10)],R['ribbon'])
    if R.get('collar'): cv.ell(cx,sh[1]-6,tw+14,30,R['collar']['col']);
    if R.get('necklace'): cv.ell(cx,sh[1]+20,34,28,None) if False else None; [cv.ell(cx-36+i*12,sh[1]+14+abs(i-3)*-3+22-abs(i-3)*0,6,6,R['necklace']) for i in range(7)]
    if R.get('stetho'): cv.d.arc([S(cx-40),S(sh[1]-10),S(cx+40),S(sh[1]+95)],20,160,fill=hx('#2b2b2b'),width=S(9)); cv.ell(cx+18,sh[1]+86,13,13,'#9aa3aa')
    # --- head
    hd=(cx+sw*3,sh[1]-82-bob*0.3)
    cv.rrect(cx-17,sh[1]-40,cx+17,sh[1]-5,10,skin)
    if R.get('hair_back'): cv.ell(hd[0],hd[1]+4,82,86,R['hair_back']); cv.rrect(hd[0]-84,hd[1]-10,hd[0]-48,hd[1]+104,16,R['hair_back']); cv.rrect(hd[0]+48,hd[1]-10,hd[0]+84,hd[1]+104,16,R['hair_back'])
    cv.ell(hd[0],hd[1],70,78,skin)
    cv.ell(hd[0]-71,hd[1]+6,12,19,skin); cv.ell(hd[0]+71,hd[1]+6,12,19,skin)
    if R.get('hair'): cv.ell(hd[0],hd[1]-48,72,40,R['hair']); cv.rrect(hd[0]-72,hd[1]-52,hd[0]+72,hd[1]-18,18,R['hair']) if R.get('fringe') else None
    blink=1 if (t%2.6)>0.12 else 0.15
    for sx in (-1,1):
        cv.ell(hd[0]+sx*27,hd[1]+2,8,9*blink,'#241612'); cv.line((hd[0]+sx*40,hd[1]-18),(hd[0]+sx*16,hd[1]-23),6,R.get('brow','#2a1a12'))
    cv.ell(hd[0],hd[1]+22,9,7,tuple(max(0,c-35) for c in skin[:3])+(255,))
    if R.get('glasses'):
        for sx in (-1,1): cv.d.ellipse([S(hd[0]+sx*27-20),S(hd[1]-14),S(hd[0]+sx*27+20),S(hd[1]+20)],outline=hx('#222222'),width=S(5))
        cv.line((hd[0]-7,hd[1]),(hd[0]+7,hd[1]),5,'#222222')
    if R.get('beard'): cv.poly([(hd[0]-54,hd[1]+8),(hd[0]-30,hd[1]+50),(hd[0]+30,hd[1]+50),(hd[0]+54,hd[1]+8),(hd[0]+48,hd[1]+66),(hd[0],hd[1]+104),(hd[0]-48,hd[1]+66)],R['beard']); cv.ell(hd[0],hd[1]+40,15,5,'#8a3b2b'); cv.ell(hd[0],hd[1]+28,30,24,skin)
    elif pose=='talk': cv.ell(hd[0],hd[1]+46,13,6+10*max(0,math.sin(t*11)),'#5a1d17')
    else: cv.d.arc([S(hd[0]-20),S(hd[1]+36),S(hd[0]+20),S(hd[1]+62)],10,170,fill=hx('#7a2f24'),width=S(5))
    if R.get('mustache'): 
        for sx in (-1,1): cv.ell(hd[0]+sx*20,hd[1]+34,24,8,R['mustache'])
    # --- headgear
    hg=R.get('headgear')
    if hg=='pagri':  # Mughal turban
        cv.ell(hd[0],hd[1]-84,84,40,R['hat']); cv.rrect(hd[0]-84,hd[1]-98,hd[0]+84,hd[1]-52,22,R['hat'])
        cv.rrect(hd[0]-86,hd[1]-72,hd[0]+86,hd[1]-54,9,R['band']); cv.ell(hd[0]-10,hd[1]-126,64,34,R['hat']); cv.ell(hd[0]-24,hd[1]-150,36,24,R['hat'])
        cv.ell(hd[0],hd[1]-66,14,16,R['jewel']); cv.ell(hd[0],hd[1]-66,7,8,'#ffe9a0')
        for i,c in enumerate(['#ffffff','#2b2b2b','#ffffff','#2b2b2b']): cv.line((hd[0]+4+i*7,hd[1]-76),(hd[0]+20+i*8+sw*2,hd[1]-170-i*6),6,c)
    elif hg=='crown':
        cv.ell(hd[0],hd[1]-70,78,34,R['wig']); 
        cv.rrect(hd[0]-76,hd[1]-98,hd[0]+76,hd[1]-72,8,R['ermine']); [cv.ell(hd[0]-60+i*24,hd[1]-85,4,5,'#1a1a1a') for i in range(6)]
        cv.poly([(hd[0]-68,hd[1]-98),(hd[0]-68,hd[1]-128),(hd[0]-42,hd[1]-108),(hd[0]-20,hd[1]-136),(hd[0],hd[1]-112),(hd[0]+20,hd[1]-136),(hd[0]+42,hd[1]-108),(hd[0]+68,hd[1]-128),(hd[0]+68,hd[1]-98)],R['gold'])
        cv.ell(hd[0],hd[1]-122,40,22,R['velvet']); cv.d.arc([S(hd[0]-60),S(hd[1]-170),S(hd[0]+60),S(hd[1]-100)],180,360,fill=hx(R['gold']),width=S(7)); cv.ell(hd[0],hd[1]-168,8,8,R['gold']); cv.rrect(hd[0]-2,hd[1]-188,hd[0]+2,hd[1]-166,1,R['gold']); cv.rrect(hd[0]-8,hd[1]-181,hd[0]+8,hd[1]-177,1,R['gold'])
        for sx in (-1,1):
            for k in range(3): cv.ell(hd[0]+sx*(82+k*0),hd[1]-30+k*30,17,16,R['wig'])
    elif hg=='farmer_pagri':
        cv.ell(hd[0],hd[1]-70,80,40,R['hat']); cv.rrect(hd[0]-80,hd[1]-86,hd[0]+80,hd[1]-48,18,R['hat']); cv.ell(hd[0]+30,hd[1]-98,46,28,R['hat']); cv.line((hd[0]-70,hd[1]-60),(hd[0]+70,hd[1]-60),7,'#d9d1be'); cv.line((hd[0]-76,hd[1]-76),(hd[0]+74,hd[1]-72),6,'#e9e2d0'); cv.poly([(hd[0]+60,hd[1]-60),(hd[0]+130,hd[1]-20+sw*6),(hd[0]+118,hd[1]-2+sw*6),(hd[0]+52,hd[1]-48)],R['hat'])
    elif hg=='hijab': pass
    # --- front arm + props
    fa=(sh[0]+62,sh[1]+10)
    if pose=='talk': limb(cv,fa,62+12*math.sin(t*6),150,34,R['sleeve'],hand=skin)
    elif pose=='point': limb(cv,fa,88,155,34,R['sleeve'],hand=skin)
    elif R.get('prop')=='sceptre':
        e=limb(cv,fa,28+sw*5,140,34,R['sleeve'],hand=skin); cv.line((e[0]-2,e[1]+70),(e[0]+4,e[1]-200),9,R['gold']); cv.ell(e[0]+4,e[1]-212,18,18,R['gold']); cv.ell(e[0]+4,e[1]-212,8,8,R['velvet'])
    elif R.get('prop')=='hoe':
        e=limb(cv,fa,26+sw*4,138,34,R['sleeve'],hand=skin); cv.line((e[0]-20,e[1]+90),(e[0]+22,e[1]-200),9,'#6b4a2a'); cv.poly([(e[0]+18,e[1]-200),(e[0]+78,e[1]-186),(e[0]+62,e[1]-158),(e[0]+22,e[1]-174)],'#9aa0a6')
    elif R.get('prop')=='clipboard':
        e=limb(cv,fa,-30,120,34,R['sleeve'],hand=skin); cv.rrect(e[0]-8,e[1]-70,e[0]+62,e[1]+36,6,'#b88a54'); cv.rrect(e[0]-2,e[1]-60,e[0]+56,e[1]+28,3,'#f5f2e8'); [cv.line((e[0]+6,e[1]-44+i*16),(e[0]+46,e[1]-44+i*16),3,'#8a8f98') for i in range(5)]
    else: limb(cv,fa,sw*24-6,150,34,R['sleeve'],hand=skin)
    # outline + soft shadow
    a=cv.im.split()[3]; big=a.filter(ImageFilter.MaxFilter(SS*2*2+1))
    ol=Image.new('RGBA',cv.im.size,OUT); ol.putalpha(big)
    out=Image.alpha_composite(ol,cv.im)
    return out.resize((W,H),Image.LANCZOS)

ROLES={
 'mughal':dict(skin=hx('#c68a5e'),headgear='pagri',hat='#f4ecd8',band='#b01e2f',jewel='#d1122b',beard='#2b2018',mustache='#2b2018',hair=None,
   coat='#f2ead8',robe='#f2ead8',hem='#e0b030',long_robe=True,sleeve='#f2ead8',sash='#b01e2f',necklace='#e0b030',shoes='#7a3b1d',legs='#f2ead8',coat_open='#e7d9b9',prop=None),
 'british_king':dict(skin=hx('#f0c8a8'),headgear='crown',wig='#eeeae2',ermine='#fbf9f4',gold='#e6b422',velvet='#9a0f24',hair=None,
   coat='#c9a227',sleeve='#c9a227',legs='#f6f3ec',shoes='#1a1410',mantle=dict(col='#9a0f24',trim='#fbf9f4'),collar=dict(col='#fbf9f4'),ribbon='#1b4fa0',prop='sceptre',sash=None,brow='#9d9a93'),
 'farmer':dict(skin=hx('#a8693f'),headgear='farmer_pagri',hat='#f3efe2',mustache='#3b2a20',coat='#efe9d8',sleeve='#efe9d8',legs='#f6f3e8',shoes='#6b4a2a',prop='hoe',torso_w=60),
 'doctor':dict(skin=hx('#d9a47a'),hair='#1c1512',fringe=True,hair_back='#1c1512',glasses=True,coat='#f7f9fb',sleeve='#f7f9fb',legs='#2f5d73',shoes='#2b2b2b',stetho=True,prop='clipboard',coat_open='#3a8fa8'),
}
if __name__=='__main__':
    import sys
    sheet=Image.new('RGB',(W*4,H),(226,208,170))
    for i,k in enumerate(ROLES): 
        im=draw(ROLES[k],0.2); sheet.paste(im,(i*W,0),im)
    sheet.save('/home/user/c2/sheet.png')
