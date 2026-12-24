"""Render the local pairs from their native templates. No author files or saved projects are written."""
import argparse
import json
from pathlib import Path
from html import escape
from zipfile import ZipFile, ZIP_DEFLATED
from urllib.parse import quote

from group_templates import BASE, LIVE, DETAIL, WORK, digest, assert_open, editor, sync_playwright, tempdir, wait_for
from cq_publish import FULL, read
from review_surfaces import FILM

ROOT = BASE.with_name("changqing-video")
SHOTS = WORK / "output" / "cq-video"
DEST = DETAIL / "原片配色复核"
HOST = WORK / "output/desktop/publish/ARK Architect.exe"
HEIGHTS = [None, None, 880, 570, 1910, 1110, 560, 622.5, 310, 1570, 17.5, 550, 1170, 1070, 580, 775]

POSE = """([id, shot, camera, z, design])=>{
 const v=arkAssets.testView,lib=v.appearances.lib
 const all=JSON.parse(JSON.parse(localStorage.getItem('ark-architect:local:1')).templateText).entries
 if(shot==='inside'){
    const keep=e=>z===null||(e.loc.z<=z&&!lib.box(e)&&!/^Roof/.test(lib.tag(e)))
    v.rebuild(all,new Set(),keep)
    if(!v.rows.some(Boolean))throw Error('Empty cutaway')
 }
 if(camera){
    const xyz=([x,z,y])=>[x,y,z]
    v.visit(xyz(camera[0]),xyz(camera[1]),camera[2])
 }else if(shot==='inside'&&id<3)v.frameView('iso',null,[.3,-.62,1],1.09)
 else if(shot==='inside')v.frameView('iso',null,[-.6,1.52,.85],1.08)
 else if(design&&shot==='front'&&[5,7,9].includes(id))v.frameView('iso',null,[.8,1,.46],1.11)
 else v.frameView('iso',null,[.96,.58,1.27],1.09)
 v.draw(true);v.render()
 return [v.cam.position.toArray(),v.controls.target.toArray(),v.cam.fov,v.rows.filter(Boolean).length]
}"""


def save(path, data):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=1),encoding='utf-8')
    tmp.replace(path)


