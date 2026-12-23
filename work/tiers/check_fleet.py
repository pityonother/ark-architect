"""Compare offline browser downloads to lossless stock, without touching a game or user tab."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import json,sys,zlib,io,zipfile,hashlib
work=Path(__file__).resolve().parents[1]
out=work.parent/'outputs'
stock=work/'output/fleet/stocks'
proof=work/'output/playwright/versions'
proof.mkdir(parents=True,exist_ok=True)
db=json.loads((work/'tiers/fleet-index.json').read_text('utf-8'))
lib=json.loads((work/'tiers/eligible.json').read_text('utf-8'))
def item(w,t,i=1):
    f=next(f for v in lib['items'] if v['id']==str(w) for f in v['files'] if f['order']==i)
    r=json.loads((stock/(f['hash']+'.json')).read_text())['files'][t]
    b=(stock/(f['hash']+'.bin')).read_bytes()[r['pos']:r['pos']+r['len']]
    b=b if r['z'] else zlib.decompress(b,-15)
    assert hashlib.sha256(b).hexdigest()==r['sha']
    return b
def same(b,a):
    if b==a:return
    def files(z):
        with zipfile.ZipFile(io.BytesIO(z)) as archive:
            assert archive.testzip() is None
            return {k:archive.read(k) for k in archive.namelist()}
    assert a.startswith(b'PK') and files(b)==files(a),'Export differs from selected stock'
def run(channel):
 with sync_playwright() as w:
  b=w.chromium.launch(channel=channel,headless=True,args=['--enable-webgl','--use-angle=d3d11','--enable-unsafe-swiftshader'])
  c=b.new_context(viewport={'width':1530,'height':960},accept_downloads=True)
  c.set_offline(True)
  p=c.new_page();p.set_default_timeout(16000)
  errors=[]
  p.on('pageerror',lambda e:errors.append(str(e)[:230]))
  p.on('console',lambda e:errors.append(e.text[:180]) if e.type=='error' else None)
  p.on('request',lambda r:errors.append(r.url[:120]) if r.url.startswith(('https:','http:')) else None)
  p.on('dialog',lambda d:(errors.append(d.message[:160]),d.dismiss()))
  q=p.locator
  def click(k):q('#'+k).click()
  def text(k):return q('#'+k).inner_text()
  def shot(k):
   p.wait_for_timeout(280)
   p.screenshot(path=proof/(channel+'-'+k+'.png'))
  def dl(selector):
   with p.expect_download(timeout=19000) as x:q(selector).first.click()
   f=x.value;print(' >',f.suggested_filename,flush=True)
   return f.path().read_bytes()
  def search(i,t):
   q('#flSearch').fill('#'+str(i))
   q('#flTier').select_option(t)
   assert q('.flRow').count()>=1,text('flCount')
  def fit():
   assert p.evaluate("['content','popup','flList'].every(id=>{let x=document.getElementById(id);return x.scrollWidth<=x.clientWidth+2})")
  def unpack(blob,target):
   with zipfile.ZipFile(io.BytesIO(blob)) as z:
    assert z.testzip() is None
    return z.read(next(n for n in z.namelist() if n.endswith(target)))
  try:
   p.goto((out/'Wikily-Construction.html').as_uri(),wait_until='commit',timeout=60000)
   q('#flCount').wait_for(timeout=50000)
   assert text('flCount').startswith(str(db['stats']['fixed'])+' '),text('flCount')
   assert '13,188' in text('content')
   fit();shot('library')
   for k,n in [('all','13,188'),('residual',str(db['stats']['left'])),('ground','41'),('risk','146'),('unassigned','20'),('limit','6')]:
    q('#flMode').select_option(k)
    assert text('flCount').startswith(n+' '),(k,text('flCount'))
   q('#flMode').select_option('fixed');click('flNext');click('flPrev')
   p.set_viewport_size({'width':390,'height':810});fit();shot('phone')
   p.set_viewport_size({'width':1530,'height':960})
   for i,t,name,part in [(710,'Stone','石制',1),(2294,'Stone','石制',1),(2280,'Stone','石制',1),(2295,'Stone','石制',1),(1941,'Wood','木制',1),(2660,'Stone','石制',2),(4294967343,'Metal','金属',1),(4294967579,'Wood','木制',1),(212,'Metal','金属',1),(1139,'Stone','石制',1)]:
    search(i,name)
    row=next(x for x in q('.flRow').all() if '第 '+str(part)+' 份' in x.inner_text())
    same(dl('[data-flsave="'+row.locator('[data-flsave]').get_attribute('data-flsave')+'"]'),item(i,t,part))
   q('[data-flopen]').first.click();q('#popup').wait_for(state='hidden')
   assert '分段' in text('saveLabel')
   same(dl('#save'),item(1139,'Stone'))
   same(unpack(dl('#zip'),'-Stone-Stages.zip'),item(1139,'Stone'))
   click('fleetHint')
   q('.br[data-state="ready"]').wait_for(timeout=65000)
   assert '6 → 0' in text('flSummary') and '9 件' in text('flSummary'),text('flSummary')
   shot('detail')
   q('.flSummary summary').click();q('[data-flpair]').first.click()
   q('#pairTools').wait_for()
   assert '#' in text('pairOrder')
   click('dismiss')
   q('#scope').select_option('泰克')
   assert q('#fleetHint').is_hidden()
   assert not dl('#save').startswith(b'PK')
   click('fleet');search(4294967579,'木制');q('[data-flopen]').first.click()
   assert '调序' in text('saveLabel')
   same(dl('#save'),item(4294967579,'Wood'))
   same(unpack(dl('#zip'),'-Wood-Ordered.json'),item(4294967579,'Wood'))
   shot('whole')
   print(channel,'browser version library OK',flush=True)
   p.goto((out/'ARK-Architect.html').as_uri()+'?library=1#wikily',timeout=75000)
   for i,t,name,mode in [(1139,'Stone','石制','分段'),(4294967579,'Wood','木制','调序')]:
    q('#wkSearch').wait_for()
    q('#wkSearch').fill('#'+str(i))
    q('#wkTarget').select_option(t)
    assert mode in text('wkBuildState')
    same(dl('#wkBuildSave'),item(i,t))
    if i==1139:shot('gallery')
    click('wkOpen');click('wholeTier')
    q('#newTier').select_option(name)
    q('#versionTier').wait_for()
    assert mode in text('versionTier'),text('versionTier')
    same(dl('#tierCopy'),item(i,t))
    click('convert');click('export')
    q('#exportVersion').wait_for()
    assert mode in text('exportVersion')
    same(dl('#getJSON'),item(i,t))
    if mode=='分段':
     assert q('#copyJSON').is_hidden()
     p.keyboard.press('Escape')
     click('samples')
    else:
     assert q('#json').input_value().replace('\r\n','\n')==item(i,t).decode().replace('\r\n','\n')
   p.keyboard.press('Escape')
   click('samples');q('#wkSearch').fill('#1941');q('#wkTarget').select_option('Wood')
   click('wkBuildOpen');q('#wk').wait_for(state='hidden')
   click('export');q('#exportVersion').wait_for();same(dl('#getJSON'),item(1941,'Wood'))
   assert not errors,errors
   print(channel,'editor version matching and downloads OK',flush=True)
  except Exception:
   print('Errors',errors,flush=True);print(q('body').inner_text()[-640:],flush=True)
   shot('error');raise
  finally:b.close()
if __name__=='__main__':
 for name in sys.argv[1:] or ['msedge','chrome']:run(name)
