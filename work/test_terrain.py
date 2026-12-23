"""Headless local file regression. Never connects to the game or a server."""
from browser import *
import csv,io,zipfile,math

folder=here.parent/"outputs"/"GTP-Genesis"
study=json.loads((here/"terrain/study.json").read_text("utf8"))
source=json.loads((folder/"GTP-1999.json").read_text("utf8"))
west=json.loads((folder/"GTP-West-2000.json").read_text("utf8"))
def verifyZip(data,t,mode):
 with zipfile.ZipFile(io.BytesIO(data)) as z:
  assert z.testzip() is None
  m=json.loads(z.read('alignment.json'))
  assert m['version']==2
  rows={}
  for stage in m['stages']:
   e=json.loads(z.read(stage['filename']))['entries']
   assert 0<len(e)<=2000 and len(e)==len(stage['ids'])
   rows.update(zip(stage['ids'],e))
  assert [rows[i] for i in range(len(rows))]==t['entries']
  if mode=='batches':
   assert m['stages'][-1]['role']=='review' and len(m['stages'][-1]['ids'])==2
  else:assert m['stages'][-1]['role']=='sunk' and len(m['stages'][-1]['ids'])==12

with sync_playwright() as pw:
 b,p=start(pw,1560,940)
 p.set_default_timeout(45000)
 errors=[];external=[]
 p.on('pageerror',lambda e:errors.append(str(e)[:180]))
 p.on('dialog',lambda d:errors.append(d.message))
 p.on('request',lambda request:external.append(request.url[:120]) if request.url.startswith(('https:','http:')) else None)
 p.on('console',lambda m:errors.append(m.text[:500]) if m.type=='error' else None)
 def el(k):return p.locator('#'+k)
 def click(k):el(k).click()
 def text(k):return el(k).inner_text()
 def fill(k,v):el(k).fill(str(v))
 def select(k,v):p.select_option('#'+k,str(v))
 def stable():
  p.wait_for_function("document.querySelector('#world').dataset.pending==='0'")
  assert not errors,errors
 def snap(k,noToast=True):
  stable()
  p.mouse.move(1,1)
  p.wait_for_timeout(480)
  if noToast and text('toast'):p.wait_for_function("!document.querySelector('#toast').textContent")
  p.screenshot(path=out/(k+'.png'),animations='disabled')
  print('cap',k,flush=True)
 def getdata():
  click('export');s=el('json').input_value();click('close')
  return json.loads(s)
 def download(k):
  with p.expect_download() as event:click(k)
  return event.value.path().read_bytes()
 def opened(path,merge=False):
  click('appendFile' if merge else 'open')
  if str(path).endswith('.json') and el('skImport').count():el('skImport').check()
  el('file').set_input_files(str(path))
  p.wait_for_function("!document.querySelector('#dialog').open")
  stable()
 def restore():
  return json.loads(download('save'))
 def gtp(case='near',drop=60):
  click('terrain')
  if not el('gtp').count():click('geo-site')
  click('gtp');select('caseName',case);fill('dropValue',drop);click('loadGTP')
  stable()
  assert '1999' in text('count') and el('area').count(),text('info')[:100]
 def moveSlider(id,n):
  el(id).evaluate("(e,n)=>{e.value=n;for(let k of ['input','change'])e.dispatchEvent(new Event(k))}",n)
 try:
  cur=getdata()
  p.goto(url+'#gtp')
  el('loadGTP').wait_for()
  click('close');assert cur==getdata()
  snap('gtp0')
  gtp()
  assert 'PVE' in text('siteBadge') and '200 / 200' in text('info')
  assert getdata()==source
  snap('gtp1')
  click('compare');snap('gtpcompare');click('compare')
  click('openMap');snap('gtpmap');click('mapPhoto');snap('gtpphoto')
  click('mapRelief');click('mapRisks');click('mapMore');click('mapMore');snap('gtprisk');click('close')
  # The study's first pass starts from the first terrain seed, yaw 0.
  click('stopSite');click('enableSite');el('searchSite').wait_for()
  click('searchSite');select('sitePriority','level');click('searchNow');el('landing0').wait_for()
  assert '3208' in text('searchProgress') and '300' in text('searchProgress')
  assert '84200' in text('landing0')
  snap('gtpres');click('landing0')
  assert getdata()==source
  click('geo-foot');click('cut');snap('gtp2')
  click('toggleDeck');snap('gtpdeck')
  click('toggleDeck')
  click('cross');el('sectionPlot').wait_for()
  click('cue1987');snap('gtpcut');click('alongY');click('zoomCut')
  moveSlider('shiftZ',200)
  assert '全楼底部风险' in text('sectionData') and '脚下悬空' in text('sectionData')
  click('cutReset');click('cutCenter');click('close')
  assert getdata()==source
  table=list(csv.reader(io.StringIO(download('groundCsv').decode('utf-8-sig'))))
  assert len(table)==498 and all(len(q)==len(table[0]) for q in table)
  assert sum(q[1]=='下沉地板' for q in table)==12
  click('geo-stage');click('solo1');snap('gtp3');click('seeAll')
  click('align1');fill('dropDeep',90);click('setDepth');click('checkAlign')
  assert '0 对' in text('alignCheck')
  click('confirmAlign')
  q=getdata()
  assert q['entries'][:-12]==source['entries'][:-12] and all(abs(i['loc']['z']-10)<.001 for i in q['entries'][-12:])
  click('undo');assert getdata()==source
  click('geo-site');click('stopSite');click('enableSite');el('searchSite').wait_for()
  click('searchSite');select('sitePriority','level');select('scope','deep');click('searchNow');el('landing0').wait_for(timeout=120000)
  assert '83729' in text('landing0') and '61.9 cm' in text('landing0'),text('landing0')
  snap('gtpdeep');click('landing0')
  assert getdata()==source
  q=restore()
  assert abs(q['survey']['site']['x']-study['samples']['best']['x'])<.01
  snap('gtpbest')
  click('openMap');click('mapPhoto');click('mapMore');snap('gtpbestmap');click('close')
  click('geo-foot');click('cut');snap('gtpbestfoot');click('cross');click('cue1987');snap('gtpbestcut');click('close')
  click('geo-site');click('seeObstacles')
  assert len(p.locator('.obItem').all())==22
  snap('gtpobjects')
  p.locator('.obItem').first.click();click('obFit');snap('gtpselected')
  click('obHome');click('obToggle');snap('gtpempty');click('obToggle')
  click('geo-site');click('stopSite');click('enableSite');el('searchSite').wait_for()
  click('searchSite');assert el('sitePriority').input_value()=='clear'
  select('scope','deep');click('searchNow');el('landing0').wait_for(timeout=180000)
  assert '372812' in text('landing0') and '81 组' in text('searchProgress'),text('landing0')
  snap('gtpofficial');click('landing0')
  assert getdata()==source
  q=restore()
  assert abs(q['survey']['site']['z']-study['samples']['clear']['z'])<.01
  snap('gtppve')
  click('openMap');click('mapRisks');click('mapMore');snap('gtppvemap');click('mapPhoto');snap('gtppvephoto');click('close')
  click('geo-clear')
  assert '下沉组关联件' in text('info') and p.locator('.obItem').count()==5
  snap('gtppveclear')
  csvobs=list(csv.reader(io.StringIO(download('obCSV').decode('utf-8-sig'))))
  assert len(csvobs)==6 and all(len(row)==10 for row in csvobs),csvobs[:2]
  assert sum('LeafyBranch' in row[2] for row in csvobs[1:])==4
  p.locator('.obItem').last.click();click('obFit');snap('gtppvefocus');click('obHome')
  click('geo-foot');click('cut');snap('gtppvefloor');click('cross');click('cue1987');snap('gtppvecut');click('close')
  click('robust');assert '81 / 81' in text('stabilityReport');snap('gtppvetol');click('close')
  click('geo-site')
  p.goto(url+'#clear');el('loadGTP').wait_for();assert el('caseName').input_value()=='clear'
  click('loadGTP');stable();assert restore()['survey']==q['survey']
  print('PASS original records, section, map, placement, depth, CSV, both searches, scene and obstacles',flush=True)
  gtp('west');click('geo-foot');click('cut');snap('gtpwest')
  click('cross');assert '57.7 cm' in text('sectionData');snap('gtpsection')
  click('zoomCut');snap('gtpzoom');click('cutVisit')
  assert el('cutFocus').count()
  click('cutFocus');assert el('cutId').input_value()=='1064';click('close')
  click('toFoot');click('robust');assert '0 / 81' in text('stabilityReport')
  click('fineSearch');el('acceptFine').wait_for()
  assert '81 / 81' in text('stabilityReport')
  snap('gtpfine');click('acceptFine')
  record=restore()
  assert abs(record['survey']['site']['x']-study['samples']['westFine']['x'])<1e-5
  assert json.loads(record['templateText'])==source
  click('undo');click('geo-foot');click('adapt');click('trialBase')
  assert '2000 件' in text('baseStats') and '1 → 0' in text('baseStats')
  snap('gtpadapt');click('applyBase');assert getdata()==west
  click('geo-foot');click('cross');assert el('cutId').input_value()=='1999'
  snap('gtpcolumn');click('close')
  click('geo-stage');verifyZip(download('downloadGroups'),west,'groups')
  verifyZip(download('downloadBatches'),west,'batches')
  click('plan');el('batchSlider').wait_for();assert el('batchSlider').get_attribute('max')=='400'
  moveSlider('batchSlider',195);snap('gtpbuilt')
  click('batchAll');click('terrain');click('geo-site')
  print('PASS micro adjustment, saved site, adapted structure & two archives',flush=True)
  gtp('rough');click('adapt');click('trialBase');el('applyBase').wait_for()
  assert '2013 件' in text('baseStats');click('applyBase')
  click('export');assert el('getJSON').is_disabled() and el('copyJSON').is_disabled() and not el('json').input_value()
  click('goStages');assert el('downloadBatches').is_visible()
  record=restore();large=json.loads(record['templateText'])
  assert len(large['entries'])==2013 and large['entries'][1987:1999]==source['entries'][1987:]
  click('geo-stage');snap('gtpstage')
  verifyZip(download('downloadGroups'),large,'groups')
  verifyZip(download('downloadBatches'),large,'batches')
  for suffix in ['groups','batches']:
   opened(folder/('GTP-Slope-2013-'+suffix+'.zip'));saved=restore()
   assert json.loads(saved['templateText'])==large
   assert saved['survey']==record['survey']
  for it in study['samples'].values():
   if 'project' not in it['files']:continue
   fp=folder/it['files']['project']['file'];opened(fp)
   saved=restore()
   assert saved==json.loads(fp.read_text('utf8')),fp.name
  opened(folder/'01-Bog.arkwork')
  p.reload();el('siteBadge').wait_for();assert not el('dialog').is_visible()
  assert getdata()==source
  click('terrain');click('geo-site')
  print('PASS phase limits, downloadable stages, reload, all demo projects',flush=True)

  for k in ['Arctic','Lunar','Ocean','Volcanic','Bog','free']:
   select('area',k)
   p.wait_for_function("k=>document.querySelector('#area')?.value===k && document.querySelector('#siteBadge').innerText.includes(k==='free'?'自由地形':({Arctic:'雪山',Bog:'沼泽',Ocean:'海洋',Volcanic:'火山',Lunar:'月球'})[k])",arg=k)
   stable()
  select('landShape','slope');fill('slopeX',8);fill('slopeY',0);click('updateFree')
  click('pose');el('useWater').check();fill('waterZ',0);fill('landYaw',12);click('poseAuto')
  click('brush');fill('dzBrush',220);box=el('surveyMap').bounding_box()
  for x,y in [(.45,.35),(.51,.4),(.59,.5)]:
   p.mouse.click(box['x']+box['width']*x,box['y']+box['height']*y)
   p.wait_for_timeout(180)
  snap('gtpbrush')
  click('commitMap')
  saved=restore();s=saved['survey']['site']
  assert s['shape']=='slope' and len(s['strokes'])==3 and s['water']==0
  assert json.loads(saved['templateText'])==source
  snap('gtpterrain')
  click('searchSite');select('yawSteps',0);fill('radius',8);click('searchNow');click('close')
  click('stopSite');p.wait_for_timeout(600);assert el('siteBadge').is_hidden()
  click('reset');click('yes');click('terrain');select('area','free');click('enableSite');el('landShape').wait_for()
  click('pose');fill('landZ',-100);click('poseSet')
  p.locator('.card').filter(has_text='泰克地基').first.click();click('top')
  box=el('world').bounding_box()
  mx=box['x']+box['width']/2;my=box['y']+box['height']/2
  p.mouse.move(mx,my);p.wait_for_timeout(280)
  print('ground placement',text('hint'),flush=True)
  assert '贴合地表' in text('hint')
  p.mouse.click(mx,my);p.keyboard.press('Escape')
  single=getdata()['entries'];assert len(single)==1 and single[0]['loc']['z']>100
  click('terrain');click('geo-stage')
  opened(here/'template-452-building-1.json',True)
  assert len(getdata()['entries'])==13
  click('terrain');click('geo-stage');assert el('align1').count()
  click('align1');fill('gx',1700);fill('gYaw',90);click('checkAlign');click('confirmAlign')
  after=getdata()
  assert abs(sum(v['loc']['x'] for v in after['entries'][1:])/12-1700)<.001
  click('undo')
  p.set_viewport_size({'width':1280,'height':760});gtp()
  snap('gtpsmall')
  assert not errors and not external,(errors,external)
  print('PASS real maps, free brush, water, placement, template overlay, responsive view; offline',flush=True)
 except Exception:
  p.screenshot(path=out/'terrain-failure.png')
  print('STATE',text('info')[:290],text('modal')[:145],errors[:2],flush=True)
  raise
 finally:b.close()