def render(exe, before, subset, *, design=False):
    folder = FULL if before else ROOT
    manifest = folder / 'index.json'
    start = digest(manifest)
    rows = read(manifest)['items']
    kind = 'before' if before else 'after'
    SHOTS.mkdir(parents=True, exist_ok=True)
    cover = ROOT / 'covers'
    if not before:
        cover.mkdir(exist_ok=True)
    with tempdir() as td, sync_playwright() as pw, editor(pw, td, '--empty', exe=exe) as (_, page, issues):
        page.set_viewport_size({'width': 1550, 'height': 1010})
        page.locator("#grid").click()
        page.add_style_tag(content="""body #stage{position:fixed!important;top:48px;left:255px;
             width:1152px!important;height:648px!important;z-index:10}
             body #stage>*:not(canvas){visibility:hidden!important}
             #world{width:100%!important;height:100%!important}""")
        for i in subset or [16,15,10,11,13,6,8,1,2,3,12,4,5,7,9,14]:
            row = rows[i-1]
            h = row['native']
            stamp = SHOTS / f'{i:02}-{kind}.json'
            if not subset and stamp.exists() and read(stamp)['native']==h:
                continue
            print('Capture',i,row['title'],flush=True)
            file = folder / (h+'.template')
            assert digest(file)==h and digest(folder/(h+'.json'))==row['hash']
            page.locator('#open').click()
            page.locator('#skImport').check()
            page.locator('#file').set_input_files(file)
            page.locator('#dialog').wait_for(state='hidden',timeout=45000)
            page.mouse.move(1450,880)
            assert_open(page,folder,row,issues)
            stats = {'native':h}
            shots = [('whole',None),('front',next(iter(FILM.get(i,{}).values()),None))]
            if design and i in (5,7,9):
                shots[1]=('front',None)
                shots.append(('room',{
                    5: ([-1560,1880,-590],[-640,1750,540],72),
                    7: ([2740,820,-1270],[1030,475,-160],72),
                    9: ([1480,325,-1000],[500,60,1650],72)
                }[i]))
            if design and i==4:
                shots.append(('room',([780,550,-900],[-165,375,240],76)))
            if design and i==13:
                shots.append(('room',([125,330,-925],[45,35,-25],75)))
            if design and i==12:
                shots[1]=('front',None)
            if i==16:
                shots.append(('gallery',([3080,2950,-2400],[-300,975,110],36)))
                shots.append(('room',([-295,412,160],[-215,345,980],78)))
            if i==14:
                shots[1]=('front',([-8300,4500,7100],[1200,1320,0],32))
                shots.append(('room',([1650,1070,70],[2460,1100,740],72)))
            if i==15:
                shots.append(('room',([-145,262,-25],[613,170,1820],72)))
            if i in (10,11):
                dz=0 if i==10 else -1552.5
                shots.append(('room',([215,1540+dz,-870],[515,1420+dz,930],72)))
            shots.append(('inside',None))
            cut = 305 if design and i==13 else HEIGHTS[i-1]
            for shot, camera in shots:
                other=SHOTS/f"{i:02}-{'after' if before else 'before'}.json"
                if camera is None and other.exists() and shot in read(other) and not (design and before and subset):
                    camera=read(other)[shot]['camera'][:3]
                state = page.evaluate(POSE,[i,shot,camera,cut,design])
                wait_for(lambda: page.locator("#world").get_attribute("data-pending") == "0")
                page.wait_for_timeout(240)
                check = page.evaluate("""()=>{const v=arkAssets.testView;v.draw(true);v.render()
                    return [v.appearances.failures,v.surfaces.failures,v.surfaces.pending]}""")
                assert check==[0,0,0] and not issues,(check,issues[:2])
                if shot!='inside':
                    assert state[3]==row['n']
                p = SHOTS / f'{i:02}-{kind}-{shot}.jpg'
                page.locator('#world').screenshot(path=p,type='jpeg',quality=95,timeout=20000)
                assert p.stat().st_size>4000
                stats[shot] = dict(camera=state,sha=digest(p))
                if shot=='whole' and not before:
                    (cover / (digest(p)+'.jpg')).write_bytes(p.read_bytes())
            save(stamp,stats)
    if not before and all(rows) and all((SHOTS/f'{i:02}-after.json').exists() for i in range(1,17)):
        imgs = {}
        for i,row in enumerate(rows,1):
            stats=read(SHOTS/f'{i:02}-after.json')
            assert row['native']==stats['native']
            img=stats['whole']['sha']
            assert digest(cover/(img+'.jpg'))==img
            imgs[stats['native']]=img
        assert start==digest(manifest)
        save(cover/'index.json',dict(source=start,images=imgs))


def verify(exe, *, design=False):
    data = read(ROOT/'index.json')
    covers = read(ROOT/'covers/index.json')
    assert data['source']==digest(BASE/'index.json')
    assert data['parent']==digest(FULL/'index.json')
    assert covers['source']==digest(ROOT/'index.json')
    rows = data['items']
    assert len(rows)==len(covers['images'])==16
    stats=[]
    with tempdir() as td, sync_playwright() as pw, editor(pw, td, '--empty', exe=exe) as (_,page,issues):
        page.set_viewport_size({'width':1660,'height':1060})
        for i in [16,15,14,1,2,3,4,5,6,7,8,9,10,11,12,13]:
            row=rows[i-1]
            h=row['native']
            src=row['from']
            print('Verify',i,row['title'],flush=True)
            assert digest(BASE/(src['original']+'.template'))==src['original']
            assert digest(FULL/(src['parent']+'.template'))==src['parent']
            assert digest(ROOT/(h+'.json'))==row['hash']
            page.locator('#samples').click()
            kind, prefix=('design','ds-') if design else ('video','vd-')
            page.locator(f'#wkFolders [data-kind="{kind}"]').click()
            cards=page.locator(f'#wkGrid [data-choose^="{prefix}"]')
            assert cards.count()==16
            code=prefix+h[:10]
            card=page.locator(f'#wkGrid [data-choose="{code}"]')
            card.click()
            wait_for(lambda: card.locator('img').evaluate('i=>i.complete&&i.naturalWidth>0'))
            assert src['note'] in page.locator('#wkInspect').inner_text()
            assert src['status'] in page.locator('#wkInspect').inner_text()
            if i==16:
                page.mouse.move(1,1)
                page.screenshot(path=SHOTS/'library.png')
            for k in ('cq-'+src['original'][:10],('vd-' if design else 'cp-')+src['parent'][:10],code):
                page.locator(f'#wkInspect [data-related="{k}"]').click()
            assert page.locator('#wkSkins').is_checked()
            assert '保存副本' in page.locator('#wkRaw').inner_text()
            with page.expect_download() as dl:
                page.locator('#wkRaw').click()
            file=Path(td)/(h+'.template')
            dl.value.save_as(file)
            assert digest(file)==h==digest(ROOT/file.name)
            page.locator('#wkOpen').click()
            page.locator('#wk').wait_for(state='hidden',timeout=45000)
            assert_open(page,ROOT,row,issues)
            check = page.evaluate("""()=>{const v=arkAssets.testView
             return [v.rows.filter(r=>r?.p?.startsWith('@skin/')).length,v.appearances.failures,
              v.surfaces.failures,v.surfaces.pending]}""")
            assert check==[src['originalCount']+src['count'],0,0,0] and not issues,(check,issues[:2])
            if not design and i in (5,7,9,13):
                count=page.evaluate("""()=>arkAssets.testView.rows.filter(r=>r?.o?.geometry.attributes.uv1 &&
                    [r.o.material].flat().some(m=>m.arkDyeMask?.image?.width>0)).length""")
                assert count==src['colorCount'], (i,count,src['colorCount'])
            stats.append({'id':i,'native':h,'resolved':check[0]})
    assert sum(x['resolved'] for x in stats)==17960
    save(SHOTS/'verified.json',dict(source=digest(ROOT/'index.json'),rows=stats))
    print('OK desktop',len(rows),'native copies 17960 rendered looks')


