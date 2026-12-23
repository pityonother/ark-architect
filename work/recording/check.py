"""End-to-end local capture of a disposable workshop tab. Only this profile's workshop is selected."""
import sys, os, subprocess, re
from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image,ImageStat,ImageChops
root=Path(__file__).resolve().parents[2]
out=root/'outputs'
shots=root/'work/output/playwright/recorder'
shots.mkdir(parents=True,exist_ok=True)
target='Epic Steampunk Starter House'
ff=Path(os.getenv('LOCALAPPDATA'))/'Programs/OhMyGame/resources/app.asar.unpacked/node_modules/ffmpeg-static/ffmpeg.exe'
def check(channel='msedge',quality='1080',mode='click'):
 args=['--window-size=2560,1440','--auto-select-tab-capture-source-by-title='+target,'--enable-webgl','--use-angle=d3d11','--enable-unsafe-swiftshader','--no-first-run','--disable-features=msEdgeSidebarV2']
 with sync_playwright() as w:
  b=w.chromium.launch(channel=channel,headless=True,args=args)
  c=b.new_context(accept_downloads=True,no_viewport=True)
  c.set_offline(True)
  p=c.new_page()
  p.goto((out/'Lookout-Materials/Steampunk-212.html').as_uri(),wait_until='commit')
  p.wait_for_function("()=>!document.getElementById('loading')&&document.querySelector('#after')?.dataset.pending==='0'",timeout=65000)
  print(channel,p.title(),flush=True)
  assert target in p.title()
  r=c.new_page()
  print('tab size',p.evaluate('[innerWidth,innerHeight,devicePixelRatio]'))
  errors=[]
  r.on('pageerror',lambda e:errors.append(str(e)))
  r.on('console',lambda m:print(m.type,m.text[:125],flush=True))
  r.goto((out/'ARK-Recorder.html').as_uri())
  r.screenshot(path=shots/'ready.png')
  r.select_option('#quality',quality)
  r.click('#start')
  try:r.wait_for_function("()=>!document.querySelector('#stop').disabled",timeout=9000)
  except:
   print(r.inner_text('article'),errors,flush=True)
   raise
  print(r.inner_text('article'),flush=True)
  print(r.evaluate('()=>[stream.getTracks().length,stream.getVideoTracks()[0].getSettings(),recorder.mimeType]'),flush=True)
  r.wait_for_timeout(700)
  r.screenshot(path=shots/'capturing.png')
  p.bring_to_front()
  for key in ['Stone','Metal','TEK']:
   p.locator('[data-tier="'+key+'"]').click()
   p.wait_for_function("()=>document.querySelector('#after')?.dataset.pending==='0'")
   p.mouse.move(720,550);p.mouse.down()
   for step in range(33):
    p.mouse.move(720+step*6,550+step)
    p.wait_for_timeout(22)
   p.mouse.up()
   p.wait_for_timeout(520)
  r.bring_to_front()
  with r.expect_download(timeout=11000) as d:
   if mode=='ended':p.close()
   else:r.click('#stop')
  path=shots/(channel+'-'+quality+'-'+mode+Path(d.value.suggested_filename).suffix)
  d.value.save_as(path)
  print('saved',path,path.stat().st_size,'errors',errors,flush=True)
  assert r.evaluate('()=>!stream&&!recorder&&!!url') and not errors
  r.screenshot(path=shots/'finished.png')
  b.close()
 assert path.stat().st_size>50000
 if ff.is_file():
  res=subprocess.run([ff,'-hide_banner','-i',path,'-fps_mode','passthrough','-enc_time_base','1:1000000','-f','null','-'],capture_output=True,encoding='utf-8',errors='replace')
  print(*[l for l in res.stderr.splitlines() if 'Video: h264' in l or 'Lsize' in l or 'error' in l or 'Duration:' in l or 'monoton' in l][:8],sep='\n')
  assert 'corrupt decoded frame' not in res.stderr and 'error while decoding' not in res.stderr
  assert ('2560x1440' if quality=='1440' else '1920x1080') in res.stderr
  assert res.returncode==0 and 'Video:' in res.stderr and 'Audio:' not in res.stderr
  im=[]
  for i,st in enumerate([1.4,4.65]):
   frame=path.with_name(path.stem+str(i)+'.jpg')
   subprocess.run([ff,'-loglevel','error','-y','-i',path,'-ss',str(st),'-frames:v','1','-vf','scale=960:-1','-q:v','2',frame],check=True)
   im.append(Image.open(frame).convert('RGB'))
   assert ImageStat.Stat(im[-1]).stddev[0]>12
  print('diff',ImageStat.Stat(ImageChops.difference(*im)).mean)
  assert sum(ImageStat.Stat(ImageChops.difference(*im)).mean)>2
if __name__=='__main__':check(*sys.argv[1:])
