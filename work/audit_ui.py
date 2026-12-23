from browser import *
import base64
with sync_playwright() as pw:
 b,p=start(pw,1650,980)
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 def click(i):p.locator('#'+i).click(timeout=5000)
 def get(i):return p.locator('#'+i).inner_text()
 def ready():
  p.wait_for_function("document.getElementById('world').dataset.pending==='0'")
  assert p.locator('#world').get_attribute('data-failures')=='0'
 def capture(i):
  ready()
  p.mouse.move(3,5)
  p.wait_for_timeout(400)
  p.screenshot(path=out/(i+'.png'))
 def choose(i):click('samples');click('ex'+str(i))
 def exp():
  click('export');s=p.locator('#json').input_value();click('close');return json.loads(s)
 def check_view():
  pos=p.locator('#world').bounding_box()
  return pos['x']+pos['width']*.5,pos['y']+pos['height']*.5
 try:
  for i,key in enumerate(['405','2054','1459','452','12','starter']):
   if i==5:click('room');click('doRoom')
   else:choose(i)
   if i==0:capture('full')
   if i==4:capture('twelve')
   if i==5:capture('glasshouse')
   click('focus')
   p.mouse.move(4,5);p.wait_for_timeout(400)
   ready()
   # Save the actual rendered viewport without the HUD, including its CSS backdrop.
   p.add_style_tag(content='body.preview .float,body.preview #toast,body.preview #hint{visibility:hidden!important}')
   p.evaluate("document.body.classList.add('preview')")
   p.locator('#world').screenshot(path=out/('render-'+key+'.png'))
   p.evaluate("document.body.classList.remove('preview')")
   if i==2:
    click('compare')
    capture('compareBig')
    click('compare')
   click('focus')
   print(key,'captured',flush=True)
  assert len(exp()['entries'])==43
  click('pieces');click('top')
  mx,my=check_view();p.keyboard.down('Shift');p.mouse.move(mx-105,my-105);p.mouse.down();p.mouse.move(mx+110,my+115,steps=4);p.mouse.up();p.keyboard.up('Shift')
  print('box selection',get('count'),flush=True)
  assert '已选' in get('count')
  click('deselect')
  p.mouse.click(mx,my)
  assert p.locator('#input_y').count()
  click('socket')
  capture('indiv')
  click('deselect');click('pieces');click('iso')
  click('all');click('changeTier');p.select_option('#newTier','金属');print(get('convertCount'),flush=True);click('convert')
  assert any('Floor_Metal_C' in x['structure'] for x in exp()['entries'])
  click('undo')
  click('all')
  click('symmetry');p.fill('#cx','1200');click('reflect');assert len(exp()['entries'])==86
  click('undo');assert len(exp()['entries'])==43
  click('all')
  p.locator('#slice').focus();p.keyboard.press('Home')
  assert '已选' not in get('count')
  click('sliceAll')
  choose(0);click('compare');click('undo');assert not p.locator('#compareBox').is_visible()
  choose(2);click('pieces');click('checks');click('audit')
  p.locator('#audit').get_by_text('重新计算').wait_for()
  capture('colored')
  click('pieces')
  p.locator('[data-index]:visible').first.click()
  assert '构件 #' in get('info')
  p.set_viewport_size({'width':1280,'height':720})
  choose(3);capture('laptop')
  p.set_viewport_size({'width':1920,'height':1080})
  choose(0);capture('desktop')
  assert not errors,errors
  print('Secondary tests OK',flush=True)
 except Exception:
  capture('fail2');print(errors);raise
 finally:b.close()
