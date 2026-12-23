"""Inventory the project's placed scene-query meshes per Genesis data layer."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import numpy as np
from world import HERE,ROOT,actors,Asset,exports,desc,i32,response_mask
from mesh_cache import rot_matrix
from scipy.spatial.transform import Rotation

def read_one(info):
    fn,_,bound,hint,*_=info
    data=(actors/fn).read_bytes()
    a=Asset(data)
    t=desc(data)[1]
    areas=[k.split('/')[-1].removeprefix('Overworld') for k in a.names if '/DataLayers/Overworld' in k]
    if len(areas)!=1:return 'layer'
    if a.parse('bActorEnableCollision','Bool') is False or a.parse('bIsEditorOnlyActor','Bool') is True:return 'inactive'
    parts=[]
    for _,name,k,_,s,e in exports(a):
        if k!='StaticMeshComponent':continue
        mesh=(a.parse('StaticMesh','Object',s,e) or '').split('.')[0]
        if not mesh.startswith('/Game/'):continue
        if name!='StaticMeshComponent0':return 'additional'
        p=a.field('CollisionEnabled','ByteProperty',s,e)
        enable=a.read_name(p+49) if p>=0 and i32(data,p+44)==8 else '-'
        profile=a.parse('CollisionProfileName','Name',s,e,'-')
        inherit=a.parse('bUseDefaultCollision','Bool',s,e)
        coords=a.parse('RelativeLocation','Struct',s,e,[0,0,0])
        angles=a.parse('RelativeRotation','Struct',s,e,[0,0,0])
        scale=a.parse('RelativeScale3D','Struct',s,e,[1,1,1])
        if max(abs(np.array(coords)-t[4:7]))>.1 or max(abs(np.array(scale)-t[7:10]))>.001 or np.max(abs(rot_matrix(angles)-Rotation.from_quat(t[:4]).as_matrix()))>.0001:
            return 'mismatched transform'
        parts.append([areas[0],mesh,profile,enable,inherit,t[:10],bound,fn,response_mask(a,s,e)])
    if len(parts)!=1:return 'mesh'
    return parts[0]

def process(info):
    try:return read_one(info)
    except (ValueError,AssertionError,IndexError) as e:return type(e).__name__

def collect():
    refs=json.loads((HERE/'actors.tmp').read_text('utf8'))
    source=[r for r in refs if r[1]=='StaticMeshActor']
    with ThreadPoolExecutor(6) as pool:
        rows=list(pool.map(process,source))
    items=[r for r in rows if not isinstance(r,str)]
    summary=Counter(r for r in rows if isinstance(r,str))
    print(len(source),len(items),summary)
    print(Counter((r[2],r[3],r[4]) for r in items).most_common(16))
    print('sources',len(set(r[1] for r in items)),Counter(r[0] for r in items))
    (HERE/'static-index.tmp').write_text(json.dumps(items,separators=(',',':')),'utf-8')
    (HERE/'static-skip.tmp').write_text(json.dumps(summary),'utf8')

if __name__=='__main__':collect()
