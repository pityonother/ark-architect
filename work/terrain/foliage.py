"""Local Genesis overworld instances with explicit scene-query collision.

Read the tagged component and bulk FMatrix44f data. Verify component-space
aggregates against BuiltInstanceBounds before converting origins to world cm.
The compressed preview cache never modifies UE packages.
"""
from collections import Counter,defaultdict
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys
import numpy as np
sys.dont_write_bytecode=True
from world import HERE,ROOT,actors,Asset,exports,desc,i32,response_mask

spec=importlib.util.spec_from_file_location('building_bodies',HERE.parent/'collision'/'extract.py')
geometry=importlib.util.module_from_spec(spec)
spec.loader.exec_module(geometry)
AREAS=['Arctic','Bog','Lunar','Ocean','Volcanic']

def batch(a,s,e,n):
    b=a.data
    j=a.field('CacheMeshExtendedBounds','StructProperty',s,e)
    if j<0:raise ValueError('cache')
    end=j+49+i32(b,j+44)
    if not j<end<=e:raise ValueError('bounds')
    ctr=a.parse('Origin','Struct',j,end) or [0,0,0]
    extent=a.parse('BoxExtent','Struct',j,end)
    if not extent or not np.all(np.asarray(extent)>0):raise ValueError('extent')
    off=s-1
    while True:
        off=b.find(struct.pack('<ii',64,n),off+1,e)
        if off<0 or off+8+n*64>e:raise ValueError('matrix')
        values=np.frombuffer(b,'<f4',count=n*16,offset=off+8).reshape(n,4,4)
        if np.isfinite(values).all() and np.all(values[:,:,3]==[0,0,0,1]):
            M=values.astype('f8')
            break
    pos=M[:,3,:3]
    R=M[:,:3,:3]
    centers=(ctr@R)+pos
    half=extent@np.abs(R)
    c=a.field('BuiltInstanceBounds','StructProperty',s,e)
    if c<0 or i32(b,c+44)!=49 or b[c+97]!=1:raise ValueError('built')
    bound=np.array(struct.unpack_from('<6d',b,c+49))
    computed=np.concatenate(((centers-half).min(0),(centers+half).max(0)))
    delta=max(abs(computed-bound))
    if not np.isfinite(delta) or delta>1:raise ValueError('disagreement')
    if any(a.parse('RelativeLocation','Struct',s,e,[0,0,0])) or any(a.parse('RelativeRotation','Struct',s,e,[0,0,0])) or a.parse('RelativeScale3D','Struct',s,e,[1]*3)!=[1,1,1]:
        raise ValueError('relative')
    return M[:,:,:3],ctr,extent,delta

def source():
    refs=json.loads((HERE/'actors.tmp').read_text('utf8'))
    skip=Counter()
    layers=Counter()
    counts=Counter()
    cfg=Counter()
    evidence=defaultdict(list)
    extentCache={}
    errors=[]
    seen=0;ok=0
    for fn,cls,box,hint,*_ in refs:
        if cls!='InstancedFoliageActor':continue
        seen+=1
        raw=(actors/fn).read_bytes()
        try:
            a=Asset(raw)
            t=desc(raw)[1]
            parts=list(exports(a))
        except Exception as ex:
            skip['package '+type(ex).__name__]+=1
            continue
        areas=[k.split('/')[-1].removeprefix('Overworld') for k in a.names if '/DataLayers/Overworld' in k]
        if len(areas)!=1 or areas[0] not in AREAS:
            skip['layer']+=1
            layers[str(areas)]+=1
            continue
        area=areas[0]
        if tuple(t[:4])!=(0,0,0,1) or tuple(t[7:10])!=(1,1,1):
            skip['actor transform']+=1
            continue
        ok+=1
        layers[area]+=1
        for _,_,k,_,s,e in parts:
            if 'FoliageInstancedStaticMeshComponent' not in k:continue
            n=a.parse('NumBuiltInstances','Int',s,e)
            if not n:continue
            counts['reported']+=n
            pos=a.field('CollisionEnabled','ByteProperty',s,e)
            kind=a.read_name(pos+49) if pos>=0 and i32(raw,pos+44)==8 else '-'
            name=a.parse('CollisionProfileName','Name',s,e,'-')
            cfg[kind+' / '+name]+=n
            if kind not in ('ECollisionEnabled::QueryAndPhysics','ECollisionEnabled::QueryOnly') or name not in ('BlockAll','BlockAllExceptIK','GroundTerrain','Ground'):continue
            counts['queries']+=n
            mesh=(a.parse('StaticMesh','Object',s,e) or '').split('.')[0]
            if not mesh.startswith('/Game/'):
                counts['unresolved']+=n
                continue
            try:
                mat,ctr,half,error=batch(a,s,e,n)
            except (ValueError,AssertionError,struct.error) as err:
                counts['skipped '+str(err)[:30]]+=n
                continue
            mat[:,3,:]+=t[4:7]
            valid=np.linalg.norm(mat[:,:3],axis=2).min(axis=1)>.00001
            counts['hidden']+=int((~valid).sum())
            if not valid.any():continue
            m=mat[valid]
            if np.max(abs(m[:,3,:]))>5000000:raise ValueError('world location')
            errors.append(float(error))
            counts['accepted']+=len(m)
            counts['components']+=1
            extentCache.setdefault(mesh,[ctr,half])
            evidence[(area,mesh,name,response_mask(a,s,e))].append(m.astype('<f4'))
    print('Layers',seen,ok,layers.most_common(10))
    print('Read',skip,counts, 'max aggregate discrepancy',max(errors))
    print('Responses',cfg.most_common(15),flush=True)
    return evidence,extentCache,dict(total=seen,actors=ok,actorSkip=dict(skip),layers=dict(layers),counts=dict(counts),profiles=dict(cfg),maxDelta=max(errors))

