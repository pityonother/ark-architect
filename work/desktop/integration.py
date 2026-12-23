"""Desktop-only workflow and compatibility tests against real exports, on isolated profiles."""
from host_test import *
import hashlib,gzip,sqlite3,shutil
from contextlib import closing

ROOTOUT=ROOT/'outputs'
def incoming(browser,channel,folder):
    p=browser.new_page()
    p.context.set_offline(True)
    p.goto((ROOTOUT/'ARK-Architect.html').as_uri(),timeout=80000)
    p.locator('#loading').wait_for(state='detached')
    p.locator('#samples').click();p.locator('#wkSearch').fill('#212')
    p.locator('#wkFav').click();p.locator('#wkSkins').check();p.locator('#wkOpen').click()
    p.locator('#wk').wait_for(state='hidden')
    p.keyboard.press('k');p.locator('.skinTile.selected img.loaded').wait_for()
    p.locator('#skinFavorite').click()
    p.locator('#skinExit').click()
    old=p.evaluate("()=>Object.fromEntries(Object.entries(localStorage).filter(([k])=>k.startsWith('ark-architect:')))")
    p.goto((ROOT/'work/desktop/migrate.html').as_uri())
    assert p.locator('#export').is_enabled(),p.locator('#items').inner_text()
    with p.expect_download() as d:p.locator('#export').click()
    after=p.evaluate("()=>Object.fromEntries(Object.entries(localStorage).filter(([k])=>k.startsWith('ark-architect:')))")
    assert after==old
    path=Path(folder)/(channel+'-workspace.json')
    d.value.save_as(path)
    data=json.loads(path.read_bytes())
    assert len(data['skin'])==1 and '212' in data['wiki']['stars']
    assert data['drafts']['home']==old['ark-architect:local:1']
    original=json.loads(json.loads(data['drafts']['home'])['templateText'])
    assert len(original['entries'])==615
    print(channel,'V1 read-only archive: 615 pieces, Wiki and cosmetic favorites')
    p.close()
    return path,original

def stable(p):
    wait_for(lambda:p.evaluate("()=>!document.querySelector('#loading')&&document.querySelector('#world')?.dataset.pending==='0'"),40)
    p.wait_for_timeout(350)
    assert p.locator('#world').get_attribute('data-failures')=='0'

def share_page(p,key,photo):
    p.locator('#workspace').click()
    p.locator('#deskSummary .desk-rev').wait_for()
    if photo:p.screenshot(path=OUT/'workspace.png',animations='disabled')
    with p.expect_download(timeout=45000)as f:p.locator('#deskShare').click()
    dst=OUT/('share-'+key+'.html')
    f.value.save_as(dst)
    assert dst.stat().st_size<40*1024*1024
    p.locator('#deskClose').click()
    return dst

def examine(browser,dst,n):
    p=browser.new_page(viewport={'width':1366,'height':800});p.context.set_offline(True)
    issues=[]
    p.on('pageerror',lambda e:issues.append(str(e)[:320]))
    p.on('request',lambda req:issues.append(req.url[:120]) if req.url.startswith(('https:','http:')) else None)
    p.on('console',lambda m:issues.append(m.text[:120]) if m.type=='error' else None)
    p.goto(dst.as_uri())
    p.wait_for_timeout(750)
    assert not issues,issues
    assert p.locator('#status').count()==0
    assert p.locator('#count').inner_text()==f'{n} / {n} 件'
    stable(p)
    assert p.evaluate("()=>document.querySelector('#world').toDataURL().length>80000")
    p.screenshot(path=dst.with_suffix('.png'))
    for name in ['top','front','side','iso','roof','roof']:p.locator('#'+name).click()
    p.locator('#level').evaluate("e=>{e.value=e.min;e.dispatchEvent(new Event('input'))}")
    assert p.locator('#count').inner_text()==f'0 / {n} 件'
    assert not issues,issues
    print('One-file offline viewer',n,dst.stat().st_size,'bytes; orbit views and cut OK')
    p.close()

