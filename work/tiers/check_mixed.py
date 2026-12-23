"""Verify actual downloads and editor state for the mixed-tier regression."""
import gzip,hashlib,io,json,sys,zipfile
from collections import Counter
from pathlib import Path
from playwright.sync_api import sync_playwright
work=Path(__file__).resolve().parent.parent
out=work.parent/'outputs'
preview=out/'Lookout-Materials'
shots=work/'output/playwright/base-build'
shots.mkdir(parents=True,exist_ok=True)
read=lambda p:json.loads(p.read_bytes())
data=read(work/'tiers/eligible.json')
db=read(work/'snap/catalog.json')['classes']
f=next(w for w in data['items'] if w['id']=='212')['files'][0]
raw=gzip.decompress((work/'wikily/cache/gzip'/(f['hash']+'.gz')).read_bytes())
original=json.loads(raw)
expected=read(work/'wikily/cache/unified'/(f['hash']+'.json'))
def clean(e):
 assert (e['skin'],e['skinId'],e['skinVariant'])==('None',0,0)
 assert e['skinData']==dict(floatParams=[],stringParams=[],nameParams=[],objectParams=[])
def verify(t,tier):
 assert len(t['entries'])==615
 assert {k:v for k,v in t.items() if k!='entries'}=={k:v for k,v in original.items() if k!='entries'}
 by=Counter()
 for i,(a,b) in enumerate(zip(original['entries'],t['entries'])):
  clean(b)
  d=db[a['structure']];e=db[b['structure']]
  assert {k:v for k,v in a.items() if k not in ('skin','skinId','skinVariant','skinData','structure')}=={k:v for k,v in b.items() if k not in ('skin','skinId','skinVariant','skinData','structure')}
  assert d['tag']==e['tag']
  by[e['tag']]+=1
  if tier and d['tag']!='WaterTank':assert e['material']==tier,(i,e['zh'],tier)
  else:assert a['structure']==b['structure']
 assert [by[k] for k in ['Floor_Square','Ceiling_Square','Ceiling_Quarter','WaterTank']]==[70,32,66,8]
