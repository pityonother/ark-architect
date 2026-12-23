"""Browser coverage of the local sample library. No user profile or game access."""
from browser import *
import hashlib,zipfile
root=here.parent/'outputs'
startfile=url+'?library=1#wikily' if desktop else (root/'Wikily.html').as_uri()
data=json.loads((here/'wikily/cache/library.json').read_bytes())
items=data['items']
total=data['totals']
byid={w['id']:w for w in items}
def check(p,browser):
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)[:180]))
 p.on('request',lambda r:errors.append(r.url[:120]) if external_request(r) else None)
 p.on('dialog',lambda d:(errors.append(d.message[:130]),d.dismiss()))
 p.set_default_timeout(21000)
 p.goto(startfile,timeout=65000)
 def el(k):return p.locator('#'+k)
 def text(k):return el(k).inner_text()
 def click(k):el(k).click()
 def search(q):el('wkSearch').fill(q)
 def pick(s):p.locator(s).click()
 def shot(n):
  p.mouse.move(1,1);p.wait_for_timeout(355)
  p.screenshot(path=out/(n+'.png'),animations='disabled')
 def count(n):assert text('wkCount')==f'{n:,} 个作品',text('wkCount')
 def download(k):
  with p.expect_download()as item:click(k)
  return item.value.path().read_bytes()
 def project():
  return p.evaluate("JSON.parse(localStorage.getItem('ark-architect:library-draft:1'))")
 def ready(n):
  p.wait_for_function("""n=>!document.querySelector('#wk').open&&document.querySelector('#world').dataset.pending==='0'&&document.querySelector('#count').textContent.startsWith(n+' 件')""",arg=n)
  assert not errors,errors
 def part(i):pick(f'#wkInspect [data-part="{i}"]')
 try:
  el('wkSearch').wait_for(timeout=65000)
  count(total['total'])
  assert p.evaluate("localStorage.getItem('ark-architect:local:1')")==None
  assert p.locator('#wkGrid .wkCard').count()==24
  assert p.locator('#wkInspect .wkDetailImage').count()==2
  shot('wikily-home-'+browser)
  click('wkNext');assert el('wkJump').input_value()=='2'
  el('wkJump').fill('53');el('wkJump').press('Enter');assert el('wkJump').input_value()=='53'
  click('wkPrev');assert el('wkJump').input_value()=='52'
  click('wkReset')
  if browser in ('chrome','webview2'):
   seen=[]
   for i in range(total['pages']):
    group=p.locator('#wkGrid [data-work]').evaluate_all('els=>els.map(e=>e.dataset.work)')
    assert len(group)==min(24,total['total']-len(seen))
    seen.extend(group)
    if i+1<total['pages']:click('wkNext')
   assert len(seen)==len(byid) and set(seen)==set(byid)
   assert el('wkNext').is_disabled()
   click('wkReset')
   print('All pages traversed. IDs match snapshot.',flush=True)
   # Decode every image actually embedded in the HTML with the browser.
   resources=json.loads((here/'wikily/cache/resources.json').read_bytes())
   ids=['wk-cover-'+h for h in resources['pictures']]+['wk-model-'+h for h,x in resources['binaries'].items() if x.get('model')]
   bad=p.evaluate("""async ids => {
     const imgs=window.arkAssets?ids.map(id=>({id})):[...document.querySelectorAll('script[id^="wk-cover-"],script[id^="wk-model-"]')]
     const bad=[]
     for(let i=0;i<imgs.length;i+=30)await Promise.all(imgs.slice(i,i+30).map(async s=>{
       const img=new Image()
       img.src=window.arkAssets?arkAssets.url(s.id):'data:'+(s.dataset.mime||'image/jpeg')+';base64,'+s.textContent
       try{await img.decode();if(img.naturalWidth<1)bad.push(s.id)}catch{bad.push(s.id)}
     }))
     return [imgs.length,bad]
   }""",ids)
   assert bad[0]==len(ids)>0
   assert not bad[1],bad[1][:2]
   print('Browser image decodes OK',bad[0],flush=True)
  pick('[data-mode="pve"]');count(total['pve'])
  el('wkstatus').select_option('ok');count(sum(bool(w['files'])and w['mode']=='pve'for w in items))
  click('wkReset')
  el('wkstatus').select_option('many');count(total['multi'])
  pick('[data-image="model"]')
  assert el('wkGrid').locator('img').first.evaluate('e=>window.arkAssets?e.src.startsWith(location.origin+"/assets/wk-model-"):e.src.startsWith("data:image/jpeg")')
  click('wkReset');el('wkstatus').select_option('unavailable')
  count(total['total']-total['works'])
  assert el('wkOpen').count()==0 and '失效' in text('wkInspect')
  pick('[data-related="2612"]');count(1)
  assert '143' in text('wkInspect') and '#2612' in text('wkInspect')
  click('wkReset');search('Gingarella gtp 3.0')
  assert '452' in p.locator('#wkGrid [data-work]').evaluate_all('els=>els.map(e=>e.dataset.work)')
  search('#452');count(1)
  pick('[data-image="photo"]')
  assert p.locator('#wkContact button').count()==3
  click('wkFav');assert el('wkFav').get_attribute('aria-pressed')=='true'
  shot('wikily-gtp-'+browser)
  pick('#wkContact [data-zoom]');assert el('wkZoom').is_visible()
  p.keyboard.press('Escape')
  assert el('wk').is_visible() and not el('wkZoom').is_visible()
  part(2)
  assert el('wkFile').input_value()==byid['452']['files'][1]['hash']
  binary=download('wkRaw')
  assert binary==(here/'template-452-building-1.json').read_bytes()
  click('wkOpen');ready(12)
  sheet=download('save')
  assert json.loads(sheet)['ref']=='wiki/452/'+hashlib.sha256(binary).hexdigest()
  click('export');assert json.loads(el('json').input_value())==json.loads(binary)
  click('close');click('undo');ready(351)
  click('redo');ready(12)
  click('samples');assert el('wkSearch').input_value()=='#452' and '第 2 份' in text('wkOpen')
  part(1);click('wkOpen');ready(1987)
  click('compare');assert el('compareImg').is_visible() and el('credit').get_attribute('href').endswith('/452')
  click('compare')
  click('samples');part(2);click('wkAdd');ready(1999)
  assert '已选 12' in text('count')
  click('undo');ready(1987)
  click('samples');click('wkReset');pick('[data-kind="star"]');count(1)
  assert '452' in text('wkInspect')
  click('wkReset');search('#4294967350');count(1)
  click('wkOpen');ready(1)
  assert 'wiki/4294967350/' in project()['ref']
  click('samples');search('#4294967343')
  assert '2,075' in text('wkInspect') and '超过' in text('wkInspect')
  click('wkOpen');ready(2075)
  click('samples');search('#375')
  assert p.locator('#wkInspect .wkDetailImage').count()==1
  click('wkOpen');ready(byid['375']['files'][0]['n'])
  assert el('compare').is_disabled()
  click('open')
  el('file').set_input_files(dict(name='saved.arkwork',mimeType='text/plain',buffer=sheet))
  ready(12);assert json.loads(sheet)['ref']==project()['ref']
  assert not el('compare').is_disabled()
  click('open')
  el('file').set_input_files(str(root/'GTP-Genesis'/'07-Bog-PVE.arkwork'))
  ready(1999)
  site=project()['survey']['site']
  click('samples');click('wkReset');search('#452');part(1)
  assert el('wkKeep').is_checked()
  click('wkOpen');ready(1987)
  assert project()['survey']['site']==site and text('siteVerdict')
  click('samples');click('wkReset');search('#452')
  el('wkKeep').uncheck();part(2);click('wkOpen');ready(12)
  assert not project()['survey']['site']
  p.reload(timeout=65000);ready(12)
  assert project()['ref']==json.loads(sheet)['ref']
  click('samples');click('wkReset');pick('[data-kind="star"]');count(1)
  assert el('wkFav').get_attribute('aria-pressed')=='true'
  click('wkFav');count(0);click('wkReset')
  for width,height in [(1024,720),(1280,720),(1366,768),(1920,1080)]:
   p.set_viewport_size(dict(width=width,height=height))
   assert p.evaluate("""['wk','wkGrid','wkInspect'].every(id=>{const e=document.getElementById(id);return e.scrollWidth<=e.clientWidth+1})"""),width
  assert not errors,errors
  print('PASS',browser,'/ Navigation, search, status, downloads, layers, original project, viewport, bookmarks and site. No online resources.',flush=True)
 except Exception:
  shot('wk-error-'+browser)
  print('Errors',errors,'Dialog',text('wkInspect')[:190] if el('wkInspect').count() else text('count'),flush=True)
  raise
if __name__=='__main__':
 with sync_playwright()as pw:
  if desktop:
   b,p=native_page(pw,1560,942,'--gallery')
   try:check(p,'webview2')
   finally:b.close()
   sys.exit(0)
  for ch in (sys.argv[1:]or ['chrome','msedge']):
   b=pw.chromium.launch(channel=ch,headless=True,args=['--enable-webgl','--use-angle=d3d11','--enable-unsafe-swiftshader'])
   try:
    p=b.new_page(viewport=dict(width=1560,height=942),accept_downloads=True)
    p.context.set_offline(True)
    check(p,ch)
   finally:b.close()

