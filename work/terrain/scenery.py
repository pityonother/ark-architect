"""Prepare static mesh context for surface sites from local UE editor geometry.

The reduced geometry is a screening proxy. It does not replace the original
heightfield, emulate game streaming, or claim to be cooked Chaos collision.
"""
from pathlib import Path
from collections import Counter
import contextlib
import ctypes as C
import gzip
import hashlib
import json
import mmap
import re
import struct
import subprocess
import sys
import tempfile
import numpy as np
sys.dont_write_bytecode=True
from world import ROOT,HERE,Asset,exports,i32
from markers import raw_marker
from foliage import geometry,AREAS
from scipy.spatial.transform import Rotation

CACHE=HERE/'scene-cache'
KIT=ROOT.parents[2]
MAGIC=bytes.fromhex("b7756362")

def decode_block(file):
    dll=C.CDLL(str(KIT/'Engine/Binaries/DotNET/UnrealBuildTool/runtimes/win-x64/native/oo2core.dll'))
    decode=dll.OodleLZ_Decompress
    pp=C.c_void_p
    size=C.c_ssize_t
    num=C.c_int
    decode.restype=size
    decode.argtypes=[C.c_char_p,size,pp,size,num,num,num,pp,size,pp,pp,pp,size,num]
    with file.open('rb') as f:
        header=f.read(4000000)
        a=Asset(header)
        first=header.find(MAGIC)
        if first<0:raise ValueError('missing description')
        scale=np.asarray(a.parse('BuildScale3D','Struct',end=first,default=[1,1,1]),np.float32)
        for found in re.finditer(MAGIC,header):
            offset=found.start()
            method,_,_,exp,n,count,total=struct.unpack_from('>BBBBIQQ',header,offset+8)
            if offset+total>file.stat().st_size or count>4_000_000_000:continue
            if method==0 and count==total-64:
                f.seek(offset+64)
                if b'Vertices\0' not in f.read(512):continue
                f.seek(offset+64)
                yield scale
                while count:
                    part=f.read(min(1048576,count));count-=len(part)
                    if not part:raise ValueError('truncated description')
                    yield part
                return
            if method!=3 or not 12<=exp<=28 or n!=((count-1)>>exp)+1:continue
            f.seek(offset+64)
            sizes=struct.unpack('>'+str(n)+'I',f.read(n*4))
            if sum(sizes)+64+n*4!=total:continue
            scratch=C.create_string_buffer(1<<exp)
            for j,length in enumerate(sizes):
                part=f.read(length)
                want=min(1<<exp,count-(j<<exp))
                if want!=length:
                    if decode(part,length,C.addressof(scratch),want,1,0,0,None,0,None,None,None,0,3)!=want:
                        raise ValueError('invalid block')
                    part=scratch[:want]
                if j==0:
                    if b'Vertices\0' not in part[:512]:break
                    yield scale
                yield part
            else:return
        raise ValueError('no geometry block')

def positions(path):
    # Stream decompression keeps peak memory low for the multi-GB snow assets.
    payload=decode_block(path)
    scale=next(payload)
    with tempfile.TemporaryFile(dir=CACHE) as file:
        for block in payload:file.write(block)
        file.flush()
        with mmap.mmap(file.fileno(),0,access=mmap.ACCESS_READ) as data:
            # MeshDescription attribute arrays are contiguous. Copy the two
            # geometry fields only, without retaining any mapped array.
            def field(key,arity,size,kind,typ,components=1):
                at=data.find(key)
                if at<0:raise ValueError('attribute missing')
                fmt,degree,count,sets,stride,bytesize,full=struct.unpack_from('<7i',data,at+len(key))
                if (fmt,degree,stride,bytesize,full)!=(kind,arity,arity,size,count*arity) or sets<1:
                    raise ValueError('attribute dimension')
                return np.frombuffer(data,typ,full*components,at+len(key)+28).reshape(-1,arity*components)
            v=field(b'Position \0',1,12,1,'<f4',3)*scale
            idx=field(b'VertexIndex\0',1,4,4,'<i4').ravel()
            tri=field(b'VertexInstanceIndex\0',3,4,4,'<i4')
            if tri.min()<0 or tri.max()>=len(idx) or idx.min()<0 or idx.max()>=len(v) or not np.isfinite(v).all():
                del idx,tri
                raise ValueError('bad indices')
            f=idx[tri]
            del idx,tri
    return v,f

