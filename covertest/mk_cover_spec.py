import json,sys
s=json.load(open('blender3d/hsr_fastcut.json'))
b=s['blender']
keep=[]
for p in b['props']:
    if p['id'] in ('via','t1','cow','fields1','fields2','house','river','chai','uncle','road'):
        p=dict(p)
        for k in ('show','hide','move','walk','walls_at'): p.pop(k,None)
        keep.append(p)
for p in keep:
    if p['id']=='t1': p['pos']=[0,0]
    if p['id']=='cow': p['pos']=[-22,-13]; p['scale']=2.4; p['rot']=-60
    if p['id']=='via': p.pop('walls_at',None)
b['props']=keep
b.pop('pins',None)
b['keep_clear']=[[-30,-30,34],[-5,-25,28]]
opts=json.load(open('/home/user/cov/shots.json'))
b['shots']=[{"at":{"line":i},"cam":"fly","points":[o['loc'],o['loc']],"target":o['target'],"subject":"t1","plan":{}} for i,o in enumerate(opts)]
json.dump(s,open('/home/user/cov/spec.json','w'))
json.dump({"duration":3*len(opts),"lines":[{"text":"x","spoken":"x","start":3*i,"end":3*i+3,"words":[]} for i in range(len(opts))]},open('/home/user/cov/work/timing.json','w'))
