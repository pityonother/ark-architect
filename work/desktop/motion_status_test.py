"""Actual host-level checks of loading status, camera settings, screen capture and cancellation."""
from orbit_test import *
from PIL import Image

folder=OUT/'eaves'
folder.mkdir(exist_ok=True,parents=True)

def running_drag(p,root,dims):
    c=p.locator('#world')
    b=c.bounding_box()
    x,y=b['x']+.33*b['width'],b['y']+.45*b['height']
    p.mouse.move(x,y)
    p.evaluate("""()=>document.querySelector('#world').addEventListener('pointerdown',e=>window.orbitPointer=e.pointerId,{capture:true,once:true})""")
    p.mouse.down()
    try:
        p.evaluate("""({x,y})=>{
          const c=document.querySelector('#world'),start=performance.now()
          window.endDrag=false
          function render(now){
           if(window.endDrag)return
           c.dispatchEvent(new PointerEvent('pointermove',{bubbles:true,buttons:1,pointerId:window.orbitPointer,pointerType:'mouse',
            isPrimary:true,clientX:x+42+40*Math.sin((now-start)/370),clientY:y}))
           requestAnimationFrame(render)
          }
          requestAnimationFrame(render)
        }""",{'x':x,'y':y})
        label=p.locator('#motionStatus[data-state="moving"]')
        wait_for(lambda:'帧/秒' in label.inner_text(timeout=8000))
        badge=label.inner_text()
        assert '拖动预览' in badge and '资源就绪' in badge,badge
        p.screenshot(path=folder/'drag.png')
        # Stop inputs and invoke the real screenshot action within the same
        # animation frame so there is no time to restore by timeout.
        with p.expect_download(timeout=10000)as download:
            reduced=p.evaluate("""()=>{
             window.endDrag=true
             const canvas=document.querySelector('#world'),width=canvas.width
             document.querySelector('#shot').click()
             return [width,canvas.width]
            }""")
        assert reduced[0]<dims[0] and reduced[1]==dims[0],reduced
    finally:
        p.mouse.up();p.mouse.move(1,1)
    capture=Path(root)/'shot.png'
    download.value.save_as(capture)
    with Image.open(capture)as png:
        assert list(png.size)==dims,png.size
        png.verify()
    settle(p,910)
    assert p.locator('#motionStatus').is_hidden()
    print(badge,'screenshot',dims,flush=True)
    return badge

def status(p,root):
    p.set_viewport_size({'width':1680,'height':1120})
    use_house(p)
    ref=current(p)
    q=lambda k:p.locator('#'+k)
    dims=q('world').evaluate('c=>[c.width,c.height]')
    p.mouse.move(4,4)
    p.keyboard.press('l')
    q('lookPanel').wait_for()
    assert q('motionQuality').input_value()=='auto' and q('motionShow').is_checked()
    p.evaluate("""()=>{
      const label=document.querySelector('#motionStatus')
      window.messages=[]
      new MutationObserver(()=>{if(!label.hidden&&window.messages.at(-1)!==label.textContent)window.messages.push(label.textContent)})
       .observe(label,{attributes:true,subtree:true,childList:true,characterData:true})
      const original=window.fetch
      window.fetch=async(...args)=>{
       if(String(args[0]).endsWith('sky-day'))await new Promise(r=>window.resumeSky=()=>{window.fetch=original;r()})
       return original(...args)
      }
    }""")
    q('day').click()
    badge=p.locator('#motionStatus[data-state=loading]')
    badge.wait_for(timeout=5000)
    reading=badge.inner_text()
    assert '本机资源' in reading,reading
    p.screenshot(path=folder/'loading.png')
    p.evaluate('()=>window.resumeSky()')
    wait_for(lambda:q('stage').get_attribute('data-light')=='day')
    settle(p,990)
    assert '正在生成日光环境' in p.evaluate('()=>messages')
    assert q('motionStatus').is_hidden()
    print('loading',reading,'visible stages',p.evaluate('()=>messages.slice(-4)'),flush=True)
    # Delayed cold request, quickly cancelled by the next light.
    p.evaluate("""()=>{
     const real=window.fetch
     window.fetch=async(...args)=>{
      if(String(args[0]).endsWith('sky-night'))await new Promise(done=>window.resumeNight=()=>{window.fetch=real;done()})
      return real(...args)
     }
    }""")
    q('night').click();badge.wait_for(timeout=4000)
    q('studio').click()
    p.evaluate('()=>window.resumeNight()')
    settle(p,920)
    assert q('stage').get_attribute('data-light')=='studio'
    q('day').click();q('motionQuality').select_option('fast');q('lookClose').click()
    moving=running_drag(p,root,dims)
    rows={}
    for mode in ('fast','full','auto','hidden'):
        q('look').click()
        if mode!='hidden':q('motionQuality').select_option(mode)
        else:q('motionQuality').select_option('fast');q('motionShow').uncheck()
        q('lookClose').click()
        p.locator('#iso').click();settle(p,320)
        row=orbit(p,96)
        assert row['bytes']==row['requests']==0 and not row['pending']
        if mode in ('fast','hidden'):assert row['backbuffer'][0]<dims[0]*.69,row
        if mode=='full':assert row['backbuffer'][0]==dims[0] and any('原画' in s for s in row['hint']),row
        if mode=='hidden':assert not row['hint'],row
        assert row['restored'][:3]==dims+['still']
        rows[mode]=row
        print(mode,row['backbuffer'],row['restored'],row['hint'][:2],flush=True)
    assert current(p)==ref
    p.reload()
    wait_for(lambda:p.evaluate('()=>!!window.arkReady'))
    q('look').click()
    assert q('motionQuality').input_value()=='fast' and not q('motionShow').is_checked()
    q('lookReset').click()
    assert q('motionQuality').input_value()=='auto' and q('motionShow').is_checked()
    p.set_viewport_size({'width':1024,'height':620})
    q('motionQuality').scroll_into_view_if_needed()
    assert q('motionQuality').is_visible()
    box=q('lookPanel').bounding_box()
    assert box['y']+box['height']<=620,box
    q('lookReset').scroll_into_view_if_needed()
    for key in ['lookReset','lookClose']:
        assert q(key).evaluate("""e=>{const r=e.getBoundingClientRect()
           return e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))}"""),key
    p.screenshot(path=folder/'narrow.png')
    (folder/'status.json').write_text(json.dumps(dict(dims=dims,reading=reading,moving=moving,rows=rows),ensure_ascii=False,indent=1),'utf-8')
    print('PASS delayed sky, rapid reversal, events, auto/fast/full, hidden badge, capture, preferences, reset and narrow screen')
if __name__=='__main__':
    os.environ.setdefault('ARK_V2_EXE',str(ROOT/'outputs/ARK-Architect-V2/ARK Architect.exe'))
    with tempdir()as root,sync_playwright()as pw,editor(pw,root,'--empty')as(_,p,issues):
        status(p,root)
        assert not issues,issues
