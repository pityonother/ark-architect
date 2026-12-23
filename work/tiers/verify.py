"""End to end, with no network or game needed. Render the actual WebGL UI."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from collections import Counter
import sys,json,hashlib,base64,gzip,io,mmap,re,zipfile
here=Path(__file__).resolve().parent
root=here.parent.parent/'outputs'/'Lookout-Materials'
(root/'Views').mkdir(exist_ok=True)
src=root/'Lookout-original-161.json'
dashboard=root/'Preview.html'
read=lambda f:json.loads(f.read_bytes())
db=read(here.parent/'snap/catalog.json')['classes']
report=read(here/'report.json')
orig=read(src)
base=read(root/'Lookout-base.json')
a=base['entries']
basebuf=(root/'Lookout-base.json').read_bytes()
mat=report['materials']
raw=src.read_bytes()
digest=lambda b:hashlib.sha256(b).hexdigest()
parts=read(here/'eligible.json')
def validate():
 assert digest(raw)==report['sha256']
 with dashboard.open('rb')as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ)as m:
  origs=set();covers=set()
  for r in re.finditer(rb'id="([fc])-([a-f0-9]{64})" data-mime="[^"]*">([^<]+)</script>',m):
   h=r[2].decode();b=base64.b64decode(r[3],validate=True)
   if r[1]==b'f':b=gzip.decompress(b);origs.add(h)
   else:covers.add(h)
   assert digest(b)==h
  assert origs=={f['hash']for w in parts['items']for f in w['files']}
  assert covers=={w['photo']for w in parts['items']if w['photo']}
  assert m.find(b'@@ASSETS@@')==-1
 print('Embedded',len(origs),'originals,',len(covers),'covers verified',flush=True)
def test(channel):
 with sync_playwright() as w:
  b=w.chromium.launch(channel=channel,headless=True,args=['--enable-webgl','--use-angle=d3d11','--enable-unsafe-swiftshader'])
  p=b.new_page(viewport=dict(width=1680,height=1000),accept_downloads=True)
  errors=[]
  def listen(page):
   page.set_default_timeout(20000)
   page.on('pageerror',lambda e:errors.append(str(e)[:300]))
   page.on('console',lambda m:errors.append(m.text[:190])if m.type=='error'else None)
   page.on('dialog',lambda d:(errors.append(d.message[:200]),d.dismiss()))
  p.context.set_offline(True)
  p.context.on('request',lambda r:errors.append('network '+r.url[:100])if r.url.startswith(('http:','https:'))else None)
  p.context.on('page',listen)
  listen(p)
  def loc(k):return p.locator('#'+k)
  def click(k):loc(k).click()
  def pick(s):p.locator(s).click()
  def wait():
   p.wait_for_function("()=>!document.getElementById('loading')&&['before','after'].every(k=>document.getElementById(k).dataset.pending==='0')",timeout=45000)
   assert p.evaluate("['before','after'].every(k=>document.getElementById(k).dataset.failures==='0')")
   p.wait_for_timeout(130)
   assert not errors,errors
  def dl(k,page=p):
   with page.expect_download(timeout=15000)as d:page.locator('#'+k).click()
   return d.value.path().read_bytes()
  def screen(name,selector='#scene'):
   if channel!='msedge':return
   p.mouse.move(2,1);wait();p.wait_for_timeout(260)
   assert loc('message').is_hidden(),name
   if selector:p.locator(selector).screenshot(path=root/(name+'.png'))
   else:p.screenshot(path=root/(name+'.png'))
  def checkzip(buf):
   with zipfile.ZipFile(io.BytesIO(buf))as z:
    assert z.read('Lookout-base.json')==basebuf
    assert len(z.namelist())==7,z.namelist()
    for d in mat.values():
     if not d['replaced']:continue
     fn='Lookout-'+d['id']+'.json'
     assert z.read(fn)==(root/fn).read_bytes(),fn
  def file(fname):loc('local').set_input_files(str(root/fname))
  def virtual(name,data):
   loc('local').set_input_files(dict(name=name,mimeType='application/json',buffer=json.dumps(data).encode()))
  def editor():
   with p.context.expect_page(timeout=30000)as page:click('edit')
   e=page.value
   e.wait_for_load_state(timeout=45000)
   e.locator('#wholeTier').wait_for(timeout=35000)
   assert '请手动存工程' in e.locator('#draft').inner_text()
   return e
  def dump(e):
   e.locator('#export').click()
   e.select_option('#range','all')
   text=e.locator('#json').input_value()
   e.locator('#close').click()
   return json.loads(text)
  try:
   p.goto(dashboard.as_uri(),timeout=60000);wait()
   assert loc('name').inner_text()=='Lookout base Pve'
   assert loc('photo').locator('img').evaluate('(e)=>e.naturalWidth>0')
   assert loc('changes').inner_text()=='963 件' and loc('green').inner_text()=='166 件'
   assert dl('raw')==basebuf and dl('save')==(root/'Lookout-TEK.json').read_bytes()
   p.wait_for_timeout(5400 if channel=='msedge' else 150)
   screen('Interface',None)
   click('compareAll')
   p.wait_for_function("document.querySelectorAll('.sample canvas').length===6&&!document.getElementById('compareZip').disabled",timeout=45000)
   assert p.locator('.sample').count()==6
   screen('Compare','#popup')
   checkzip(dl('compareZip'))
   pick('[data-card="2"]');wait()
   assert loc('afterLabel').inner_text()=='木制'
   assert loc('scene').get_attribute('data-mode')=='target'
   print(channel,'grid and ZIP OK',flush=True)
   for name,d in mat.items():
    i=d['id']
    pick('[data-tier="'+i+'"]');wait()
    assert loc('changes').inner_text()==str(d['total'])+' 件'
    assert loc('green').inner_text()=='166 件'
    assert loc('audit').is_visible()
    screen('Views/'+i)
    assert dl('save')==(root/('Lookout-'+i+'.json')).read_bytes()
    assert not p.locator('#strip,#retain,[data-tier=Greenhouse]').count()
    click('audit');assert p.locator('[data-pair]').count()==15
    assert '1,129'in loc('content').inner_text() and '226'in loc('content').inner_text()
    click('close')
   checkzip(dl('zip'))
   print(channel,'six grades and both archives OK',flush=True)
   pick('[data-tier=TEK]');pick('[data-preset=night]');wait()
   screen('Night')
   click('back');pick('[data-preset=day]');click('reset')
   pick('[data-show=split]');pick('[data-preset=studio]');wait()
   click('choose');click('none')
   p.locator('.fields').filter(has_text='石制地基').locator('input').check()
   click('confirm');wait()
   assert loc('changes').inner_text()=='78 件' and loc('audit').is_hidden()
   with zipfile.ZipFile(io.BytesIO(dl('zip')))as z:
    assert set(z.namelist())=={'Lookout-'+m+'.json' for m in ['base','Thatch','Wood','Adobe','Metal','TEK']}|{'说明.txt'}, z.namelist()
    for f in z.namelist():
     if f.endswith('.json') and not f.endswith('base.json'):
      out=json.loads(z.read(f))['entries']
      assert sum(x!=y for x,y in zip(a,out))==78
      assert all(x==y or db[x['structure']]['tag']=='Floor_Square' for x,y in zip(a,out))
   pick('[data-tier=Metal]');assert loc('changes').inner_text()=='78 件'
   click('choose');click('all');click('confirm');wait()
   click('audit');pick('[data-pair="6"]');wait()
   assert '10 厘米' in loc('picked').inner_text()
   click('reset');wait()
   box=loc('scene').bounding_box();x=box['x'];y=box['y'];ww=box['width'];hh=box['height']
   p.mouse.move(x+ww*.46,y+hh*.52);p.mouse.down();p.mouse.move(x+ww*.25,y+hh*.52,steps=5);p.mouse.up()
   assert 24<=int(loc('divider').get_attribute('aria-valuenow'))<=26
   p.mouse.click(x+ww*.55,y+hh*.48);assert loc('picked').is_visible();click('dismiss')
   p.keyboard.down('Space');assert loc('scene').get_attribute('data-mode')=='source'
   p.keyboard.up('Space');assert loc('scene').get_attribute('data-mode')=='split'
   for k in ['top','front','back','iso','grid','expand','expand','reset']:click(k)
   print(channel,'partial conversions, presets, divider and inspection OK',flush=True)
   pick('[data-tier=Wood]');wait()
   e=editor()
   assert dump(e)==read(root/'Lookout-Wood.json')
   e.locator('#wholeTier').click()
   assert e.locator('#sourceTier').input_value()=='木制'
   assert e.locator('#newTier').input_value()=='泰克'
   assert '保护原温室 166 件' in e.locator('#convertCount').inner_text()
   assert dl('tierCopy',e)==(root/'Lookout-TEK.json').read_bytes()
   assert len(zipfile.ZipFile(io.BytesIO(dl('tierPack',e))).namelist())==7
   e.locator('#convert').click()
   assert dump(e)==read(root/'Lookout-TEK.json')
   e.locator('#undo').click();assert dump(e)==read(root/'Lookout-Wood.json')
   e.locator('#redo').click();assert dump(e)==read(root/'Lookout-TEK.json')
   assert json.loads(json.loads(dl('save',e))['templateText'])==read(root/'Lookout-TEK.json')
   e.close()
   assert dl('save')==(root/'Lookout-Wood.json').read_bytes()
   assert dl('raw')==basebuf
   click('browse')
   assert '1,904'in loc('results').inner_text()
   click('next');click('prev');click('pve')
   loc('query').fill('#161');pick('[data-work="161"]');wait()
   assert loc('changes').inner_text()=='963 件'
   click('browse');p.locator('#list [data-work]').first.click();wait()
   assert loc('name').inner_text()!='Lookout base Pve' and loc('audit').is_hidden()
   changed=json.loads(dl('save'));unchanged=json.loads(dl('raw'))
   assert len(changed['entries'])==len(unchanged['entries'])
   for r,s in zip(changed['entries'],unchanged['entries']):
    if r!=s:assert db[s['structure']]['material']!='温室'
   file('Lookout-original-161.json')
   p.wait_for_function("document.getElementById('changes').textContent==='963 件'");wait()
   assert dl('save')==(root/'Lookout-TEK.json').read_bytes()
   sample={'arkArchitect':1,'templateText':raw.decode(),'locked':[0,398]}
   virtual('copy.arkwork',sample)
   p.wait_for_function("document.getElementById('changes').textContent==='962 件'")
   out=json.loads(dl('save'))['entries']
   assert out[0]==a[0] and all(out[i]==e for i,e in enumerate(a)if db[e['structure']]['material']=='温室')
   file('Lookout-Wood.json')
   p.wait_for_function("document.getElementById('scope').value==='木制'")
   assert dl('save')==(root/'Lookout-TEK.json').read_bytes()
   sample=read(src);sample['entries'][0]=read(root/'Lookout-Wood.json')['entries'][0]
   virtual('two.json',sample)
   p.wait_for_function("document.getElementById('scope').options.length===3")
   assert loc('changes').inner_text()=='1 件' and loc('scope').input_value()=='全部'
   assert loc('afterLabel').inner_text()=='石制'
   p.select_option('#scope','木制');pick('[data-tier=TEK]');wait()
   assert loc('changes').inner_text()=='1 件'
   assert json.loads(dl('save'))['entries'][1:]==a[1:]
   p.select_option('#scope','全部');pick('[data-tier=TEK]');wait()
   assert dl('save')==(root/'Lookout-TEK.json').read_bytes()
   only={**orig,'entries':[a[398]],'snapOverrides':[]}
   virtual('protected.json',only)
   p.wait_for_function("document.getElementById('green').textContent==='1 件'")
   assert loc('save').is_enabled() and loc('zip').is_disabled()
   assert json.loads(dl('save'))['entries']==[a[398]]
   file('Lookout-original-161.json')
   p.wait_for_function("document.getElementById('changes').textContent==='963 件'")
   for width,height in [(1920,1080),(1366,768),(1024,720),(865,800),(640,900),(390,844),(360,720)]:
    p.set_viewport_size(dict(width=width,height=height));p.wait_for_timeout(150)
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),width
    for s in ['header','.controls','#palette','.actions']:
     assert p.locator(s).evaluate('(el)=>el.scrollWidth<=el.clientWidth+1'),(s,width)
   wait()
   print(channel,'PASS editor, undo, library, imports, locked pieces, mixed material, greenhouse-only, mobile',flush=True)
  except Exception:
   p.screenshot(path=here/('fail-'+channel+'.png'))
   print(errors,flush=True);raise
  finally:b.close()
if __name__=='__main__':
 validate()
 for ch in (sys.argv[1:]or['msedge','chrome']):test(ch)
