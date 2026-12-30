import json,sys
d=json.load(open(sys.argv[1]))
print(type(d).__name__, list(d.keys()) if isinstance(d,dict) else len(d))
if isinstance(d,dict):
    for k,v in d.items():
        print(k, type(v).__name__, (len(v) if hasattr(v,'__len__') else v))
        if isinstance(v,list): print(json.dumps(v[:2])[:600]); print(json.dumps(v[-3:])[:900])
