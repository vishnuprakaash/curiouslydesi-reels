import bpy,math
KK=__import__("os").environ.get("KAYKIT","/tmp/kaykit")+"/addons/kaykit_character_pack_adventures/Characters/gltf/"
def reset(): bpy.ops.wm.read_factory_settings(use_empty=True)
def load(name):
    before=set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=KK+name+".glb")
    new=[o for o in bpy.data.objects if o not in before]
    arm=[o for o in new if o.type=='ARMATURE'][0]
    return arm,[o for o in new if o.type=='MESH']
def setup(w=540,h=960,samples=8,cam=(0,-5.2,1.0),lens=50,bg=(.6,.65,.75,1),sun=3):
    sc=bpy.context.scene
    sc.render.engine='CYCLES'; sc.cycles.samples=samples; sc.cycles.use_denoising=True
    sc.render.resolution_x=w; sc.render.resolution_y=h
    wd=bpy.data.worlds.new("w"); sc.world=wd; wd.use_nodes=True; wd.node_tree.nodes['Background'].inputs[0].default_value=bg
    c=bpy.data.objects.new("c",bpy.data.cameras.new("c")); sc.collection.objects.link(c); sc.camera=c
    c.location=cam; c.rotation_euler=(math.radians(90),0,0); c.data.lens=lens
    l=bpy.data.objects.new("l",bpy.data.lights.new("l",'SUN')); sc.collection.objects.link(l)
    l.rotation_euler=(math.radians(50),0,math.radians(-25)); l.data.energy=sun
    return sc,c
