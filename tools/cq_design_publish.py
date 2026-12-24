"""Offline screenshots, installed gallery verification and local delivery of the design collection."""
import argparse
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
import cq_video_publish as review
from cq_publish import read
from group_templates import BASE, DETAIL, LIVE, WORK, digest

PARENT = BASE.with_name('changqing-video')
ROOT = BASE.with_name('changqing-design')
SHOTS = WORK / 'output/cq-design'
DEST = DETAIL / '工坊原创改造'


def setup(draft):
    review.ROOT = SHOTS/'draft' if draft else ROOT
    review.FULL = PARENT
    review.SHOTS = SHOTS/'trials' if draft else SHOTS
    review.DEST = DEST


def export():
    rows = read(ROOT/'index.json')['items']
    report = read(ROOT/'audit.json')
    verified = read(SHOTS/'verified.json')
    assert verified['source'] == digest(ROOT/'index.json')
    assert len(rows) == len(report['audit']) == len(verified['rows']) == 16
    assert {r['native'] for r in rows} == {v['native'] for v in verified['rows']}
    files = {'逐件设计.json': (ROOT/'audit.json').read_bytes(), '示例库.png': (SHOTS/'library.png').read_bytes()}
    cards = []
    for number in [13, 3, 16, 10, 11, 14, 15, 5, 9, 7, 6, 8, 12, 4, 1, 2]:
        a = report['audit'][number-1]
        r = rows[number-1]
        info = r['from']
        assert a['id'] == number and all(a[k] == v for k, v in r.items())
        assert len(a['changes']) == sum(a['zones'].values()) == info['changed']
        assert digest(BASE/(info['original']+'.template')) == info['original']
        assert digest(PARENT/(info['parent']+'.template')) == info['parent']
        label = f"{number:02} {r['title']}"
        assert not any(c in label for c in '<>:"/\\|?*')
        card = {k:a[k] for k in ('id','n','base','exterior','interior','zones','colors','styles')}
        card.update({k:info[k] for k in ('changed','lookCount','colorCount','surface','theme')})
        for ext, key, folder in [('.template','native','模板锤'),('.json','hash','工程')]:
            p = ROOT/(r['native']+ext)
            assert digest(p) == r[key]
            card[key] = folder+'/'+label+ext
            files[card[key]] = p.read_bytes()
        frames = {ver:read(SHOTS/f'{number:02}-{ver}.json') for ver in ['before','after']}
        assert frames['before'].pop('native') == info['parent']
        assert frames['after'].pop('native') == r['native']
        assert frames['before'].keys() == frames['after'].keys()
        card['views'] = {}
        for shot in ['front','whole','gallery','room','inside']:
            if shot not in frames['before']:
                continue
            def unpack(cam):
                return [*cam[0], *cam[1], *cam[2:]]
            x, y = [unpack(f[shot]['camera']) for f in frames.values()]
            assert len(x)==len(y) and all(abs(l-r)<0.01 for l,r in zip(x,y)), (number,shot,x,y)
            if shot=='whole' and frames['before'][shot]['camera']==frames['before']['front']['camera']:
                continue
            views = []
            for ver, frame in frames.items():
                file = SHOTS/f'{number:02}-{ver}-{shot}.jpg'
                assert digest(file)==frame[shot]['sha']
                rel = '画面/'+file.name
                files[rel] = file.read_bytes()
                views.append(rel)
            card['views'][shot] = views
        cards.append(card)
    data = json.dumps(dict(cards=cards,legend=report['legend'],totals=report['totals']),
                      ensure_ascii=False).replace('<',r'\u003c')
    page = Path(__file__).with_name('cq_design.html').read_text(encoding='utf-8-sig')
    assert page.count('@@DATA@@')==1
    files['index.html'] = page.replace('@@DATA@@',data).encode()
    for rel, body in files.items():
        path = DEST/rel
        if path.exists() and path.suffix in ('.template','.json') and path.read_bytes()!=body:
            raise ValueError('保留已有文件 '+str(path))
    for rel, body in files.items():
        path = DEST/rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    for compact in (True,False):
        archive = DEST.parent/'工坊原创改造-16份模板锤.zip' if compact else DEST.with_suffix('.zip')
        temp = archive.with_suffix('.zip.part')
        with ZipFile(temp,'w',compression=ZIP_DEFLATED) as z:
            for name,body in sorted(files.items()):
                if not compact:
                    z.writestr(DEST.name+'/'+name,body)
                elif name.startswith('模板锤/'):
                    z.writestr(name.split('/')[1],body)
        with ZipFile(temp) as z:
            assert not z.testzip() and len(z.namelist())==(16 if compact else len(files))
            for card in cards:
                name = card['native']
                key = name.split('/')[1] if compact else DEST.name+'/'+name
                assert z.read(key)==files[name]
        temp.replace(archive)
    print('OK', DEST, len(cards), 'templates', sum(len(a['views']) for a in cards), 'paired views')


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('mode',choices=['before','draft','after','verify','export'])
    cli.add_argument('ids',nargs='*',type=int)
    args=cli.parse_args()
    setup(args.mode=='draft')
    if args.mode in ('before','draft','after'):
        review.render(review.HOST,args.mode=='before',args.ids,design=True)
    if args.mode=='verify':
        review.verify(LIVE,design=True)
    if args.mode=='export':
        export()


if __name__=='__main__':
    main()
