"""Exercise local report controls with all network traffic disabled."""
from host_test import *
with sync_playwright()as pw:
 with pw.chromium.launch(channel='msedge',headless=True)as browser:
    p=browser.new_page(viewport={'width':1350,'height':856})
    p.context.set_offline(True)
    issues=[]
    p.on('pageerror',lambda ex:issues.append(str(ex)))
    p.on('console',lambda msg:issues.append(msg.text[:190])if msg.type=='error' else None)
    p.goto((ROOT/'outputs/V2-Review/泰克屋檐与镜头.html').as_uri())
    p.wait_for_timeout(300)
    def snap(name):
       p.screenshot(path=OUT/f'report201-{name}.png',animations='disabled')
    snap('primary')
    print('initial',p.locator('#frame').get_attribute('aria-valuenow'),issues[:4])
    for screen in [(1350,856),(1024,690),(390,844)]:
        p.set_viewport_size({'width':screen[0],'height':screen[1]})
        p.locator('#compare').click()
        p.locator('.sample').first.click()
        p.locator('[data-light=day]').click()
        p.locator('[data-zoom=focus]').click()
        p.wait_for_timeout(200)
        if screen[0]<1200:
            p.evaluate('window.scrollTo(0,0)')
            snap('mobile-'+str(screen[0]))
        assert p.evaluate('()=>document.documentElement.scrollWidth<=innerWidth')
        for i in (0,1,2):
            p.locator('.sample').nth(i).click()
            for light in ['day','studio']+(['night']if i==0 else []):
                p.locator('[data-light='+light+']').click()
                for power in (['100','0']if i==0 else ['100']):
                    if i==0:p.locator('#glow').select_option(power)
                    p.evaluate('()=>Promise.all([...document.querySelectorAll(".layer img")].map(i=>i.decode()))')
                    assert p.evaluate('()=>document.querySelectorAll(".layer img")[0].naturalWidth===1141')
            for v in ['all','detail','focus']:p.locator('[data-zoom='+v+']').click()
            p.locator('#frame').focus()
            for key,n in [('Home','0'),('ArrowRight','5'),('End','100')]:
                p.keyboard.press(key)
                assert p.locator('#frame').get_attribute('aria-valuenow')==n
            p.locator('#frame').dblclick()
            assert p.locator('#frame').get_attribute('aria-valuenow')=='50'
        p.locator('#measure').click()
        p.wait_for_timeout(150)
        p.evaluate('window.scrollTo(0,0)')
        snap('perf-'+str(screen[0]))
        assert p.evaluate('()=>document.documentElement.scrollWidth<=innerWidth')
        for profile in ['standard','large']:
            p.select_option('#screen',profile)
            print(screen,profile,p.locator('#pixels').inner_text(),p.locator('#switchTime').inner_text())
        for state in ('drag','loading'):
            p.locator('[data-name='+state+']').click()
            p.evaluate('()=>document.getElementById("shot").decode()')
        assert p.evaluate('()=>[...document.links].every(e=>e.href.startsWith("file:"))')
    assert not issues,issues
    print('PASS layout, offline, scenes, light, pointer, keyboard and timing tabs')
