"""Offline end-to-end checks for the local skin browser and existing editor."""
from browser import *
import gzip
target=Path(os.environ.get('ARK_TEST_HTML',here.parent/'outputs/ARK-Architect.html')).resolve()
report=out if desktop else here/'output/skins'
report.mkdir(parents=True,exist_ok=True)
channel=os.environ.get('ARK_CHANNEL','chrome')
with sync_playwright() as pw:
    if desktop:browser,page=native_page(pw,1520,928)
    else:
        browser=pw.chromium.launch(channel=channel,headless=True,args=['--enable-webgl','--use-angle=d3d11','--enable-unsafe-swiftshader'])
        page=browser.new_page(viewport={'width':1520,'height':928},accept_downloads=True)
        page.context.set_offline(True)
    page.set_default_timeout(16000)
    errors=[]
    page.on('dialog',lambda dialog:(errors.append(dialog.message),dialog.dismiss()))
    page.on('pageerror',lambda error:errors.append(str(error.stack)[:580]))
    page.on('request',lambda req:errors.append(req.url[:80]) if external_request(req)else None)
    page.on('console',lambda m:errors.append(m.text[:250])if m.type=='error' else None)
    q=lambda id:page.locator('#'+id)
    click=lambda id:q(id).click()
    text=lambda id:q(id).inner_text()
    fill=lambda id,s:q(id).fill(str(s))
    wait=page.wait_for_timeout
    key=page.keyboard.press
    def capture(name):
        page.mouse.move(5,5)
        wait(380)
        page.screenshot(path=report/(name+'-'+channel+'.png'),animations='disabled')
    def project():
        return json.loads(page.evaluate("()=>JSON.parse(localStorage.getItem('ark-architect:local:1')).templateText"))
    def current():return project()['entries']
    def paste(t,keep=False):
        click('open')
        if keep:q('skImport').check()
        fill('paste',json.dumps(t,ensure_ascii=False))
        click('readPaste')
        # A skin and its base box can use different meshes. The desktop
        # editor primes missing geometry before committing a pasted template.
        q('dialog').wait_for(state='hidden')
    def check_width():
        assert page.evaluate("""()=>['skinDialog','skinDetails','skinActions','skinScene'].every(id=>{
          const el=document.getElementById(id);return el.clientWidth+1>=el.scrollWidth
        })""")
    def pick(x):
        fill('skinSearch',x)
        page.wait_for_selector('.skinTile.selected img.loaded')
        page.wait_for_function("document.querySelector('#skinSize').innerText.includes('cm')")
        return page.locator('.skinTile.selected').get_attribute('title')
    def exported(mode):
        click('export')
        q('skExport').select_option(mode)
        data=json.loads(q('json').input_value());click('close');return data
    def save():
        with page.expect_download() as f:click('save')
        assert f.value.suggested_filename.endswith('.arkwork')
        return f.value.path().read_bytes()
    try:
        page.goto(url+'#skins',timeout=85000)
        page.wait_for_selector('.skinTile.selected img.loaded')
        page.wait_for_function("document.querySelectorAll('.skinTile img.loaded').length>=14")
        print('shelf',text('skinCount'),text('skinTotal'),flush=True)
        check_width();capture('Skin-Library')
        click('skinBuild')
        check_width()
        page.wait_for_function("document.querySelectorAll('.skinTile img.loaded').length>=14")
        capture('Skin-Build')
        assert 'Weiyi' in pick('WeiyiStack')
        assert not q('skinPlace').count() and '预览' in text('skinActions')
        click('skinDecor')
        assert 'Wolf Pup' in pick('Wolf Pup')
        click('skinSeries')
        page.wait_for_function("document.querySelectorAll('.skinTile img.loaded').length===15")
        assert '15 个' in text('skinTotal') and 'Wolf Pup' in text('skinDetails')
        capture('Skin-Variants')
        click('skinSeriesExit');assert 'Wolf Pup' in text('skinDetails')
        click('skinFavorite');click('skinStarred')
        assert page.locator('.skinTile').count()==1
        click('skinStarred');click('skinFavorite')
        assert page.locator('.skinPickBox').count()==3
        before=text('skinSize')
        click('skinHost')
        assert q('skinHost').get_attribute('aria-pressed')=='true'
        click('skinNight');click('skinReset')
        page.locator('.skinPickBox').nth(2).click()
        assert '大型' in text('skinPlace')
        click('skinHost')
        click('skinNight')
        assert '大型' in text('skinPlace')
        click('skinExit')
        click('reset');fill('name','Decor offline');click('yes')
        click('array');fill('arrcols',4);fill('arrrows',4);click('make')
        assert len(current())==16
        key('Escape');click('top')
        field=q('world').bounding_box()
        mx=field['x']+field['width']/2;my=field['y']+field['height']/2
        click('skinOpen');pick('Wolf Pup');page.locator('.skinPickBox').nth(1).click();click('skinPlace')
        assert '中型装饰箱' in text('info')
        page.mouse.move(mx-61,my+49);wait(90);key('r');key('e')
        assert q('skAngle').input_value()=='90' and q('skOffset').input_value()=='1'
        page.mouse.click(mx-61,my+49);wait(155)
        page.mouse.click(mx+66,my-43);wait(155)
        key('Escape')
        a=current()
        assert len(a)==18 and all('DecorBox_Medium' in e['structure']for e in a[-2:])
        assert a[-1]['skinId']>0 and a[-1]['skinData']['stringParams']==['VRT^8']
        assert q('skNew').is_visible() and 'Wolf Pup' in text('info')
        assert '皮肤材质与贴图' in text('info') and '占位模型' not in text('info')
        click('iso');key('f');capture('Skin-Scene')
        click('skShow');capture('Skin-Box')
        assert a==current()
        click('skShow');click('skNew');click('skinForward');click('skinApply')
        b=current()
        assert b[:-1]==a[:-1] and b[-1]['skinData']!=a[-1]['skinData']
        assert b[-1]['loc']==a[-1]['loc'] and b[-1]['rot']==a[-1]['rot']
        click('undo');assert current()==a
        click('redo');assert current()==b
        click('export')
        assert q('skExport').input_value()=='all'
        assert json.loads(q('json').input_value())==project()
        click('close')
        assert exported('all')==project()
        clean=exported('bare')
        assert all(e['skin']=='None' for e in clean['entries'])
        print('continuous placement, preview, size, variants, undo/redo, bare export OK',flush=True)
        saved=save()
        click('reset');click('yes')
        click('open')
        q('file').set_input_files(dict(name='decor.arkwork',mimeType='text/plain',buffer=saved))
        q('dialog').wait_for(state='hidden')
        assert current()==b
        page.reload(timeout=85000)
        q('loading').wait_for(state='detached')
        assert current()==b
        raw=exported('all')
        paste(raw);assert current()==clean['entries']
        paste(raw,True);assert current()==b
        click('skinOpen');pick('Gargoyle 02')
        assert '小型' in text('skinPlace')
        click('skinPlace')
        page.mouse.click(mx-102,my+71);key('Escape')
        original=current()[-1]
        assert original['skinData']['stringParams']==['VRT^2']
        out=exported('observed')
        assert out['entries'][-1]==original and out['entries'][-2]['skin']=='None'
        click('skNew');pick('Rex Gargoyle');click('skinApply')
        altered=current()[-1]
        assert 'DecorBox_Large' in altered['structure'] and original['loc']==altered['loc'] and original['rot']==altered['rot']
        click('skClear')
        assert current()[-1]['skin']=='None' and 'DecorBox_Large' in current()[-1]['structure']
        click('undo');assert current()[-1]==altered
        print('draft, arkwork, imported originals, exact sample, class switch OK',flush=True)
        key('Escape')
        click('wholeTier')
        q('newTier').select_option('金属');click('convert')
        assert current()[-1]==altered and current()[-2]==b[-1]
        assert 'Metal' in current()[0]['structure']
        key('Control+a')
        click('skNew')
        click('skinBuild');pick('Clear Glass')
        assert q('skinApply').count()
        click('skinApply')
        after=current()
        assert 'ClearGlass' in after[0]['skin'] and after[-1]==altered
        assert all(x['structure']==after[0]['structure'] and x['skinId']==after[0]['skinId'] for x in after[:16])
        assert exported('all')==project()
        key('Escape')
        click('skinOpen')
        page.set_viewport_size({'width':1024,'height':704})
        wait(350)
        check_width()
        capture('Skin-Compact')
        print('tier change, batch application, compact layout OK',flush=True)
        if os.getenv('ARK_SKIN_PROFILE','all')=='all':
            # Source file lives only in the user's local library.
            files=json.loads((here/'tiers/eligible.json').read_bytes())['items']
            ident=next(w for w in files if str(w['id'])=='212')['files'][0]['hash']
            raw=json.loads(gzip.decompress((here/'wikily/cache/gzip'/(ident+'.gz')).read_bytes()))
            page.set_viewport_size({'width':1660,'height':964})
            click('skinExit');click('example');fill('wkSearch','#212')
            assert not q('wkSkins').is_checked()
            q('wkSkins').check()
            assert '按原模板' in text('wkSourceHint')
            click('wkOpen');q('wk').wait_for(state='hidden')
            page.wait_for_function("document.querySelector('#world').dataset.pending==='0'")
            assert '570 / 570' in text('info') and len(current())==615
            assert project()==raw==exported('all')==exported('observed')
            assert all(e['skin']=='None' for e in exported('bare')['entries'])
            click('compare');wait(500);capture('Skin-Steampunk')
            click('compare');click('skShow')
            assert project()==raw
            print('Wikily #212 original 570 skins and full hammer roundtrip OK',flush=True)
            # Separate showroom storage, even when opened from the actual editor.
            home=project()
            page.goto(url+'?showroom=1',timeout=85000)
            q('skRestart').wait_for()
            showroom=lambda:json.loads(page.evaluate("()=>JSON.parse(localStorage.getItem('ark-architect:showroom:1')).templateText"))
            initial=showroom()
            assert len(initial['entries'])==62
            assert sum('DecorBox' in e['structure']for e in initial['entries'])==28
            assert '62 / 62' in text('info')
            wait(650);capture('Skin-Garden')
            click('skShow');capture('Skin-Garden-Boxes');click('skShow')
            assert initial==exported('all')
            assert sum(e['skin']!='None'for e in exported('observed')['entries'])>=1
            click('skinOpen');pick('Wolf Pup');click('skinPlace')
            canvas=q('world').bounding_box()
            page.mouse.click(canvas['x']+canvas['width']*.48,canvas['y']+canvas['height']*.68)
            key('Escape')
            assert len(showroom()['entries'])==63
            click('skNew');pick('Dodo Sculpture');click('skinApply')
            changed=showroom()
            assert changed['entries'][-1]['skinId']!=initial['entries'][-2]['skinId']
            assert changed['entries'][:-1]==initial['entries']
            edited=save()
            assert json.loads(json.loads(edited)['templateText'])==changed
            page.reload(timeout=85000)
            q('skRestart').wait_for()
            assert showroom()==changed
            click('skRestart')
            assert showroom()==initial
            click('undo');assert showroom()==changed
            click('redo');assert showroom()==initial
            assert project()==home
            print('isolated showroom, variants, archive, reset and undo OK',flush=True)
        assert not errors,errors[:3]
    except Exception:
        capture('Skin-Failure')
        print('page errors',errors[:4])
        raise
    finally:
        browser.close()
