import bpy, math, sys, os, random
from mathutils import Vector, Euler
argv = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
OUT = argv[0]; F0=int(argv[1]); F1=int(argv[2]); SAMPLES=int(argv[3]); RES=int(argv[4]) if len(argv)>4 else 540
FPS=12
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.render.engine='CYCLES'; sc.cycles.device='CPU'; sc.cycles.samples=SAMPLES
sc.cycles.use_denoising=True; sc.cycles.max_bounces=4
sc.render.resolution_x=RES; sc.render.resolution_y=int(RES*16/9); sc.render.fps=FPS
sc.frame_start=1; sc.frame_end=72
sc.view_settings.view_transform='AgX'; sc.view_settings.look='AgX - Medium High Contrast'
def mat(name,col,rough=0.6,metal=0,emit=0):
    m=bpy.data.materials.new(name); m.use_nodes=True
    b=m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*col,1); b.inputs['Roughness'].default_value=rough; b.inputs['Metallic'].default_value=metal
    if emit:
        b.inputs['Emission Color'].default_value=(*col,1); b.inputs['Emission Strength'].default_value=emit
    # subtle noise bump for plaster feel
    n=m.node_tree.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value=60; n.inputs['Detail'].default_value=8
    bp=m.node_tree.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value=0.08
    m.node_tree.links.new(n.outputs['Fac'],bp.inputs['Height']); m.node_tree.links.new(bp.outputs['Normal'],b.inputs['Normal'])
    return m
def box(name,loc,size,m):
    bpy.ops.mesh.primitive_cube_add(location=loc); o=bpy.context.object; o.name=name
    o.scale=(size[0]/2,size[1]/2,size[2]/2); o.data.materials.append(m)
    bpy.ops.object.transform_apply(scale=True); return o
def cyl(name,loc,r,h,m):
    bpy.ops.mesh.primitive_cylinder_add(location=loc,radius=r,depth=h,vertices=48); o=bpy.context.object; o.name=name; o.data.materials.append(m)
    bpy.ops.object.shade_smooth(); return o
wall=mat('wall',(0.34,0.50,0.18),0.9)
floor=mat('floor',(0.16,0.025,0.025),0.3)
roofm=mat('roof',(0.30,0.10,0.06),0.8)
dark=mat('granite',(0.03,0.03,0.03),0.25)
steel=mat('steel',(0.6,0.6,0.62),0.3,1.0)
conc=mat('conc',(0.6,0.58,0.52),0.9)
red=mat('lpg',(0.5,0.06,0.04),0.4,0.3)
wood=mat('wood',(0.45,0.26,0.12),0.6)
gframe=mat('frame',(0.04,0.18,0.07),0.6)
# room: x -2.2..2.2 (width), y 0..4.4 (depth, camera at y negative looking +y), z 0..3
box('floor',(0,2.2,-0.05),(4.4,4.4,0.1),floor)
box('back',(0,4.45,1.5),(4.4,0.1,3),wall)
box('left',(-2.25,2.2,1.5),(0.1,4.4,3),wall)
box('right',(2.25,2.2,1.5),(0.1,4.4,3),wall)
box('roof',(0,2.2,3.05),(4.4,4.4,0.1),roofm)
for i in range(5): box('rafter%d'%i,(-1.8+0.9*i,2.2,2.93),(0.08,4.4,0.14),mat('raf%d'%i,(0.05,0.02,0.01),0.7))
# window on left wall with bars and sunset glow
box('winglass',(-2.17,2.6,1.7),(0.02,1.0,1.1),mat('sky',(1.0,0.45,0.18),1,0,emit=6))
for i in range(5): box('bar%d'%i,(-2.12,2.6,1.2+0.22*i),(0.04,1.1,0.03),gframe)
box('wf_t',(-2.13,2.6,2.28),(0.1,1.2,0.07),gframe); box('wf_b',(-2.13,2.6,1.12),(0.1,1.2,0.07),gframe)
box('wf_l',(-2.13,2.05,1.7),(0.1,0.07,1.2),gframe); box('wf_r',(-2.13,3.15,1.7),(0.1,0.07,1.2),gframe)
# counter along back wall: slab + concrete legs + stove + cylinder
box('slab',(-0.1,4.05,0.9),(3.4,0.7,0.06),dark)
for x in (-1.7,-0.1,1.5): box('leg',(x,4.05,0.44),(0.22,0.66,0.88),conc)
box('shelfunder',(-0.9,4.05,0.35),(1.4,0.6,0.04),wood)
for x in (-1.1,-0.7): cyl('pot',(x,4.05,0.45),0.17,0.28,steel)
box('stove',(0.8,4.05,0.97),(0.7,0.42,0.08),steel)
for x in (0.65,0.95): cyl('burner',(x,4.05,1.02),0.07,0.03,dark)
cyl('lpg',(1.95,4.1,0.4),0.19,0.8,red)
box('board',(-0.9,4.05,0.95),(0.6,0.38,0.04),wood)
# plate rack on back wall
for z in (1.5,1.9): box('shelf',(-1.0,4.38,z),(0.9,0.2,0.03),steel)
for i in range(4): cyl('plate',(-1.2+0.12*i,4.33,1.62),0.19,0.015,steel).rotation_euler=(math.radians(80),0,0)
# door on right wall, frame
box('door_f',(2.15,3.2,1.1),(0.15,1.0,2.2),gframe)
# tube light
box('tube',(0.2,3.5,2.85),(1.2,0.09,0.05),mat('tube',(1,0.95,0.7),1,0,emit=25))
# character
bpy.ops.import_scene.gltf(filepath='/tmp/Michelle.glb')
for o in list(bpy.data.objects):
    if o.name=='Icosphere': bpy.data.objects.remove(o)
