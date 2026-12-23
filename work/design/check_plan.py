from pathlib import Path
from playwright.sync_api import sync_playwright
import sys
work=Path(__file__).resolve().parents[1]
out=work.parent/'outputs/Tideworks'
cache=work/'output/design'
driver='msedge' if 'msedge' in sys.argv else 'chrome'
with sync_playwright() as w:
 b=w.chromium.launch(channel=driver,headless=True)
 c=b.new_context(accept_downloads=True,viewport={'width':1470,'height':940})
 c.set_offline(True)
 p=c.new_page()
 p.set_default_timeout(6500)
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)[:200]))
 p.on('request',lambda r:errors.append(r.url[:120]) if r.url.startswith(('https:','http:')) else None)
 p.on('console',lambda e:errors.append(e.text[:180]) if e.type=='error' else None)
 def shot(name):
  p.wait_for_timeout(170)
  if driver=='chrome':p.screenshot(path=cache/('plan-'+name+'.png'),full_page=True)
 def measure():
  assert p.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
  assert p.locator('#plan').bounding_box()['width']>256
  assert p.locator('nav button[aria-pressed=true]').count()==1
  for el in p.locator('.trip:visible,nav button,.link').all():
   assert el.evaluate("b=>b.scrollWidth<=b.clientWidth+1"),el.inner_text()
 try:
  p.goto((out/'Tideworks-Plan.html').as_uri())
  p.locator('.trip').first.wait_for()
  measure();shot('main')
  for i,k in enumerate(['35.10','29.85','38.40','21.15']):
   p.locator('.trip').nth(i).click()
   assert k in p.locator('#caption').inner_text()
   assert p.locator('circle').count()==(4 if i==1 else 3)
   assert p.locator('#trace polyline').count()>=4
   if i==0:shot('first')
  for i,s in enumerate(['upper','entire','night'],start=1):
   p.locator('nav button').nth(i).click();measure();shot(s)
   assert not p.locator('#choices').is_visible() and p.locator('#other').is_visible()
  p.locator('.back').click();assert '21.15' in p.locator('#caption').inner_text()
  for link in p.locator('a[download]').all():
   with p.expect_download() as d:link.click()
   name=link.get_attribute('download')
   assert d.value.path().read_bytes()==(out/name).read_bytes(),name
  p.locator('.trip').nth(1).click()
  for width,height in [(1920,1080),(1366,768),(1024,768),(850,900),(390,844),(320,660)]:
   p.set_viewport_size({'width':width,'height':height});measure()
   if width in (1366,390):shot(str(width))
  print(driver,'Views, four journeys, all downloads, desktop to mobile widths checked',flush=True)
  assert not errors,errors
 except Exception:
  print(errors,flush=True);shot('error');raise
 finally:b.close()
