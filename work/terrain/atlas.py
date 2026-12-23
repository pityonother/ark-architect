"""Build private offline Genesis collision atlas and shortlist a diverse set of sites.
Uses the original sample spacing, without smoothing or repairing gaps.
"""
from pathlib import Path
import gzip
import json
import sys
import hashlib
import numpy as np

BASE=Path(__file__).resolve().parent
sys.path[:0]=[str(BASE/"deps")]
from scipy.ndimage import minimum_filter,maximum_filter


def zone_mask(shape, origin, samples, hazard, stride):
    # Cheap conservative pass. Test every vertical column at sample pitch against
    # world-space convex halfspaces. The editor checks final poses separately.
    out=np.zeros(shape,np.uint8)
    pitch=stride*100
    def cut(bb):
        x0,y0=np.maximum(np.floor((bb[:2]-origin[:2])/pitch).astype(int),0)
        x1,y1=np.minimum(np.ceil((bb[3:5]-origin[:2])/pitch).astype(int)+1,shape[::-1])
        if y1>y0 and x1>x0 and bb[5]>origin[2]-46100 and bb[2]<origin[2]+50100:
            return np.s_[y0:y1,x0:x1]
    for b in hazard["objects"]:
        box=np.array(b)
        s=cut(box)
        if s is not None:
            hit=(samples[s]-50<box[5])&(samples[s]+2100>box[2])
            out[s][hit]|=1
    for kind,b,planes,*_ in hazard["volumes"]:
        box=np.array(b)
        s=cut(box)
        if s is None:continue
        sy,sx=s
        y,x=np.ogrid[sy,sx]
        x=origin[0]+x*pitch
        y=origin[1]+y*pitch
        lo=np.maximum(samples[s]-20,box[2])
        hi=np.minimum(samples[s]+2100,box[5])
        for a,b,c,d in planes:
            tmp=a*x+b*y+d
            if abs(c)<1e-9:
                hi[tmp>0]=-1e9
            elif c>0:
                np.minimum(hi,-tmp/c,out=hi)
            else:
                np.maximum(lo,-tmp/c,out=lo)
        out[s][hi>=lo]|=2 if kind in ("restriction","mission","review","subsurface") else 4
    return out


def candidates(raw, valid, pos, scene, area):
    # Screen 4 m centres against full resolution 56 x 50 m windows. Keep
    # several hundred well-spaced alternatives so the JS pass can vary yaw.
    valid=valid&(raw>1650)&(raw<64400)
    # Bog and Ocean have significant submerged / edge regions.
    if area=="Bog":valid&=raw>=32670
    if area=="Ocean":valid&=raw>5500
    stride=4
    low=minimum_filter(np.where(valid,raw,0),size=(51,57))[::stride,::stride]
    high=maximum_filter(raw,size=(51,57))[::stride,::stride]
    sampled=(raw[::stride,::stride].astype("f4")-32768)*180/128+pos[2]
    risks=zone_mask(low.shape,pos,sampled,scene,stride)
    spread=(high.astype("f4")-low)*180/128
    effort=spread.copy()
    for bit,weight in [(1,220),(2,1300),(4,3500)]:
        effort+=maximum_filter(((risks&bit)>0).astype("f4"),size=17)*weight
    effort[low==0]=1e7
    # Add a soft penalty for being close to the boundary of the landscape.
    m=22
    effort[:m]=effort[-m:]=1e7
    effort[:,:m]=effort[:,-m:]=1e7
    shortlist=[]
    # Retain one local best in each block, including smaller uneven tracts.
    for step in (13,38):
        for y0 in range(0,effort.shape[0],step):
            for x0 in range(0,effort.shape[1],step):
                sl=effort[y0:y0+step,x0:x0+step]
                y,x=np.unravel_index(sl.argmin(),sl.shape)
                x+=x0;y+=y0
                if effort[y,x]>=5000:continue
                shortlist.append((round(float(effort[y,x]),2),int(x*stride),int(y*stride)))
    # A grid of distinct candidates, not a long list of adjacent pixels.
    selected=[]; taken=set()
    for cost,x,y in sorted(shortlist):
        key=x//68,y//68
        if key in taken:continue
        taken.add(key)
        selected.append([x,y,cost])
        if len(selected)>=400:break
    return selected


def pack(heights):
    # Paeth-like prediction without a filter or loss of precision. Reversible
    # modulo 2^16 in both Python and JavaScript.
    delta=heights.copy()
    delta[:,1:]-=heights[:,:-1]
    delta[1:]-=delta[:-1].copy()
    sign=delta.view("<i2")
    code=((sign<<1)^(sign>>15)).view("<u2")
    binary=code.astype("u1").tobytes()+(code>>8).astype("u1").tobytes()
    compressed=gzip.compress(binary,compresslevel=5,mtime=0)
    raw=np.frombuffer(gzip.decompress(compressed),"u1").reshape(2,*heights.shape).astype("<u2")
    rec=raw[0]+(raw[1]<<8)
    rec=(rec>>1)^(-(rec&1))
    rec=rec.cumsum(axis=0,dtype="<u2").cumsum(axis=1,dtype="<u2")
    assert np.array_equal(rec,heights)
    return compressed


def storage_ranges(area,raw):
    # The heightfield stores integers again relative to the current component.
    # Compute min and span on the full 128x128 (before masking holes/extremes).
    ids=json.loads((BASE/(area+".sources.json")).read_text("utf8"))
    w,h=raw.shape[1]//127,raw.shape[0]//127
    ranges=[None]*(w*h)
    maxerr=0.0
    for _,_,x,y in ids:
        assert x%127==0 and y%127==0
        k=y//127*w+x//127
        assert ranges[k] is None
        tile=raw[y:y+128,x:x+128]
        lo,hi=int(tile.min()),int(tile.max())
        ranges[k]=[lo,hi-lo]
        if hi>lo:
            unit=(hi-lo)/65535.0
            delta=tile.astype("f8")-lo
            err=abs(np.trunc(delta/unit)*unit-delta).max()*180/128
            maxerr=max(maxerr,float(err))
    assert len(ids)==w*h and None not in ranges
    return {"width":w,"ranges":ranges,"maxError":maxerr}

def main():
    atlas=json.loads((BASE/"verification.json").read_text("utf-8"))
    scene=json.loads((BASE/"hazards.json").read_text("utf-8"))
    for area,item in atlas["areas"].items():
        with np.load(BASE/(area+".npz")) as z:
            r=z["raw"];v=z["valid"];origin=z["origin"]
        seeds=candidates(r,v,origin,scene,area)
        item["chaos"]=storage_ranges(area,r)
        safe=np.where(v&(r!=65535),r,0).astype("<u2")
        out=pack(safe)
        (BASE/(area+".gz")).write_bytes(out)
        item["sha256"]=hashlib.sha256(safe.tobytes()).hexdigest()
        item["seeds"]=seeds
        print(area,r.shape,len(out),len(seeds),seeds[:3],flush=True)
    (BASE/"atlas.json").write_text(json.dumps(atlas,separators=(",",":")),"utf-8")


if __name__=="__main__":
    main()

