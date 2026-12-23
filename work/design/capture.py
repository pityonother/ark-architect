from pathlib import Path
from playwright.sync_api import sync_playwright
import sys,json
work=Path(__file__).resolve().parents[1]
out=work.parent/'outputs/Tideworks'
cache=work/'output/design'
info=json.loads((cache/'candidate.json').read_text('utf-8'))
channel='msedge' if 'msedge' in sys.argv else 'chrome'
W,H=(1470,1100) if 'final' in sys.argv else (1120,740)
with sync_playwright() as w:
 b=w.chromium.launch(channel=channel,headless=True,args=['--enable-webgl','--use-angle=d3d11','--enable-unsafe-swiftshader'])
 c=b.new_context(viewport={'width':W,'height':H},accept_downloads=True)
 c.set_offline(True)
 p=c.new_page();p.set_default_timeout(25000);errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)[:250]))
 p.on('console',lambda e:errors.append(e.text[:180]) if e.type=='error' else None)
 p.on('request',lambda r:errors.append(r.url[:120]) if r.url.startswith(('https:','http:')) else None)
 p.on('dialog',lambda d:(errors.append(d.message[:150]),d.dismiss()))
 def el(id):return p.locator('#'+id)
 def click(id):el(id).click()
 def rest():
  p.mouse.move(1,1)
  p.wait_for_function("document.getElementById('world').dataset.pending==='0'")
  p.wait_for_timeout(390)
  assert el('world').get_attribute('data-failures')=='0'
 def download(s):
  with p.expect_download() as result:click(s)
  return result.value.path().read_bytes()
 def preset(name):
  click('look');click(name);click('lookClose')
 def shot(name):
  rest()
  p.evaluate("document.body.classList.add('capture')")
  el('world').screenshot(path=cache/(name+'.png'))
  p.evaluate("document.body.classList.remove('capture')")
 def cutoff(val):
  el('slice').evaluate("(el,v)=>{el.value=String(v);el.dispatchEvent(new Event('input',{bubbles:true}))}",val)
 try:
  p.goto((out/'Open-Tideworks.html').as_uri(),timeout=55000)
  el('loading').wait_for(state='detached')
  p.add_style_tag(content="body.capture .float, body.capture #toast,body.capture #hint{visibility:hidden!important}")
  rest()
  print(p.title(),el('count').inner_text(),el('info').inner_text()[:100],flush=True)
  assert str(info['report']['count']) in el('count').inner_text()
  click('focus');preset('studio');shot('studio')
  preset('day');shot('day')
  preset('night')
  for k,v in [('levelEv',137),('glowEv',135)]:el(k).evaluate("(el,v)=>{el.value=String(v);el.dispatchEvent(new Event('input',{bubbles:true}))}",v)
  shot('night')
  for k in ['levelEv','glowEv']:el(k).evaluate("el=>{el.value='100';el.dispatchEvent(new Event('input',{bubbles:true}))}")
  preset('studio');cutoff(580);click('top');shot('lower')
  cutoff(900);click('top');shot('upper')
  click('sliceAll');click('iso');click('focus')
  if 'final' in sys.argv:
   rest();p.screenshot(path=cache/'editor.png')
   click('checks');click('audit')
   el('audit').get_by_text('重新计算').wait_for()
   print('audit',el('info').inner_text()[:350],flush=True)
   click('export')
   raw=download('getJSON');assert raw==info['t'].encode()
   click('close')
   doc=json.loads(download('save'))
   assert json.loads(doc['templateText'])==json.loads(info['t'])
   assert doc['survey']['layers']==info['project']['survey']['layers']
   assert len(doc['locked'])==0
   print(channel,'lossless hammer and project downloads',len(raw),len(doc['survey']['layers']))
  assert not errors,errors
 except Exception:
  print('Errors',errors,flush=True)
  p.screenshot(path=cache/'error.png')
  raise
 finally:b.close()
