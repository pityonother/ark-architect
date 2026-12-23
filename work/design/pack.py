from pathlib import Path
import hashlib, csv, io, zipfile, json
work=Path(__file__).resolve().parents[1]
base=work.parent/'outputs'
folder=base/'Tideworks'
cache=work/'output/design'
deliver=base/'Tideworks.zip'
def sha(x):return hashlib.sha256(x).hexdigest()
parts=['说明.md','Tideworks-Plan.html','Tideworks.arkwork','Tideworks.json','Preview.png','Night.png','Floor.png','Upper.png','Construction.csv','Checks.json','Materials-check.json']
files={f:folder/f for f in parts}
versions=sorted((cache/'materials').glob('Tideworks-*.json'))
assert len(versions)==6
for f in versions:files['Materials/'+f.name]=f
tmp=deliver.with_suffix('.stage.zip')
with zipfile.ZipFile(tmp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=7) as zf:
 for name,path in files.items():zf.write(path,name)
with zipfile.ZipFile(tmp) as zf:
 assert zf.testzip() is None
 assert len(zf.namelist())==len(files)
 for k,p in files.items():assert zf.read(k)==p.read_bytes()
 hammer=zf.read('Tideworks.json')
 assert hammer.decode('utf8')==json.loads(zf.read('Tideworks.arkwork'))['templateText']
 assert sha(hammer)==json.loads(zf.read('Checks.json'))['hammerSHA256']
 assert hammer==zf.read('Materials/Tideworks-TEK.json')
 entries=json.loads(hammer)['entries']
 materials=json.loads(zf.read('Materials-check.json'))
 for m in materials['rows']:
  data=zf.read('Materials/Tideworks-'+m['id']+'.json')
  assert sha(data)==m['sha256']
  v=json.loads(data)['entries']
  assert len(v)==len(entries)==275
  for i,(a,b) in enumerate(zip(entries,v)):
   if 'greenhouse' in a['structure'].lower() or i>=263:assert a==b
   assert a['loc']==b['loc'] and a['rot']==b['rot']
 assert sum(len(row['matches']) for row in materials['evidence'] if row['withoutSkin'])==11
 rows=list(csv.reader(io.StringIO(zf.read('Construction.csv').decode('utf-8-sig'))))[1:]
 assert len(rows)==275 and {int(r[1]) for r in rows}==set(range(275))
 assert {int(r[6]) for r in rows}==set(range(1,56))
 assert (cache/'chrome-proof.txt').read_bytes()==(cache/'msedge-proof.txt').read_bytes()
 print('Six preserved variants, 11 witnessed joints, 275 unique schedule entries in 55 batches and all embedded files verified')
tmp.replace(deliver)
print(deliver,len(files),deliver.stat().st_size,sha(deliver.read_bytes()))
