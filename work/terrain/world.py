"""Index only bounded editor actor descriptors and tagged brush geometry for Genesis."""
import base64
from collections import Counter
import concurrent.futures
import json
import os
from pathlib import Path
import re
import struct
import sys
import numpy as np

sys.dont_write_bytecode = True
sys.path[:0] = [str(Path(__file__).resolve().parent / "deps")]
from extract import HERE, ROOT, Asset, exports, i32, LAND


def desc(data):
    p = data.index(b"ActorMetaData\x00")+14
    length = i32(data,p)
    if not 32 <= length < 2_000_000:
        raise ValueError("Invalid actor descriptor size")
    q = base64.b64decode(data[p+4:p+3+length],validate=True)
    m = re.search(rb"/Script/[A-Za-z0-9_]+\x00", q)
    if not m:
        raise ValueError("No native actor class")
    pos = m.end()
    z = i32(q,pos)
    if not 1 < z < 200:
        raise ValueError("Bad actor type")
    cls = q[pos+4:pos+3+z].decode("ascii")
    pos += z+4+16
    xfm = struct.unpack_from("<16d",q,pos)
    if (not all(np.isfinite(xfm)) or abs(sum(t*t for t in xfm[:4])-1)>.001
            or not all(-5e7<v<5e7 for v in xfm[4:]) or any(xfm[i]>xfm[i+3] for i in range(10,13))):
        raise ValueError("Invalid actor bounds")
    return cls, xfm, q


def assets(root):
    for x in os.scandir(root):
        if x.is_dir():
            yield from assets(x.path)
        elif x.name.endswith(".uasset"):
            yield x.path


def index_one(path):
    with open(path,"rb") as f:
        hdr=f.read(16384)
        if b"ActorMetaData\0" not in hdr or i32(hdr,44)>len(hdr) and i32(hdr,4)==-9:
            hdr+=f.read(245760)
    try:
        name,xfm,q=desc(hdr)
        bounds=[round(v,3) for v in xfm[10:]]
    except (ValueError,IndexError,struct.error):
        name,bounds="?",[]
    interesting = name in ("StructurePreventionZoneVolume","BlockingVolume") or (b"bWaterVolume\0" in hdr and name in ("PhysicsVolume","PainCausingVolume"))
    tile=LAND.encode()+b"\0" in hdr
    if b"LandscapeMeshCollisionComponent\0" in hdr:
        raise ValueError("XY offset landscape found")
    name_hint=""
    if name in ("StaticMeshActor","InstancedFoliageActor") or "Rock" in name:
        m=re.findall(rb"/Game/[a-zA-Z0-9_/.\- ]{4,250}\0",hdr)
        name_hint=next((s.split(b"/")[-1][:-1].decode("ascii") for s in m if any(k in s.lower() for k in [b"/sm_",b"cliff",b"rock",b"peak",b"boulder",b"/tree",b"ice_",b"/mountain"])), "")
    return [str(Path(path).relative_to(actors)),name,bounds,name_hint,interesting,tile]


actors=ROOT/"__ExternalActors__/Maps/Genesis/Genesis_WP"


def census():
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        items = sorted(pool.map(index_one,assets(actors)))
    print(len(items), Counter(row[1] for row in items).most_common(25))
    print("Brushes",Counter(t[1] for t in items if t[4]))
    (HERE/"actors.tmp").write_text(json.dumps(items,separators=(",",":")),"utf-8")
    proxies = [[row[0],(actors/row[0]).stat().st_size] for row in items if row[5]]
    (HERE/"proxies.json").write_text(json.dumps(proxies),"utf-8")
    print("Landscape", len(proxies))


