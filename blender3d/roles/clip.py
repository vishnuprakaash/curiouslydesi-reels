import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from costumes import *
role,anim,f0,f1=sys.argv[-4],sys.argv[-3],int(sys.argv[-2]),int(sys.argv[-1])
reset(); arm,ms=load('Rogue'); hide_gear(ms)
sc,c=setup(samples=10,cam=(0,-4.5,1.35),lens=50,bg=(.07,.05,.05,1) if role=='mughal' else (.05,.07,.13,1),sun=2.5)
globals()[role](arm,ms)
a=play(arm,anim); fs,fe=a.frame_range; print("range",fs,fe)
# floor + backdrop
bpy.ops.mesh.primitive_plane_add(size=40); fl=bpy.context.object; fl.data.materials.append(mat('#7a1f1f' if role=='mughal' else '#7a1020',0.9))
bg=box(mat('#d9a066' if role=='mughal' else '#1c2f66',0.9),(0,4,3),(24,0.3,10),"wall")
# pillars / arches
for sx in (-1,1):
    cone(mat('#e8d9b5' if role=='mughal' else '#c9a227',0.6),(sx*3.0,2.5,2.5),0.35,0.35,5,"pillar",seg=24)
if role=='mughal':
    torus(mat('#e8d9b5',0.6),(0,2.4,1.2),2.0,0.28,"arch",rot=(math.radians(90),0,0),scale=(1,1,1.4))
    torus(mat('#e0b030',0.3,1.0),(0,2.2,1.2),1.75,0.07,"archgold",rot=(math.radians(90),0,0),scale=(1,1,1.4))
sc.render.resolution_percentage=100; sc.render.threads_mode='FIXED'; sc.render.threads=2
fr=f1-f0+1
OUT=os.environ.get('OUT','/tmp/roles_out'); os.makedirs(f'{OUT}/{role}',exist_ok=True)
for i in range(fr):
    t=min(fs+2.0*i,fe)
    sc.frame_set(int(t),subframe=t-int(t))
    sc.render.filepath=f'{OUT}/{role}/f{f0+i:03d}.png'; bpy.ops.render.render(write_still=True)
