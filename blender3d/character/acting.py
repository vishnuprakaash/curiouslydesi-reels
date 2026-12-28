from mathutils import Matrix, Vector
import math
arm.location=(-0.9,3.45,0); from mathutils import Quaternion
FACE=140
arm.rotation_quaternion=Quaternion((0,0,1),math.radians(FACE))@Quaternion((1,0,0),math.radians(90))
for b in arm.pose.bones: b.rotation_mode='QUATERNION'
def reset():
    for b in arm.pose.bones: b.rotation_quaternion=(1,0,0,0)
    bpy.context.view_layer.update()
def PB(n): return arm.pose.bones['mixamorig:'+n]
CHILD={'Spine':'Spine1','Spine2':'Neck','Neck':'Head','Head':'HeadTop_End','RightArm':'RightForeArm','RightForeArm':'RightHand','LeftArm':'LeftForeArm','LeftForeArm':'LeftHand'}
def aim(n,target_w):
    pb=PB(n); inv=arm.matrix_world.inverted()
    t=inv@Vector(target_w); head=pb.head.copy(); ch=CHILD[n]; d=(PB(ch).head-pb.head).normalized(); w=(t-head).normalized()
    R=d.rotation_difference(w).to_matrix().to_4x4()
    T=Matrix.Translation(head); pb.matrix=T@R@T.inverted()@pb.matrix
    bpy.context.view_layer.update()
def ease(x): x=max(0,min(1,x)); return x*x*(3-2*x)
def lerp(a,b,k): return tuple(a[i]+(b[i]-a[i])*k for i in range(3))
def W(p): return arm.matrix_world@Vector(p)
def act(t):
    # t seconds 0..6. phase A (0-3.2s): chopping, lean forward. phase B (3.2-6): straighten, hand to lower back, look at camera
    reset()
    k=ease((t-3.0)/0.9)          # 0 chopping -> 1 straighten
    sway=math.sin(t*2.0)*0.01
    base=arm.location
    hip=Vector(base)+Vector((0,0,0.95))
    # spine lean: aim spine toward point forward/up
    lean=0.07*(1-k)+0.02*k
    aim('Spine',(base.x+sway,base.y+lean,1.25)); 
    aim('Spine2',(base.x+sway,base.y+lean*1.1,1.55))
    aim('Neck',(base.x,base.y+lean*0.9,1.72))
    # head: looks at board then turns toward camera
    look_board=(base.x-0.05,base.y+0.55,1.25); look_cam=(1.5,1.9,1.5)
    hd=lerp(look_board,look_cam,ease((t-3.9)/0.8))
    aim('Head',hd)
    # right hand chops: knife hand moves up/down at ~3Hz during phase A, rests on back in B
    ch=math.sin(t*6.5*math.pi/2)*0.5+0.5
    chop=(base.x+0.18,base.y+0.42,1.0+0.1*ch) if t<3.0 else None
    back=(base.x+0.12,base.y-0.17,1.02)       # R hand to lower back
    rh_pos=lerp((base.x+0.18,base.y+0.42,1.0+0.1*ch),back,k)
    relb_chop=(base.x+0.30,base.y+0.12,1.12); relb_back=(base.x+0.33,base.y-0.05,1.15)
    aim('RightArm',lerp(relb_chop,relb_back,k)); aim('RightForeArm',rh_pos)
    # left hand holds food on board then rests on counter edge / hip
    lh_hold=(base.x-0.22,base.y+0.42,0.99); lh_hip=(base.x-0.20,base.y-0.02,0.98)
    lh=lerp(lh_hold,lh_hip,k)
    lelb_hold=(base.x-0.28,base.y+0.12,1.10); lelb_hip=(base.x-0.36,base.y-0.02,1.12)
    aim('LeftArm',lerp(lelb_hold,lelb_hip,k)); aim('LeftForeArm',lh)
