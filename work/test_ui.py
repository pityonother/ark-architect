from browser import *
from math import isclose
import hashlib
def baseline(f):
 # The five local fixtures are all single-tier once greenhouse is excluded.
 # Verify the working copy against the author record independently of UI JS.
 v=json.loads(f.read_bytes())
 for e in v['entries']:
  if 'greenhouse' in e['structure'].lower():continue
  e.update(skin='None',skinId=0,skinVariant=0,skinData=dict(floatParams=[],nameParams=[],objectParams=[],stringParams=[]))
 return v
with sync_playwright() as pw:
 b,p=start(pw,1440,900)
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)[:230]))
 p.on('dialog',lambda d:errors.append(d.message))
 def click(k):p.locator('#'+k).click(timeout=5500)
 def key(k):p.keyboard.press(k)
 def text(k):return p.locator('#'+k).inner_text()
 def fill(k,s):p.locator('#'+k).fill(str(s))
 def pick(i):click('samples');click('ex'+str(i))
 def data(k='added'):
  click('export')
  p.select_option('#range',k)
  s=p.locator('#json').input_value()
  click('close')
  return json.loads(s)
 def capture(name):p.screenshot(path=out/(name+'.png'))
 try:
  for i,name in enumerate(['405','2054','1459','452','452-1']):
   pick(i)
   orig=here/('template-'+(name+'-building-0' if i!=4 else '452-building-1')+'.json')
   click('export')
   payload=p.locator('#json').input_value().encode()
   assert json.loads(payload)==baseline(orig),name
   packaged=here/'wikily/cache/unified'/(hashlib.sha256(orig.read_bytes()).hexdigest()+'.json')
   if packaged.is_file():assert payload==packaged.read_bytes(),name
   with p.expect_download() as d:click('getJSON')
   assert d.value.path().read_bytes()==payload,name
   click('close')
   print('Export bytes verified',name,flush=True)
   click('checks');click('audit');p.locator('#audit').get_by_text('重新计算').wait_for(timeout=8000)
   print('Audit:',text('info').split('检查结果')[-1][:45],flush=True)
   click('properties')
  click('top')
  view=p.locator('#world')
  box=view.bounding_box();mx=box['x']+box['width']*.5;my=box['y']+box['height']*.5
  p.mouse.click(mx,my+40)
  print('selected',text('info')[:150],flush=True);capture('selected')
  assert p.locator('#input_x').count()
  click('finish')
  assert not p.locator('#finishSkin').count() and '染色区域' in text('modal')
  p.locator('[data-dye="1"]').click()
  click('finishApply');assert any(1 in e.get('colors',[]) for e in data()['entries'])
  click('undo');assert data()==baseline(orig)
  p.mouse.click(mx,my+40)
  fill('input_x','321.228');key('Enter')
  updated=data();assert sum(e['loc']['x']==321.228 for e in updated['entries'])==1
  click('undo');assert data()==baseline(orig);click('redo');assert updated==data()
  click('undo');p.mouse.click(mx,my+40);click('anchor');click('lock')
  assert len(data()['entries'])==11;assert len(data('all')['snapOverrides'])==1
  with p.expect_download() as d:click('save')
  saved=d.value.path().read_bytes()
  click('reset');click('yes')
  click('open');p.locator('#file').set_input_files(dict(name="test.arkwork",mimeType="text/plain",buffer=saved))
  assert len(data()['entries'])==11 and len(data('all')['entries'])==12
  print('Select, exact edits, undo/redo, lock and project reload OK',flush=True)
  click('reset');click('yes');click('top');p.mouse.click(mx,my)
  print('new',text('count'),text('status'),flush=True)
  assert len(data()['entries'])==1
  p.locator('.card').filter(has_text='泰克墙').first.click()
  p.mouse.move(mx+36,my)
  print('hint',text('hint'),flush=True);capture('placing')
  p.mouse.click(mx+36,my);key('Escape')
  after=data()
  print('new entries',[(e['structure'].split('.')[-1],e['loc'],e['rot']) for e in after['entries']],flush=True)
  assert len(after['entries'])==2 and isclose(after['entries'][1]['loc']['z'],200)
  click('reset');click('yes');click('array');fill('arrcols',20);fill('arrrows',20);click('make')
  assert len(data()['entries'])==400
  print('Placement, snap to foundation, 20x20 array OK',flush=True)
  click('remove');assert len(data()['entries'])==0
  click('undo');assert len(data()['entries'])==400
  gtp=Path(r'C:\Program Files (x86)\Steam\steamapps\common\ARK Survival Ascended\ShooterGame\Saved\StructureTemplates\GTP HQ 3.0 Functional and Efficient.template')
  click('open');p.locator('#file').set_input_files(str(gtp))
  assert data()==baseline(here/'template-452-building-0.json')
  print('Native GTP -> base appearance with matching coordinates, structure types, colors and metadata',flush=True)
  pick(0);click('compare');capture('compare');click('compare')
  click('open');fill('paste',(here/'template-1459-building-0.json').read_text());click('readPaste')
  p.locator('#dialog').wait_for(state='hidden')
  assert data()['snapOverrides']==[277,278]
  print('Text paste OK',flush=True)
  if p.locator('#room').count():
   click('room');click('doRoom')
   assert data()==json.loads((here/'snap'/'starter.json').read_bytes())
   print('Starter exact',flush=True)
  assert not errors,errors
  print('All UI tests passed.',flush=True)
 except Exception as err:
  capture('fail');print('errors',errors,flush=True);raise
 finally:b.close()