def convex_brushes(path):
    from scipy.spatial.transform import Rotation
    from scipy.spatial import ConvexHull
    data=path.read_bytes()
    cls,x,q=desc(data)
    a=Asset(data)
    props=["bIsMissionZone","bOnlyPreventInPvE","bPreventAllStructures","bStructurePreventionOnly","bWaterVolume"]
    flags={k:a.parse(k,"Bool") for k in props}
    disabled=a.parse("bDisabled","Bool") is True
    # PVE surface mode. Never enable an inactive volume using a PVP exception.
    if disabled:return
    underground=any(re.search(r"cave|underground",n,re.I) for n in a.names if n.startswith(("SPV_","SPZ_","Biome_")))
    if cls=="BiomeZoneVolume":
        if not underground:return
        kind="subsurface"
    elif cls=="StructurePreventionZoneVolume":
        kind = "subsurface" if underground else "mission" if flags["bIsMissionZone"] else "restriction"
    elif cls=="BlockingVolume":
        kind="block"
    elif flags["bWaterVolume"]:
        kind="lava" if any("Lava" in n for n in a.names) else "water"
    else:
        return
    meshes=0
    for _,_,t,_,start,end in exports(a):
        if t!="BodySetup":continue
        at=start
        while (at:=a.field("VertexData","ArrayProperty",at,end))>=0:
            if a.read_name(at+32)!="Vector":
                raise ValueError("Non-vector convex")
            count=i32(data,at+61)
            if count<4 or i32(data,at+56)!=4+count*24 or at+65+count*24>end:
                raise ValueError("Bad brush vertex array")
            points=np.frombuffer(data,dtype="<f8",count=count*3,offset=at+65).reshape(-1,3)
            points=Rotation.from_quat(x[:4]).apply(points*x[7:10])+x[4:7]
            bb=np.concatenate([points.min(axis=0),points.max(axis=0)])
            if (bb[:3]<np.array(x[10:13])-10).any() or (bb[3:]>np.array(x[13:16])+10).any():
                raise ValueError("Transformed brush outside descriptor")
            planes=np.unique(ConvexHull(points).equations.round(8),axis=0)
            hull=points[ConvexHull(points[:,:2]).vertices,:2].round(3)
            visual=hull.tolist()
            yield [kind,bb.round(3).tolist(),planes.tolist(),[flags[k] for k in props[1:4]]+[a.parse("bOnlyPreventInDedicated","Bool"),a.parse("bForceOnGenesis","Bool")],visual]
            meshes+=1
            at+=65+count*24
    if not meshes:
        raise ValueError("Empty brush")


def package():
    items=json.loads((HERE/"actors.tmp").read_text("utf-8"))
    brushes=[]
    fail=Counter()
    for fn,t,box,hint,interesting,_ in items:
        if not interesting and t!="BiomeZoneVolume":continue
        try:brushes.extend(list(convex_brushes(actors/fn)))
        except (ValueError,struct.error) as ex:
            fail[str(ex)]+=1
            brushes.append(["review",box,[],[t]])
    # A biome exclusion can have a coincident prevention brush.
    excluded=set()
    unique=[]
    for item in brushes:
        if item[0]=="subsurface":
            key=json.dumps(item[:3])
            if key in excluded:continue
            excluded.add(key)
        unique.append(item)
    brushes=unique
    rocks=[box for fn,t,box,hint,_,_ in items if t=="StaticMeshActor" and box and
           re.search(r"rock|cliff|stone|crag|mountain|boulder|glacier|iceberg|deadwood|big_tree|gianttree|bogtree|tekspire|torturedtree|snow_drift|obsidian|coralform|crater",hint,re.I)
           and not re.search("pebble|gravel|debris|_small",hint,re.I)]
    print("Brush hulls",Counter(b[0] for b in brushes),"fallback",fail,"static bounds",len(rocks))
    (HERE/"hazards.json").write_text(json.dumps({"volumes":brushes,"objects":rocks},separators=(",",":")),"utf-8")


if __name__=="__main__":
    if "--cached" not in sys.argv:
        census()
    package()


# Per-component responses in the current DevKit override the broad category.
# A missing entry remains unknown, it is never mapped to an implicit blocker.
def response_mask(a,s,e):
    bits={'StructureFloor':1,'WorldGeometry':2,'TerrainTrace':4,'GroundTrace':8}
    result=0
    pos=s
    while (pos:=a.field('Channel','NameProperty',pos,e))>=0:
        which=a.read_name(pos+25)
        n=pos+33
        if which in bits and n+57<=e and a.field('Response','ByteProperty',n,n+16)==n and i32(a.data,n+44)==8:
            if a.read_name(n+49)=='ECR_Block':result|=bits[which]
        pos+=33
    return result
