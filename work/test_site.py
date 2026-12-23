"""Interactive user acceptance path with the local HTML and no game launch."""
from browser import *
from math import isclose
folder=here.parent/'outputs'/'GTP-Genesis'
def template(name):
 return json.loads((folder/name).read_bytes())
source=template('GTP-1999.json')
fixed=template('GTP-West-2000.json')
project=template('07-Bog-PVE.arkwork')
with sync_playwright() as pw:
 b,p=start(pw,1560,940)
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.on('dialog',lambda d:errors.append(d.message))
 p.on('request',lambda r:errors.append(r.url[:100]) if r.url.startswith(('http:','https:')) else None)
 def el(k):return p.locator('#'+k)
 def click(k):el(k).click()
 def fill(k,n):el(k).fill(str(n))
 def text(k):return el(k).inner_text()
 def stable():
  p.wait_for_function("document.querySelector('#world').dataset.pending==='0'")
  assert not errors,errors
 def snap(name):
  stable()
  p.mouse.move(1,1)
  if text('toast'):p.wait_for_function("!document.querySelector('#toast').textContent")
  p.wait_for_timeout(385)
  p.screenshot(path=out/(name+'.png'),animations='disabled')
  print('capture',name,flush=True)
 def download(k):
  with p.expect_download() as x:click(k)
  return x.value.path().read_bytes()
 def saved():return json.loads(download('save'))
 def actual():
  click('export');raw=el('json').input_value();click('close')
  return json.loads(raw)
 def openFile(name):
  click('open')
  # These fixtures compare the original hammer records, including cosmetics.
  if name.endswith('.json') and el('skImport').count():el('skImport').check()
  el('file').set_input_files(str(folder/name))
  p.wait_for_function("!document.querySelector('#dialog').open")
  stable()
 def pick(key):
  click('terrain')
  if not el('gtp').count():click('geo-site')
  click('gtp');p.select_option('#caseName',key);click('loadGTP');stable()
 def address(x,y,z,yaw,auto=False):
  click('pose')
  for k,n in zip(('landX','landY','landZ','landYaw'),(x,y,z,yaw)):fill(k,n)
  p.wait_for_timeout(260)
  click('poseAuto' if auto else 'poseSet');stable()
 try:
  p.goto(url+'#terrain');el('enableSite').wait_for()
  click('enableSite');el('openMap').wait_for()
  click('openMap')
  m=el('surveyMap').bounding_box()
  p.mouse.click(m['x']+.65*m['width'],m['y']+.57*m['height'])
  p.wait_for_timeout(250)
  assert 'XY' in text('patchStatus')
  click('commitMap')
  assert text('siteVerdict')
  a=saved()['survey']['site']
  openFile('GTP-1999.json')
  held=saved()
  assert held['survey']['site']==a and held['survey']['layers']==project['survey']['layers']
  assert actual()==source
  print('PASS select location first and import raw hammer',flush=True)
  openFile('07-Bog-PVE.arkwork')
  assert '地形支持当前建筑' in text('siteVerdict') and '200 / 200' in text('siteVerdict')
  assert '小石块 × 1' in text('seeObstacles') and '树枝 × 4' in text('seeObstacles')
  assert '12 / 12' in text('siteVerdict') and not el('repairHere').count()
  snap('verdict')
  click('compare');snap('verdictcompare');click('compare')
  click('openMap');click('mapRisks');click('mapMore');snap('verdictmap');click('mapPhoto');snap('map-photo')
  click('commitMap')
  assert saved()['survey']==project['survey']
  click('seeObstacles')
  assert p.locator('.obItem').count()==5
  assert '西南 2.3 m' in text('obList')
  snap('clutter')
  p.locator('.obItem').first.click()
  assert '#554' in text('info')
  click('obFit');snap('clutter-focus')
  click('obFind');assert actual()==source
  print('PASS clear list, select a branch, exact site despite map view change',flush=True)
  click('pose');fill('landZ',250);p.wait_for_timeout(380)
  assert '当前高度不支持' in text('poseVerdict');snap('input-spot')
  click('poseSet')
  assert '整栋降低' in text('siteVerdict')
  high=saved()['survey']['site']
  click('repairHere');assert '只调整高度' in text('approveRepair');click('approveRepair')
  lower=saved()['survey']['site']
  assert lower==dict(high,z=lower['z']) and high['z']>lower['z'] and actual()==source
  print('PASS live Z diagnosis and vertical-only repair',flush=True)
  address(82200,306536,-171.47711861945572,0)
  assert '#1064' in text('siteVerdict') and '57.7 cm' in text('siteVerdict')
  west=saved()['survey']['site']
  snap('verdictwest')
  click('showRisk');assert el('cutId').input_value()=='1064';snap('gtpsection');click('close')
  sheet=download('siteSheet').decode('utf-8-sig')
  assert '#1999 泰克柱子' in sheet and '位置' in sheet and '泰克三角地基' in sheet
  click('repairHere');snap('verdictfix')
  assert '泰克三角天花板' in text('repairPreview')
  click('cancelRepair');assert actual()==source
  click('repairHere');click('approveRepair');stable()
  assert '地形支持当前建筑' in text('siteVerdict') and '柱脚 1 / 1' in text('siteVerdict')
  snap('verdictfixed')
  assert actual()==fixed and saved()['survey']['site']==west
  click('undo');assert actual()==source and saved()['survey']['site']==west
  assert '原结构不支持' in text('siteVerdict')
  click('redo');assert actual()==fixed
  print('PASS one recommended at-site repair, cancel, apply, export, undo and redo',flush=True)
  pick('rough');click('repairHere')
  assert '2,000' in text('repairPreview') and p.locator('.fixItem').count()==10
  snap('multi-fix');click('approveRepair')
  assert json.loads(saved()['templateText'])==json.loads(template('05-Slope-supported.arkwork')['templateText'])
  click('export');assert el('getJSON').is_disabled();click('goStages')
  assert download('downloadGroups').startswith(b'PK')
  pick('clear')
  address(302226.6485,148129.7575,-53.4357,270)
  assert '区域限制' in text('siteVerdict') and not el('repairHere').count()
  snap('sitezone')
  address(4500000,4700000,0,0)
  assert '待核' in text('siteVerdict') and not el('repairHere').count()
  pick('west');p.set_viewport_size({'width':1280,'height':760});snap('site-small')
  assert p.evaluate("document.documentElement.scrollWidth<=innerWidth && document.querySelector('#info').scrollWidth <= document.querySelector('#info').clientWidth+1")
  assert not errors,errors
  print('PASS stage limit, partial map coverage, excluded areas and smaller viewport',flush=True)
 finally:b.close()
