"""Matched V1 Edge and V2 WebView2 profiles. Never opens or reads the user's browser."""
from host_test import ROOT, OUT, app_path, editor, tempdir, wait_for, sync_playwright
import argparse, base64, hashlib, json, os, platform, shutil, statistics, time
import psutil
from pathlib import Path
from datetime import datetime,timezone
from io import BytesIO
from PIL import Image,ImageChops,ImageStat

V1=ROOT/'outputs/ARK-Architect.html'
V2=ROOT/'outputs/ARK-Architect-V2/ARK Architect.exe'
SIZE={'width':1520,'height':939}
CASES={'empty':0,'starter':351,'garden':62,'steampunk':615}
FLAGS={'empty':['--empty'],'starter':[],'garden':['--garden'],'steampunk':[]}
KEY='ark-architect:local:1'
INIT="""(() => {
 const r=Element.prototype.remove;
 Element.prototype.remove=function(...args){
   const isLoading=this.id==='loading',v=r.apply(this,args);
   if(isLoading)requestAnimationFrame(()=>requestAnimationFrame(()=>{window.arkFirstPaint=performance.now()}));
   return v
 }
})();"""
STATE="""()=>{const c=document.getElementById('world'), gl=c.getContext('webgl2'),
 dbg=gl.getExtension('WEBGL_debug_renderer_info')
 return {draw:performance.timeOrigin+window.arkFirstPaint, pageMs:Math.round(window.arkFirstPaint),
 name:document.getElementById('project').innerText, count:document.getElementById('count').innerText,
 viewport:[innerWidth,innerHeight],canvas:[c.width,c.height],dpr:devicePixelRatio,
 gpu:dbg?gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL):gl.getParameter(gl.RENDERER),
 texErrors:+c.dataset.failures}
}"""
def textkey(v):
    return hashlib.sha256(json.dumps(v,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()

def private(pid):
    proc=psutil.Process(pid)
    renderer=[];all_bytes=0;n=0
    for child in [proc,*proc.children(recursive=True)]:
        try:
            args=child.cmdline()
            size=child.memory_info().private
        except psutil.NoSuchProcess:continue
        n+=1;all_bytes+=size
        if '--type=renderer' in args:renderer.append(size)
    if not renderer:raise RuntimeError('No isolated renderer process')
    return {'rendererMiB':round(max(renderer)/1048576,1),'totalMiB':round(all_bytes/1048576,1),'processes':n}

def interaction(page):
    # Measure from the actual DOM click. Wait for the first visible thumbnail
    # and two animation frames. Do not include typing time in the opening cost.
    gallery=page.evaluate("""async()=>{
        const frame=()=>new Promise(r=>requestAnimationFrame(r)), start=performance.now()
        document.getElementById('samples').click()
        for(;;){
            const a=document.querySelectorAll('#wkGrid .wkCard')
            if(a.length===24&&a[0].querySelector('img')?.naturalWidth)break
            if(performance.now()-start>25000)throw Error('Gallery timeout')
            await frame()
        }
        await frame();await frame()
        return Math.round(performance.now()-start)
    }""")
    page.locator('#wkSearch').fill('#212')
    page.locator('#wkGrid [data-work="212"]').wait_for()
    page.locator('#wkSkins').check()
    ms=page.evaluate("""async()=>{
        const frame=()=>new Promise(r=>requestAnimationFrame(r)), start=performance.now()
        document.getElementById('wkOpen').click()
        for(;;){
            if(!document.getElementById('wk').open&&document.getElementById('count').innerText.startsWith('615 件')
              &&document.getElementById('world').dataset.pending==='0')break
            if(performance.now()-start>25000)throw Error('Sample timeout')
            await frame()
        }
        await frame();await frame()
        return Math.round(performance.now()-start)
    }""")
    page.wait_for_timeout(600)
    assert '570 / 570' in page.locator('#info').inner_text()
    assert page.locator('#world').get_attribute('data-failures')=='0'
    return dict(galleryMs=gallery,open212Ms=ms)

def measure(page,pid,scene,version,t0,issues,folder,iteration):
    wait_for(lambda:page.evaluate("()=>!!window.arkFirstPaint && document.getElementById('world')?.dataset.pending==='0'"),60)
    page.wait_for_timeout(1500)
    state=page.evaluate(STATE)
    state['launchMs']=round(state.pop('draw')-t0)
    assert state['launchMs']>=state['pageMs']>0
    assert state['count'].startswith(str(CASES[scene])+' 件') and not state['texErrors'],state
    assert state['viewport']==list(SIZE.values()) and state['dpr']==1,state
    ram=[]
    for _ in range(3):
        ram.append(private(pid))
        page.wait_for_timeout(100)
    state.update({k:statistics.median(x[k] for x in ram) for k in ram[0]})
    if version=='V2':
        stats=page.evaluate("()=>arkAssets.send('stats')")
        state.update(bytes=stats['readBytes'],groups=stats['groups'],requests=stats['requests'],
                     sync=page.evaluate("()=>arkAssets.stats().inline"))
        assert not stats['errors'] and state['sync']==0,state
        if scene=='empty':assert set(stats['groups'])=={'index','thumb'}
    else:state.update(bytes=V1.stat().st_size)
    body=page.evaluate("k=>localStorage.getItem(k)",'ark-architect:showroom:1' if scene=='garden' else KEY)
    template=json.loads(json.loads(body)['templateText'])
    assert len(template['entries'])==CASES[scene]
    state['template']=textkey(template)
    data=base64.b64decode(page.evaluate("()=>document.getElementById('world').toDataURL().split(',')[1]"))
    state['viewportHash']=hashlib.sha256(data).hexdigest()
    if not iteration:(folder/(version+'-'+scene+'.png')).write_bytes(data)
    if scene=='starter':state.update(interaction(page))
    assert not issues,issues
    return state

def legacy(pw,scene,folder,drafts,iteration):
    start=time.time_ns()/1e6
    browser=pw.chromium.launch(channel='msedge',headless=True,args=['--enable-webgl','--use-angle=d3d11',
        '--disable-backgrounding-occluded-windows','--disable-renderer-backgrounding','--disable-extensions'])
    try:
        page=browser.new_page(viewport=SIZE)
        page.context.set_offline(True)
        issues=[];page.on('pageerror',lambda e:issues.append(str(e)[:240]))
        page.on('console',lambda m:issues.append(m.text[:200]) if m.type=='error' else None)
        init=INIT
        if scene in drafts:init+='\nlocalStorage.setItem('+json.dumps(KEY)+','+json.dumps(drafts[scene])+');'
        page.add_init_script(script=init)
        page.goto(V1.as_uri()+('?showroom=1' if scene=='garden' else ''),timeout=85000)
        cdp=browser.new_browser_cdp_session()
        pid=next(row['id']for row in cdp.send('SystemInfo.getProcessInfo')['processInfo']if row['type']=='browser')
        result=measure(page,pid,scene,'V1',start,issues,folder,iteration)
        return dict(result,engine=browser.version)
    finally:browser.close()

def modern(pw,scene,folder,drafts,iteration):
    with tempdir() as root:
        if scene=='steampunk':shutil.copyfile(drafts['db'],Path(root)/'workspace.db')
        start=time.time_ns()/1e6
        with editor(pw,root,*FLAGS[scene])as(proc,p,issues):
            result=measure(p,proc.pid,scene,'V2',start,issues,folder,iteration)
            return dict(result,engine=json.loads((Path(root)/'ready.json').read_bytes())['msedge'])

def fixtures(pw,root,scenes):
    blank={'dataVersion':1,'name':'Empty performance study','creator':'Player','description':'','miscData':'','snapOverrides':[],'entries':[]}
    drafts={'empty':json.dumps({'arkArchitect':1,'locked':[],'ref':-1,'survey':None,'templateText':json.dumps(blank)})}
    if 'steampunk' in scenes:
        with editor(pw,root,'--empty')as(_,p,issues):
            p.locator('#samples').click();p.locator('#wkSearch').fill('#212')
            p.locator('#wkSkins').check();p.locator('#wkOpen').click()
            p.locator('#wk').wait_for(state='hidden')
            p.locator('#project:has-text("Steampunk")').wait_for()
            body=p.evaluate("k=>localStorage.getItem(k)",KEY)
            assert len(json.loads(json.loads(body)['templateText'])['entries'])==615 and not issues
            p.evaluate("s=>arkAssets.send('save',{kind:'snapshot',body:s})",body)
            drafts.update(steampunk=body,db=Path(root)/'workspace.db')
    return drafts

def compare(folder,scene,rows):
    for k in ('gpu','canvas','template','name'):
        assert len({str(row[k])for row in rows})==1,(scene,k,[row[k]for row in rows])
    with Image.open(folder/('V1-'+scene+'.png'))as old,Image.open(folder/('V2-'+scene+'.png'))as new:
        diff=ImageChops.difference(old.convert('RGBA'),new.convert('RGBA'))
        means=ImageStat.Stat(diff).mean
        bands=diff.split()
        maximum=ImageChops.lighter(ImageChops.lighter(*bands[:2]),ImageChops.lighter(*bands[2:]))
        return dict(rgbaMean=[round(x,5)for x in means],identical=all(x==0 for x in means),
                    maxDelta=maximum.getextrema()[1],different=sum(maximum.histogram()[1:]),
                    sizes=list(new.size),distinctImages=len({row['viewportHash'] for row in rows}))

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--trials',type=int,default=5)
    cli.add_argument('--scenes',nargs='+',choices=CASES,default=list(CASES))
    cli.add_argument('--name',type=str,choices=('probe','benchmark','repeat'),default='benchmark')
    args=cli.parse_args()
    assert 1<=args.trials<=20
    os.environ.setdefault('ARK_V2_EXE',str(V2))
    folder=OUT/args.name;folder.mkdir(parents=True,exist_ok=True)
    readings=[]
    with tempdir()as root,sync_playwright()as pw:
        d=fixtures(pw,root,args.scenes)
        for i in range(args.trials):
            for j,k in enumerate(args.scenes):
                order=[('V1',legacy),('V2',modern)]
                if (i+j)%2:order.reverse()
                for label,call in order:
                    item=call(pw,k,folder,d,i)
                    readings.append(dict(iteration=i+1,scene=k,version=label,**item))
                    print(i+1,k,label,item['launchMs'],item['pageMs'],item['rendererMiB'],item['totalMiB'],item['bytes'],item['engine'],item['gpu'] if i+j==0 else '',flush=True)
                    (folder/'partial.json').write_text(json.dumps(readings,ensure_ascii=False,indent=1),encoding='utf-8')
    result={'time':datetime.now(timezone.utc).isoformat(),'os':platform.platform(),'cores':os.cpu_count(),
            'ramGiB':round(psutil.virtual_memory().total/2**30,1),'trials':args.trials,'data':readings,'scenes':{}}
    for k in args.scenes:
        rows=[row for row in readings if row['scene']==k]
        entry={'visual':compare(folder,k,rows)}
        for v in ['V1','V2']:
            group=[row for row in rows if row['version']==v]
            metrics=['launchMs','pageMs','rendererMiB','totalMiB','bytes']
            if k=='starter':metrics+=['galleryMs','open212Ms']
            entry[v]={x:statistics.median(r[x]for r in group) for x in metrics}
        result['scenes'][k]=entry
        print(k,entry,flush=True)
    (folder/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__':main()
