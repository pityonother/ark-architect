"""Read back the embedded archive and compare to both CSVs and ZIP offline."""
from assets import *
import csv,io,gzip,zipfile,mmap
meta=load(CACHE/'library.json')
lib=meta['items']
out=ROOT.parent/'outputs'
html=CACHE/'preview.html' if '--preview' in sys.argv else out/'ARK-Architect.html'
def csvrows(name):
    with (out/name).open('r',encoding='utf-8-sig',newline='')as f:
        rows=list(csv.reader(f))
    assert all(len(row)==len(rows[0]) for row in rows)
    return rows[1:]
works=csvrows('Wikily-Index.csv');parts=csvrows('Wikily-Files.csv')
assert [x[0]for x in works]==[w['id'] for w in lib]
assert len(parts)==meta['totals']['links']
ids=set(w['id']for w in lib)
valid={w['id']for w in lib if w['files']}
hashes={p['hash']for w in lib for p in w['files']}
pics={w['photo'] for w in lib if w['photo']}
assert len(ids)==len(lib)==meta['totals']['total'] and len(valid)==meta['totals']['works']
assert [w['id']for w in lib if not w['files']]==[row[0]for row in works if row[7]!='可编辑']
assert hashes==set(load(CACHE/'audit.json')['result'])
assert len(hashes)==meta['totals']['distinct'] and all(w['photo']or w['files']for w in lib)
lookup={'original':set(),'model':set(),'cover':set()}
with html.open('rb')as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ)as doc:
    m=re.search(rb'id="wk-index">([^<]+)</script>',doc)
    assert json.loads(gzip.decompress(base64.b64decode(m[1],validate=True)))==meta
    levels=json.loads(gzip.decompress(base64.b64decode(re.search(rb'id="wk-levels">([^<]+)</script>',doc)[1],validate=True)))
    assert set(levels)==hashes
    for m in re.finditer(rb'<script type="application/octet-stream" id="wk-(original|model|cover)-([0-9a-f]{64})"([^>]*)>([^<]+)</script>',doc):
        typ=m[1].decode();h=m[2].decode();raw=base64.b64decode(m[4],validate=True)
        assert h not in lookup[typ]
        lookup[typ].add(h)
        if typ=='original':assert sig(gzip.decompress(raw))==h
        else:
            if typ=='model':
                v=levels[h]
                folder='unified-models' if v['skins'] or v['from'] else 'models'
                image=load(CACHE/folder/(h+'.json'))
                assert sig(raw)==image['image'] and image['sha']==(v['digest'] if folder=='unified-models' else h)
            else:assert sig(raw)==h
            with Image.open(io.BytesIO(raw))as im:
                if typ=='model':assert im.size==(480,288) and im.format=='JPEG'
                else:assert Image.MIME[im.format].encode() in m[3]
                im.verify()
    assert lookup==dict(original=hashes,model=hashes,cover=pics)
    assert doc.find(b'@@WIKILY@@')==-1 and doc.find(b'@@DATA@@')==-1
print('Embedded JSON gzip hashes / WebGL captures / author covers',list(map(len,lookup.values())),flush=True)
with zipfile.ZipFile(out/'Wikily-Templates.zip')as z:
    for n in ('Wikily-Index.csv','Wikily-Files.csv'):assert z.read(n)==(out/n).read_bytes()
    names=[n for n in z.namelist()if n.endswith('.json')]
    assert len(set(names))==len(names)==meta['totals']['parts']
    assert set(n.split('/')[1]for n in names)==valid
    actual={n:sig(z.read(n)) for n in names}
    assert hashes==set(actual.values()) and all(row[3] in actual and actual[row[3]]==row[10] for row in parts if row[3])
    for w in lib:
        for p in w['files']:
            assert actual['Templates/{0}/Wikily-{0}-{1:02}.json'.format(w['id'],p['order'])]==p['hash']
    for slug in ['405','2054','1459','452']:
        for i in range(2 if slug=='452'else 1):
            assert z.read(f'Templates/{slug}/Wikily-{slug}-{i+1:02}.json')==(ROOT/f'template-{slug}-building-{i}.json').read_bytes()
print('Verified original ZIP',len(names),'files and both indexes, including previous featured examples')