def shape(ref,fallback):
    why=None
    try:raw=geometry.bodies(ref)
    except Exception as e:
        why=type(e).__name__
        raw=[]
    parts=[]
    kinds=[]
    if raw:
        try:
            for v,f,key in raw:
                part=geometry.compact(v,f)
                if key in ('SphylElems','SphereElems'):
                    lo,hi=v[::2].mean(0),v[1::2].mean(0)
                    r=float(np.linalg.norm(v[0]-v[2]))/2
                    u=(hi-lo)/np.linalg.norm(hi-lo)
                    part['capsule']=np.concatenate((lo+u*r,hi-u*r,[r])).round(5).tolist()
                parts.append(part)
                kinds.append(key)
        except Exception as e:
            why=type(e).__name__
            parts=[];kinds=[]
    if not parts:
        v,f=geometry.box(*fallback)
        parts=[geometry.compact(v,f)]
        kinds=['Bounds']
        if not why:why='no simple shapes'
    points=np.concatenate([np.asarray(q['v']).reshape(-1,3) for q in parts])
    return {'name':ref.split('/')[-1],'parts':parts,'kinds':kinds,'approx':why,
            'box':np.r_[points.min(0),points.max(0)].tolist()}

def build():
    inputs,cache,index=source()
    refs=sorted(cache)
    models=[shape(key,cache[key]) for key in refs]
    out={'models':models,'areas':{}}
    print('Models',len(models),Counter(m['approx'] for m in models))
    index['areas']={}
    index['models']=len(models)
    index['usedSimple']=sum(not m['approx'] for m in models)
    for area in AREAS:
        blocks=[]
        order=[]
        direct=0
        for (zone,key,mode,mask),mats in sorted(inputs.items()):
            if area!=zone:continue
            mi=refs.index(key)
            m=np.concatenate(mats)
            if not models[mi]['approx']:direct+=len(m)
            blocks.append(m)
            order.append([mi,len(m),mode,mask])
        matrix=np.concatenate(blocks)
        binary=matrix.reshape(-1,12).view('u1').T.tobytes()
        zipped=gzip.compress(binary,compresslevel=6,mtime=0)
        assert gzip.decompress(zipped)==binary
        (HERE/('foliage-'+area+'.gz')).write_bytes(zipped)
        meta={'count':len(matrix),'simple':direct,'bytes':len(zipped),'sha256':hashlib.sha256(binary).hexdigest()}
        out['areas'][area]={**meta,'order':order}
        index['areas'][area]=meta
        print(area,len(order),len(matrix),direct,len(zipped),flush=True)
    (HERE/'foliage.json').write_text(json.dumps(out,separators=(',',':'),allow_nan=False),'utf8')
    (HERE/'foliage-check.json').write_text(json.dumps(index,indent=2,allow_nan=False),'utf8')

if __name__=='__main__':build()

