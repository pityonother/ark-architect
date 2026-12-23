"""Exercise the released editor, not a development build. Use a throwaway offline profile."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import json,hashlib,sys
work=Path(__file__).resolve().parents[1]
app=work.parent/'outputs/ARK-Architect.html'
folder=app.parent/'Tideworks'
cache=work/'output/design'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
before=sha(app)
project=json.loads((folder/'Tideworks.arkwork').read_text('utf-8'))
raw=(folder/'Tideworks.json').read_bytes()
t=json.loads(raw)
driver='msedge' if 'msedge' in sys.argv else 'chrome'
with sync_playwright() as pw:
 b=pw.chromium.launch(channel=driver,headless=True,args=['--enable-webgl','--use-angle=d3d11','--enable-unsafe-swiftshader'])
 c=b.new_context(accept_downloads=True,viewport=dict(width=1552,height=960))
 c.set_offline(True)
 p=c.new_page()
 p.set_default_timeout(18000)
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)[:180]))
 p.on('request',lambda r:errors.append(r.url[:120]) if r.url.startswith(('https:','http:')) else None)
 p.on('console',lambda e:errors.append(e.text[:150])if e.type=='error'else None)
 p.on('dialog',lambda d:(errors.append(d.message[:170]),d.dismiss()))
 def el(k):return p.locator('#'+k)
 def click(k):el(k).click()
 def wait():
  el('dialog').wait_for(state='hidden')
  p.wait_for_function("document.getElementById('world').dataset.pending==='0'")
  assert el('world').get_attribute('data-failures')=='0'
  assert '275' in el('count').inner_text()
 def download(button):
  with p.expect_download() as download:click(button)
  return download.value.path().read_bytes()
 def hammer():
  click('export');el('range').select_option('all')
  data=download('getJSON');click('close')
  return data
 def projectDoc():
  saved=json.loads(download('save'))
  assert saved['survey']['layers']==project['survey']['layers']
  assert saved['locked']==[] and saved['ref']==-1
  return json.loads(saved['templateText'])
 try:
  p.goto(app.as_uri(),timeout=75000)
  el('loading').wait_for(state='detached',timeout=60000)
  for file in ['Tideworks.json','Tideworks.arkwork']:
   click('open');el('file').set_input_files(str(folder/file));wait()
   assert hammer()==raw
   print(driver,file,'exact export',len(raw),flush=True)
  assert projectDoc()==t
  click('top')
  bounds=el('world').bounding_box()
  p.mouse.click(bounds['x']+bounds['width']*.5,bounds['y']+bounds['height']*.47)
  el('input_x').wait_for(state='visible')
  val=float(el('input_x').input_value())
  el('input_x').fill(str(val+13.125))
  el('input_x').press('Enter')
  updated=projectDoc()
  assert sum(a!=b for a,b in zip(t['entries'],updated['entries']))==1
  click('undo');assert projectDoc()==t
  click('redo');assert projectDoc()==updated
  click('undo');assert projectDoc()==t and hammer()==raw
  print(driver,'10 groups, change one part, undo/redo, export unchanged',flush=True)
  click('iso');click('checks');click('audit')
  el('audit').get_by_text('重新计算').wait_for()
  proof=el('info').inner_text()
  for part in ['275 / 0','0 / 0 对','194 / 12','55','0 / 0 / 0']:assert part in proof,part
  (cache/(driver+'-proof.txt')).write_text(proof,encoding='utf-8')
  p.screenshot(path=cache/(driver+'-check.png'))
  assert not errors,errors
  print(driver,'original audit OK',flush=True)
  versions=sorted((cache/'materials').glob('Tideworks-*.json'))
  assert len(versions)==6
  report=json.loads((folder/'Materials-check.json').read_bytes())
  for ver in versions:
   click('open');el('file').set_input_files(str(ver));wait()
   data=hammer()
   assert data==ver.read_bytes()
   row=next(r for r in report['rows'] if r['id']==ver.stem[10:])
   assert row['sha256']==hashlib.sha256(data).hexdigest()
   click('checks');click('audit')
   el('audit').get_by_text('重新计算').wait_for()
   phase=el('info').inner_text()
   assert '275 / 0' in phase and '0 / 0 / 0' in phase
   assert ('8 / 3 对' if row['tier']=='金属' else '0 / 0 对') in phase
   assert not errors,errors
   print(driver,row['tier'],'OK',flush=True)
 except Exception:
  print('errors',errors,flush=True)
  p.screenshot(path=cache/(driver+'-roundtrip-error.png'))
  raise
 finally:b.close()
assert sha(app)==before
print(driver,'original workbench unchanged',before)
