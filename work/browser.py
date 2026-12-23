from playwright.sync_api import sync_playwright
from pathlib import Path
import json,sys,os
here=Path(__file__).resolve().parent
out=here/'output'/'playwright'
out.mkdir(parents=True,exist_ok=True)
url=Path(os.environ.get('ARK_TEST_HTML',here.parent/'outputs'/'ARK-Architect.html')).resolve().as_uri()
def start(pw,width=1560,height=942):
 b=pw.chromium.launch(channel='chrome',headless=True,args=['--enable-webgl','--use-angle=d3d11','--enable-unsafe-swiftshader'])
 p=b.new_page(viewport={'width':width,'height':height},accept_downloads=True)
 p.on('pageerror',lambda e:print("ERROR",str(e)[:280],flush=True))
 p.on('console',lambda msg:print('console', msg.text[:260],flush=True) if msg.type in ('error','warning') else None)
 p.on('dialog',lambda d:(print('DIALOG',d.message),d.dismiss()))
 p.set_default_timeout(20000)
 p.goto(url)
 p.wait_for_timeout(1200)
 print('startup',p.locator('body').inner_text()[:70],flush=True)
 return b,p
if __name__=="__main__":
 with sync_playwright() as pw:
  b,p=start(pw)
  p.screenshot(path=out/'first.png')
  print('startup screenshot',flush=True)
  if len(sys.argv)>1:
   for i in [1,2,3,4]:
    p.locator('#samples').click()
    p.locator('#ex'+str(i)).click()
    p.wait_for_timeout(300)
    p.locator('#world').screenshot(path=out/f'scene{i}.png')
    print('sample',i,flush=True)
  b.close()