arm=bpy.data.objects['Character']; body=bpy.data.objects['Ch03']
for a in list(bpy.data.actions): bpy.data.actions.remove(a)
arm.animation_data_clear()
arm.location=(-0.9,3.35,0); arm.rotation_euler=(0,0,math.radians(180))  # facing -y?? adjust below
# saree-ish/nightie colour on body
bm=body.material_slots[0].material; bm.use_nodes=True
bsdf=bm.node_tree.nodes['Principled BSDF']
# warm skin, maroon dress via vertex height mask: simple approach: tint whole base colour map multiply
tex=[n for n in bm.node_tree.nodes if n.type=='TEX_IMAGE']
if tex:
    mix=bm.node_tree.nodes.new('ShaderNodeMix'); mix.data_type='RGBA'; mix.blend_type='MULTIPLY'
    mix.inputs['Factor'].default_value=0.0
# lights
bpy.ops.object.light_add(type='AREA',location=(0.2,3.2,2.7)); L=bpy.context.object; L.data.energy=250; L.data.size=1.2; L.data.shape='RECTANGLE'; L.data.size_y=0.2
L.data.color=(1,0.95,0.75)
bpy.ops.object.light_add(type='AREA',location=(-1.9,2.6,1.7)); W=bpy.context.object; W.data.energy=200; W.data.size=1.0; W.data.color=(1,0.5,0.25)
W.rotation_euler=(0,math.radians(90),0)
bpy.ops.object.light_add(type='AREA',location=(0,0.3,2.4)); K=bpy.context.object; K.data.energy=60; K.data.size=3; K.rotation_euler=(math.radians(35),0,0); K.data.color=(1,0.9,0.8)
sc.world=bpy.data.worlds.new('w'); sc.world.use_nodes=True; sc.world.node_tree.nodes['Background'].inputs['Color'].default_value=(0.05,0.04,0.04,1)
# camera
bpy.ops.object.camera_add(location=(1.5,1.9,1.3)); cam=bpy.context.object; sc.camera=cam
cam.data.lens=30; cam.data.dof.use_dof=True; cam.data.dof.aperture_fstop=4.0
tgt=bpy.data.objects.new('t',None); sc.collection.objects.link(tgt); tgt.location=(-0.85,3.5,1.15)
cam.data.dof.focus_object=tgt
tc=cam.constraints.new('TRACK_TO'); tc.target=tgt; tc.track_axis='TRACK_NEGATIVE_Z'; tc.up_axis='UP_Y'
# acting: pose bones
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'acting.py')).read())
sc.render.image_settings.file_format='PNG'
os.makedirs(OUT,exist_ok=True)
for f in range(F0,F1+1):
    sc.frame_set(f); act((f-1)/FPS); sc.render.filepath=f'{OUT}/f{f:04d}.png'; bpy.ops.render.render(write_still=True)
