"""Capture the real offline preview tab in an isolated MS Edge context, with no desktop or sound."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import math,subprocess,os,time
from PIL import Image,ImageStat
work=Path(__file__).resolve().parents[1]
out=work.parent/'outputs'
shots=work/'output/playwright/recorder'
shots.mkdir(parents=True,exist_ok=True)
raw=shots/'workshop-demo.mp4'
movie=out/'ARK-212-Demo.mp4'
ff=Path(os.getenv('LOCALAPPDATA'))/'Programs/OhMyGame/resources/app.asar.unpacked/node_modules/ffmpeg-static/ffmpeg.exe'
with sync_playwright() as w:
 b=w.chromium.launch(channel='msedge',headless=True,args=[
  '--window-size=1944,1172','--auto-select-tab-capture-source-by-title=Epic Steampunk Starter House',
  '--enable-webgl','--use-angle=d3d11','--enable-unsafe-swiftshader','--no-first-run'])
 c=b.new_context(accept_downloads=True,no_viewport=True)
 c.set_offline(True)
 errors=[]
 p=c.new_page()
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.goto((out/'Lookout-Materials/Preview.html').as_uri()+'#id=212&material=Stone',wait_until='commit')
 def wait():
  p.wait_for_function("()=>!document.getElementById('loading')&&document.querySelector('#after')?.dataset.pending==='0'",timeout=65000)
  assert p.evaluate("['before','after'].every(k=>document.getElementById(k).dataset.failures==='0')")
 wait()
 x,y=p.evaluate('[innerWidth,innerHeight]')
 print('viewport',x,y,p.title(),flush=True)
 assert p.locator('#afterLabel').inner_text()=='石制'
 r=c.new_page();r.on('pageerror',lambda e:errors.append(str(e)))
 r.goto((out/'ARK-Recorder.html').as_uri());r.select_option('#quality','1080')
 r.click('#start');r.locator('#stop:enabled').wait_for()
 print(r.inner_text('#state'),flush=True)
 p.bring_to_front()
 epoch=time.perf_counter()
 def act(selector,ms=850):
  p.locator(selector).first.click()
  p.wait_for_timeout(ms)
  print(round(time.perf_counter()-epoch,2),selector,flush=True)
 def orbit(sign=1,secs=2.1):
  p.mouse.move(x*.39,y*.52);p.mouse.down()
  start=time.perf_counter()
  while True:
   ratio=min(1,(time.perf_counter()-start)/secs)
   u=(1-math.cos(math.pi*ratio))/2
   p.mouse.move(x*(.39+sign*.119*u),y*(.52-.043*math.sin(math.pi*u)))
   if ratio>=1:break
   p.wait_for_timeout(8)
  p.mouse.up()
  p.wait_for_timeout(280)
 p.wait_for_timeout(900);orbit()
 act('[data-tier="Metal"]',1000);wait()
 act('[data-show="split"]',680)
 d=p.locator('#divider').bounding_box()
 p.mouse.move(d['x']+d['width']/2,d['y']+d['height']/2);p.mouse.down()
 for i in range(45):
  p.mouse.move(d['x']+d['width']/2+230*math.sin(i*math.pi/22),d['y']+d['height']/2)
  p.wait_for_timeout(14)
 p.mouse.up()
 act('[data-show="target"]',700)
 act('#diff',0);p.locator('.br[data-state="ready"]').wait_for()
 p.wait_for_timeout(1900)
 act('[data-rank="inherited"] [data-locate]',740);wait()
 orbit(-1,1.65)
 act('#pairReverse',1300);wait()
 orbit(1,1.55)
 act('#pairBack',570)
 act('#brTry',0);p.locator('#brBody').wait_for();p.wait_for_timeout(1800)
 act('#close',460);act('[data-tier="TEK"]',900);wait();orbit(-1,2.2)
 act('#diff',0);p.locator('.br[data-state="ready"]').wait_for();p.wait_for_timeout(1500)
 act('[data-locate="0"]',950);wait();orbit(1,1.5)
 act('#reset',550);wait();act('[data-preset="night"]',800);wait()
 orbit(-1,2);act('[data-preset="studio"]',880);wait()
 with r.expect_download(timeout=15000) as dl:p.close()
 dl.value.save_as(raw)
 print('recorded',raw.stat().st_size,errors,flush=True)
 assert not errors and dl.value.suggested_filename.endswith('.mp4')
 b.close()
subprocess.run([ff,'-loglevel','error','-xerror','-y','-i',raw,'-an','-vf','fps=30,format=yuv420p',
 '-c:v','libx264','-preset','veryfast','-crf','17','-movflags','+faststart',movie],check=True)
res=subprocess.run([ff,'-hide_banner','-xerror','-i',movie,'-f','null','-'],capture_output=True,check=True)
print(*[k for k in res.stderr.decode(errors='replace').splitlines() if 'Duration:' in k or 'Video: h264' in k or 'Lsize' in k],sep='\n')
subprocess.run([ff,'-loglevel','error','-y','-i',movie,'-vf','fps=1/2,scale=360:202,tile=4x5:padding=3:margin=3','-frames:v','1','-q:v','2',shots/'demo-frames.jpg'],check=True)
assert ImageStat.Stat(Image.open(shots/'demo-frames.jpg')).stddev[0]>14