def run(channel):
 with sync_playwright() as w:
  b=w.chromium.launch(channel=channel,headless=True,args=['--enable-webgl','--use-angle=d3d11','--enable-unsafe-swiftshader'])
  p=b.new_page(viewport={'width':1580,'height':930},accept_downloads=True)
  p.set_default_timeout(24000)
  p.context.set_offline(True)
  errors=[]
  p.on('pageerror',lambda e:errors.append(str(e)[:200]))
  p.on('console',lambda e:errors.append(e.text[:155]) if e.type=='error' else None)
  p.on('dialog',lambda d:(errors.append(d.message[:160]),d.dismiss()))
  p.on('request',lambda r:errors.append(r.url[:120]) if r.url.startswith(('https:','http:')) else None)
  el=lambda k:p.locator('#'+k)
  click=lambda k:el(k).click()
  txt=lambda k:el(k).inner_text()
  def wait():
   p.wait_for_function("()=>!document.getElementById('loading')&&['before','after'].every(k=>document.getElementById(k)?.dataset.pending==='0')",timeout=48000)
   assert p.evaluate("['before','after'].every(k=>document.getElementById(k).dataset.failures==='0')")
   p.wait_for_timeout(180)
   assert not errors,errors
  def dl(k):
   with p.expect_download()as d:click(k)
   return d.value.path().read_bytes()
  def snap(name):
   if channel=='msedge':
    p.mouse.move(4,3);p.wait_for_timeout(170);p.screenshot(path=shots/(name+'.png'))
  def dump():
   click('export');p.select_option('#range','all')
   result=json.loads(el('json').input_value());click('close');return result
  try:
   p.goto((preview/'Steampunk-212.html').as_uri(),wait_until='commit',timeout=65000)
   p.wait_for_url('**/Preview.html#id=212',timeout=50000)
   wait();snap('default212')
   assert 'Steampunk' in txt('name') and el('scope').input_value()=='全部'
   assert txt('changes')=='584 件' and txt('afterLabel')=='石制'
   assert el('scene').get_attribute('data-mode')=='target'
   assert '607' in txt('coverage') and '8 件' in txt('keptSummary')
   assert p.locator('#strip,#retain,[data-tier=Greenhouse]').count()==0
   assert p.locator('[data-tier]').count()==6
   click('keptSummary');assert '蓄水池' in txt('keptList')
   click('browse');snap('library212')
   assert '1,904' in txt('results')
   click('mixed');assert '698' in txt('results')
   el('query').fill('#212');p.locator('[data-work="212"]').click();wait()
   for key,tier,num in [('TEK','泰克',607),('Metal','金属',607),('Stone','石制',584),('Thatch','茅草',381),('Wood','木制',249),('Adobe','黏土',607)]:
    p.locator('[data-tier="'+key+'"]').click();wait()
    assert txt('changes')==str(num)+' 件' and txt('afterLabel')==tier
    if key=='TEK':
     snap('tek212')
     assert '新增相交 2 对' in txt('diffLabel')
     click('diff')
     assert p.locator('[data-locate]').count()==2
     assert '#344' in txt('diffPairs')
     p.locator('[data-locate="0"]').click()
     assert '#344' in txt('picked')
     click('dismiss');click('reset');wait()
    if key=='Stone':assert '未新增相交' in txt('diffLabel')
    blob=dl('save');doc=json.loads(blob);verify(doc,tier)
    if key=='Stone':assert doc==expected
    if channel=='msedge':(shots/('Steampunk-212-'+key+'.json')).write_bytes(blob)
   base=json.loads(dl('raw'));verify(base,None)
   with zipfile.ZipFile(io.BytesIO(dl('zip')))as z:
    assert z.testzip()==None and len(z.namelist())==8
    assert all('keep-skins' not in n and 'Greenhouse' not in n for n in z.namelist())
    for n in z.namelist():
     if n.endswith('.json'):
      for e in json.loads(z.read(n))['entries']:clean(e)
   click('uniform');wait();assert json.loads(dl('save'))==expected
   print(channel,'#212 6 levels, 607 reusable / 8 tanks, suite ZIP and mixed preset OK',flush=True)
   click('browse');el('query').fill('#2065');p.locator('[data-work="2065"]').click();wait()
   assert txt('green')=='40 件' and el('zip').is_disabled()
   assert all(db[e['structure']]['material']=='温室' for e in json.loads(dl('save'))['entries'])
   p.goto((out/'ARK-Architect.html').as_uri()+'?library=1#wikily',timeout=65000)
   el('wkSearch').wait_for();el('wkSearch').fill('#212')
   assert '统一为石制' in txt('wkInspect')
   assert dl('wkRaw')==raw
   click('wkOpen');el('wholeTier').wait_for()
   assert dump()==expected
   click('undo');assert dump()==base
   click('redo');assert dump()==expected
   click('wholeTier');assert el('sourceTier').input_value()=='石制'
   assert p.locator('#skins,#finishSkin,#keepTierSkins').count()==0
   assert '温室' not in txt('newTier')
   p.select_option('#newTier','泰克')
   assert '607' in txt('convertCount')
   verify(json.loads(dl('tierCopy')),'泰克')
   click('convert');verify(dump(),'泰克')
   saved=dl('save');verify(json.loads(json.loads(saved)['templateText']),'泰克')
   click('open');el('file').set_input_files(dict(name='212.json',mimeType='application/json',buffer=raw))
   el('dialog').wait_for(state='hidden');assert dump()==expected
   click('open');el('file').set_input_files(dict(name='212.arkwork',mimeType='application/json',buffer=saved))
   el('dialog').wait_for(state='hidden');verify(dump(),'泰克')
   assert not errors,errors
   print(channel,'main, author raw, clean undo, redo, tier copy, apply, JSON and project reload OK',flush=True)
  except Exception:
   print(errors,flush=True);p.screenshot(path=shots/('mixed-fail-'+channel+'.png'));raise
  finally:b.close()
if __name__=='__main__':
 for c in sys.argv[1:] or ['msedge','chrome']:run(c)
