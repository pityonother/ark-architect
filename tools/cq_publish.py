"""Render and verify the full set of local Changqing skin proposals in isolation."""
import argparse
import json
from html import escape
from zipfile import ZipFile, ZIP_DEFLATED
from urllib.parse import quote
from pathlib import Path
from group_templates import (
    BASE, LIVE, DETAIL, WORK, digest, refresh_covers, assert_open,
    editor, sync_playwright, tempdir, wait_for,
)

FULL = BASE.with_name('changqing-completed')
DEST = DETAIL / '全套补肤'


def read(f):
    return json.loads(f.read_bytes())


def manifest():
    m = read(FULL / 'index.json')
    assert m['source'] == digest(BASE / 'index.json')
    originals = read(BASE / 'index.json')['items']
    assert len(m['items']) == len(originals) == 16
    assert [i['from']['original'] for i in m['items']] == [r['native'] for r in originals]
    return m['items']


CUTS = WORK / "output/cq-sections"


def inspect_decks(page, row, pos):
    before = read(BASE / (row["from"]["original"] + ".json"))["entries"]
    expected = read(FULL / (row["native"] + ".json"))["entries"]
    ident = [e["structure"].split(".")[-1] for e in expected]
    categories = {"base": ("Floor_",), "deck": ("BP_TriCeiling_", "Ceiling_"), "beam": ("Beam_",)}
    stats = {}
    select = page.locator("#sectionKind")
    visible = """()=>arkAssets.testView.rows.filter(Boolean).map(r=>[r.i,r.p.startsWith('@skin/')])"""
    for kind, prefix in categories.items():
        ids = [i for i, tag in enumerate(ident) if tag.startswith(prefix)]
        if not ids:
            stats[kind] = [0,0]
            continue
        select.select_option(kind)
        viewed = page.evaluate(visible)
        assert viewed == [[i,True] for i in ids], (kind, pos, len(ids), len(viewed))
        stats[kind] = [len(ids),sum(before[i]["skin"] == "None" for i in ids)]
    select.select_option("bare")
    assert page.evaluate(visible) == [[i,False] for i,e in enumerate(expected) if e["skin"] == "None"]
    if any(n for n,_ in stats.values()):
        select.select_option("slabs")
        assert len(page.evaluate(visible)) == sum(n for n,_ in stats.values())
        wait_for(lambda: page.locator("#world").get_attribute("data-pending") == "0")
        if pos == 9:
            page.evaluate("document.getElementById('level').style.setProperty('opacity','1','important')")
            page.screenshot(path=CUTS / "section-ui.png")
            page.evaluate("document.getElementById('level').style.removeProperty('opacity')")
        page.evaluate("""()=>{
          const v=arkAssets.testView
          v.frameView('iso',null,[.96,.98,.48],1.13)
          v.render()
        }""")
        page.locator("#world").screenshot(path=CUTS / (row["native"] + ".jpg"),type="jpeg",quality=95)
        # Check an individual height band using the same slider the user sees.
        z = sorted([round(expected[i]["loc"]["z"]) for i,_ in page.evaluate(visible)])
        top = z[len(z)//2]+1
        page.locator("#slice").evaluate("""(el,top)=>{
          el.value=top
          el.dispatchEvent(new Event("input",{bubbles:true}))
        }""", top)
        clipped = page.evaluate(visible)
        assert clipped and all(expected[i]['loc']['z']<=top and covered for i,covered in clipped)
    page.locator("#sliceAll").click()
    assert len(page.evaluate(visible)) == len(expected)
    return stats


def verify(exe, rows):
    covers = read(FULL / 'covers/index.json')
    assert covers['source'] == digest(FULL / 'index.json')
    counts, sections = [], {}
    CUTS.mkdir(exist_ok=True, parents=True)
    with tempdir() as folder, sync_playwright() as pw, editor(
        pw, folder, '--empty', exe=exe
    ) as (_, page, issues):
        page.set_viewport_size({'width': 1650, 'height': 1080})
        page.locator("#grid").click()
        page.add_style_tag(content="#stage>*:not(canvas){opacity:0!important}")
        for pos, row in enumerate(rows):
            h, source = row['native'], row['from']
            print('Verify', pos + 1, row['title'], flush=True)
            page.locator('#samples').click()
            page.locator('#wkFolders [data-kind="completed"]').click()
            cards = page.locator('#wkGrid [data-choose^="cp-"]')
            assert cards.count() == len(rows)
            code = 'cp-' + h[:10]
            card = page.locator(f'#wkGrid [data-choose="{code}"]')
            card.click()
            wait_for(lambda: card.locator('img').evaluate('i=>i.complete&&i.naturalWidth>0'))
            assert source['note'] in page.locator('#wkInspect').inner_text()
            if row['from']['base'].startswith('古风-'):
                page.mouse.move(5, 6)
                (WORK / 'output/mat-pass').mkdir(parents=True,exist_ok=True)
                page.screenshot(path=WORK / 'output/mat-pass/cq-library.png')
            orig = 'cq-' + source['original'][:10]
            page.locator(f'#wkInspect [data-related="{orig}"]').click()
            assert '保存原件' in page.locator('#wkRaw').inner_text()
            page.locator(f'#wkInspect [data-related="{code}"]').click()
            assert '保存副本' in page.locator('#wkRaw').inner_text()
            assert page.locator('#wkSkins').is_checked()
            with page.expect_download() as dl:
                page.locator('#wkRaw').click()
            file = Path(folder) / (h + '.template')
            dl.value.save_as(file)
            assert digest(file) == h == digest(FULL / file.name)
            assert digest(BASE / (source['original'] + '.template')) == source['original']
            page.locator('#wkOpen').click()
            page.locator('#wk').wait_for(state='hidden', timeout=45000)
            assert_open(page, FULL, row, issues)
            result = page.evaluate("""()=>{
                const v=arkAssets.testView
                return [v.rows.filter(r=>r?.p?.startsWith('@skin/')).length,
                        v.appearances.failures,v.surfaces.failures,v.surfaces.pending]
            }""")
            expected = source['originalCount'] + source['count']
            assert result == [expected, 0, 0, 0], (result, expected)
            counts.append(result[0])
            sections[h] = inspect_decks(page,row,pos)
            assert_open(page,FULL,row,issues)
            assert not issues, issues[:3]
    assert sum(counts) == 17960
    totals = {k: [sum(v[k][i] for v in sections.values()) for i in range(2)] for k in ('base','deck','beam')}
    print(totals)
    assert totals == {'base':[602,517],'deck':[5491,2129],'beam':[449,224]}
    (CUTS / 'sections.json').write_text(json.dumps(sections), encoding='utf-8')
    print('Verified local native downloads, intact originals and rendering', len(counts), sum(counts))


def export(rows):
    sections = read(CUTS / 'sections.json')
    data = read(FULL / 'audit.json')
    photos = {}
    for folder in (BASE, FULL):
        index = read(folder / 'covers/index.json')
        assert index['source'] == digest(folder / 'index.json')
        photos.update(index['images'])
    files = {}
    cards = []
    by_hash = {r['native']:r for r in data['audit']}
    order = [9,10,13,14,11,0,1,2,15,3,12,5,7,6,4,8]
    for pos in order:
        row = rows[pos]
        h = row['native']
        source = row['from']
        orig = source['original']
        name = f"{pos+1:02d} " + row['title'].removesuffix(' · 补肤')
        fig = []
        for k,folder,mode,key in [('原件',BASE,'before',orig),('补肤',FULL,'after',h)]:
            raw = folder / (key + '.template')
            assert digest(raw) == key
            files[k+'/'+name+'.template'] = raw.read_bytes()
            photo = folder / 'covers' / (photos[key]+'.jpg')
            assert digest(photo) == photos[key]
            rel = f'预览/{pos+1:02d}-{mode}.jpg'
            files[rel] = photo.read_bytes()
            fig.append(f'<figure><a target="_blank" href="{rel}"><img loading="lazy" alt="{k}" src="{rel}"></a><figcaption>{k}</figcaption></figure>')
        editor = FULL / (h+'.json')
        assert digest(editor) == row['hash']
        files['JSON/'+name+'.json'] = editor.read_bytes()
        links = [f'<a href="{quote(k+"/"+name+ext)}" download>{txt}</a>'
                 for k,ext,txt in [('补肤','.template','补肤模板锤'),('原件','.template','原始模板锤'),('JSON','.json','补肤 JSON')]]
        sec = sections[h]
        layer = ''
        if sum(n for n,_ in sec.values()):
            rel = f'预览/{pos+1:02d}-decks.jpg'
            files[rel] = (CUTS / (h+'.jpg')).read_bytes()
            links.append(f'<a href="{rel}" target="_blank">查看内部楼板</a>')
            layer = '<p>楼板核对　' + '　'.join(
                f'{label} {sec[k][0]} 件（补 {sec[k][1]}）' for k,label in
                [('base','地基'),('deck','天花板'),('beam','横梁')] if sec[k][0]
            ) + '</p>'
        details = '　/　'.join(escape(s)+f' × {n}' for s,n in by_hash[h]['mods'].items())
        cards.append(f"""<article id="item-{pos}">
          <section><h2>{escape(name)}</h2><b>共 {row["n"]:,} 件　·　补肤 {source["count"]:,} 件</b></section>
          <div class="pair">{''.join(fig)}</div>
          <div class="data"><p>来源文件　{escape(source["base"])}　·　{escape(source["note"])}</p>{layer}
          <div class="links">{''.join(links)}</div>
          <details><summary>本机皮肤来源</summary>{details}</details></div></article>""")
    template = Path(__file__).with_name("cq_compare.html").read_text(encoding="utf-8")
    files['index.html'] = template.replace('@@CARDS@@', ''.join(cards)).encode()
    files['逐件依据.json'] = (FULL / 'audit.json').read_bytes()
    extra = FULL / (data['extra']['native'] + '.template')
    assert digest(extra) == data['extra']['native']
    files['橙梁参考.template'] = extra.read_bytes()
    files['示例库.png'] = (WORK / 'output/mat-pass/cq-library.png').read_bytes()
    for key,content in files.items():
        dest = DEST / key
        dest.parent.mkdir(exist_ok=True, parents=True)
        if dest.exists() and dest.read_bytes() == content:
            continue
        if dest.exists() and dest.suffix in ['.template','.json']:
            raise FileExistsError('原有导出不同，保留 '+str(dest))
        dest.write_bytes(content)
    archive = DEST.with_suffix('.zip')
    temp = archive.with_suffix('.zip.part')
    with ZipFile(temp, 'w', compression=ZIP_DEFLATED) as z:
        for key,content in files.items():
            z.writestr('长情全套补肤/'+key,content)
    with ZipFile(temp) as z:
        assert not z.testzip() and len(z.namelist())==len(files)
    temp.replace(archive)
    print('Exported', len(cards), len(files), archive)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--exe', type=Path, default=LIVE)
    parser.add_argument('mode', choices=['covers', 'verify', 'export'])
    args = parser.parse_args()
    rows = manifest()
    if args.mode == 'covers':
        refresh_covers(args.exe.resolve(), FULL)
    elif args.mode == 'verify':
        verify(args.exe.resolve(), rows)
    else:
        export(rows)


if __name__ == '__main__':
    main()
