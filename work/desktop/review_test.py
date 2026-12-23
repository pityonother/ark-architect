"""Verify the local comparisons and their downloadable evidence on both installed browsers."""
from host_test import ROOT,OUT,sync_playwright

def review(browser,shots):
    page=browser.new_page(viewport={'width':1440,'height':960})
    page.context.set_offline(True)
    issues=[]
    page.on('pageerror',lambda e:issues.append(str(e)[:150]))
    page.on('console',lambda m:issues.append(m.text[:160]) if m.type=='error' else None)
    page.on('request',lambda r:issues.append(r.url[:80])if r.url.startswith(('https:','http:'))else None)
    path=ROOT/'outputs/V2-Review/对照报告.html'
    page.goto(path.as_uri())
    assert not issues,issues
    assert page.locator('#tabs button').count()==page.locator('#results tr').count()==4
    assert '40 次' in page.locator('#lead').inner_text()
    for ref in page.locator('a[href]').evaluate_all("els=>els.map(x=>x.getAttribute('href'))"):
        assert ref.startswith('#')or(path.parent/ref).is_file(),ref
    for name in ('empty','garden','steampunk','starter'):
        page.locator(f'[data-key="{name}"]').click()
        page.evaluate("()=>Promise.all([...document.images].map(i=>i.decode()))")
        assert page.evaluate("()=>[...document.images].every(i=>i.naturalWidth===998&&i.naturalHeight===849)")
        assert page.locator('#charts .bar-row').count()==6
        assert page.locator('#loaded').inner_text().endswith('MiB')
        for key,value in [('Home','0%'),('End','100%')]:
            page.locator('#slider').press(key)
            assert page.locator('#visual').evaluate("el=>el.style.getPropertyValue('--x')")==value
    page.locator('#slider').evaluate("e=>{e.value=50;e.dispatchEvent(new Event('input'))}")
    page.mouse.move(1,1)
    page.locator('#slider').blur()
    for x,y in [(1440,960),(1024,680),(412,900)]:
        page.set_viewport_size({'width':x,'height':y})
        assert page.evaluate("()=>document.documentElement.scrollWidth<=innerWidth+1")
        if shots:page.screenshot(path=OUT/('review-'+str(x)+'.png'),full_page=True)
    assert not issues,issues
    page.close()

if __name__=='__main__':
    with sync_playwright()as pw:
        for name in ('msedge','chrome'):
            b=pw.chromium.launch(channel=name,headless=True)
            try:review(b,name=='msedge')
            finally:b.close()
            print(name,'offline comparison, all local links, slider, four scenes and three sizes OK')
