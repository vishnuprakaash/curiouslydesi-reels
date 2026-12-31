from roles import *
import random

def mughal(arm,ms):
    recolor(arm,ms,'Rogue',dict(skin='#c68a5e',hair='#2b1d14',tunic='#f2ead8',scarf='#e8dcc0',pants='#f2ead8',boots='#7a3b1d',belt='#b01e2f'),'/tmp/tex_mughal.png')
    gold=mat('#e0b030',0.25,1.0); cream=mat('#f6efdd',0.8); red=mat('#a8182a',0.6); green=mat('#0f7a4a',0.3,0.2); dk=mat('#1d1713',0.9); white=mat('#f4f1ea',0.9)
    ruby=mat('#d1122b',0.1,0.0)
    # turban: layered wraps + gold band + jewel + plume
    for z,R,rr,col in [(1.80,0.57,0.10,cream),(1.91,0.58,0.09,red),(2.01,0.56,0.10,cream)]:
        w=torus(col,(0,0.02,z),R,rr,"wrap",rot=(math.radians(5),0,0),scale=(1,1.0,1)); attach(arm,'head',w)
    t=sphere(cream,(0,0.04,2.14),(0.57,0.56,0.40),"turban"); attach(arm,'head',t)
    t2=sphere(cream,(-0.06,0.05,2.38),(0.36,0.36,0.26),"turban_top"); attach(arm,'head',t2)
    band=torus(gold,(0,0.02,1.86),0.60,0.03,"band",rot=(math.radians(5),0,0)); attach(arm,'head',band)
    j=sphere(ruby,(0,-0.61,1.93),(0.1,0.06,0.13),"jewel"); attach(arm,'head',j)
    jf=torus(gold,(0,-0.64,1.93),0.13,0.025,"jewelframe",rot=(math.radians(90),0,0)); attach(arm,'head',jf)
    for k in range(5):
        p=cone(white if k%2==0 else dk,(0.04*k-0.08,-0.64-0.03*k,2.15+0.05*k),0.03,0.002,0.45,"plume%d"%k,seg=8,rot=(math.radians(-20),math.radians(-10+5*k),0)); attach(arm,'head',p)
    # beard + moustache (Shah Jahan style: neat dark beard, curled moustache)
    b=sphere(dk,(0,-0.37,1.27),(0.22,0.12,0.2),"beard"); attach(arm,'head',b)
    b2=cone(dk,(0,-0.40,1.06),0.15,0.0,0.30,"beard_tip",seg=12,rot=(math.pi,0,0)); b2.scale=(1,0.6,1); attach(arm,'head',b2)
    for sx in (-1,1):
        m_=sphere(dk,(sx*0.14,-0.49,1.40),(0.17,0.045,0.05),"mus"); m_.rotation_euler=(0,sx*math.radians(-16),0); attach(arm,'head',m_)
    # jama: long ivory robe skirt + red/gold sash + gold necklace + pearl strand
    sk=cone(cream,(0,0,0.55),0.62,0.40,0.80,"jama_skirt",seg=36,cap=False); attach(arm,'hips',sk)
    hem=torus(gold,(0,0,0.16),0.62,0.03,"hem",ms=48); attach(arm,'hips',hem)
    sash=torus(red,(0,0,0.82),0.44,0.09,"sash",scale=(1,0.85,0.55)); attach(arm,'spine',sash)
    sk2=cone(red,(0.28,-0.3,0.72),0.06,0.04,0.55,"sash_tail",seg=10,rot=(math.radians(8),0,math.radians(10))); sk2.scale=(1.6,0.5,1); attach(arm,'hips',sk2)
    for r_,col in [(0.3,gold),(0.36,mat('#f8f4ec',0.2,0.0))]:
        n=torus(col,(0,-0.06,1.17-r_*0.2),r_,0.04,"neck",scale=(1,0.8,1.2)); attach(arm,'chest',n)
    pend=sphere(green,(0,-0.33,0.93),(0.07,0.05,0.09),"pendant"); attach(arm,'chest',pend)
    # emerald-trimmed jama collar line
    col=torus(gold,(0,0,1.15),0.29,0.03,"collar"); attach(arm,'chest',col)
    # bracelets
    for sx,bone in ((1,'lowerarm.l'),(-1,'lowerarm.r')):
        br=torus(gold,(sx*0.7,0,1.11),0.07,0.025,"bracelet",rot=(0,math.radians(90),0)); attach(arm,bone,br)
    # shoulder sash/dupatta stripe
    return dict(anim=['Unarmed_Idle','Interact','Cheer'])