def export():
    rows=read(ROOT/'index.json')['items']
    verified=read(SHOTS/'verified.json')
    assert verified['source']==digest(ROOT/'index.json')
    report=read(ROOT/'audit.json')
    legends={x['id']:x for x in report['legend']}
    files={'逐件配色.json': (ROOT/'audit.json').read_bytes(),'示例库.png':(SHOTS/'library.png').read_bytes()}
    articles=[]
    for i in [16,15,10,11,1,2,3,12,6,8,13,14,4,9,7,5]:
        a=report['audit'][i-1]
        r=rows[i-1]
        assert a['native']==r['native']
        info=a['from']
        label=f"{i:02} "+r['title'].rsplit(' · ',1)[0]
        # Keep the original hashes in the audit log even when alternate camera views are used.
        shots={s:read(SHOTS/f'{i:02}-{s}.json') for s in ('before','after')}
        assert shots['before']['native']==info['parent'] and shots['after']['native']==r['native']
        media=[]
        switches=[]
        views=[('front','外观' if i in FILM or i==14 else '全景'),('room','室内'),('gallery','环廊'),
               ('inside','剖开楼层' if i>2 else '梁底'),('whole','全景')]
        if i==12:
            views=[('whole','全景'),('front','塔脚近景'),('inside','剖开楼层')]
        for shot,name in views:
            if shot not in shots['before'] or (i not in FILM and i!=14 and shot=='whole'):
                continue
            def flatten(cam):
                return [*cam[0],*cam[1],*cam[2:]]
            x,y=[flatten(shots[s][shot]['camera']) for s in ('before','after')]
            assert len(x)==len(y) and all(abs(l-r)<0.01 for l,r in zip(x,y)), (i,shot,x,y)
            frames=[]
            for ver,caption in [('before','上版补肤'),('after','配色副本' if a['changes'] else '复核保留')]:
                path=SHOTS/f'{i:02}-{ver}-{shot}.jpg'
                assert digest(path)==shots[ver][shot]['sha']
                rel='画面/'+path.name
                files[rel]=path.read_bytes()
                frames.append(f'<figure><a target="_blank" href="{rel}"><img loading="lazy" alt="{caption} · {name}" src="{rel}" width="1152" height="648"></a><figcaption>{caption} · {name}</figcaption></figure>')
            switches.append(f'<button data-shot="{shot}" aria-pressed="{str(not media).lower()}">{name}</button>')
            media.append(f'<div class="pair" data-picture="{shot}" {"" if not media else "hidden"}>{"".join(frames)}</div>')
        links=[]
        for key,folder,h,ext,name in [('配色',ROOT,r['native'],'.template','配色模板锤'),('工程',ROOT,r['native'],'.json','编辑 JSON'),('补肤',FULL,info['parent'],'.template','上版补肤'),('原件',BASE,info['original'],'.template','群原件')]:
            src=folder/(h+ext)
            assert digest(src)==(r['hash'] if ext=='.json' else h)
            rel=key+'/'+label+ext
            files[rel]=src.read_bytes()
            links.append(f'<a href="{quote(rel)}" download>{name}</a>')
        clips=[]
        seen=set()
        for code,sec,desc in a['clips']:
            if (code,sec) in seen:continue
            seen.add((code,sec))
            url=f'https://www.bilibili.com/video/{code}/?t={sec}'
            clips.append(f'<a target="_blank" rel="noopener" href="{url}">▶ {sec//60:02}:{sec%60:02} {escape(desc)}</a>')
        palette=[]
        for k,n in sorted(a['colors'].items(),key=lambda t:-t[1]):
            c=legends[int(k)]
            palette.append(f'<span><i style="background:{c["hex"]}"></i>{escape(c["zh"])} #{k}　{n:,} 区</span>')
        zones='　·　'.join(f'{escape(k)} {v} 件' for k,v in a['zones'].items())
        styles='<br>'.join(f'{escape(k)}　×　{n}' for k,n in sorted(a['styles'].items(),key=lambda t:-t[1]))
        cl='known' if info['status']=='原片对应' else 'guess'
        clipTitle='候选镜头' if info['status']=='待确认' else '原片镜头'
        articles.append(f"""<article id="item-{i}">
         <section><div><small class="{cl}">{info["status"]}　/　{r["n"]:,} 件　/　{escape(info['base'])}</small>
         <h2>{escape(label)}</h2></div><div class="switch">{"".join(switches)}</div></section>
         {''.join(media)}
         <div class="data"><p><strong>外观与变体</strong>　{escape(a['outside'])}</p><p><strong>内部与遮挡处</strong>　{escape(a['inside'])}</p>
         <div class="palette">{''.join(palette) or '未新增染料，保留贴图原色。'}</div>
         <p>外观调整 {info['lookCount']:,} 件　·　染色 {info['colorCount']:,} 件　·　覆盖 {a['slots']:,} 个染区</p>
         <div class="links">{''.join(links)}</div><div class="clips"><strong>{clipTitle}</strong>　{'　'.join(clips)}</div>
         <details><summary>镜头判断、分区和皮肤变体清单</summary><p>{escape(a['film'])}</p><p>{zones}</p>{styles}</details>
         </div></article>""")
    template=Path(__file__).with_name('cq_video.html').read_text(encoding='utf-8-sig')
    total=report['totals']
    files['index.html']=template.replace('@@CARDS@@',''.join(articles)).replace('@@TOTAL@@',f"{total['adjusted']:,}").replace('@@REGIONS@@',f"{total['slots']:,}").encode()
    assert len(articles)==16
    for rel,body in files.items():
        dest=DEST/rel
        dest.parent.mkdir(parents=True,exist_ok=True)
        if dest.is_file() and dest.read_bytes()!=body and dest.suffix in ('.json','.template'):
            raise ValueError('Preserve existing export '+str(dest))
        dest.write_bytes(body)
    archive=DEST.with_suffix('.zip')
    temp=archive.with_suffix('.zip.part')
    with ZipFile(temp,'w',compression=ZIP_DEFLATED) as z:
        for k,v in files.items():
            z.writestr('长情原片配色/'+k,v)
    with ZipFile(temp) as z:
        assert z.testzip() is None and len(z.namelist())==len(files)
    temp.replace(archive)
    native=DEST.parent/'长情配色模板锤-16份.zip'
    tmp=native.with_suffix('.zip.part')
    with ZipFile(tmp,'w',compression=ZIP_DEFLATED) as z:
        for k,v in sorted(files.items()):
            if k.startswith('配色/'):
                z.writestr(k.split('/')[1],v)
    with ZipFile(tmp) as z:
        assert z.testzip() is None and len(z.namelist())==16
        for name,row in zip(z.namelist(),rows):
            assert z.read(name)==(ROOT/(row['native']+'.template')).read_bytes()
    tmp.replace(native)
    print('Exported',len(articles),len(files),archive,native)




if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('mode')
    a.add_argument('ids',nargs='*',type=int)
    a.add_argument('--exe',type=Path,default=HOST)
    arg=a.parse_args()
    if arg.mode in ['before','after']:
        render(arg.exe.resolve(),arg.mode=='before',arg.ids)
    elif arg.mode=='verify':
        verify(arg.exe.resolve())
    elif arg.mode=='export':
        export()
    else:
        a.error(arg.mode)
