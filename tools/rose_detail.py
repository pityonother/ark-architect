"""Audit the installed Rose Palace preview against the mounted mod's local LODs.

The gallery remains a separate, versioned, local database. Never overwrite the
source cache or ship models in the report. Reuse unchanged assets byte-for-byte.
"""
import argparse
from collections import Counter
from contextlib import closing
import csv
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import sys

import numpy as np

from verify_desktop import verify
from rose_review import ROOT, read, dump, sha
from work.devkit.rose_sequence import STOCK

sys.path.insert(0,str(ROOT/'work/skins'))
import geometry


def hash_bytes(buf):
    return hashlib.sha256(buf).hexdigest()


def json_bytes(value):
    return json.dumps(value,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf8')


def from_pack(folder, key):
    with closing(sqlite3.connect((folder/'catalog.db').as_uri()+'?mode=ro',uri=True)) as db:
        at,n,expected=db.execute('SELECT offset,size,sha FROM assets JOIN objects USING(sha) WHERE id=?',(key,)).fetchone()
    with (folder/'resources.pack').open('rb') as src:
        src.seek(at)
        data=src.read(n)
        if hash_bytes(data)!=expected:
            raise ValueError('Changed source '+key)
    return data


class Candidate(geometry.Cache):
    def __init__(self, temp):
        super().__init__()
        self.temp=temp
        self.padded={}

    def path(self, kind, key):
        original=super().path(kind,key)
        return self.temp/original.name if kind=='shape' else original


def study(folder, source, temp):
    meshes=read(folder/'mesh-lods.json')
    live=read(folder/'snapshot-native.json')
    observed=Counter(c['asset'].rsplit('.',1)[0] for a in live for c in a['visible'])
    if (len(live)!=2148 or {k:z['count'] for k,z in meshes.items()}!=observed or
            len({a['id'] for a in live})!=len(live)):
        raise ValueError('Unmatched world snapshot')
    temp.mkdir(parents=True,exist_ok=False)
    candidate=Candidate(temp)
    if candidate.ver.get('DollhouseDeluxe')!='9404233':
        raise ValueError('A different mod version is installed')
    original=read(geometry.CACHE/'all-shapes.json')
    catalog=json.loads(gzip.decompress(from_pack(source,'skin-catalog')))
    patches={}
    records=[]
    worker=geometry.mc.Worker(keep_outline=True)
    try:
        for path,record in sorted(meshes.items()):
            if not path.startswith('/DollhouseDeluxe/'):
                continue
            old=original[path]
            key=old['key']
            data=catalog['models'][key]
            if (any(data[f]!=old[f] for f in ('vertices','indices','bounds','groups'))
                    or record['levels']!=1 or candidate.path('shape',path).stem!=key):
                raise ValueError('Different cache, LOD or installed model '+path)
            points,tri,_,_,_,_=geometry.model(candidate,path)
            if len(tri)!=old['source']:
                raise ValueError('Unexpected input topology')
            # Compare the six local limits of referenced vertices, not UE's
            # padded bounds, the pivot or a screen-space silhouette.
            used=points[np.unique(tri)]
            actual=np.r_[used.min(0),used.max(0)].astype(np.float64)
            def delta(obj):
                return float(np.max(np.abs(np.array(obj['bounds'])-actual)))
            new=geometry.pack(candidate,worker,path,old['budget'])
            if (new['key']!=key or new['mats']!=old['mats'] or
                    [e[2] for e in new['groups']]!=[e[2] for e in old['groups']]
                    or new['indices']>len(tri)*3 or delta(new)>delta(old)+1e-5):
                raise ValueError('Shape verification failed '+path)
            payload=(temp/(key+'.gz')).read_bytes()
            old_bytes=from_pack(source,'skin-m-'+key)
            changed=gzip.decompress(payload)!=gzip.decompress(old_bytes)
            if changed:
                if new['indices']<=old['indices']:
                    raise ValueError('Unrelated change to original mesh '+path)
                patches['skin-m-'+key]=payload
                data.update({k:new[k] for k in ('vertices','indices','bounds','groups')})
            elif any(new[k]!=old[k] for k in ('vertices','indices','bounds','groups')):
                raise ValueError('Mesh metadata changed alone')
            records.append(dict(name=path.rsplit('/',1)[1],instances=record['count'],source=len(tri),
                                before=old['indices']//3,after=new['indices']//3,
                                lossBefore=round(delta(old),6),lossAfter=round(delta(new),6),
                                restored=changed,asset=key))
    finally:
        worker.stop()
    if len(records)!=55 or not patches:
        raise ValueError('Incomplete or already updated local library')
    patches['skin-catalog']=gzip.compress(json_bytes(catalog),compresslevel=6,mtime=0)
    return patches,records


def rebuild(source, output, changes):
    """Write an independent copy of the immutable pair, with the same asset keys."""
    prior=verify(source)
    output.mkdir(parents=True,exist_ok=False)
    shutil.copyfile(source/'catalog.db',output/'catalog.db')
    with closing(sqlite3.connect(output/'catalog.db')) as db, (source/'resources.pack').open('rb') as old, \
            (output/'resources.pack').open('xb') as new:
        db.execute('PRAGMA foreign_keys=ON')
        info=json.loads(db.execute("SELECT value FROM metadata WHERE name='summary'").fetchone()[0])
        links=dict(db.execute('SELECT id,sha FROM assets'))
        if changes.keys()-links.keys():
            raise ValueError('Unknown asset')
        for key,raw in changes.items():
            links[key]=hash_bytes(raw)
        needed=set(links.values())
        offsets={}
        digest=hashlib.sha256()
        def add(h,buf):
            if hash_bytes(buf)!=h:
                raise ValueError('Unexpected input digest')
            offsets[h]=(new.tell(),len(buf))
            if new.write(buf)!=len(buf):
                raise OSError('Short write')
            digest.update(buf)
        for h,off,n in db.execute('SELECT sha,offset,size FROM objects ORDER BY offset'):
            if h in needed:
                old.seek(off)
                add(h,old.read(n))
        for key,buf in changes.items():
            if links[key] not in offsets:
                add(links[key],buf)
        if set(offsets)!=needed:
            raise ValueError('Incomplete stream')
        with db:
            for h,(off,n) in offsets.items():
                db.execute('INSERT INTO objects VALUES(?,?,?) ON CONFLICT(sha) DO UPDATE SET offset=excluded.offset',(h,off,n))
            for k in changes:
                db.execute('UPDATE assets SET sha=? WHERE id=?',(links[k],k))
            db.execute('DELETE FROM objects WHERE sha NOT IN (SELECT sha FROM assets)')
            info.update(objects=len(offsets),bytes=new.tell(),packSha256=digest.hexdigest(),
                        saved=sum(offsets[h][1] for h in links.values())-new.tell())
            db.execute("UPDATE metadata SET value=? WHERE name='summary'",(json_bytes(info).decode(),))
    summary=verify(output)
    if any(summary[k]!=prior[k] for k in prior if k not in
           ('objects','saved','bytes','indexBytes','packSha256')):
        raise ValueError('Counts changed')
    with closing(sqlite3.connect((output/'catalog.db').as_uri()+'?mode=ro',uri=True)) as db:
        if dict(db.execute('SELECT id,sha FROM assets'))!=links:
            raise ValueError('Unrelated objects changed')
    return summary


def tables(dest, doc):
    dump(dest/'网格轮廓核对.json',doc)
    with (dest/'网格轮廓核对.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['本机模组模型','可见组件数','原网格三角面','旧预览三角面','新预览三角面',
                    '原顶点范围与旧预览最大差值厘米','原顶点范围与新预览最大差值厘米'])
        for r in sorted(doc['meshes'],key=lambda x:-x['lossBefore']):
            w.writerow([r[k] for k in ('name','instances','source','before','after','lossBefore','lossAfter')])


