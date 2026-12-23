"""Independent check of Genesis mission markers, read-only.

These five legacy editor meshes are visual guides with zero collision primitives.
Use their XY projection only as a conservative search guard. Never let them
contribute ground heights or assert a per-structure denial.
"""
import hashlib
import json
import re
import struct
import numpy as np
from world import ROOT, HERE, Asset, actors, desc, exports
import shapely as sh
from scipy.spatial.transform import Rotation

def raw_marker(data):
    def count(offset):
        return struct.unpack_from('<i',data,offset)[0]
    assert count(0)==-1641380927 and count(4)==-3 and count(12)==404
    assert count(len(data)-4)==count(0)
    # Old package summary uses Int64 bulk offset, followed by raw FRawMesh.
    start=struct.unpack_from('<q',data,155)[0]
    assert count(24)<=start<len(data)-20
    header=data[:start]
    def registry(key):
        m=re.search(key+b'\\x00(.{4})([0-9]+)\\x00',header,re.S)
        assert m and struct.unpack('<i',m[1])[0]==len(m[2])+1
        return int(m[2])
    assert registry(b'CollisionPrims')==0
    version,licensee,n=struct.unpack_from('<3i',data,start)
    assert (version,licensee)==(1,0) and n==registry(b'Triangles') and 0<n<10000
    assert count(start+12+4*n)==n
    p=start+16+8*n
    m=count(p)
    assert 0<m<50000
    v=np.frombuffer(data,'<f4',count=3*m,offset=p+4).reshape(m,3)
    q=p+4+12*m
    assert count(q)==3*n
    f=np.frombuffer(data,'<i4',count=3*n,offset=q+4).reshape(n,3)
    assert np.isfinite(v).all() and f.max()<m and f.min()>=0
    return v,f

def collect():
    refs=json.loads((HERE/'actors.tmp').read_text('utf8'))
    result={}
    for fn,cls,box,hint,*_ in refs:
        if cls!='StaticMeshActor' or not re.fullmatch('SM_(Bog|Arctic|Volcanic|Lunar|Ocean)NoBuild',hint):continue
        placed=(actors/fn).read_bytes()
        asset=Asset(placed)
        assert 'MissionAreaMarker' in asset.names
        part=next((s,e) for _,_,k,_,s,e in exports(asset) if k=='StaticMeshComponent')
        ref=asset.parse('StaticMesh','Object',*part).split('.')[0]
        assert ref=='/Game/Genesis/Environment/Gameplay/'+hint
        data=(ROOT/(ref[6:]+'.uasset')).read_bytes()
        v,f=raw_marker(data)
        t=desc(placed)[1]
        v=Rotation.from_quat(t[:4]).apply(v*t[7:10])+t[4:7]
        diff=float(max(abs(np.r_[v.min(0),v.max(0)]-box)))
        assert diff<.1
        shape=sh.union_all(sh.polygons(v[f,:2]))
        assert sh.is_valid(shape) and shape.area>0
        parts=list(sh.get_parts(shape))
        assert all(g.geom_type=='Polygon' for g in parts)
        rings=[np.asarray(r.coords).round(5).tolist() for g in parts for r in [g.exterior,*g.interiors]]
        area=hint[3:-7]
        assert area not in result
        result[area]={'source':ref,'digest':hashlib.sha256(data).hexdigest(),'vertices':len(v),'triangles':len(f),
                      'error':round(diff,5),'bounds':box,'rings':rings}
    assert set(result)=={'Arctic','Bog','Volcanic','Lunar','Ocean'}
    return result

if __name__=='__main__':
    for a,item in collect().items():
        print(a,item['triangles'],len(item['rings']),item['error'])

