"""Offline regression for ASA metal roofs. Replays identical model-space camera paths.
Capture fresh pixels from the WebGL framebuffer, not a gallery image.
"""
from pathlib import Path
import sys, json, subprocess
from playwright.sync_api import sync_playwright
base=Path(__file__).resolve().parent
subprocess.run(['node',str(base/'bench.cjs')],check=True)
def run(browser):
 with sync_playwright()as w:
  b=w.chromium.launch(channel=browser,headless=True,args=['--enable-webgl','--use-angle=d3d11','--enable-unsafe-swiftshader'])
  p=b.new_page(viewport=dict(width=800,height=570))
  p.context.set_offline(True)
  issues=[]
  p.on('pageerror',lambda e:issues.append(str(e)[:280]))
  p.on('console',lambda m:issues.append(m.text[:260])if m.type=='error'else None)
  params=[
   ('isolated',dict(scene='one'),dict()),
   ('inside',dict(scene='one',material='faces'),dict()),
   ('neighbour',dict(scene='pair'),dict(d=5678,angle=.31)),
   ('rotate',dict(scene='all'),dict(d=5678,angle=.34,elev=.47,delta=.00055,step=0)),
   ('selected',dict(scene='all',highlight=True),dict(d=5678,angle=.34,elev=.47,delta=.00055,step=0)),
   ('day',dict(scene='all',preset='day'),dict(d=5678,angle=.34,elev=.47,delta=.00055,step=0)),
   ('night',dict(scene='all',preset='night'),dict(d=5678,angle=.34,elev=.47,delta=.00055,step=0)),
   ('close',dict(scene='one'),dict(d=660,angle=.34,elev=.55,delta=.00055,step=0)),
   ('far',dict(scene='one'),dict(d=17000,angle=.38,legacyNear=1.0))]
  results={}
  try:
   for mode in ['legacy','live']:
    p.goto((base/'bench.html').as_uri()+'?mode='+mode)
    info=p.evaluate('window.info')
    assert info['log']==(mode=='live'),info
    res=results[mode]={'caps':info}
    for name,setup,cam in params:
     ready=p.evaluate('(s)=>window.setup(s)',setup)
     assert not ready['errors'] and ready['ready']==0,ready
     assert not issues,issues
     score=p.evaluate('(o)=>window.batch(o)',{'frames':24,**cam})
     res[name]={'camera':cam,'setup':setup,**score}
     print(browser,mode,name,'large changes %.5f%% peak %.5f%% mean %.2f'%(100*score['fraction'],100*score['max'],score['mean']),flush=True)
    assert not issues,issues
   (base/(browser+'-results.json')).write_text(json.dumps(results,indent=2),'utf8')
   old,new=results['legacy'],results['live']
   assert new['isolated']['fraction']<.003
   assert new['inside']['flips']<.002
   for name,_,_ in params:
    assert new[name]['mean']>3
    assert new[name]['fraction']<.02,(name,new[name])
    if old[name]['fraction']>.06:assert new[name]['fraction']<old[name]['fraction']*.2
  finally:b.close()
if __name__=='__main__':
 for browser in sys.argv[1:]or['msedge','chrome']:run(browser)
