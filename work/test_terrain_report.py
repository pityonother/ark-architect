"""Verify the served files from an isolated, completely extracted copy in Edge."""
from browser import *
import csv,hashlib,zipfile,tempfile,io
from urllib.parse import unquote
root=here.parent/'outputs'
data=json.loads((here/'terrain/study.json').read_bytes())
cards=json.loads((here/'terrain/examples.json').read_bytes())
source=zipfile.ZipFile(root/'ARK-Architect-source.zip')
assert source.testzip() is None
assert all('work/'+k in source.namelist() for k in ['terrain/verdict.js','terrain/scenery.py','terrain/site-ui.js','test_terrain_report.py','terrain_report.py','test_site.py','terrain/evidence.md','terrain/examples.json','terrain/study.json','README.md'])
assert all((root.parent/p).read_bytes()==source.read(p) for p in source.namelist())
source.close()
print('Source matches work directory.')
with tempfile.TemporaryDirectory(prefix='ArkPVE-') as d:
 base=Path(d)
 with zipfile.ZipFile(root/'ARK-Architect-PVE.zip') as z:
  assert z.testzip() is None
  assert len(z.namelist())==len(set(z.namelist()))
  for fn in z.namelist():
   assert (base/fn).resolve().is_relative_to(base) and not Path(fn).is_absolute()
   if fn!='使用说明.txt':
    assert (root/fn).read_bytes()==z.read(fn)
  z.extractall(base)
 folder=base/'GTP-Genesis'
 projects=phases=0
 for key,r in data['samples'].items():
  files=r['files']
  if 'project' not in files:continue
  projects+=1
  for key2,o in files.items():
   raw=(folder/o['file']).read_bytes()
   assert o['bytes']==len(raw) and hashlib.sha256(raw).hexdigest()==o['sha256']
  save=json.loads((folder/files['project']['file']).read_bytes())
  t=json.loads(save['templateText'])
  assert len(t['entries'])==r['entries']
  assert all(save['survey']['site'][k]==r[k]for k in ['x','y','z','yaw','area'])
  if 'hammer' in files:assert json.loads((folder/files['hammer']['file']).read_bytes())==t
  else:assert len(t['entries'])>2000
  for kind in ['site','ground','plan','stress']:
   with open(folder/files[kind]['file'],encoding='utf-8-sig',newline='') as f:rows=list(csv.reader(f))
   assert all(len(e)==len(rows[0]) for e in rows)
   if kind!='site':assert len(rows)=={'ground':r['probes'],'plan':r['entries'],'stress':81}[kind]+1
  for kind in ['groups','batches']:
   phases+=1
   with zipfile.ZipFile(folder/files[kind]['file']) as z:
    assert z.testzip() is None
    m=json.loads(z.read('alignment.json'))
    assert m['version']==2 and m['site']==save['survey']['site']
    got={}
    for stage in m['stages']:
     e=json.loads(z.read(stage['filename']))['entries']
     assert len(stage['ids'])==len(e) and 0<len(e)<=2000
     assert not set(stage['ids']).intersection(got)
     got.update(zip(stage['ids'],e))
    assert [got[i]for i in range(len(got))]==t['entries']
 assert projects==7 and phases==14
 print('Verified',projects,'projects, templates, tables,',phases,'reassembled stage packages.',flush=True)
 with sync_playwright() as pw:
  b=pw.chromium.launch(channel='msedge',headless=True,args=['--enable-unsafe-swiftshader'])
  p=b.new_page(viewport=dict(width=1440,height=966),accept_downloads=True)
  p.set_default_timeout(24000)
  errors=[]
  p.on('pageerror',lambda e:errors.append(str(e)[:180]))
  p.on('request',lambda r:errors.append(r.url[:140]) if r.url.startswith(('http:','https:')) else None)
  uri=(base/'Terrain-Review.html').as_uri()
  p.goto(uri)
  assert p.locator('.shot img').evaluate_all('imgs=>imgs.every(i=>i.naturalWidth>=1200)')
  for href in p.locator('a').evaluate_all("nodes=>nodes.map(el=>el.getAttribute('href'))"):
   if not href.startswith(('http:','https:','#')):assert (base/unquote(href.split('#')[0])).is_file(),href
  p.screenshot(path=out/'tguide.png')
  for which,card in cards.items():
   p.locator('[data-case='+which+']').click()
   block=p.locator('[data-panel='+which+']')
   assert block.is_visible() and block.locator('h2').inner_text()==card['title']
   for x in block.locator('[data-photo]').all():
    x.click()
    block.locator('.shot:visible').click()
    assert p.locator('dialog').is_visible()
    p.keyboard.press('Escape')
   for detail in block.locator('summary').all():detail.click()
   assert block.locator('.file').first.get_attribute('href').endswith(card['file'])
   for link in block.locator('.file').all():
    name=link.get_attribute('href').split('/')[-1]
    # Space real clicks, since Edge throttles a rapid burst of 20 downloads.
    p.wait_for_timeout(1100)
    print('Checking',name,flush=True)
    with p.expect_download(timeout=9000) as download:link.click()
    assert download.value.suggested_filename==name
    assert download.value.path().read_bytes()==(folder/name).read_bytes(),name
   print(which,'local downloads match',flush=True)
   p.set_viewport_size(dict(width=380,height=850))
   assert p.evaluate("document.documentElement.scrollWidth<=innerWidth"),which
   p.set_viewport_size(dict(width=1440,height=966))
  p.locator('[data-case=west]').click()
  p.locator('[data-panel=west] .open').click()
  p.locator('#loadGTP').wait_for()
  assert p.locator('#caseName').input_value()=='west'
  p.locator('#loadGTP').click()
  assert '57.7 cm' in p.locator('#siteVerdict').inner_text()
  p.locator('#repairHere').click();p.locator('#approveRepair').click()
  assert '地形支持' in p.locator('#siteVerdict').inner_text()
  p.locator('#export').click()
  assert json.loads(p.locator('#json').input_value())==json.loads((folder/'GTP-West-2000.json').read_bytes())
  assert not errors,errors
  b.close()
 print('Offline Edge guide, all links, 10 screenshots, 380px, example links and extraction -> repair -> hammer passed.')

