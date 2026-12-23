"""Build local display-only meshes. Never substitute these for collision or snap data."""
from pathlib import Path
import json,struct,sys,re
import numpy as np
from functools import lru_cache
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/k)for k in ['mesh','snap']]
import mesh_cache as mc
kit=Path(r'C:\ADK101')
out=root/'output/skins'
assets=out/'cooked'
read=lambda path:json.loads(path.read_bytes())
xyz=lambda v:np.array([v[k] for k in ('X','Y','Z')])
rot=lambda v:mc.rot_matrix([v[k]for k in ('Pitch','Yaw','Roll')])

def cooked(path):
    """One inlined LOD, with UE standard positions, packed tangents, UVs and indices.
    Reject streamed or unfamiliar layouts. Never manufacture a mesh on a miss.
    """
    b=path.read_bytes()
    for h in re.finditer(rb'\x0c\0\0\0(....)\x0c\0\0\0\1',b,re.DOTALL):
        n=struct.unpack('<I',h[1])[0]
        if not 2<n<=400000 or h.end()+n*12+26>len(b):continue
        k=h.end()
        def take(dt,size):
            nonlocal k
            v=np.frombuffer(b,dtype=dt,count=size,offset=k)
            k+=v.nbytes
            return v
        pts=take('<f4',n*3).reshape(-1,3)
        flags,channels,count,full,high,step,num=struct.unpack_from('<H6i',b,k)
        k+=26
        if count!=n or num!=n or flags!=5 or step!=8 or high or full or not 1<=channels<=4:continue
        normal=take('i1',n*8).reshape(n,8)[:,4:7].astype(np.float32)/127
        width,length=take('<i4',2)
        if width!=4 or length!=n*channels:continue
        uv=take('<f2',channels*n*2).reshape(n,-1)[:,:2]
        strip,stride,nc,big,unit,size=struct.unpack_from('<H5i',b,k)
        k+=22
        if strip!=5 or stride!=0 or nc!=0 or big not in (0,1) or unit!=1:continue
        step=4 if big else 2
        if not 0<size<=len(b)-k or size%(step*3):continue
        tri=take('<u'+str(step),size//step).reshape(-1,3)
        if tri.max()>=n or not np.isfinite(pts).all() or np.abs(pts).max()>25000:continue
        if not np.isfinite(uv).all() or np.quantile(np.linalg.norm(normal,axis=1),.5)<.9:continue
        return pts,tri,normal,uv
    raise ValueError('unknown static geometry')

@lru_cache(maxsize=100)
def model(name):
    if name.startswith('/Game/'):
        p,f,g,m,b,n,uv=mc.preview_model(kit,name)
        if b>2:raise ValueError('bounds delta '+str(b))
        return p,f,n,uv
    if not re.fullmatch(r'/(?:ArkitectsParadise|CastleCraftStructures)/[A-Za-z0-9_/]+/SM_\w+',name):raise ValueError('package scope')
    return cooked(assets/(name.split('/')[-1]+'.mesh'))

def write(f,key,comp,base,box=False):
    path=(comp.get("StaticMesh") or comp.get("Mesh"))['AssetPathName'].split('.')[0]
    p,t,n,uv=model(path)
    m=rot(base['RootRot'])
    off=m@xyz(comp['MeshLoc'])+xyz(base['RootLoc'])
    m=m@rot(comp['MeshRot'])*xyz(comp['MeshScale'])
    if box:
        rel=boxes[base['Tag']]['relative']
        axes=mc.rot_matrix(rel[1])*np.array(rel[2])
        off=axes@off+rel[0]
        m=axes@m
    if np.linalg.det(m)<0:t=t[:,[0,2,1]]
    p=(p@m.T+off).astype('<f4')
    n=mc.normalise(n@np.linalg.inv(m))
    meta=mc.pack_geometry(f,p,t,[[0,t.size,0]],n,uv)
    meta.update(mesh=path,style='stone' if box else 'glass',tag=base['Tag'],
        materials=['carved stone' if box else 'MIC_ClearGlass'],
        localTransform=dict(matrix=m.round(7).tolist(),offset=off.round(6).tolist()))
    cache[key]=meta

boxes={k.split('.')[-1][12:-2]:v for k,v in read(out/'meshes/meshes.json').items()}
cache={}
glass=read(assets/'StructureSkin_ClearGlass.json')
castle=read(assets/'StructureSkin_Tileset_Decor.json')
skips={}
with (out/'cosmetics.bin').open('wb')as f:
    for d in glass['Properties']['SkinData']:
        tag=d['Tag']
        if d['ExtraComponents'] or d['bUseMeshForPreviewOnly'] or tag=='Wall_Large':
            skips[tag]='multiple components or preview only'
            continue
        if not any('MIC_ClearGlass' in str(m.get('MaterialOverride',''))for m in d['MaterialOverrides']):
            skips[tag]='other material'
            continue
        try:write(f,'ap/'+tag,d,d)
        except Exception as e:skips[tag]=str(e)[:100]
    for d in castle['Properties']['SkinData']:
        tag=d['Tag']
        if tag not in boxes:continue
        write(f,'cc/'+tag+'/0',d,d,True)
        for i,v in enumerate(d['Variants'],1):
            if len(v['Components'])!=1:continue
            write(f,'cc/'+tag+'/'+str(i),v['Components'][0],{**v,'Tag':tag},True)
print('Mod displays',len(cache),'glass',sum(k.startswith('ap/') for k in cache),'decor',sum(k.startswith('cc/') for k in cache))
print('Unresolved',list(skips.items())[:9])
for k in ['ap/Wall','ap/Ceiling_Square','ap/Pillar','cc/DecorBox_Small/0','cc/DecorBox_Medium/0','cc/DecorBox_Large/2']:print(k,cache.get(k,{}).get('bounds'))
assert len(boxes)==3 and all(k in cache for k in ['ap/Wall','cc/DecorBox_Small/0','cc/DecorBox_Medium/0','cc/DecorBox_Large/0'])
(out/'cosmetics.json').write_text(json.dumps(dict(meshes=cache,defaultOpacity=glass['Properties']['DefaultOpacity'],skips=skips)),encoding='utf8')
