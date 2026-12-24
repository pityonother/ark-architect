"""Validated low-poly geometry for the offline gallery and the main renderer.
Only static source LODs; unknown layouts are omitted with a reason. UE space.
"""
from sources import *
import struct,gzip,numpy as np
sys.path[:0]=[str(ROOT/'mesh'),str(ROOT/'snap')]
import mesh_cache as mc
POS=re.compile(rb'\x0c\0\0\0(....)\x0c\0\0\0\1',re.DOTALL)
def sections(buf,index,tri,n,slots):
    # Each record stores material slot, first index, triangle and vertex ranges.
    # UE5 added section flags; don't assume table ordering or one section per slot.
    if slots<=1:return np.zeros(len(tri),np.int32)
    for tail in (78,74,82,70,86,90,66,94):
        for stride in (40,36,44):
            for size in range(1,min(129,1+max(slots*3,slots+8))):
                pos=index-tail-4-stride*size
                if pos<0 or struct.unpack_from('<i',buf,pos)[0]!=size:continue
                arr=np.frombuffer(buf,dtype='<i4',count=stride//4*size,offset=pos+4).reshape(size,-1)
                descriptors=sorted(arr[:,:5].tolist(),key=lambda r:(r[1],r[2]))
                prev=0
                g=np.full(len(tri),-1,np.int32)
                for mat,first,count,lo,hi in descriptors:
                    if not count:continue
                    if first!=prev or not (0<=mat<slots and 0<=lo<=hi<n and 0<count<=len(tri)-prev//3):break
                    sub=tri[first//3:first//3+count]
                    if sub.min()<lo or sub.max()>hi:break
                    g[first//3:first//3+count]=mat
                    prev+=3*count
                else:
                    if prev==tri.size:return g
    raise ValueError('section table')
def cooked(path,materials):
    b=path.read_bytes()
    error='unknown LOD'
    for h in POS.finditer(b):
        size=struct.unpack('<I',h[1])[0]
        if not 2<size<=3000000 or h.end()+size*12+42>len(b):continue
        k=h.end()
        def take(dt,count):
            nonlocal k
            a=np.frombuffer(b,dtype=dt,count=count,offset=k)
            k+=a.nbytes
            return a
        points=take('<f4',size*3).reshape(size,3)
        strip,channels,n,full,high,step,num=struct.unpack_from('<H6i',b,k)
        k+=26
        if n!=size or num!=size or strip!=5 or high not in (0,1) or step!=(16 if high else 8) or full not in (0,1) or not 1<=channels<=8:continue
        no=take('<i2' if high else 'i1',n*8).reshape(n,8)[:,4:7].astype(np.float32)/(32767 if high else 127)
        width,length=take('<i4',2)
        if width!=(8 if full else 4) or length!=channels*n:continue
        uv=take('<f4' if full else '<f2',channels*n*2).reshape(n,-1)[:,:2]
        flags,stride,nc=struct.unpack_from('<H2i',b,k);k+=10
        if flags!=5:continue
        if stride==4 and nc==n:
            unit,nb=take('<i4',2)
            if unit!=4 or nb!=nc:continue
            k+=4*n
        elif stride or nc:continue
        big,unit,count=struct.unpack_from('<3i',b,k);k+=12
        if big not in (0,1) or unit!=1:continue
        unit=4 if big else 2
        if not 0<count<=len(b)-k or count%(unit*3):continue
        tri=take('<u'+str(unit),count//unit).reshape(-1,3)
        if tri.max()>=n or not np.isfinite(points).all() or np.abs(points).max()>150000:continue
        if not np.isfinite(uv).all() or np.quantile(np.linalg.norm(no,axis=1),.5)<.80:continue
        try:groups=sections(b,h.start(),tri,n,len(materials))
        except ValueError as e:error=str(e);continue
        return points,tri,groups,no,uv.astype('<f4')
    raise ValueError(error)
def model(s,p):
    if p.startswith('/Game/'):
        if '..' in p or '\\' in p:raise ValueError('invalid package')
        pts,f,groups,mats,db,n,uv=mc.preview_model(KIT,p,paired_bounds=True)
        # Large trees have padded rendering bounds. Keep original geometry,
        # mark a discrepancy, and require the delta to be small at this scale.
        if db>5:
            if db>.06*max(np.ptp(pts,axis=0)):raise ValueError('bounds delta')
            s.padded[p]=db
        return pts,f,groups,n,uv[:,:2],mats
    q=s.path('mesh',p)
    attrs=s.get('mesh',p)
    if not attrs:raise ValueError('missing mesh')
    mats=[ref(k.get('MaterialInterface')) for k in attrs.get('materials')or[]]
    return *cooked(q.with_suffix('.dat'),mats),mats

def shrink(worker,v,tri,g,n,uv,limit):
    # Limit each simplification job to one material's actual vertices.
    xyz=[];nn=[];u=[];idx=[];groups=[];i=j=0
    for slot in np.unique(g):
        faces=tri[g==slot]
        use,inv=np.unique(faces.ravel(),return_inverse=True)
        vv,tn,un=v[use],n[use],uv[use]
        sub=inv.reshape(-1,3)
        want=max(110,round(limit*len(faces)/len(tri)))
        sub,err,bad=worker.reduce(vv,sub,tn,un,want)
        if not len(sub):continue
        rest,edges=np.unique(sub.ravel(),return_inverse=True)
        xyz.append(vv[rest]);nn.append(tn[rest]);u.append(un[rest])
        idx.append(edges+i);groups.append([j,len(edges),int(slot)])
        i+=len(rest);j+=len(edges)
    return np.concatenate(xyz),np.concatenate(idx),groups,np.concatenate(nn),np.concatenate(u)

def flower_cards(stem,base):
    """Thin genuine Nanite flower cards, keeping paired triangles and their UVs.
    Sampling triangles independently destroys these disconnected flowers.
    """
    v,idx,groups,n,uv=base
    rows=np.fromfile(stem.with_suffix('.verts'),'<f4').reshape(-1,8)
    faces=np.fromfile(stem.with_suffix('.tris'),'<u4').reshape(-1,6)
    if (len(rows)!=4*len(faces) or len(faces)!=162616 or faces.max()>=len(rows) or
            not np.isfinite(rows).all() or len(groups)!=1 or groups[0][2]!=0):
        raise ValueError('unexpected pink tree topology')
    if not np.all(np.sum(np.diff(np.sort(faces,axis=1),axis=1)!=0,axis=1)==3):
        raise ValueError('incomplete flower cards')
    # The original cluster order is spatial. Keep one complete card per
    # run of 12, and the cards at the six extremes of the canopy.
    xyz=rows[:,:3]
    lo=xyz.min(axis=0);hi=xyz.max(axis=0)
    ends=np.r_[xyz.argmin(0),xyz.argmax(0)]
    edge=np.flatnonzero(np.isin(faces,ends).any(1))
    selected=np.union1d(np.arange(5,len(faces),12),edge)
    cards=faces[selected]
    # Compact each quad without depending on the winding or the diagonal.
    unique=np.sort(cards,axis=1)
    unique=unique[np.diff(unique,axis=1,prepend=-1)!=0].reshape(-1,4)
    batch=rows[unique]
    pos=batch[:,:,:3]
    center=pos.mean(axis=1,keepdims=True)
    # Compensate for the lower density without growing the source envelope.
    pos=np.clip(center+(pos-center)*3.1,lo,hi)
    indices=(cards[:,:,None]==unique[:,None,:]).argmax(axis=2)
    indices+=len(v)+4*np.arange(len(cards))[:,None]
    groups.append([len(idx),indices.size,1])
    meta=dict(kind='nanite-cards',sourceCards=len(faces),cards=len(cards))
    return (np.vstack((v,pos.reshape(-1,3))),np.r_[idx,indices.ravel()],groups,
            np.vstack((n,batch[:,:,3:6].reshape(-1,3))),np.vstack((uv,batch[:,:,6:8].reshape(-1,2)))),meta

def pack(cache,worker,p,limit):
    k=cache.path('shape',p)
    flowers=p=='/Trees/vegetation/arbrefleuri/rose/rose' and cache.ver.get('Trees')=='9404131'
    revision=5 if flowers else 4 if worker.keep_outline else 3
    out=k.with_suffix('.gz')
    if k.is_file() and out.is_file():
        item=read(k)
        if item.get("generator")==revision and item.get('budget',0)>=limit:return item
    if not hasattr(cache,'padded'):cache.padded={}
    v,tri,gi,n,uv,mats=model(cache,p)
    raw=len(tri)
    base=shrink(worker,v,tri,gi,n,uv,limit)
    if flowers:base,foliage=flower_cards(cache.path('mesh',p),base)
    v,idx,groups,n,uv=base
    lo=v.min(0);hi=v.max(0)
    if not np.isfinite(v).all() or np.any(hi-lo>200000) or max(hi-lo)<.01:raise ValueError('invalid bounds')
    pos=np.rint(np.clip((v-lo)/np.maximum(.0001,hi-lo),0,1)*65535).astype('<u2')
    directions=np.rint(np.clip(n,-1,1)*127).astype('i1')
    coords=np.clip(uv,-65000,65000).astype('<f2')
    idx=idx.astype('<u2' if len(v)<65536 else '<u4')
    blob=pos.tobytes()+coords.tobytes()+idx.tobytes()+directions.tobytes()
    key=k.stem
    meta=dict(key=key,vertices=len(v),indices=len(idx),bounds=[round(float(x),5)for x in (*lo,*hi)],groups=groups,mats=mats,source=raw,budget=limit,generator=revision)
    if flowers:meta['foliage']=foliage
    if p in cache.padded:meta["boundsMargin"]=cache.padded[p]
    k.parent.mkdir(exist_ok=True)
    tmp=k.with_suffix('.part')
    tmp.write_bytes(gzip.compress(blob,compresslevel=4,mtime=0))
    tmp.replace(out)
    put(k,meta)
    return meta
def main(mode):
    s=Cache()
    deco=set(read(CACHE/'decor-inputs.json')['mesh'])
    items=read(CACHE/(mode+'-inputs.json'))['mesh']
    good={};bad={};worker=mc.Worker(keep_outline=True)
    try:
        for j,p in enumerate(items):
            try:good[p]=pack(s,worker,p,9500 if p in deco else 3400)
            except (ValueError,OSError,RuntimeError,IndexError,AssertionError,struct.error,TypeError) as e:
                bad[p]=str(e)[:110]
                if worker.proc.poll()!=None:
                    worker=mc.Worker(keep_outline=True)
            if j%150==0:print(j,len(good),len(bad),flush=True)
    finally:worker.stop()
    put(CACHE/(mode+'-shapes.json'),good);put(CACHE/(mode+'-shapes-missing.json'),bad)
    print('shapes',len(good),len(bad),collections.Counter(bad.values()).most_common(5))
if __name__=='__main__':main(sys.argv[1] if len(sys.argv)>1 else 'decor')