def include_results(study_dir, preview, output):
    doc=read(study_dir/'网格轮廓核对.json')
    view=read(preview/'renderer.json')
    if (doc['project']!=STOCK or view['library']!=doc['index']
            or view['scene']!=sha(preview/'rendered.json') or len(doc['meshes'])!=55
            or doc['updated']!=9 or len(view['images'])<9):
        raise ValueError('Different library or workshop recording')
    for name,digest in view['images'].items():
        if Path(name).name!=name or sha(preview/(name+'.png'))!=digest:
            raise ValueError('A workshop frame has changed')
    stat={m['asset']:m for m in doc['meshes']}
    counts=Counter()
    for item in read(preview/'rendered.json'):
        for key,_,_,_,bounds in (item['look'] or {}).get('parts',[]):
            if bounds!=read(study_dir/'shapes'/(key+'.json'))['bounds']:
                raise ValueError('The active workshop loaded a different mesh')
            counts[key]+=1
    if counts!={k:v['instances'] for k,v in stat.items()}:
        raise ValueError('Different visible component inventory')
    tables(output,doc)
    c=doc['counts']
    growth=100*(c['after']/c['before']-1)
    by_name={r['name']:r for r in doc['meshes']}
    if max(m['lossAfter'] for m in doc['meshes'])>.001:
        raise ValueError('Unverified outline')
    lines=''
    for key,label in [('DH_DoorwayDouble5','拱门框'),('DH_Floor4','地面'),
                      ('DH_RoseWall1_Test','玫瑰花墙 1'),('DH_RoseWall4_Test','玫瑰花墙 4')]:
        m=by_name[key]
        lines+=f"<tr><td>{label}</td><td>{m['instances']}</td><td>{m['lossBefore']:.2f} cm</td><td>&lt;0.01 cm</td></tr>"
    section=f"""<div class="row"><h2>网格简化与轮廓</h2><a href="网格轮廓核对.csv" download>55 种模型 ↓</a></div>
<p>对照本机模组原网格与两版工坊的顶点范围。2.1.2 补回了 9 种模型边缘被删掉的独立小块。表内是局部坐标六个边界中最大的偏差。</p>
<table><thead><tr><th>模型</th><th>组件数</th><th>2.1.1</th><th>2.1.2</th></tr></thead><tbody>{lines}</tbody></table>
<p>按场景内 {doc['instances']:,} 个带皮肤的可见静态组件展开计算，预览网格从 {c['before']:,} 面增至 {c['after']:,} 面，增加 {growth:.2f}%。原网格合计 {c['source']:,} 面。外缘恢复后，模型内部仍有简化，表面细节与材质需要单独比较。</p>"""
    return section,dict(version='2.1.2',models=len(stat),instances=doc['instances'],
                        triangles=c,changed=doc['updated'],catalog=doc['index'],scene=view['scene'])


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('capture',type=Path)
    cli.add_argument('base',type=Path)
    cli.add_argument('output',type=Path)
    args=cli.parse_args()
    dst=args.output.resolve()
    base=args.base.resolve()
    if dst.exists():
        raise FileExistsError(dst)
    changes,records=study(args.capture.resolve(),base,dst/'shapes')
    final=rebuild(base,dst/'library',changes)
    counts={k:sum(r[k]*r['instances'] for r in records) for k in ('before','source','after')}
    doc=dict(project=STOCK,beforeIndex=sha(base/'catalog.db'),index=sha(dst/'library/catalog.db'),
        size=final['bytes'],assets=final['assets'],updated=len(changes)-1,instances=sum(r['instances'] for r in records),
        counts=counts,meshes=records)
    tables(dst,doc)
    print('Verified',len(records),'models,',doc['updated'],'changed,',counts,doc['index'])


if __name__=='__main__':
    main()
