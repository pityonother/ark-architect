from browser import *
with sync_playwright() as pw:
 b,p=start(pw,1700,1020)
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.on('console',lambda m:errors.append(m.text[:300]) if m.type=='error' else None)
 def click(id):p.locator('#'+id).click()
 def settle():
  p.mouse.move(1,1)
  p.wait_for_function("document.getElementById('world').dataset.pending==='0'")
  p.wait_for_timeout(380)
  assert p.locator('#world').get_attribute('data-failures')=='0'
 def capture(id):
  settle()
  p.evaluate("document.body.classList.add('preview')")
  p.locator('#world').screenshot(path=out/('court-'+id+'.png'))
  if id=='night':
   p.locator('#world').screenshot(type='jpeg',quality=92,path=out/'court-banner.jpg')
  p.evaluate("document.body.classList.remove('preview')")
 try:
  p.add_style_tag(content='body.preview .float,body.preview #toast,body.preview #hint{visibility:hidden!important}')
  assert '351' in p.locator('#count').inner_text()
  click('grid')
  settle();p.screenshot(path=out/'court-editor.png')
  click('switchLight')
  settle();p.screenshot(path=out/'court-night-ui.png')
  click('focus')
  capture('night')
  click('look');click('day');click('lookClose')
  capture('day')
  click('look');click('studio');click('lookClose')
  capture('studio')
  click('focus')
  click('checks');click('audit')
  p.locator('#audit').get_by_text('重新计算').wait_for()
  print('Courtyard audit',p.locator('#info').inner_text()[-225:])
  assert '位置与角度吻合\n351' in p.locator('#info').inner_text()
  click('export')
  assert p.locator('#json').input_value().encode()==(here/'snap/showcase.json').read_bytes()
  with p.expect_download() as d:click('getJSON')
  assert d.value.path().read_bytes()==(here.parent/'outputs/Tek-Courtyard.json').read_bytes()
  click('close')
  click('samples');click('ex0');click('samples');click('ex5')
  assert '351' in p.locator('#count').inner_text()
  assert not errors,errors
  print('Courtyard presets, selection and JSON OK',flush=True)
 except Exception:
  p.screenshot(path=out/'failure.png');print(errors);raise
 finally:b.close()
