from browser import *
import csv,io
with sync_playwright() as pw:
 b,p=start(pw,1560,940)
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.on('console',lambda m:errors.append(m.text[:1400]) if m.type=='error' else None)
 def click(k):p.locator('#'+k).click()
 def text(k):return p.locator('#'+k).inner_text()
 def exp():
  click('export');s=p.locator('#json').input_value();click('close')
  return s
 def snap(n):
  p.mouse.move(1,1)
  p.wait_for_function("document.querySelector('#world').dataset.pending==='0'")
  p.wait_for_timeout(470)
  p.screenshot(path=out/(n+'.png'))
  assert not errors,errors
 def step(n):
  p.locator('#batchSlider').evaluate("(e,v)=>{e.value=v;for(let k of ['input','change'])e.dispatchEvent(new Event(k))}",n)
 def pick(i):
  click('samples');click('ex'+str(i))
 try:
  raw=exp();assert len(json.loads(raw)['entries'])==351
  click('plan');p.locator('#batchSlider').wait_for()
  print(text('info')[:160],flush=True)
  assert p.locator('#batchSlider').get_attribute('max')=='71'
  step(52);snap('plan')
  assert '第 52 / 71 批' in text('info')
  click('batchPrev');assert '第 51 / 71 批' in text('info')
  click('batchPlay');p.wait_for_timeout(980);click('batchPlay')
  assert '第 51 / 71 批' not in text('info')
  with p.expect_download() as event:click('batchCsv')
  table=list(csv.reader(io.StringIO(event.value.path().read_bytes().decode('utf-8-sig'))))
  assert len(table)==352 and len(set(r[1] for r in table[1:]))==351
  assert exp()==raw
  click('batchFirst');click('batchNext');click('batchAll')
  p.fill('#locateNum','275');click('locateEntry')
  click('trace');click('collisionBox')
  assert p.locator('.chain button').count()>1
  snap('chain')
  click('jumpPlan');assert '第 ' in text('info')
  click('properties');p.keyboard.press('Control+a')
  click('finish');assert p.locator('[data-dye]').count()==127
  p.locator('[data-zone="4"]').click();p.locator('[data-dye="67"]').click()
  snap('palettes');click('finishApply');click('deselect')
  snap('cobalt')
  e=json.loads(exp())['entries'];print('DYED',sum(bool(i['colors']) for i in e),flush=True)
  assert sum(bool(i['colors']) for i in e)>200
  assert all(not i['colors'] or i['colors']==[0,0,0,0,67,0] for i in e)
  click('undo');assert exp()==raw
  pick(0);orig=exp();click('checks');click('audit')
  p.locator('[data-pair]').first.wait_for()
  p.locator('[data-pair]').first.click()
  assert '隐藏碰撞线框' in text('info')
  snap('intersect');assert orig==exp()
  click('plan');click('avoidOverlap');assert '暂缓' in text('info')
  click('checks');p.locator('[data-pair]').first.click()
  # The template loads as base pieces. Changing the selected pair can edit
  # only dye slots, without bringing back skins or disturbing the build.
  before=json.loads(orig)['entries']
  assert all(e['skin']=='None' and not e['skinId'] and not e['skinVariant']
             and not any(e['skinData'].values()) for e in before if 'greenhouse' not in e['structure'].lower())
  click('finish')
  assert p.locator('#finishSkin').count()==0 and p.locator('#finishApply').is_disabled()
  p.locator('[data-dye="67"]').click();click('finishApply')
  after=json.loads(exp())['entries']
  assert len(after)==len(before)
  changed=[(a,b) for a,b in zip(before,after) if a!=b]
  assert 1<=len(changed)<=2 and all(67 in b['colors'] and {**a,'colors':b['colors']}==b for a,b in changed)
  click('undo');assert exp()==orig
  p.keyboard.press('Control+a');click('finish')
  p.locator('[data-dye="99"]').click();click('finishApply');click('deselect')
  snap('frontier-gray')
  pick(1);orig=exp();click('plan');p.locator('#assume').wait_for()
  assert p.locator('#batchSlider').get_attribute('max')=='0'
  p.select_option('#assume','bottom')
  print('底柱',text('info')[:105],flush=True)
  p.select_option('#assume','all')
  print(text('info')[:170],flush=True)
  assert int(p.locator('#batchSlider').get_attribute('max'))>=78
  assert exp()==orig
  click('batchFirst');click('batchNext');snap('pillar')
  click('checks')
  p.locator('#info .proof summary').first.click()
  p.locator('#info .proof [data-index]').first.click()
  assert '构件 #' in text('info')
  pick(2);snap('public-paint')
  click('plan');click('samples');click('ex5')
  p.wait_for_timeout(1000)
  assert exp()==raw
  assert not errors,errors
  print('PASS planning, trace, wire, collision, dyes, base appearance, undo, CSV, source, stale job',flush=True)
 except Exception:
  p.screenshot(path=out/'plan-failure.png');print(text('info')[:400],errors[:1],flush=True);raise
 finally:b.close()