class Reducer:
    def __init__(self):
        self.proc=None
    def close(self):
        if self.proc:
            self.proc.stdin.close()
            self.proc.wait()
            self.proc=None
    def reduce(self,v,f,want):
        if len(f)<=want:return f,0.
        if self.proc is None:
            self.proc=subprocess.Popen(['node',str(HERE.parent/'mesh/scene-reduce.mjs')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        p=self.proc
        p.stdin.write(struct.pack('<III',len(v),f.size,want*3))
        p.stdin.write(memoryview(np.ascontiguousarray(v)).cast('B'))
        p.stdin.write(memoryview(np.ascontiguousarray(f)).cast('B'))
        p.stdin.flush()
        n,err,coarse=struct.unpack('<Iff',p.stdout.read(12))
        if not 3<=n<=f.size or n%3:raise ValueError('bad output count')
        return np.frombuffer(p.stdout.read(n*4),'<u4').reshape(-1,3),err+coarse

def memo(name):
    return CACHE/(hashlib.sha256(name.encode()).hexdigest()[:24]+'.npz')

def cache_one(ref,tool):
    path=ROOT/(ref[6:]+'.uasset')
    if ref.endswith('/SM_Barrier_Ceiling_Tiles'):
        raw=path.read_bytes()
        v,f=raw_marker(raw)
        assert b'CTF_UseSimpleAsComplex' in raw and len(f)==200 and np.allclose(np.ptp(v,axis=0),[7000,7000,0],atol=.5)
        np.savez(memo(ref),v=v,f=f.astype('<u2'),bounds=np.r_[v.min(0),v.max(0)],err=0.,flag='LegacyMarker',count=len(f),path=ref)
        return
    with path.open('rb') as f:a=Asset(f.read(4000000))
    flag=next((k for k in a.names if k.startswith('CTF_')),'default')
    # Prefer simple geometry for meshes that actually have it.
    if flag!='CTF_UseComplexAsSimple':
        try:pieces=geometry.bodies(ref)
        except (ValueError,TypeError,AssertionError):pieces=[]
        if pieces and all(k in ('ConvexElems','BoxElems') for _,_,k in pieces):
            starts=np.cumsum([0]+[len(v) for v,_,_ in pieces])
            v=np.concatenate([p for p,_,_ in pieces]).astype('<f4')
            f=np.concatenate([t+offset for offset,(_,t,_) in zip(starts,pieces)]).astype('<i4')
            flag='Simple'
        else:v,f=positions(path)
    else:v,f=positions(path)
    b=np.r_[v.min(axis=0),v.max(axis=0)]
    count=len(f)
    want=3400 if 'MudPile' in ref else 2200 if max(b[3:]-b[:3])>2500 else 1300
    red,error=tool.reduce(v,f,want)
    if not len(red) or np.max(red)>=len(v):raise ValueError('bad reduction')
    ids,ix=np.unique(red.ravel(),return_inverse=True)
    if len(ids)>65535:raise ValueError('index overflow')
    pts=v[ids]
    np.savez(memo(ref),v=pts,f=ix.astype('<u2').reshape(-1,3),bounds=b,err=error,flag=flag,count=count,path=ref)

def refs():
    return [r for r in json.loads((HERE/'static-index.tmp').read_text('utf8')) if r[3]=='ECollisionEnabled::QueryAndPhysics']

def cache():
    CACHE.mkdir(exist_ok=True)
    targets=sorted({r[1] for r in refs()},key=lambda k:('MudPile' not in k,'Bog' not in k,k))
    errors={}
    with contextlib.closing(Reducer()) as tool:
        for i,r in enumerate(targets):
            if memo(r).exists():continue
            try:cache_one(r,tool)
            except (ValueError,AssertionError,IndexError,struct.error,BrokenPipeError) as e:
                errors[r]=str(e)[:100]
                print('SKIP',r.split('/')[-1],errors[r],flush=True)
                if tool.proc and tool.proc.poll() is not None:tool.proc=None
            if i%12==0:print(i+1,'/',len(targets),r.split('/')[-1],flush=True)
    (HERE/'scene-errors.tmp').write_text(json.dumps(errors,indent=2),'utf8')
    print('reduced',len(targets)-len(errors),'skipped',len(errors))

if __name__=='__main__' and '--pack' not in sys.argv:cache()

def pack():
    # One shared quantized vertex/index buffer plus five instance tables.
    # Use the unreduced asset bounds for coarse selection. Keep the mesh
    # reduction metadata so the review can distinguish source and preview.
    rows=refs()
    keys=sorted({r[1] for r in rows})
    blob=bytearray()
    models=[]
    modelsByKind=Counter()
    for k in keys:
        with np.load(memo(k)) as d:
            assert str(d['path'])==k
            v=d['v'].astype('f8')
            faces=d['f']
            lo=d['bounds'][:3].astype('f8')
            hi=d['bounds'][3:].astype('f8')
            quant=np.maximum(hi-lo,1)/65535
            points=np.rint((v-lo)/quant).clip(0,65535).astype('<u2')
            assert np.max(abs(lo+quant*points-v))<=max(quant)*.501 and faces.max()<len(points)
            flag=str(d['flag'])
            modelsByKind[flag]+=1
            models.append({'name':k.split('/')[-1],'box':np.r_[lo,hi].tolist(),'offset':len(blob),
             'nv':len(v),'nf':len(faces),'source':int(d['count']),'kind':flag,'error':round(float(d['err']),6)})
            blob.extend(points.tobytes())
            blob.extend(faces.tobytes())
    assert len(models)==len(keys)
    cfg={'models':models,'areas':{},'bytes':len(blob),'sha256':hashlib.sha256(blob).hexdigest()}
    meta={'models':len(models),'kind':dict(modelsByKind),'read':len(rows),'skipped':json.loads((HERE/'static-skip.tmp').read_bytes()),
          'sourceTriangles':sum(v['source'] for v in models),'triangles':sum(v['nf'] for v in models),'areas':{}}
    (HERE/'scenery.gz').write_bytes(gzip.compress(blob,compresslevel=6,mtime=0))
    print(len(models),len(blob),meta)
    for area in AREAS:
        order=[]
        matrices=[]
        masks=Counter()
        cho=[t for t in rows if t[0]==area]
        for key,profile,mask in sorted({(r[1],r[2],r[8]) for r in cho}):
            t=np.asarray([r[5] for r in cho if (r[1],r[2],r[8])==(key,profile,mask)])
            n=len(t)
            basis=Rotation.from_quat(t[:,:4]).as_matrix().transpose(0,2,1)*t[:,7:10,None]
            m=np.concatenate([basis,t[:,None,4:7]],axis=1)
            matrices.append(m)
            order.append([keys.index(key),n,profile,mask])
            masks[str(mask)]+=n
        data=np.concatenate(matrices).astype('<f4')
        assert len(data)==len(cho) and np.isfinite(data).all()
        raw=data.reshape(-1,12).view('u1').T.tobytes()
        compressed=gzip.compress(raw,compresslevel=6,mtime=0)
        (HERE/('scenery-'+area+'.gz')).write_bytes(compressed)
        small={'count':len(data),'masks':dict(masks),'floor':sum(n for k,n in masks.items() if int(k)&1),
               'sha256':hashlib.sha256(raw).hexdigest()}
        cfg['areas'][area]={**small,'order':order}
        meta['areas'][area]=small
        print(area,len(data),small['floor'],masks)
    assert sum(a['count'] for a in meta['areas'].values())==len(rows)
    (HERE/'scenery.json').write_text(json.dumps(cfg,separators=(',',':'),allow_nan=False),'utf8')
    (HERE/'scenery-check.json').write_text(json.dumps(meta,indent=2,allow_nan=False),'utf8')

if __name__=='__main__' and '--pack' in sys.argv:pack()
