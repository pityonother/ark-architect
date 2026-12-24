"""Offline mesh lookup for finished reports. Standard library only.

The journal is the source of actor identity, material names and transforms.
The local Workshop pack only contributes display geometry. Never substitute a
different mesh just because an asset has the same short name.
"""
from array import array
import base64
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import sqlite3
import struct
import sys

MAX_BYTES = 96 * 1024 * 1024


def require(ok):
    if not ok:
        raise ValueError('网格索引或资源内容与本机资源库不一致')


def unpack(data):
    with gzip.GzipFile(fileobj=io.BytesIO(data)) as gz:
        raw = gz.read(MAX_BYTES+1)
    require(0 < len(raw) <= MAX_BYTES)
    return raw


def little(code, values):
    a = array(code, values)
    if sys.byteorder != 'little':
        a.byteswap()
    return a.tobytes()


def unbake(data, obj):
    """Invert the relative UE transform baked into the base structure pack."""
    n, count, offset = obj['vertices'], obj['indices'], obj['offset']
    start = offset + 12*n
    end = start + 4*count
    require(0 <= offset < start < end <= len(data))
    loc, angles, scale = obj['relative']
    p,y,r = map(math.radians, angles)
    sp,sy,sr = map(math.sin,(p,y,r))
    cp,cy,cr = map(math.cos,(p,y,r))
    require(len(scale)==len(loc)==3 and min(map(abs, scale)) > 1e-8)
    pts = []
    for x,y,z in struct.iter_unpack('<fff', data[offset:start]):
        a,b,c = x-loc[0],y-loc[1],z-loc[2]
        d = cy*a+sy*b
        e = cy*b-sy*a
        f = sp*d-cp*c
        pts.append(((cp*d+sp*c)/scale[0], (sr*f+cr*e)/scale[1], (sr*e-cr*f)/scale[2]))
    cols = list(zip(*pts))
    lo,hi = list(map(min,cols)),list(map(max,cols))
    factors = [65535/max(1e-6,h-l) for h,l in zip(hi,lo)]
    xyz = little('H', (round((v-lo[k])*factors[k]) for p in pts for k,v in enumerate(p)))
    indices = list(struct.unpack_from('<'+str(count)+'I',data,start))
    require(max(indices) < n)
    if math.prod(scale)<0:
        indices[1::3],indices[2::3] = indices[2::3],indices[1::3]
    idx = little('H' if n<65536 else 'I', indices)
    return [round(v,6) for v in lo+hi],xyz,idx


def prepare(data, obj, skin):
    n,count = obj['vertices'],obj['indices']
    require(isinstance(n,int) and isinstance(count,int) and 0<n<=2_000_000
            and 0<count<=8_000_000 and count%3==0)
    if skin:
        stop = 10*n + count*(2 if n<65536 else 4)
        require(len(data)==stop+3*n)
        bounds,xyz,idx = obj['bounds'],data[:6*n],data[10*n:stop]
        require(max(v[0] for v in struct.iter_unpack('<H' if n<65536 else '<I',idx)) < n)
    else:
        bounds,xyz,idx = unbake(data,obj)
    groups = obj['groups']
    require(len(bounds)==6 and all(math.isfinite(v) for v in bounds))
    for a,b,m in groups:
        require(0<=a<=a+b<=count and 0<=m<=1024)
    return [bounds,n,base64.b64encode(xyz).decode('ascii'),
            base64.b64encode(idx).decode('ascii'),groups]


def resolve(assets, names, emit):
    """Load only the shapes observed in this report. Skip missing resources."""
    home = assets.parent.parent
    cfg = json.loads((home/'library.json').read_text('utf-8-sig'))
    lib = (home/cfg['directory']).resolve()
    catalog = lib/'catalog.db'
    with catalog.open('rb') as index:
        require(hashlib.file_digest(index,'sha256').hexdigest()==cfg['indexSha256'])
    table = json.loads(unpack((assets/'mesh-paths.gz').read_bytes()))
    db = sqlite3.connect(catalog.as_uri()+'?mode=ro&immutable=1',uri=True)
    try:
        with (lib/'resources.pack').open('rb') as pack:
            def read(key):
                row = db.execute('SELECT sha,offset,size FROM assets JOIN objects USING(sha) WHERE id=?',
                                 (key,)).fetchone()
                require(row and row[1]>=0 and 0<row[2]<=MAX_BYTES)
                sha,offset,size = row
                pack.seek(offset)
                raw=pack.read(size)
                require(len(raw)==size and hashlib.sha256(raw).hexdigest()==sha)
                return unpack(raw)
            builtin = {}
            for item in json.loads(read('core'))['meshes'].values():
                builtin.setdefault(item['mesh'],item)
            skin = json.loads(read('skin-catalog'))['models'] if any(
                a.rsplit('.',1)[0] in table for a in names) else {}
            for asset in names:
                name = asset.rsplit('.',1)[0]
                key = table.get(name)
                if key in skin:
                    emit(asset,prepare(read('skin-m-'+key),skin[key],True))
                elif name in builtin:
                    item = builtin[name]
                    emit(asset,prepare(read(item['resource']),item,False))
    finally:
        db.close()