def migration(folder,pw,path,original):
    scope=Path(folder)/'workspace'
    with editor(pw,scope,'--empty')as(_proc,p,issues):
        q=lambda name:p.locator('#'+name)
        stable(p)
        records=p.evaluate("()=>arkAssets.send('stats')")
        assert not records['errors'] and set(records['groups']).issubset({'index','thumb'})
        assert records['readBytes']<1024*1024 and records['groups']['index']['count']==1
        print('Blank read',records['readBytes'],'bytes',records['groups'])
        q('workspace').click();q('deskSummary .desk-rev').wait_for()
        q('deskSave').click();p.get_by_text('已留存当前版本。',exact=False).wait_for()
        q('deskFile').set_input_files(path)
        p.get_by_text('已归档 1 份',exact=False).wait_for()
        assert q('count').inner_text().startswith('0 件')
        p.locator('.desk-row:has-text("Steampunk")').click();q('desk').wait_for(state='hidden')
        stable(p)
        assert '570 / 570' in q('info').inner_text()
        q('export').click()
        assert json.loads(q('json').input_value())==original
        q('close').click()
        assert p.evaluate("()=>JSON.parse(localStorage.getItem('ark-architect:skin-favorites:1')).length===1")
        assert p.evaluate("()=>JSON.parse(localStorage.getItem('ark-architect:wikily:v1')).stars.includes('212')")
        q('undo').click();assert q('count').inner_text().startswith('0 件')
        q('redo').click();stable(p)
        assert q('count').inner_text().startswith('615 件')
        with p.expect_download()as f:q('save').click()
        assert json.loads(json.loads(f.value.path().read_bytes())['templateText'])==original
        q('workspace').click()
        q('deskSave').click();p.get_by_text('已留存当前版本。',exact=False).wait_for()
        q('deskClose').click()
        p.screenshot(path=OUT/'steampunk.png',animations='disabled')
        a=share_page(p,'steampunk',True)
        assert not issues,issues
        # Simulate a stale web cache, e.g. a project that exceeded the browser quota.
        p.evaluate("""()=>localStorage.setItem('ark-architect:local:1','{"arkArchitect":1}')""")
        print('V1 archive -> V2 -> undo/redo -> .arkwork and hammer roundtrip OK')
    with closing(sqlite3.connect(str(scope/'workspace.db')))as db:
        assert db.execute('pragma integrity_check').fetchone()[0]=='ok'
        assert db.execute("select count(*) from versions where kind='snapshot'").fetchone()[0]==2
    with editor(pw,scope)as(_,p,issues):
        stable(p)
        assert '570 / 570' in p.locator('#info').inner_text()
        assert p.evaluate("()=>arkAssets.stats().inline")==0
        print('Restart and SQLite draft recovery, no synchronous resource misses',info(p))
        p.locator('#workspace').click()
        p.locator('[data-tab="garden"]').click()
        p.locator('#deskSwitch').click()
        p.locator('#skRestart').wait_for()
        stable(p)
        assert '62 / 62' in p.locator('#info').inner_text()
        assert p.evaluate("()=>arkAssets.stats().inline")==0
        p.screenshot(path=OUT/'garden.png')
        b=share_page(p,'garden',False)
        p.locator('#workspace').click()
        with p.expect_download() as export:p.locator('#deskBackup').click()
        copy=Path(folder)/'my-works.json'
        export.value.save_as(copy)
        backup=json.loads(copy.read_bytes())
        assert set(backup['drafts'])=={'home','garden'}
        assert json.loads(json.loads(backup['drafts']['home'])['templateText'])==original
        assert len(backup['skin'])==1 and '212' in backup['wiki']['stars']
        p.locator('[data-tab="home"]').click()
        p.locator('#deskSwitch').click()
        p.locator('#project:has-text("Steampunk")').wait_for()
        stable(p)
        assert not issues,issues
    with editor(pw,Path(folder)/'recovered','--empty')as(_proc,p,issues):
        p.locator('#workspace').click()
        p.locator('#deskFile').set_input_files(copy)
        p.get_by_text('已归档 2 份',exact=False).wait_for()
        assert p.locator('#count').inner_text().startswith('0 件')
        p.locator('[data-tab="garden"]').click()
        p.locator('.desk-row:has-text("62 件")').wait_for()
        p.locator('[data-tab="home"]').click()
        p.locator('.desk-row:has-text("615 件")').wait_for()
        assert p.evaluate("()=>JSON.parse(localStorage.getItem('ark-architect:skin-favorites:1')).length===1")
        assert not issues,issues
        print('V2 backup and independent import, two scopes, favorites and current project OK')
    return a,b

def run():
    with tempdir()as folder,sync_playwright()as pw:
        for channel in ('chrome','msedge'):
            browser=pw.chromium.launch(channel=channel,headless=True)
            try:path,original=incoming(browser,channel,folder)
            finally:browser.close()
        a,b=migration(folder,pw,path,original)
        for channel in ('chrome','msedge'):
            browser=pw.chromium.launch(channel=channel,headless=True)
            try:examine(browser,a,615);examine(browser,b,62)
            finally:browser.close()
        print('PASS desktop, SQLite recovery, transfer, standalone offline pages')
if __name__=='__main__':run()
