"""Offline UI and file integrity checks for the independent preview."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import json, sys, hashlib, csv, re, mmap, base64, gzip, io, collections
here=Path(__file__).resolve().parent
work=here.parent
output=work.parent/'outputs'/'Lookout-Tek'
source=output/'Lookout-original-161.json'
bare=output/'Lookout-TEK.json'
skinned=output/'Lookout-TEK-keep-skins.json'
dashboard=output/'Preview.html'
report=json.loads((here/'report.json').read_bytes())
db=json.loads((work/'snap'/'catalog.json').read_bytes())['classes']
original=json.loads(source.read_bytes())
a=original['entries']
green=[i for i,e in enumerate(a) if db[e['structure']]['material']=='温室']
stone=[i for i,e in enumerate(a) if db[e['structure']]['material']=='石制']
skin_fields={'skin','skinId','skinVariant','skinData'}
def sha(b):return hashlib.sha256(b).hexdigest()
def verify_files():
 assert sha(source.read_bytes())==report['sha256']
 assert len(a)==1129 and len(stone)==963 and len(green)==166
 for f in [bare,skinned]:
  t=json.loads(f.read_bytes())
  assert {k:v for k,v in t.items() if k!='entries'}=={k:v for k,v in original.items() if k!='entries'}
  entries=t['entries']
  assert len(entries)==len(a)
  assert all(a[i]==entries[i] for i in green)
  for i in stone:
   e1,e2=a[i],entries[i]
   s=db[e1['structure']];d=db[e2['structure']]
   assert d['material']=='泰克'
   assert all(s.get(k)==d.get(k) for k in ['tag','base','snaps','flags','extra','rotate','rotateTags'])
   assert all(v==e2[k] for k,v in e1.items() if k!='structure'and (k not in skin_fields or f==skinned))
   if f==bare:assert e2['skin']=='None' and e2['skinId']==0
  assert entries[398]==a[398] and entries[398]['skinId']==1155064
  print(f.name,'OK',sha(f.read_bytes())[:12],flush=True)
 old=json.loads((here/'delta.json').read_bytes())
 assert old['old']==old['new']and len(old['old'])==15
 for pair in old['old']:
  assert pair['depth']==10 and all(db[a[pair[k]]['structure']]['tag']=='Roof'for k in ['i','j'])
 assert report['before']==report['after'] and not any(report['changes'].values())
 eligible=json.loads((here/'eligible.json').read_bytes())
 with dashboard.open('rb')as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as m:
  seen=set()
  for r in re.finditer(rb'id="f-([a-f0-9]{64})" data-mime="">([^<]+)</script>',m):
   assert sha(gzip.decompress(base64.b64decode(r[2],validate=True)))==r[1].decode()
   seen.add(r[1].decode())
  assert seen=={f['hash']for w in eligible['items']for f in w['files']}
 print('Offline template hashes',len(seen),'structure report verified',flush=True)
def run(browser):
 with sync_playwright() as pw:
  b=pw.chromium.launch(channel=browser,headless=True,args=['--enable-webgl','--use-angle=d3d11','--enable-unsafe-swiftshader'])
  p=b.new_page(viewport=dict(width=1600,height=970),accept_downloads=True)
  p.context.set_offline(True)
  p.set_default_timeout(18000)
  errors=[]
  p.on('pageerror',lambda e:errors.append(str(e)[:180]))
  p.on('console',lambda e:errors.append(e.text[:130]) if e.type=='error'else None)
  p.on('request',lambda r:errors.append(r.url[:100])if r.url.startswith(('http:','https:'))else None)
  def el(k):return p.locator('#'+k)
  def click(k):el(k).click()
  def pick(s):p.locator(s).click()
  def wait():
   p.wait_for_function("""()=>['before','after'].every(k=>document.getElementById(k).dataset.pending==='0')""")
   assert p.evaluate("""['before','after'].every(k=>document.getElementById(k).dataset.failures==='0')""")
   p.wait_for_timeout(150)
   assert not errors,errors
  def dl(k):
   with p.expect_download() as d:click(k)
   return d.value.path().read_bytes()
  def screen(fname):
   if browser!='msedge':return
   p.mouse.move(2,1);wait();p.wait_for_timeout(260)
   el('scene').screenshot(path=output/(fname+'.png'))
  def compare():
   assert el('changes').inner_text()=='963 件' and el('green').inner_text()=='166 件'
  try:
   p.goto(dashboard.as_uri(),timeout=65000)
   el('loading').wait_for(state='detached',timeout=30000)
   wait();compare()
   assert el('name').inner_text()=='Lookout base Pve'
   assert el('photo').locator('img').evaluate('(e)=>e.naturalWidth>0')
   if browser=='msedge':p.screenshot(path=output/'Interface.png')
   screen('Comparison')
   assert dl('raw')==source.read_bytes()
   assert dl('save')==bare.read_bytes()
   click('retain');wait()
   assert dl('save')==skinned.read_bytes()
   click('strip')
   pick('[data-show="target"]');wait()
   p.wait_for_timeout(5300 if browser=='msedge'else 250)
   screen('Tek')
   pick('[data-preset="night"]');screen('Night')
   click('back');screen('Glass')
   pick('[data-preset="day"]');click('reset');wait()
   pick('[data-show="split"]');pick('[data-preset="studio"]')
   click('choose')
   assert p.locator('.fields').count()==16
   click('none');p.locator('.fields').filter(has_text='石制地基').locator('input').check()
   click('confirm');wait()
   assert el('changes').inner_text()=='78 件' and el('audit').is_hidden()
   single=json.loads(dl('save'))['entries']
   assert sum(x!=y for x,y in zip(a,single))==78
   assert all(x==y or db[x['structure']]['tag']=='Floor_Square' for x,y in zip(a,single))
   click('choose');click('all');click('confirm');wait();compare()
   click('audit');assert p.locator('[data-pair]').count()==15
   pick('[data-pair="2"]');wait();assert '10 厘米' in el('picked').inner_text()
   click('reset');wait()
   box=el('scene').bounding_box();x=box['x'];y=box['y'];w=box['width'];h=box['height']
   p.mouse.move(x+w*.46,y+h*.5);p.mouse.down();p.mouse.move(x+w*.23,y+h*.5,steps=5);p.mouse.up()
   assert 22<=int(el('divider').get_attribute('aria-valuenow'))<=24
   p.mouse.click(x+w*.54,y+h*.49)
   assert el('picked').is_visible()
   click('dismiss')
   p.mouse.move(x+w*.65,y+h*.45);p.mouse.down();p.mouse.move(x+w*.75,y+h*.48,steps=4);p.mouse.up()
   p.mouse.wheel(0,-98);wait()
   p.keyboard.down('Space');assert el('scene').get_attribute('data-mode')=='source'
   p.keyboard.up('Space');assert el('scene').get_attribute('data-mode')=='split'
   for k in ['top','front','back','iso','grid','expand','expand','reset']:click(k)
   click('browse')
   assert '618' in el('results').inner_text(),el('results').inner_text()
   click('next');click('prev');click('pve')
   el('query').fill('#161');pick('[data-work="161"]')
   wait();compare()
   click('browse')
   other=p.locator('#list [data-work]').first
   other.click();wait();assert el('name').inner_text()!='Lookout base Pve'
   assert el('audit').is_hidden()
   changed=json.loads(dl('save'));unchanged=json.loads(dl('raw'))
   assert len(changed['entries'])==len(unchanged['entries'])
   for r,s in zip(changed['entries'],unchanged['entries']):
    if r!=s:assert db[s['structure']]['material']=='石制'and db[r['structure']]['material']=='泰克'
   el('local').set_input_files(str(source));el('name').get_by_text(original['name']).wait_for()
   wait();compare();assert dl('save')==bare.read_bytes()
   # Preserve all greenhouse data, locked objects, arbitrary material names and paint.
   sample={'arkArchitect':1,'templateText':source.read_text('utf-8'),'locked':[stone[0],green[0]]}
   el('local').set_input_files(dict(name='test.arkwork',mimeType='application/json',buffer=json.dumps(sample).encode()))
   p.wait_for_function("document.getElementById('changes').textContent==='962 件'")
   out=json.loads(dl('save'))['entries']
   assert out[stone[0]]==a[stone[0]] and all(out[i]==a[i]for i in green)
   el('local').set_input_files(str(bare))
   p.wait_for_function("document.getElementById('changes').textContent==='0 件'")
   assert el('save').is_disabled()
   for width,height in [(1920,1080),(1366,768),(1024,720),(600,900),(390,844)]:
    p.set_viewport_size(dict(width=width,height=height));p.wait_for_timeout(130)
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),width
    assert p.evaluate("document.querySelector('.controls').scrollWidth<=document.querySelector('.controls').clientWidth+1"),width
   wait()
   print(browser,'PASS offline scene / exports / skin flags / 78 foundations / draggable comparison / inspection / library / locks / responsive',flush=True)
  except Exception:
   p.screenshot(path=here/('failure-'+browser+'.png'))
   print('ERRORS',errors,flush=True);raise
  finally:b.close()
if __name__=='__main__':
 verify_files()
 for s in (sys.argv[1:]or['msedge','chrome']):run(s)

