"""Open each generated raw copy via the original local workbench's file import."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import json,hashlib
work=Path(__file__).resolve().parent.parent
root=work.parent/'outputs'
folder=root/'Lookout-Materials'
app=root/'ARK-Architect.html'
def sha(p):
 with p.open('rb')as f:
  return hashlib.file_digest(f,'sha256').hexdigest()
baseline=sha(app)
files=[folder/('Lookout-'+name+'.json') for name in ['original-161','base','Thatch','Wood','Adobe','Stone','Metal','TEK']]
files+=sorted((work/'output/playwright/base-build').glob('Steampunk-212-*.json'))
assert len(files)==14
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='chrome',headless=True,args=['--enable-webgl','--use-angle=d3d11','--enable-unsafe-swiftshader'])
 p=b.new_page(viewport=dict(width=1632,height=930))
 p.context.set_offline(True)
 p.set_default_timeout(30000)
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)[:200]))
 p.on('console',lambda e:errors.append(e.text[:150])if e.type=='error'else None)
 p.on('dialog',lambda d:(errors.append(d.message[:200]),d.dismiss()))
 try:
  p.goto(app.as_uri(),timeout=65000)
  p.locator('#loading').wait_for(state='detached')
  def click(k):p.locator('#'+k).click()
  for f in files:
   original=json.loads(((folder/'Lookout-base.json') if 'original' in f.name else f).read_bytes())
   click('open')
   p.locator('#file').set_input_files(str(f))
   p.locator('#dialog').wait_for(state='hidden')
   p.wait_for_function("document.getElementById('world').dataset.pending==='0'")
   assert p.locator('#world').get_attribute('data-failures')=='0'
   click('export')
   p.select_option('#range','all')
   contents=p.locator('#json').input_value()
   assert json.loads(contents)==original,f.name
   if 'original'not in f.name:assert contents.encode('utf-8')==f.read_bytes()
   click('close')
   assert not errors,errors
   print(f.name,'OK',flush=True)
 finally:b.close()
assert sha(app)==baseline
print('Verified base import and all material variants in the current editor. Editor unchanged during checks.',flush=True)
