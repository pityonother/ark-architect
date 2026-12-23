"""Audit the complete V2 SQLite/pack pair independently against an optional offline V1 page."""
import argparse, base64, collections, gzip, hashlib, json, mmap, re, sqlite3
from pathlib import Path
from contextlib import closing
from local_data import digest

def check(ok,what):
    if not ok:raise ValueError(str(what))

def data_uri(value):
    return base64.b64decode(value.split(',',1)[1],validate=True)

def library_of(app):
    app=Path(app).resolve()
    cfg=json.loads((app/'library.json').read_text(encoding='utf-8-sig'))
    lib=(app/cfg['directory']).resolve()
    check(digest(lib/'catalog.db')==cfg['indexSha256'],'index checksum')
    return lib

def verify(path,old=None):
    path=Path(path).resolve()
    pack=path/'resources.pack'
    with closing(sqlite3.connect((path/'catalog.db').as_uri()+'?mode=ro',uri=True))as db,pack.open('rb')as src,mmap.mmap(src.fileno(),0,access=mmap.ACCESS_READ)as payload:
        check(db.execute('pragma integrity_check').fetchall()==[('ok',)],'SQLite integrity check')
        check(not db.execute('pragma foreign_key_check').fetchall(),'SQLite references')
        info=json.loads(db.execute("select value from metadata where name='summary'").fetchone()[0])
        check(info['schema']==2 and len(payload)==info['bytes'],'pack size / schema')
        check(hashlib.sha256(payload).hexdigest()==info['packSha256'],'pack sha256')
        links={};kinds=collections.Counter()
        for i,start,size,t,checksum in db.execute('select a.id,o.offset,o.size,a.kind,o.sha from assets a join objects o on a.sha=o.sha'):
            links[i]=(start,size,checksum);kinds[t]+=1
        check(len(links)==info['assets'],'assets count')
        def get(k):
            a,n,sha=links[k]
            return payload[a:a+n]
        def unzip(k):return json.loads(gzip.decompress(get(k)))
        end=0
        count=0
        for sha,at,n in db.execute('select * from objects order by offset'):
            check(end==at and n>0 and hashlib.sha256(payload[at:at+n]).hexdigest()==sha,sha)
            end+=n;count+=1
        check(end==len(payload) and count==info['objects'],'objects')
        check(sum(n for _,n,_ in links.values())-end==info['saved'],'dedup')
        for key,table in [('classes','structures'),('parts','templates'),('works','works')]:
            check(db.execute('select count(*) from '+table).fetchone()[0]==info[key],table)
        check(db.execute('select count(distinct skin) from looks').fetchone()[0]==info['skinSets'],'previewable skins')
        check(kinds['wk-original']==info['templates'],'Wikily originals')
        check(kinds['skin-m']==info['skinModels'] and kinds['skin-t']==info['skinMaps'],'cosmetics')
        check(db.execute('select count(distinct series) from looks where decor=1').fetchone()[0]==info['decor'],'decoration variants')
        check(db.execute('select count(*) from looks where decor=0').fetchone()[0]==info['building'],'building looks')
        core=unzip('core')
        for pathkey,thumb in core.get('thumbnails',{}).items():
            check('thumb-'+thumb in links,pathkey)
        for name,m in core['meshes'].items():
            check(m['resource'] in links,name)
            check(m['offset']==0,name)
        for item in core['materials']['maps'].values():check(item.removeprefix('assets/') in links,item)
        check(len(core['meshes'])==info['models'],'mesh count')
        stats={**info,'counts':dict(kinds),'indexBytes':(path/'catalog.db').stat().st_size}
        if old:
            stats['v1']=compare_v1(old,core,get,unzip,links)
        return stats

def compare_v1(old,core,get,unzip,links):
    # Reconstitute the V1 payload in memory, including original mesh offsets.
    expected=set(k for k in links if k.startswith(('wk-','map-','scenery-','foliage-','skin-')))
    matched=0;matrix=original=None
    with Path(old).open('rb') as fd,mmap.mmap(fd.fileno(),0,access=mmap.ACCESS_READ) as mm:
        for row in re.finditer(br'<script type="application/octet-stream" id="([^"]+)"[^>]*>',mm):
            k=row[1].decode()
            end=mm.find(b'</script>',row.end())
            check(end>row.end(),k)
            b=base64.b64decode(mm[row.end():end],validate=True)
            if k=='payload':original=json.loads(gzip.decompress(b));continue
            if k=='meshdata':matrix=gzip.decompress(b);continue
            check(k in expected,k)
            check(b==get(k),'changed '+k)
            expected.remove(k);matched+=1
    check(not expected,sorted(expected)[:4])
    check(original is not None and matrix is not None,'missing V1 data')
    core.pop('thumbnails',None)
    cover=bytearray(len(matrix))
    for p,m in core['meshes'].items():
        idx=m.pop('resource')
        start=original['meshes'][p]['offset']
        mbytes=gzip.decompress(get(idx))
        check(matrix[start:start+len(mbytes)]==mbytes,p)
        cover[start:start+len(mbytes)]=b'\x01'*len(mbytes)
        for k in ['offset','normalOffset','uvOffset','uv1Offset']:
            if m.get(k) is not None:m[k]+=start
    check(all(cover),'unused original geometry bytes '+str(cover.count(0)))
    for key,url in core['materials']['maps'].items():
        before=original['materials']['maps'][key]
        check(get(url.removeprefix('assets/'))==data_uri(before),'material '+key)
        core['materials']['maps'][key]=before
    for key,sky in core['materials']['skies'].items():
        sky['pixels']=base64.b64encode(get('sky-'+key)).decode()
    for k in ['hazards','resources','scenery','fleet']:core[k]=unzip('detail-'+k)
    counts=core.pop('exampleCounts')
    core['examples']=[unzip('sample-'+str(i))for i in range(len(counts))]
    check(counts==[len(t['entries']) for t in core['examples']],'example totals')
    def restore(obj,reference,k):
        check(get(obj[k].removeprefix('assets/'))==data_uri(reference[k]),k)
        obj[k]=reference[k]
    for i in range(len(core['pics'])):restore(core['pics'],original['pics'],i)
    if 'poster' in original:restore(core,original,'poster')
    for r,meta in core['hazards']['context']['maps'].items():restore(meta,original['hazards']['context']['maps'][r],'image')
    check(core.keys()==original.keys(),'payload keys')
    for field in original:check(core[field]==original[field],'changed payload.'+field)
    return dict(originalBlocks=matched+2,byteIdenticalBlocks=matched,meshBytes=len(matrix),
                surfaceMaps=len(core['materials']['maps']),fields=list(original),payloadEquivalent=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('path',type=Path)
    parser.add_argument('--v1',type=Path)
    parser.add_argument('--save',type=Path)
    args=parser.parse_args()
    path=library_of(args.path) if (args.path/'library.json').is_file() else args.path
    verified=verify(path,args.v1)
    print(json.dumps(verified,ensure_ascii=False))
    if args.save:args.save.write_text(json.dumps(verified,ensure_ascii=False,indent=2),encoding='utf-8')
