"""Role costume kit on the KayKit Adventurers rig (CC0). Pieces are procedural meshes parented to bones.
Rig rest pose is a T-pose, +Z up, character faces -Y, head spans z 1.17..2.19."""
import bpy,bmesh,math,sys
from mathutils import Vector,Matrix
from stage import *
from PIL import Image

def rgb(h): h=h.lstrip('#'); return tuple(int(h[i:i+2],16)/255 for i in (0,2,4))
_mats={}
def mat(color,rough=0.55,metal=0.0,emit=0):
    k=(color,rough,metal,emit)
    if k in _mats: return _mats[k]
    m=bpy.data.materials.new("m"); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*rgb(color),1); b.inputs['Roughness'].default_value=rough; b.inputs['Metallic'].default_value=metal
    _mats[k]=m; return m

def _obj(name,bm,m,loc,rot=(0,0,0),scale=(1,1,1)):
    me=bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth=True
    o=bpy.data.objects.new(name,me); bpy.context.scene.collection.objects.link(o)
    o.location=loc; o.rotation_euler=rot; o.scale=scale; o.data.materials.append(m); return o
def sphere(m,loc,r=(1,1,1),name="sph",seg=20):
    bm=bmesh.new(); bmesh.ops.create_uvsphere(bm,u_segments=seg,v_segments=seg//2,radius=1); return _obj(name,bm,m,loc,scale=r)
def cone(m,loc,r1,r2,h,name="cone",seg=32,rot=(0,0,0),cap=True,back=False):
    bm=bmesh.new(); bmesh.ops.create_cone(bm,cap_ends=cap,segments=seg,radius1=r1,radius2=r2,depth=h)
    if back:  # open at the front (-Y): a drape, not a bucket
        bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.calc_center_median().y<-0.12],context='FACES')
    return _obj(name,bm,m,loc,rot)
def torus(m,loc,R,r,name="torus",rot=(0,0,0),scale=(1,1,1),ms=40,mn=12):
    bm=bmesh.new()
    import math
    verts=[]
    for i in range(ms):
        a=2*math.pi*i/ms
        ring=[]
        for j in range(mn):
            t=2*math.pi*j/mn; ring.append(bm.verts.new(((R+r*math.cos(t))*math.cos(a),(R+r*math.cos(t))*math.sin(a),r*math.sin(t))))
        verts.append(ring)
    for i in range(ms):
        for j in range(mn):
            bm.faces.new((verts[i][j],verts[i][(j+1)%mn],verts[(i+1)%ms][(j+1)%mn],verts[(i+1)%ms][j]))
    return _obj(name,bm,m,loc,rot,scale)
def box(m,loc,size,name="box",rot=(0,0,0)):
    bm=bmesh.new(); bmesh.ops.create_cube(bm,size=1); return _obj(name,bm,m,loc,rot,size)

def attach(arm,bone,obj):
    """parent obj to a bone keeping its world placement (arm must be in rest pose)"""
    bpy.context.view_layer.update()
    obj.parent=arm; obj.parent_type='BONE'; obj.parent_bone=bone
    b=arm.data.bones[bone]
    obj.matrix_parent_inverse=(arm.matrix_world@b.matrix_local@Matrix.Translation((0,b.length,0))).inverted()

PAL_ROGUE=dict(skin=0,hair=1,belt=5,tunic=8,scarf=9,pants=15,boots=19)
def recolor(arm,meshes,name,colors,out):
    """KayKit uses one 8x4 swatch atlas (128x256 px each); repaint swatches per role and swap the image in."""
    src=KK.replace('gltf/','')+"../Textures/%s_texture.png"%name.lower()
    im=Image.open(src).convert('RGB')
    for k,c in colors.items():
        i=PAL_ROGUE[k]; r,cc=divmod(i,8); col=tuple(int(x*255) for x in rgb(c))
        for y in range(r*256,r*256+256):
            for x in range(cc*128,cc*128+128): im.putpixel((x,y),col)
    im.save(out); img=bpy.data.images.load(out)
    for o in meshes:
        for m in o.data.materials:
            for n in m.node_tree.nodes:
                if n.type=='TEX_IMAGE': n.image=img

def hide_gear(meshes,keep=('Body','Head','ArmLeft','ArmRight','LegLeft','LegRight')):
    for o in meshes:
        if not any(o.name.endswith(k) for k in keep): o.hide_render=True; o.hide_viewport=True

def play(arm,action,start=1):
    a=bpy.data.actions[action]; ad=arm.animation_data_create(); ad.action=a
    if a.slots: ad.action_slot=a.slots[0]
    return a
