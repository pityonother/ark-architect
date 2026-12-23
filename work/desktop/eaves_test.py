"""Compare Tek eaves against 2.0.0, including shader response, lighting switches and final full-size restores."""
from orbit_test import *
from PIL import Image
import numpy as np

prior=ROOT/'local-data/restores/v2.0.0-verified/outputs/ARK-Architect-V2/ARK Architect.exe'
folder=OUT/'eaves'
folder.mkdir(parents=True,exist_ok=True)
def front(p):
    p.locator('#iso').click()
    b=p.locator('#world').bounding_box()
    x,y=int(b['x']+b['width']*.57),int(b['y']+b['height']*.56)
    p.mouse.move(x,y);p.mouse.down()
    p.mouse.move(x+b['height']*.155,y+b['height']*.027,steps=16)
    p.mouse.up();p.mouse.move(b['x']+b['width']/2,b['y']+b['height']/2)
    p.mouse.wheel(0,-315);p.mouse.move(3,4)
    settle(p,900)
def light_time(p,key):
    return p.evaluate("""async key=>{
        const raf=()=>new Promise(requestAnimationFrame)
        const start=performance.now();document.getElementById(key).click()
        while(document.getElementById('stage').dataset.light!==key || +document.getElementById('world').dataset.pending){
            if(performance.now()-start>8000)throw Error('Light did not settle')
            await raf()
        }
        await raf();await raf()
        return +(performance.now()-start).toFixed(1)
    }""",key)
def glow(p,value):
    p.locator('#glowEv').evaluate("""(e,n)=>{e.value=n;e.dispatchEvent(new Event('input'))}""",value)
    settle(p,250)

def compare(pw,label,exe):
    with tempdir()as root,editor(pw,root,'--empty',exe=exe)as(_,p,issues):
        p.set_viewport_size({'width':1680,'height':1120});use_house(p)
        original=current(p)
        p.mouse.move(1,1);p.keyboard.press('Escape')
        front(p)
        p.locator('#look').click()
        for key in ['studio','day','night']:
            if key!='studio':light_time(p,key)
            for level in (100,0):
                glow(p,level);snap(p,folder/f'{label}-{key}-{level}.png')
            glow(p,100)
        light_time(p,'studio')
        times=[light_time(p,k) for _ in range(5) for k in ('day','studio')]
        print(label,'day/studio switch',times,'median',statistics.median(times),flush=True)
        assert current(p)==original and not issues,issues
        return original,times
def response():
    data={}
    for key in ['studio','day','night']:
        for label in ['before','after']:
            a,b=[np.asarray(Image.open(folder/f'{label}-{key}-{n}.png')).astype(float)[:,:,:3]for n in (100,0)]
            diff=np.max(np.abs(a-b),2)
            data[key+'-'+label]={'mean':float(diff.mean()),'lit':int(np.sum(diff>20)),'hot':int(np.sum(diff>58))}
        print(key,data[key+'-before'],data[key+'-after'])
    assert data['day-after']['lit']<.65*data['day-before']['lit']
    return data

def run():
    os.environ.setdefault('ARK_V2_EXE',str(ROOT/'outputs/ARK-Architect-V2/ARK Architect.exe'))
    with sync_playwright()as pw:
        a,old=compare(pw,'before',prior)
        b,new=compare(pw,'after',Path(os.environ['ARK_V2_EXE']))
        assert a==b
        result={'before':old,'after':new,'pixels':response(),'templateSame':True}
        (folder/'response.json').write_text(json.dumps(result,indent=2))
if __name__=='__main__':run()
