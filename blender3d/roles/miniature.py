"""Miniature use: small walking figures inside a scene (diorama look: high camera, shallow DoF, tilt-shift feel).
python miniature.py <mughal|british_king> <first> <last>   (env KAYKIT, OUT)"""
import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from costumes import *
role,f0,f1=sys.argv[-3],int(sys.argv[-2]),int(sys.argv[-1])
reset(); arm,ms=load('Rogue'); hide_gear(ms)
sc,c=setup(samples=10,cam=(0,-17,8.5),lens=50,bg=(.62,.75,.9,1) if role=='mughal' else (.55,.62,.72,1),sun=3.2)
globals()[role](arm,ms)
S=0.55; arm.scale=(S,S,S)
a=play(arm,'Walking_A'); fs,fe=a.frame_range
# look-at target
tg=bpy.data.objects.new("t",None); sc.collection.objects.link(tg); tg.location=(0,1.5,2.4)
tc=c.constraints.new('TRACK_TO'); tc.target=tg; tc.track_axis='TRACK_NEGATIVE_Z'; tc.up_axis='UP_Y'
c.data.dof.use_dof=True; c.data.dof.focus_object=tg; c.data.dof.aperture_fstop=2.0
sand=mat('#d8c08e',0.95); stone=mat('#e9dcc0',0.7); gold=mat('#e0b030',0.3,1.0)
bpy.ops.mesh.primitive_plane_add(size=60); pl=bpy.context.object; pl.data.materials.append(mat('#8fae6a' if role=='british_king' else '#d2b27a',0.95))
if role=='mughal':   # tomb: plinth, big dome, minarets, arch gate (Taj-like, generic Mughal)
    box(stone,(0,5,0.5),(7,5,1),"plinth"); box(stone,(0,5,2.2),(4,3.4,2.4),"hall")
    d=sphere(stone,(0,5,5.0),(1.9,1.9,2.2),"dome"); sphere(gold,(0,5,7.3),(0.12,0.12,0.5),"finial")
    for sx in (-1,1):
        cone(stone,(sx*3.5,5,3.0),0.28,0.28,6,"minaret",seg=20); sphere(stone,(sx*3.5,5,6.2),(0.4,0.4,0.5),"mincap")
        sphere(stone,(sx*1.9,5,4.0),(0.7,0.7,0.8),"minidome")
    box(mat('#14202e',0.9),(0,3.28,1.9),(1.3,0.05,1.9),"door")
    torus(gold,(0,3.25,2.6),0.65,0.06,"arch",rot=(math.radians(90),0,0))
    for i in range(-3,4): cone(mat('#2a6fa8',0.5),(i*0.9,-2+0*i,0.05),0.12,0.12,0.1,"tile",seg=6)
else:                # Georgian palace front + clock tower + gate
    box(mat('#c9b48a',0.85),(0,5,2.0),(9,3,4),"palace")
    box(mat('#c9b48a',0.85),(0,5,3.6),(2.2,2.2,7.2),"tower"); cone(mat('#2d4a5a',0.7),(0,5,8.2),1.4,0.0,2.6,"spire",seg=4,rot=(0,0,math.radians(45)))
    cl=cone(mat('#f6f1e0',0.6),(0,3.88,6.0),0.7,0.7,0.1,"clock",seg=32,rot=(math.radians(90),0,0))
    for x in range(-3,4):
        for z in (1.3,3.0):
            if abs(x)>0: box(mat('#f2f0e8',0.5),(x*1.15,3.49,z),(0.55,0.05,1.0),"win")
    for sx in (-1,1): cone(mat('#7a1020',0.8),(sx*2.2,-0.8,0.9),0.18,0.18,1.8,"post",seg=12)
OUT=os.environ.get('OUT','/tmp/roles_out'); os.makedirs(f'{OUT}/m_{role}',exist_ok=True)
sc.render.threads_mode='FIXED'; sc.render.threads=2
n=f1-f0+1
for i in range(n):
    t=fs+2.0*i; tt=(t-fs)%(fe-fs)
    sc.frame_set(int(tt),subframe=tt-int(tt))
    arm.location=(0.9*math.sin(i/n*3.14159*0.9-0.4),0.5-(i/n)*4.0,0)   # walks out of the building toward the camera
    arm.rotation_mode='XYZ'; arm.rotation_euler=(0,0,0)   # faces the camera (-Y), walking out of the building
    sc.render.filepath=f'{OUT}/m_{role}/f{f0+i:03d}.png'; bpy.ops.render.render(write_still=True)
