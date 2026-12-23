"""Read the two MinimapData_GEN1 coordinate frames and local Bog water surfaces."""
from collections import Counter
from pathlib import Path
import json
import struct
import sys
import numpy as np
sys.dont_write_bytecode=True
from world import desc, actors, HERE, ROOT, exports, Asset
from mesh_cache import preview_model
from scipy.spatial.transform import Rotation
import shapely as sh
sys.path[:0]=[str(HERE.parent/"texture")]
from decode import decode
from markers import collect as mission_markers

def maps():
    package=ROOT/"ASA/Minimap/Core/MinimapData_GEN1.uasset"
    asset=Asset(package.read_bytes())
    result={}
    for _,name,_,_,lo,hi in exports(asset):
        if not name.startswith("Default__"):continue
        q=lo
        while (q:=asset.field("MapTexture","ObjectProperty",q,hi))>=0:
            path=asset.parse("MapTexture","Object",q,hi).split(".")[0]
            key="Ocean" if "Ocean" in path else "Main"
            if not path.startswith("/Game/ASA/Minimap/Gen1/"):raise ValueError(path)
            low=asset.parse("OriginMin","Struct",q,hi)
            high=asset.parse("OriginMax","Struct",q,hi)
            assert low==asset.parse("PlayableMin","Struct",q,hi)
            assert high==asset.parse("PlayableMax","Struct",q,hi)
            im=decode(path)
            im.save(HERE/f"map-{key}.png")
            result[key]={"path":path,"size":im.size,"min":low,"max":high}
            q+=29
    assert len(result)==2
    return result

def water():
    cache={}
    surfaces={}
    meta=Counter()
    for fn,cls,bounds,hint,*_ in json.loads((HERE/"actors.tmp").read_text("utf8")):
        if cls!="StaticMeshActor" or hint not in ["SM_SwampWater","SM_LakeWater","SM_E6Lake"]:continue
        data=(actors/fn).read_bytes()
        _,xfm,_=desc(data)
        asset=Asset(data)
        for _,name,kind,_,lo,hi in exports(asset):
            if kind!="StaticMeshComponent" or name!="StaticMeshComponent0":continue
            path=(asset.parse("StaticMesh","Object",lo,hi) or "").split(".")[0]
            if path!="/Game/Genesis/Environment/Bog/Meshes/"+hint:continue
            identity=(path,*xfm[:10])
            if identity in surfaces:continue
            if path not in cache:cache[path]=preview_model(ROOT.parents[2],path)[:2]
            v,f=cache[path]
            v=Rotation.from_quat(xfm[:4]).apply(v*xfm[7:10])+xfm[4:7]
            low=v.min(axis=0);high=v.max(axis=0)
            if max(abs(low[:2]-bounds[:2]))>.35 or max(abs(high-bounds[3:]))>.35 or high[2]-low[2]>.01:
                raise ValueError(f"Non-planar or unexpected source transform {fn} {low} {high} {bounds}")
            p=sh.union_all(sh.polygons(v[f,:2]))
            assert sh.is_valid(p)
            p=p.simplify(.002)
            poly=[g for g in sh.get_parts(p) if g.geom_type=="Polygon"]
            assert poly
            rings=[np.array(r.coords).round(4).tolist() for g in poly for r in (g.exterior,*g.interiors)]
            surfaces[identity]={"asset":hint,"z":round(float(high[2]),4),"bounds":p.bounds,"rings":rings}
            meta[hint]+=1
    print("Unique static water planes",meta,"vertices",sum(sum(map(len,v["rings"])) for v in surfaces.values()))
    assert meta["SM_SwampWater"]==1
    return sorted(surfaces.values(),key=lambda q:-q["z"])

if __name__=="__main__":
    ctx={"maps":maps(),"water":{"Bog":water()},"markers":mission_markers()}
    (HERE/"context.json").write_text(json.dumps(ctx,separators=(",",":")),"utf8")
    print(ctx["maps"])

