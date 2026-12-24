"""Check the exported offline design review in an isolated browser profile."""
from playwright.sync_api import sync_playwright
from urllib.parse import unquote
from zipfile import ZipFile
from cq_design_publish import DEST as f, SHOTS as d
for archive in (f.with_suffix('.zip'),f.parent/'工坊原创改造-16份模板锤.zip'):
 with ZipFile(archive) as z:
  assert z.testzip() is None
  print(archive.name,len(z.namelist()))
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge',headless=True)
 p=b.new_page(viewport={'width':1440,'height':960})
 errors=[]
 p.on('pageerror',lambda exc:errors.append(str(exc)))
 p.goto((f/'index.html').as_uri())
 def imgs(q): p.locator(q).evaluate_all('els=>Promise.all(els.map(i=>i.decode()))')
 imgs('img')
 p.screenshot(path=d/'report.png',full_page=True)
 for t,n in [('inside',16),('room',10),('front',16)]:
  p.locator('#angle [data-key='+t+']').click()
  assert p.locator('.tile').count()==n
  for v in ['0','1']:
   p.locator('#version [data-key="'+v+'"]').click()
   imgs('#list img')
 n=0
 for tile in p.locator('.tile').all():
  tile.click()
  for btn in p.locator('#views button').all():
   btn.click()
   assert p.locator('figure').count()==2
   imgs('figure img')
   n+=1
   if n==1:p.screenshot(path=d/'compare.png')
   for l in p.locator('a').evaluate_all('els=>els.map(a=>a.getAttribute("href"))'):
    assert (f/unquote(l)).is_file(),l
  p.locator('summary').click()
  assert p.locator('#styles div').count()>0
  p.locator('#exit').click()
 assert n==p.evaluate('cards.reduce((x,a)=>x+Object.keys(a.views).length,0)')
 p.locator('.tile').first.click()
 for v in ['1','0','pair']:
  p.locator('#mode [data-key="'+v+'"]').click()
  assert p.locator('figure').count()==(2 if v=='pair' else 1)
 p.keyboard.press('ArrowRight')
 assert p.locator('#title').inner_text()=='青金穹庭'
 p.keyboard.press('ArrowLeft')
 assert p.locator('#title').inner_text()=='绯瓦山庄'
 p.set_viewport_size({'width':390,'height':844})
 p.locator('summary').click()
 assert p.evaluate('document.querySelector("dialog").scrollWidth<=document.querySelector("dialog").clientWidth')
 p.keyboard.press('Escape')
 assert p.evaluate('document.documentElement.scrollWidth')==390
 assert not errors,errors
 print('OK links, shots, modes, navigation, mobile layout',n)
 # Capture a compact review sheet using the report's own captions and unmodified frames.
 p.set_viewport_size({'width':1560,'height':330})
 p.evaluate("""()=>{
   const grid=document.createElement('main')
   grid.style.cssText='display:grid;grid-template-columns:1fr 1fr;gap:20px 24px;margin:18px auto'
   for(const [id,shot] of [[13,'front'],[3,'front'],[7,'front'],[16,'room'],[10,'front'],[6,'inside']]){
    openCard(cards.findIndex(c=>c.id===id),shot)
    const entry=document.createElement('div')
    const title=node('h3',cards[index].theme+'　·　'+cards[index].base)
    title.style.cssText='color:#f3ce90;font-size:20px;font-weight:500;margin-bottom:8px'
    const frames=$('images').cloneNode(true)
    frames.style.display='grid'
    frames.removeAttribute('id')
    frames.style.cssText='display:grid;grid-template-columns:1fr 1fr;gap:4px'
    entry.append(title,frames)
    grid.append(entry)
   }
   document.body.replaceChildren(grid)
 }""")
 imgs('img')
 p.screenshot(path=d/'highlights.png',full_page=True)
 b.close()
