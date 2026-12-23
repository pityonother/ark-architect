from browser import *
from pathlib import Path
from urllib.parse import unquote
import csv
folder=here.parent/'outputs'
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True)
 p=b.new_page(viewport={'width':1390,'height':920})
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.goto((folder/'Construction-Review.html').as_uri())
 assert p.locator('#summary tr').count()==3 and p.locator('#examples tr').count()==5
 for k,n in [('scheduled','3,737'),('avoidOverlap','3,729'),('assumingPillarGround','4,291'),('assumingBottomGround','4,291')]:
  p.select_option('#mode',k)
  assert p.locator('#summary tr').first.locator('td').nth(3).inner_text()==n
 p.screenshot(path=out/'review.png')
 for i in range(5):
  p.locator('#tabs button').nth(i).click()
  assert p.locator('figure:visible img').evaluate('el=>el.naturalWidth')==1560
  p.locator('figure:visible img').click()
  assert p.locator('dialog').is_visible()
  p.keyboard.press('Escape')
 for html in ['Comparison.html','Construction-Review.html']:
  p.goto((folder/html).as_uri())
  for href in p.locator('a').evaluate_all("els=>els.map(el=>el.getAttribute('href'))"):
   if not href or href.startswith(('#','http')):continue
   assert (folder/unquote(href.split('#')[0])).exists(),href
 p.set_viewport_size({'width':414,'height':890})
 p.goto((folder/'Construction-Review.html').as_uri())
 assert p.evaluate('document.documentElement.scrollWidth<=window.innerWidth')
 assert not errors,errors
 b.close()
rows=list(csv.reader((folder/'Courtyard-Construction.csv').read_text('utf-8-sig').splitlines()))
assert len(rows)==352 and len({row[1] for row in rows[1:]})==351
assert max(int(row[6]) for row in rows[1:])==71
print('Review cases, five screenshots, all links, narrow layout and 351 CSV entries passed')
