"""WPF collection, actual exports, project isolation, comparison and diagnostics.
Does not start an editor or touch the user's WebView profile.
"""
from pathlib import Path
import hashlib
import io
import json
import zipfile

from host_test import app_path, editor, sync_playwright, tempdir, wait_for
from orbit_test import settle


def test_lab(page,folder):
    p=page
    base=app_path().parent/'Projects'
    def hit(selector):
        p.locator(selector).click(timeout=8500)
    def wait(js):
        wait_for(lambda:p.evaluate('()=>'+js),20)
    def open_lab(section='test'):
        hit('#labOpen')
        wait('!!document.getElementById("labRun")')
        hit('[data-pane="'+section+'"]')
    def parts(name):
        return json.loads((base/name).read_bytes())
    def download():
        with p.expect_download(timeout=30000) as event:
            hit('#labFile')
        return event.value.path().read_bytes()
    p.set_viewport_size({'width':1440,'height':900})
    wait('arkAssets.testView?.rows.length===2148')
    settle(p,500)
    assert p.evaluate('()=>arkAssets.scope')=='collection'
    assert not p.evaluate("()=>localStorage.getItem('ark-architect:local:1')")
    assert p.evaluate('()=>arkAssets.testView.grass?.visible')
    for n in (1,2,3,4):
        hit(f'#roseTour [data-eye="{n}"]')
    assert p.locator('#seamLegend').is_visible()
    assert p.evaluate('()=>arkAssets.testView.seam.visible')
    hit('#fit')
    assert not p.locator('#seamLegend').is_visible()
    hit('#lawn')
    assert not p.evaluate('()=>arkAssets.testView.grass.visible')
    hit('#export')
    with p.expect_download(timeout=30000) as event:
        hit('#allStages')
    with zipfile.ZipFile(event.value.path()) as archive:
        assert archive.read('01-base.json')==(base/'01-base.json').read_bytes()
        assert archive.read('02-part.json')==(base/'02-part.json').read_bytes()
    hit('#close')
    open_lab()
    assert not p.locator('#labLedge').is_checked()
    assert '2,148 / 2,148' in p.locator('#labProof').inner_text()
    assert '1,947 / 1,947' in p.locator('#labProof').inner_text()
    assert '0 / 1,947' in p.locator('#labProof').inner_text()
    assert p.locator('#labPhotos').is_visible()
    hit('#labPhotos')
    wait('Array.from(document.querySelectorAll("#sitePhotos img")).every(im=>im.naturalWidth>=900)')
    hit('#sitePhotosClose')
    hit('#labStock summary')
    assert p.locator('#labStock tbody tr').count()==22
    assert '411' in p.locator('#labStock').inner_text()
    raw=download()
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for name in ['01-base.json','02-part.json']:
            assert archive.read(name)==(base/name).read_bytes()
        alignment=json.loads(archive.read('alignment.json'))
        assert alignment['stages'][1]['link']['method']=='anchor'
    hit('[data-pane="works"]')
    hit('[data-demo="original-issues"]')
    wait('arkAssets.testView.rows.length===615')
    assert '已选 14' in p.locator('#count').inner_text()
    assert not p.evaluate('()=>arkAssets.testView.grass.visible')
    for n,expected in enumerate([10,2,2]):
        open_lab()
        assert p.locator('#labLedge').is_checked()
        assert '538 / 570' in p.locator('#labProof').inner_text()
        assert '32 件' in p.locator('#labProof').inner_text()
        hit(f'#labIssues [data-locate="{n}"]')
        assert f'已选 {expected}' in p.locator('#count').inner_text()
    open_lab('works')
    hit('.labLink[data-demo="clock"]')
    wait('arkAssets.testView.rows.length===628')
    open_lab()
    assert p.locator('#labLedge').is_checked()
    assert '628 / 628' in p.locator('#labProof').inner_text()
    assert '583 / 583' in p.locator('#labProof').inner_text()
    assert download()==(base/'clock.json').read_bytes()
    assert p.locator('#labIssues .labLocate').count()==5
    hit('#labIssues [data-locate="4"]')
    assert '已选 4' in p.locator('#count').inner_text()
    open_lab()
    for key in ['rose','clock']:
        for row in parts('index.json')[key]['summary']['stages']:
            filename=('clock' if key=='clock' else '01-base' if row['name'].startswith('01') else '02-part')+'.template'
            assert hashlib.sha256((base/filename).read_bytes()).hexdigest()==row['sha256']
    hit('#labClose')
    # A visually identical name is never evidence after an edit.
    body=parts('clock.arkwork')
    t=json.loads(body['templateText'])
    t['entries'][0]['loc']['x']=4501
    body['templateText']=json.dumps(t,ensure_ascii=False)
    p.evaluate("b=>arkAssets.openBody(b)",json.dumps(body,ensure_ascii=False))
    open_lab()
    assert p.locator('#labRun').is_disabled()
    assert p.locator('.labBlank').count()==1
    hit('#labIssues .labLocate')
    assert '已选 1' in p.locator('#count').inner_text()
    assert not p.evaluate("()=>localStorage.getItem('ark-architect:local:1')")
    assert not (Path(folder)/'DevKit').exists()
    for w in [960,1152,1280,1366,1440,1920]:
        p.set_viewport_size({'width':w,'height':760})
        assert p.evaluate('()=>document.querySelector("body>header").scrollWidth<=innerWidth'),w


if __name__=='__main__':
    with tempdir() as folder,sync_playwright() as pw,editor(pw,folder,'--rose')as(_,p,issues):
        test_lab(p,folder)
        assert not issues,issues
    print('PASS: tour, native fingerprints, both exports, 14 issues, scene photos, draft isolation, bounds, edited project, responsive toolbar')
