"""Independently read UE's rendering heights (Texture2D -> BGRA8) and check
the collision values bit for bit. No texture or mesh is exported by this check.
"""
import json
import re
from collections import Counter
from pathlib import Path
import numpy as np
import sys
sys.dont_write_bytecode=True
from extract import ROOT,HERE,Asset,exports,components,i32
from mesh_cache import expand


def check(path):
    d=path.read_bytes()
    a=Asset(d)
    rows={i:(n,t,b,e) for i,n,t,j,b,e in exports(a)}
    payloads={d[m.start()+32:m.start()+52]:m.start() for m in re.finditer(bytes.fromhex("b7756362"),d)}
    collisions={label:(h,area,m) for area,label,loc,h,mask,m in components(path)}
    found=set()
    for n,t,b,e in rows.values():
        if t!="LandscapeComponent":continue
        def ref(k):
            at=a.field(k,"ObjectProperty",b,e)
            if at<0:raise ValueError("Unrecognized landscape component")
            return rows[i32(d,at+25)]
        label=ref("CollisionComponentRef")[0]
        target,area,dev=collisions[label]
        name,typ,s,stop=ref("HeightmapTexture")
        assert typ=="Texture2D" and label not in found
        found.add(label)
        digest=d[stop-34:stop-14]
        if digest not in payloads:
            digest=next((k for k in payloads if k in d[s:stop]),None)
        if digest not in payloads:
            raise ValueError(f"Missing source for {path} {name}")
        blob=expand(d,payloads[digest],ROOT.parents[2])
        if len(blob)!=87380:raise ValueError(f"Unsupported mip layout {name} {len(blob)}")
        tex=np.frombuffer(blob,"u1",count=128*128*4).reshape(128,128,4)
        tex=tex.cumsum(axis=0,dtype="u1")
        visual=tex[:,:,2].astype("u2")*256+tex[:,:,1]
        delta=np.abs(target.astype(int)-visual)
        yield area,{"checked":1,"samples":int(delta.size),"different":int((delta>0).sum()),
                    "differentComponents":int(delta.max()>0),"paddedBounds":int(dev>0)}
    assert len(found)==len(collisions)


if __name__=="__main__":
    counts={}
    for file,_ in json.loads((HERE/"proxies.json").read_text("utf-8")):
        for area,row in check(ROOT/"__ExternalActors__/Maps/Genesis/Genesis_WP"/file):
            counts.setdefault(area,Counter()).update(row)
    print(counts)
    (HERE/"texture-check.json").write_text(json.dumps(counts,indent=2),"utf-8")

