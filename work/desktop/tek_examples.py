"""Render unconverted half-roof examples and export an actual rotating #2054 from the installed editor."""
from eaves_test import *
from integration import share_page,examine

other=[('1141',916,0,22),('1082',1510,70,10)]

def load_original(p,num,n,straight,inverted):
    q=lambda k:p.locator('#'+k)
    q('samples').click();q('wkSearch').fill('#'+num)
    q('wkSkins').uncheck()
    q('wkOpen').click()
    q('wk').wait_for(state='hidden')
    wait_for(lambda:p.locator('#count').inner_text().startswith(str(n)+' 件'))
    settle(p)
    raw=current(p)
    entries=raw['entries']
    assert len(entries)==n
    assert sum('BP_Roof_Half_Tek_C' in r['structure'] for r in entries)==straight
    assert sum('BP_Roof_Half_Tek_Inverted_C' in r['structure'] for r in entries)==inverted
    p.mouse.move(1,1)
    q('iso').click();settle(p,410)
    return raw

def check_other(pw,label,exe):
    result=[]
    with tempdir()as temp,editor(pw,temp,'--empty',exe=exe)as(_,p,issues):
        p.set_viewport_size({'width':1680,'height':1120})
        for num,n,straight,inverted in other:
            t=load_original(p,num,n,straight,inverted)
            for key in ('studio','day'):
                light(p,key)
                snap(p,folder/f'{label}-{num}-{key}.png')
            assert current(p)==t and not issues,issues
            result.append(t)
            print(label,num,n,straight,inverted,flush=True)
    return result

def share(pw,exe):
    with tempdir()as temp,editor(pw,temp,'--empty',exe=exe)as(_,p,issues):
        p.set_viewport_size({'width':1680,'height':1120})
        use_house(p)
        t=current(p)
        front(p)
        light(p,'day')
        dst=share_page(p,'hillside',False)
        assert t==current(p) and not issues,issues
    with pw.chromium.launch(channel='msedge',headless=True,args=['--enable-webgl','--use-angle=d3d11'])as browser:
        examine(browser,dst,390)
    print('Standalone share',dst.name,dst.stat().st_size,flush=True)

def main():
    exe=Path(os.environ.get('ARK_V2_EXE',ROOT/'outputs/ARK-Architect-V2/ARK Architect.exe'))
    with sync_playwright()as pw:
        a=check_other(pw,'before',prior)
        b=check_other(pw,'after',exe)
        assert a==b
        for num,*_ in other:
            for light_key in ('studio','day'):
                old,new=[np.array(Image.open(folder/f'{key}-{num}-{light_key}.png'),dtype=np.int16) for key in ('before','after')]
                d=np.max(np.abs(old[:,:,:3]-new[:,:,:3]),2)
                assert (d>24).sum()>10 and (d>24).mean()<.25,((d>24).sum(),d.mean())
                print(num,light_key,'visible pixel changes',int((d>24).sum()))
        share(pw,exe)

if __name__=='__main__':main()
