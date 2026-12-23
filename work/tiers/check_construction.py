"""Offline integration check of the material preview and editor. No game process."""
import csv, io, json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
work=Path(__file__).resolve().parents[1]
dest=work.parent/'outputs'
proof=work/'output/playwright/construction-check'
proof.mkdir(parents=True,exist_ok=True)
staging='--staging' in sys.argv
entry=(work/'output/compat' if staging else dest/'Lookout-Materials')/'Preview.html'
editor=(work/'output/compat' if staging else dest)/'ARK-Architect.html'
def run(channel):
 with sync_playwright() as w:
  b=w.chromium.launch(channel=channel,headless=True,args=['--enable-webgl','--use-angle=d3d11','--enable-unsafe-swiftshader'])
  context=b.new_context(viewport={'width':1540,'height':925},accept_downloads=True)
  context.set_offline(True)
  p=context.new_page();p.set_default_timeout(45000)
  errors=[]
  p.on('pageerror',lambda e:errors.append(str(e)[:250]))
  p.on('console',lambda e:errors.append(e.text[:160]) if e.type=='error' else None)
  p.on('dialog',lambda d:(errors.append(d.message[:160]),d.dismiss()))
  p.on('request',lambda r:errors.append(r.url[:120]) if r.url.startswith(('https:','http:')) else None)
  q=p.locator
  def text(s):return q('#'+s).inner_text()
  def click(s):q('#'+s).click()
  def wait():
   p.wait_for_function("()=>!document.getElementById('loading')&&['before','after'].every(k=>document.getElementById(k)?.dataset.pending==='0')",timeout=65000)
   p.wait_for_timeout(140)
   assert p.evaluate("['before','after'].every(k=>document.getElementById(k).dataset.failures==='0')")
  def done():
   q('.br[data-state="ready"]').wait_for()
   assert not errors,errors
  def dl(s):
   with p.expect_download() as d:click(s)
   return d.value.path().read_bytes()
  def snap(s):
   p.mouse.move(2,2);p.wait_for_timeout(170)
   p.screenshot(path=proof/(channel+'-'+s+'.png'))
  try:
   start=entry.as_uri()+'#id=212&material=Metal&review=1' if staging else (entry.parent/'Steampunk-212-Metal-Check.html').as_uri()
   p.goto(start,wait_until='commit')
   done();wait();snap('metal')
   print(channel,'preview',text('brSummary')[:255],flush=True)
   assert '新增静态相交' in text('brSummary') and '18 对' in text('brSummary') and '#336' in text('brSummary')
   assert q('[data-locate]').count()==18
   assert q('[data-rank="filtered"]').count()==7
   assert q('[data-rank="clear"]').count()==9
   assert q('[data-rank="inherited"]').count()==q('[data-rank="order"]').count()==1
   csvrows=list(csv.DictReader(io.StringIO(dl('brExport').decode('utf-8-sig'))))
   assert len([x for x in csvrows if x['项目']=='新增静态相交'])==18
   click('brTry');q('#brBody').wait_for();snap('stage')
   part=json.loads(dl('brBody'));assert len(part['entries'])==614
   notes=list(csv.DictReader(io.StringIO(dl('brSteps').decode('utf-8-sig'))))
   assert len(notes)==1 and notes[0]['完整模板补件编号']=='336'
   q('[data-rank="inherited"] [data-locate]').click();wait()
   print(text('pairOrder'),flush=True)
   assert '#336 → 后 #337' in text('pairOrder') and '检测命中' in text('pairOrder')
   snap('forward')
   click('pairReverse');wait();assert '#337 → 后 #336' in text('pairOrder') and '未碰到' in text('pairOrder')
   snap('reverse');click('pairIsolate');wait();snap('context');click('pairBack');done()
   assert q('#brBody').is_visible()
   click('close')
   full=json.loads(dl('save'))
   assert part['entries']==full['entries'][:336]+full['entries'][337:]
   assert full==json.loads((dest/'Lookout-Materials/Steampunk-212/Steampunk-212-Metal.json').read_bytes())
   q('[data-tier="TEK"]').click();wait();click('diff');done();snap('tek')
   print(channel,'TEK',text('brSummary')[:226],flush=True)
   assert q('[data-rank="filtered"]').count()==2
   assert q('#brTry,#brBody').count()==0
   q('.br-basis summary').first.click();snap('tek-proof')
   assert '#344' in text('diffPairs') and '类型值' in text('diffPairs')
   q('[data-locate="0"]').click();wait();assert '#344' in text('picked');snap('roof')
   click('dismiss');click('reset');wait()
   assert not q('#pairTools').is_visible()
   q('[data-tier="Stone"]').click();wait();click('diff');done();assert q('[data-locate]').count()==0
   click('close')
   q('[data-tier="Metal"]').click();wait();click('diff');click('close')
   q('[data-tier="TEK"]').click();wait();click('diff');done();assert q('[data-locate]').count()==2
   p.set_viewport_size({'width':920,'height':720})
   assert p.evaluate("()=>document.querySelector('#content').scrollWidth<=document.querySelector('#content').clientWidth+2")
   snap('small');click('close');p.set_viewport_size({'width':1540,'height':925})
   if not staging:
    p.goto((entry.parent/'Steampunk-212-TEK-Check.html').as_uri(),wait_until='commit')
    done()
    assert q('[data-rank="filtered"]').count()==2 and '泰克' in text('dialogName')
    click('close')
   click('browse');q('#query').fill('#198');q('[data-work="198"]').click();wait()
   q('[data-tier="Metal"]').click();wait();click('diff');done()
   assert '缺少柱脚接地依据' in text('brSummary') and '81 根底柱' in text('brSummary')
   assert '#373、#422、#456' in text('brSummary') and q('#brTry').count()==0
   snap('pillars')
   print(channel,'stage, recheck, stable downloads, close and switch, pair inspection, pillar-only example OK',flush=True)
   p.goto(editor.as_uri()+'?library=1#wikily',timeout=75000)
   q('#wkSearch').wait_for();q('#wkSearch').fill('#212');click('wkOpen');q('#wholeTier').wait_for()
   click('undo');click('wholeTier');p.select_option('#newTier','金属')
   click('tierCheck');done()
   assert q('[data-locate]').count()==18
   snap('editor')
   assert json.loads(dl('tierCopy'))==full
   p.select_option('#newTier','泰克');assert q('#brSummary').count()==0
   click('tierCheck');done();assert q('[data-locate]').count()==2
   q('[data-locate="0"]').click();q('#dialog').wait_for(state='hidden')
   assert not errors,errors
   print(channel,'full editor, original scope, download, reset, locate OK',flush=True)
  except Exception:
   print('Error',errors,flush=True);print(p.locator('body').inner_text()[-990:],flush=True)
   snap('error');raise
  finally:b.close()
if __name__=='__main__':
 for c in [s for s in sys.argv[1:] if not s.startswith('--')] or ['msedge','chrome']:run(c)