def british_king(arm,ms):
    recolor(arm,ms,'Rogue',dict(skin='#f0c8a8',hair='#e9e6df',tunic='#c9a227',scarf='#c9a227',pants='#f6f3ec',boots='#17110d',belt='#6b1020'),'/tmp/tex_brit.png')
    gold=mat('#e6b422',0.22,1.0); redv=mat('#9a0f24',0.85); ermine=mat('#fbf9f4',0.95); black=mat('#111111',0.9); wig=mat('#efece6',0.95)
    # wig: Georgian curls
    w=sphere(wig,(0,0.12,1.98),(0.62,0.6,0.42),"wig"); attach(arm,'head',w)
    for sx in (-1,1):
        for k,z in enumerate((1.80,1.64,1.50)):
            c=sphere(wig,(sx*(0.60-0.01*k),0.0,z),(0.12,0.14,0.11),"curl"); attach(arm,'head',c)
    bow=box(black,(0,0.62,1.62),(0.12,0.05,0.14),"bow"); attach(arm,'head',bow)
    # crown: gold band, ermine brim, arches, red cap, orb+cross
    br=cone(ermine,(0,0.0,2.13),0.52,0.50,0.13,"brim",seg=40,cap=False); attach(arm,'head',br)
    r1=torus(ermine,(0,0.0,2.13),0.51,0.055,"brimrim"); attach(arm,'head',r1)
    random.seed(4)
    for i in range(10):
        a=i*math.tau/10; s=sphere(black,(0.57*math.cos(a),0.57*math.sin(a),2.13),(0.025,0.025,0.04),"spot"); attach(arm,'head',s)
    band=cone(gold,(0,0.0,2.24),0.50,0.47,0.14,"crownband",seg=40,cap=False); attach(arm,'head',band)
    for i in range(8):
        a=i*math.tau/8; fl=cone(gold,(0.48*math.cos(a),0.48*math.sin(a),2.35),0.06,0.0,0.14,"fleuron",seg=4); attach(arm,'head',fl)
        g=sphere(mat('#c21030' if i%2 else '#1d6fb5',0.1),(0.495*math.cos(a),0.495*math.sin(a),2.24),(0.04,0.04,0.04),"gem"); attach(arm,'head',g)
    cap=sphere(redv,(0,0,2.33),(0.42,0.42,0.28),"velvet"); attach(arm,'head',cap)
    for rot in (0,math.pi/2):
        ar=torus(gold,(0,0,2.32),0.44,0.03,"arch",rot=(math.radians(90),0,rot),ms=40); 
        # keep only upper half by scaling z and clipping later: simple full ring sunk partly in cap
        ar.scale=(1,1,0.7); attach(arm,'head',ar)
    orb=sphere(gold,(0,0,2.66),(0.07,0.07,0.07),"orb"); attach(arm,'head',orb)
    cx=box(gold,(0,0,2.78),(0.04,0.04,0.14),"cross_v"); attach(arm,'head',cx)
    ch=box(gold,(0,0,2.80),(0.11,0.04,0.04),"cross_h"); attach(arm,'head',ch)
    # coronation robe: crimson mantle + ermine collar + gold trim
    mantle=cone(redv,(0,0.0,0.62),0.50,0.78,1.18,"mantle",seg=40,cap=False,back=True); mantle.scale=(1,0.75,1); attach(arm,'chest',mantle)
    coll=torus(ermine,(0,0.0,1.14),0.36,0.12,"ermine_collar",scale=(1,0.9,1)); attach(arm,'chest',coll)
    for i in range(14):
        a=i*math.tau/14+0.2; s=sphere(black,(0.38*math.cos(a),0.34*math.sin(a),1.18),(0.025,0.025,0.025),"spot"); attach(arm,'chest',s)
    trim=cone(ermine,(0,0.0,0.05),0.79,0.80,0.10,"mantle_trim",seg=40,cap=False,back=True); trim.scale=(1,0.75,1); attach(arm,'hips',trim)
    # sash, medal (Order ribbon), sceptre in the right hand
    sash=torus(mat('#1b4fa0',0.5),(0,0,0.9),0.43,0.06,"ribbon",rot=(math.radians(25),math.radians(40),0),scale=(1,0.9,1)); attach(arm,'spine',sash)
    star=sphere(gold,(0.18,-0.35,0.9),(0.1,0.03,0.1),"star"); attach(arm,'chest',star)
    sc=cone(gold,(-0.88,-0.40,1.05),0.03,0.03,1.0,"sceptre",seg=10,rot=(math.radians(90),0,0)); attach(arm,'handslot.r',sc)
    sb=sphere(gold,(-0.88,-0.95,1.05),(0.09,0.09,0.09),"sceptre_orb"); attach(arm,'handslot.r',sb)
    return dict(anim=['Unarmed_Idle','Interact','Cheer'])
