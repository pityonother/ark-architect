"""Offline Edge checks for the installed Rose evidence and generic worker viewer."""
from pathlib import Path
import argparse
import json
import sqlite3
import time
from urllib.parse import unquote

from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[2]
DEFAULT=ROOT/'outputs/方舟工坊实测/绯蔷宫双锤研究/逐件核查'


def check(browser,directory,width,height,local):
    page=browser.new_page(viewport=dict(width=width,height=height))
    errors=[]
    page.on('pageerror',lambda exc:errors.append(str(exc)))
    page.on('console',lambda msg:errors.append(msg.text) if msg.type=='error' else None)
    page.on('request',lambda r:errors.append(r.url) if r.url.startswith(('http:', 'https:')) else None)
    page.set_default_timeout(8000)
    url=(directory/'构件实录.html').as_uri()
    page.goto(url+('' if local else '#run=source&id=366'))
    page.wait_for_selector('#focus')
    def current():
        return json.loads(page.locator('#data').text_content())
    def wait(condition):
        until=time.monotonic()+9
        while not page.evaluate('()=>('+condition+')'):
            if time.monotonic()>until:
                raise AssertionError((condition,errors))
            page.wait_for_timeout(80)
    def switch(key):
        page.select_option('#run',key)
        wait("document.querySelector('#detail').getAttribute('aria-busy')==='false' && "
             "JSON.parse(document.querySelector('#data').textContent).run==="+json.dumps(key))
    def no_overflow():
        assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth'), width
        assert not page.is_visible('#warn') and not page.is_visible('#threeError'),errors
    def count():
        return int(page.inner_text('#found').partition('/')[0].replace(',','').strip())
    def query(text):
        page.fill('#needle',text)
    db=sqlite3.connect((directory/'placements.sqlite').as_uri()+'?mode=ro',uri=True)
    if local:
        n=db.execute('select count(*) from run').fetchone()[0]
        available = page.evaluate("window.recordingIndex.models")
        assert page.is_visible('#mode')==bool(available) and page.is_visible('#across')==(n>1)
        assert page.locator('#stage3d canvas:visible').count()==1
        assert count()==db.execute('select count(*) from placement where run=?',(current()['run'],)).fetchone()[0]
        if available:
            if db.execute("select count(*) from placement where id=409 and actual_model like '%Steampunk%'").fetchone()[0]:
                query('#409')
                assert '数值' in page.inner_text('#skin') and current()['params_ok']==0
            page.click('#mode')
            wait("document.querySelector('#model').width>250")
            assert page.locator('#stage3d.single').count()==1 and page.is_hidden('.pane.second')
            assert '本机简化网格' in page.inner_text('#modelNote')
            page.click('#worldPose')
            assert '按建筑局部朝向' in page.inner_text('#modelNote')
            page.click('#worldPose')
            no_overflow()
            if n>1:
                switch('menu')
                assert '原生施工' in page.inner_text('#refName') and page.is_visible('.pane.second')
                switch('native')
            page.click('#mode')
            page.click('#clear')
        if n>1:
            assert current()['run']=='native'
            switch('menu')
            assert '本机脚本补应用' in page.inner_text('#phase')
            switch('native')
        page.click('#turn')
        assert 'YZ' in page.inner_text('#refName')
        query('#'+str(current()['id']))
        assert count()==1
        page.click('#clear')
    else:
        wait("document.querySelector('#model').width>300")
        a=current()
        assert (a['id'],a['file_idx'],a['upload_idx'],a['built_idx'],a['press'])==(366,366,686,678,1)
        assert a['link']=='BuiltStructures' and a['actual_series']==48117 and a['actual_vrt'] is None
        assert '按实测朝向' in page.inner_text('#modelNote')
        page.click('#worldPose')
        assert '按建筑局部朝向' in page.inner_text('#modelNote')
        page.click('#worldPose')
        assert 'DH_Wall1' in page.inner_text('#actualName') and 'DH_Window8' in page.inner_text('#wishName')
        assert 'VRT^59' in page.inner_text('#skin') and str(round(a['wx'],5)) in page.inner_text('#xyz')
        assert '蓝图下标 58' in page.inner_text('#variantTitle') and current()['blueprint_size']==71
        page.click('#variantTitle')
        rows=page.locator('#variants tbody tr')
        assert rows.count()==3 and 'VRT^58' in rows.nth(0).inner_text() and 'DH_Window8' in rows.nth(1).inner_text()
        page.click('#variantTitle')
        query('顺位679 蓝图58')
        assert current()['id']==366 and count()==1
        query('')
        page.click('#across summary')
        page.wait_for_selector('#otherRuns tbody tr')
        assert page.locator('#otherRuns tbody tr').count()==db.execute('select count(*) from placement where id=366').fetchone()[0]
        page.locator('#otherRuns button').filter(has_text='C++').click()
        wait("location.hash==='#run=cpp&id=366'")
        a=current()
        assert a['copied_vrt']==a['actual_vrt']=='VRT^59' and a['copy_sent']==1
        assert a['exact']==1 and a['save_ok']==1 and len(a['components'])==2
        assert '辅助应用' in page.inner_text('#skin') and len(a['components'][0]['local'])==3
        page.click('#across summary')
        no_overflow()
        switch('five')
        assert current()['file_idx']==0 and current()['stage']==2 and current()['menu_sample']==5
        page.select_option('#kind','box')
        assert count()==293
        page.select_option('#kind','bare')
        assert count()==201
        page.select_option('#kind','diff')
        assert count()==0 and page.is_visible('#empty')
        page.click('#clear')
        switch('hall')
        page.select_option('#kind','diff')
        assert count()==433
        page.click('#clear')
        query('锤2 建造74')
        assert count()==1 and current()['built_idx']==74 and current()['stage']==2
        query('VRT^59')
        assert count()==db.execute("select count(*) from placement where run='hall' and (vrt='VRT^59' or actual_vrt='VRT^59')").fetchone()[0]
        query('#1925')
        assert current()['id']==1925 and count()==1
        page.click('#mode')
        page.click('#turn')
        assert 'YZ' in page.inner_text('#refName')
        page.click('#clear')
        page.select_option('#stage','1')
        assert count()==1065
        page.select_option('#sorting','file_idx')
        page.eval_on_selector('#cursor',"(s)=>{s.value='0';s.dispatchEvent(new Event('input'))}")
        assert current()['file_idx']==0
        page.click('#nextPage')
        assert current()['file_idx']==36
        page.click('#prevPage')
        page.click('#clear')
        page.select_option('#sorting','built_idx')
        if db.execute("SELECT count(*) FROM run WHERE run='four'").fetchone()[0]:
            switch('four')
            query('#1516')
            assert current()['actual_vrt']=='VRT^42' and abs(current()['wh'])<.1
            assert current()['yaw']==0 and '偏航角从' in page.inner_text('#phase')
            assert current()['pose_ok']==0 and current()['params_ok']==1
            switch('five')
            assert current()['yaw']==180 and current()['pose_ok']==1
            page.click('#clear')
        switch('caps')
        page.select_option('#kind','miss')
        assert count()==8
        query('#1516')
        assert current()['placement_code']==0 and current()['built_idx'] is None
        assert '未吸附' in page.inner_text('#problem')
        page.click('#mode')
        assert '无现场模型' in page.inner_text('#actualName')
        page.click('#clear')
        page.select_option('#kind','diff')
        assert count()==8
        page.click('#clear')
        switch('source')
        query('DH_Wall1')
        assert count()>1
        page.click('#clear')
    no_overflow()
    page.eval_on_selector('#cursor',"(s)=>{s.value='0';s.dispatchEvent(new Event('input'))}")
    first=current()
    if count()>1:
        page.click('#next')
        assert current()['id']!=first['id']
        page.click('#back')
        assert current()['id']==first['id']
        page.click('#play')
        wait("document.querySelector('#cursor').value!=='0'")
        page.click('#play')
    page.click('#raw')
    wait("document.querySelector('#raw span').textContent!=='复制记录'")
    for link in page.locator('a[href]').evaluate_all('els=>els.map(e=>e.getAttribute("href"))'):
        assert (directory/unquote(link.split('#')[0])).is_file(),link
    no_overflow()
    assert not errors, errors
    db.close()
    page.close()
    print('PASS',width,height,'generic' if local else 'palace')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--palace',type=Path,default=DEFAULT)
    parser.add_argument('--local',type=Path)
    args=parser.parse_args()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='msedge',headless=True)
        for width,height in ((1412,912),(390,844)):
            check(browser,args.palace.resolve(),width,height,False)
            if args.local:
                check(browser,args.local.resolve(),width,height,True)
        browser.close()
