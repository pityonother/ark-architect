"""Photograph each unique, valid template in
the local editor's 3D viewport. No game sessions or author images are edited.
Run from work/ with Python + Playwright and a headless Chrome installation.
"""
from assets import *
from playwright.sync_api import sync_playwright
def jobs(force=False):
    rows=load(CACHE/'browse.json')['items']
    outputs=CACHE/'models';outputs.mkdir(parents=True,exist_ok=True)
    seen=set()
    for r in sorted(rows,key=lambda r:bool(coverkey(r))):
        if coverkey(r) and not force:continue
        for key in links(r):
            f=file('originals',key)
            if not f.is_file():continue
            raw=f.read_bytes();h=sig(raw)
            target=outputs/(h+'.jpg')
            if h in seen or (target.is_file() and target.with_suffix('.json').is_file()):continue
            seen.add(h)
            t=json.loads(raw)
            if not t.get('entries'):continue
            yield r['slug']+'-'+h[:10],f,target,len(t['entries'])
def unified_jobs():
    rows=load(ROOT/'tiers'/'eligible.json')['items']
    seen=set()
    for w in rows:
        for f in w['files']:
            h=f['hash']
            if h in seen or not (f['from'] or f['skins']):continue
            seen.add(h)
            target=CACHE/'unified-models'/(h+'.jpg')
            if target.is_file() and target.with_suffix('.json').is_file():
                meta=load(target.with_suffix('.json'))
                if meta['sha']==f['digest'] and meta['image']==sig(target.read_bytes()):continue
            src=CACHE/'unified'/(h+'.json')
            assert sig(src.read_bytes())==f['digest']
            yield w['id']+'-'+h[:10],src,target,f['n']
def draw(src,allworks=False,limit=0,unified=False):
    batch=list(unified_jobs() if unified else jobs(allworks))
    if limit:batch=batch[:limit]
    log('Cover render queue',len(batch))
    if not batch:return
    errors={}
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome',headless=True,args=['--enable-webgl','--use-angle=d3d11','--enable-unsafe-swiftshader'])
        issues=[]
        def alert(d):
            issues.append(d.message[:180]);d.dismiss()
        p=browser.new_page(viewport={'width':1220,'height':760},device_scale_factor=1)
        p.context.set_offline(True)
        p.on('pageerror',lambda e:issues.append(str(e)[:180]))
        p.on('dialog',alert)
        p.set_default_timeout(16000)
        p.goto(src.as_uri(),timeout=90000)
        p.locator('#loading').wait_for(state='detached',timeout=60000)
        p.locator('#grid').click()
        p.add_style_tag(content='body main {display:block!important} body #stage{position:fixed!important;top:0;left:0;width:480px;height:288px;z-index:30} body #stage>*:not(canvas){visibility:hidden!important} #world {width:100%!important;height:100%!important}')
        p.mouse.move(1010,605)
        canvas=p.locator('#world')
        assert canvas.bounding_box()['width']==480
        for j,(k,f,target,n) in enumerate(batch):
            try:
                issues.clear()
                p.evaluate("document.querySelector('#count').textContent = ''")
                p.locator('#file').set_input_files(str(f))
                p.wait_for_function("""count=>document.getElementById('count').textContent.startsWith(count+' 件')&&document.getElementById('world').dataset.pending==='0'""",arg=n)
                p.evaluate('()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(1))))')
                assert canvas.get_attribute('data-failures')=='0'
                assert p.evaluate("""([n,title])=>{const t=JSON.parse(JSON.parse(localStorage['ark-architect:local:1']).templateText);return t.entries.length===n && (t.name||'')===title}""",[n,load(f).get('name')or''])
                if issues:raise ValueError(str(issues[:2]))
                image=canvas.screenshot(type='jpeg',quality=83,timeout=10000)
                validate('covers',image)
                save(target,image)
                put(target.with_suffix('.json'),{'id':k,'sha':sig(f.read_bytes()),'pieces':n,'view':'iso','image':sig(image)})
            except Exception as e:
                errors[k]=[str(e)[:120],issues[:2]]
                log('Render failed',k,errors[k])
                if len(errors)>7:break
            if (j+1)%25==0 or j+1==len(batch):log('3D covers',j+1,'/',len(batch),'issues',len(errors))
        put(CACHE/'render-errors.json',errors)
        browser.close()
        if errors:raise ValueError('Check missing renders')
if __name__=='__main__':
    src=ROOT.parent/'outputs'/'ARK-Architect.html'
    if '--shell' in sys.argv:src=ROOT/'output/playwright/base-build/shell.html'
    draw(src,'--all' in sys.argv, next((int(x)for x in sys.argv if x.isdigit()),0),'--unified' in sys.argv)

