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
    sequence=parts('index.json')['rose'].get('sequence')
    if sequence:
        assert p.locator('#labQuick').is_checked()
        if (base/'rose-five.json').exists():
            route=parts('rose-five.json')
            assert p.locator('#labFiveMode').get_attribute('aria-pressed')=='true'
            assert not p.locator('#labDreamhouse').count()
            assert not p.locator('#labLedge').count()
            assert not p.locator('#labPhotos').count()
            text=p.locator('#labProof').inner_text()
            assert all(v in text for v in ('293 / 293','1,947 / 1,947','4 / 4','2,148 / 2,148'))
            assert p.locator('#labProof .labPhase').count()==5
            assert p.locator('#labStock th').count()==7
            for cells,item in zip(p.locator('#labStock tbody tr').all(),route['materials'],strict=True):
                values=cells.locator('td').all_text_contents()[1:]
                assert [int(v.replace('–','0').replace(',','')) for v in values]==item['per']+[item['total']]
            raw=download()
            assert hashlib.sha256(raw).hexdigest()==route['zipSha256']
            assert raw==(base/'RoseFive.zip').read_bytes()
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                assert archive.testzip() is None and '五锤对位图.html' in archive.namelist()
                assert len([v for v in archive.namelist() if v.endswith('.template')])==5
            hit('#labAnchors summary')
            assert p.locator('[data-anchor]').count()==5
            hit('[data-anchor="2"]')
            assert '已选 2' in p.locator('#count').inner_text()
            open_lab()
            hit('#labQuick')
            hit('#labSeqMode')
            assert not p.locator('#labQuick').is_checked()
            hit('#labQuick')
        assert p.locator('#labSeqMode').get_attribute('aria-pressed')=='true'
        assert not p.locator('#labDreamhouse').count()
        assert not p.locator('#labLedge').count()
        proof=p.locator('#labProof').inner_text()
        assert all(k in proof for k in ('293 / 293','1,947 / 1,947','8 / 8','2,148 / 2,148'))
        assert p.locator('#labProof .labPhase').count()==9
        assert p.locator('#labStock tbody tr').count()==22
        assert p.locator('#labStock th').count()==11
        for cells,item in zip(p.locator('#labStock tbody tr').all(),sequence['materials'],strict=True):
            values=cells.locator('td').all_text_contents()[1:]
            assert [int(v.replace('–','0').replace(',','')) for v in values]==item['per']+[item['total']]
        raw=download()
        assert raw==(base/'RoseFinish.zip').read_bytes()
        assert hashlib.sha256(raw).hexdigest()==sequence['zipSha256']
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            assert len(archive.namelist())==14 and archive.testzip() is None
            assert '九锤对位图.html' in archive.namelist()
            for stage in sequence['steps']:
                assert hashlib.sha256(archive.read(stage['file'])).hexdigest()==stage['sha256']
        hit('#labPhotos')
        wait('document.getElementById("photoSequence").getAttribute("aria-pressed")==="true"')
        assert '九锤完工' in p.locator('#sitePhotos figure').first.inner_text()
        if parts('index.json')['rose'].get('regions'):
            p.locator('#photoRegion').select_option(label='花廊 · 背光玫瑰')
            wait('Array.from(document.querySelectorAll(".photoWindow")).every(s=>s.classList.contains("magnified"))')
            marks=p.locator('.photoWindow i')
            assert marks.count()==2 and marks.first.get_attribute('style')==marks.last.get_attribute('style')
            prev=marks.first.get_attribute('style')
            assert all('212 × 300 px' in t for t in p.locator('#sitePhotos figcaption small').all_inner_texts())
            p.locator('.photoWindow').last.press('ArrowRight')
            wait('document.querySelector("#sitePhotos figcaption small").innerText.includes("96 × 96")')
            assert marks.first.get_attribute('style')!=prev
            assert marks.first.get_attribute('style')==marks.last.get_attribute('style')
            hit('#photoFocus [data-zoom="8"]')
            assert p.locator('.photoWindow img').first.evaluate('el=>el.style.width')=='800%'
        hit('#photoCompare')
        wait('document.getElementById("photoCompare").getAttribute("aria-pressed")==="true"')
        assert '两锤' in p.locator('#sitePhotos figure').first.inner_text()
        assert '九锤完工' in p.locator('#sitePhotos figure').last.inner_text()
        if parts('index.json')['rose'].get('regions'):
            assert p.locator('.photoWindow img').last.evaluate('el=>el.style.width')=='800%'
            hit('#photoFocus [data-zoom="1"]')
            assert p.locator('.photoWindow i:visible').count()==0
            assert p.locator('#sitePhotos figcaption small:visible').count()==0
        hit('#sitePhotosClose')
        for n in (6,8):
            hit('#labAnchors summary')
            assert p.locator('[data-anchor]').count()==9
            hit('[data-anchor="'+str(n)+'"]')
            assert '已选 2' in p.locator('#count').inner_text()
            open_lab()
        hit('#labPairMode')
    assert not p.locator('#labLedge').is_checked()
    assert p.locator('#labDreamhouse').is_visible()
    assert not p.locator('#labDreamhouse').is_checked()
    assert '2,148 / 2,148' in p.locator('#labProof').inner_text()
    assert '1,947 / 1,947' in p.locator('#labProof').inner_text()
    assert '0 / 1,947' in p.locator('#labProof').inner_text()
    assert p.locator('#labPhotos').is_visible()
    hit('#labPhotos')
    wait('document.querySelectorAll("#sitePhotos img").length===2 && Array.from(document.querySelectorAll("#sitePhotos img")).every(im=>im.naturalWidth>=900)')
    if parts('index.json')['rose']['summary'].get('appearanceTrial'):
        assert p.locator('#photoRaw').get_attribute('aria-pressed')=='true'
        hit('#photoMenu')
        wait('document.getElementById("photoMenu").getAttribute("aria-pressed")==="true"')
        wait('Array.from(document.querySelectorAll("#sitePhotos img")).every(im=>im.naturalWidth>=900)')
        hit('#photoBoth')
        wait('document.getElementById("photoBoth").getAttribute("aria-pressed")==="true"')
        assert '原版自动建造' in p.locator('#sitePhotos figure').nth(0).inner_text()
        assert '已补应用' in p.locator('#sitePhotos figure').nth(1).inner_text()
        if p.locator('#photoAngle option[value="4"]').count():
            p.locator('#photoAngle').select_option('4')
            wait('document.querySelector("#sitePhotos img").alt.startsWith("中殿")')
            assert '中位亮度 44' in p.locator('#sitePhotos figure').nth(1).inner_text()
        hit('#photoRaw')
        wait('document.getElementById("photoRaw").getAttribute("aria-pressed")==="true"')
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
    if sequence:
        # Editing just a cosmetic variant must invalidate the measured package.
        body=parts('rose.arkwork')
        t=json.loads(body['templateText'])
        assert t['entries'][2066]['skinData']['stringParams']==['VRT^1']
        t['entries'][2066]['skinData']['stringParams']=['VRT^2']
        body['templateText']=json.dumps(t,ensure_ascii=False)
        p.evaluate("b=>arkAssets.openBody(b)",json.dumps(body,ensure_ascii=False))
        wait('arkAssets.testView.rows.length===2148')
        open_lab()
        assert not p.locator('#labSeqMode').count()
        assert not p.locator('#labPhotos').count()
        assert p.locator('.labBlank').count()==1
        assert '九锤' not in p.locator('#labFile').inner_text()
        with zipfile.ZipFile(io.BytesIO(download())) as archive:
            entry=json.loads(archive.read('02-part.json'))['entries'][2066-1691]
            assert entry['skinData']['stringParams']==['VRT^2']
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
