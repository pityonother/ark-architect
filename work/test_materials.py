"""Check that light/material changes touch only the viewport, including .template JSON."""
from browser import *
import hashlib
with sync_playwright() as pw:
 b,p=start(pw,1620,980)
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.on('console',lambda m:errors.append(m.text[:1400]) if m.type=='error' else None)
 def click(id):p.locator('#'+id).click()
 def exp():
  click('export');s=p.locator('#json').input_value().encode();click('close');return s
 p.add_style_tag(content='body.preview .float,body.preview #toast,body.preview #hint{visibility:hidden!important}')
 def settle():
  p.mouse.move(1,1)
  p.wait_for_function("document.getElementById('world').dataset.pending==='0'")
  p.wait_for_timeout(240)
  assert p.locator('#world').get_attribute('data-failures')=='0'
 def capture(name,ui=False):
  settle()
  if ui:p.screenshot(path=out/(name+'.png'));return
  p.evaluate("document.body.classList.add('preview')")
  pic=p.locator('#world').screenshot(path=out/(name+'.png'))
  p.evaluate("document.body.classList.remove('preview')")
  return hashlib.sha256(pic).digest()
 try:
  click('room');click('doRoom')
  before=exp()
  assert before==(here/'snap'/'starter.json').read_bytes()
  p.keyboard.press('l');assert p.locator('#lookPanel').is_visible()
  a=capture('tek-studio')
  click('plain');c=capture('tek-plain')
  click('real');click('day');d=capture('tek-day')
  click('night');n=capture('tek-night')
  capture('tek-ui',True)
  assert len({a,c,d,n})==4
  def slide(k,value):
   p.locator('#'+k+'Ev').evaluate("(el,v)=>{el.value=v;el.dispatchEvent(new Event('input'))}",value)
  slide('glow',0);n0=capture('tek-off')
  slide('glass',215);n1=capture('tek-dark')
  assert len({n,n0,n1})==3
  click('lookReset');click('lookClose')
  assert exp()==before
  print('Lighting presets, separate emission/opacity and byte-identical JSON OK',flush=True)
  click('top');pt=p.locator('#world').bounding_box()
  p.mouse.click(pt['x']+pt['width']*.5,pt['y']+pt['height']*.5)
  assert '放置条件' in p.locator('#info').inner_text()
  p.locator('#materialSource summary').click()
  print(p.locator('#materialSource').inner_text()[:300],flush=True)
  assert 'MI_Tek' in p.locator('#materialSource').inner_text()
  p.locator('#rules summary').click()
  assert 'bRequires' in p.locator('#rules').inner_text() or 'Foundation' in p.locator('#rules').inner_text()
  click('deselect');click('iso')
  click('checks');click('audit')
  p.locator('#audit').get_by_text('重新计算').wait_for()
  assert '放置条件复核' in p.locator('#info').inner_text()
  print('Inspector and placement review OK',flush=True)
  assert not errors,errors
 except Exception:
  p.screenshot(path=out/'fail-look.png');print(errors);raise
 finally:b.close()
