"""Create a small offline placement index for a verified Rose Palace experiment."""
from collections import Counter
from pathlib import Path
import argparse
import csv
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from work.devkit import rose_research as study


PACKS = {48115: '基础建筑', 48117: '外墙装饰', 48119: '花园', 48121: '室内与灯饰', 0: '保留原貌'}
TAGS = dict(Bed_Simple='床', Bench='长凳', Ceiling_Square='天花板', Chair='座椅',
            DecorBox_Small='小装饰箱', Door_Double='双开门', Fabricator='机床',
            Floor_Square='地基', Pillar='柱子', Pillar_Flat='扁柱', Pillar_Half='半柱',
            Railing='栏杆', Smithy='铁匠台', Stairs='楼梯', StorageBox_Huge='保险柜',
            StorageBox_Large='大型储物箱', Table='桌子', Wall='墙壁',
            Wall_Doorway_Double='双开门框')
BARE = dict(MetalRoof_SM_C='金属斜屋顶', Greenhouse_Ceiling_C='温室天花板',
            Greenhouse_Roof_C='温室斜屋顶', StructureBP_Roof_Corner_Right_Metal_C='金属右角屋顶',
            StructureBP_Roof_Corner_Left_Metal_C='金属左角屋顶', Greenhouse_Wall_C='温室墙',
            Greenhouse_Sloped_Wall_Left_C='温室左斜墙', Greenhouse_Sloped_Wall_Right_C='温室右斜墙')
STATUS = ['缺变体', '已还原', '系列不符', '姿态或模型不符', '保持原建筑', '意外套皮肤']


def category(row, changed):
    if row is None:
        return 5 if changed else 4
    if not row['appearance']:
        return 2
    if not row['metadata']:
        return 0
    return 1 if row['exact'] else 3


def data(source, job, native, assisted=None):
    rows = study.original(source)
    steps = {i: k for k, part in enumerate(job['parts'], 1) for i in part['ids']}
    observed = {r['id']: r for r in native['items']}
    stats = native['summary']
    if stats['label'] != 'native' or len(steps) != len(rows):
        raise ValueError('必须保留独立的原生试验')
    after = {}
    if assisted:
        a = assisted['summary']
        if (a['nativeSha256'] != stats['nativeSha256'] or not a['label'].startswith('wheel')
                or a['steps'] != stats['steps']):
            raise ValueError('轮盘观察与原生施工不同源')
        after = {r['id']: r['exact'] for r in assisted['items']}
    keys, groups, points = {}, [], []
    for i, e in sorted(rows.items()):
        row = observed.get(i)
        actor = e['structure'].rsplit('.', 1)[-1]
        k = e['skinVariant']
        if bool(row) != bool(k) or k not in PACKS:
            raise ValueError(f'构件资料缺失 #{i}')
        state = category(row, i in stats['alteredBare'])
        tag = row['tag'] if row else actor
        title = row['label'].strip() if row else ''
        variant = int(row['requested'][0].split('^')[1]) if row else 0
        # Never merge different recipient structures merely because their label
        # and VRT happen to be the same.
        key = (actor, k, tag, variant)
        if key not in keys:
            keys[key] = len(groups)
            base = TAGS.get(tag, BARE.get(actor, tag))
            groups.append(dict(base=base, tag=tag, title=title, actor=actor, kind=k,
                               series=PACKS[k], vrt=variant, box=bool(row and row['decor'])))
        coords = [round(e['loc'][k], 3) for k in 'xyz']
        points.append([i, keys[key], *coords, round(e['rot']['yaw'], 2), steps[i], state,
                       after.get(i), row['family'] if row else 0, ', '.join(row['found'] or []) if row else ''])
    # Short labels are used by the drawing. The complete records stay in JSON and CSV.
    return dict(points=points, groups=groups, states=STATUS, summary=stats,
                wheel=assisted['summary'] if assisted else None)


def number_guide(payload):
    missing = Counter(p[1] for p in payload['points'] if p[7] == 0)
    return dict(parts=sum(missing.values()), groups=len(missing),
                examples=sum(payload['groups'][k]['vrt'] for k in missing),
                paste=sum(missing.values())-len(missing))


def export(payload, target, title):
    target = Path(target)
    target.mkdir(parents=True, exist_ok=True)
    page = (ROOT/'work/devkit/rose-map/index.html').read_text('utf-8')
    if page.count('/*PACK*/null') != 1:
        raise ValueError('页面数据槽不唯一')
    context = dict(payload, label=title, guide=number_guide(payload))
    encoded = json.dumps(context, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    page = page.replace('/*PACK*/null', encoded.replace('<', r'\u003c'))
    (target/'构件对位图.html').write_text(page, 'utf-8')
    with (target/'构件位置.csv').open('w', newline='', encoding='utf-8-sig') as fp:
        w = csv.writer(fp)
        w.writerow(['原稿编号', '第几锤', '建筑', '皮肤系列', '系列编号', '目标变体', '轮盘名称',
                    '相对X厘米', '相对Y厘米', '相对Z厘米', '偏航度', '刚建完', '实测系列号',
                    '实测参数', '轮盘另测是否吻合', '原建筑类'])
        for i, g, x, y, z, yaw, step, state, final, actual, params in payload['points']:
            group = payload['groups'][g]
            w.writerow([i, step, group['base'], group['series'], group['kind'], group['vrt'] or '',
                        group['title'], x, y, z, yaw, STATUS[state], actual, params,
                        '' if final is None else '是' if final else '否', group['actor']])
    return context['guide']


def aligned_steps(job, scene, payload, hints, titles, names):
    """Use the snap parent actually observed by PIE, not a guessed neighboring tile."""
    steps = []
    previous = {}
    base = scene['stages'][0]['origin']
    for rec, part, stage, anchor, hint, title, filename in zip(
            payload['summary']['steps'], job['parts'], scene['stages'], job['anchors'],
            hints, titles, names, strict=True):
        pose = study.rose.STEPS[anchor][3]
        parent = previous.get((stage['snapParent'] or '').split('.')[-1])
        if bool(stage['snapped']) != (parent is not None):
            raise ValueError('未能在先前分段中识别实际吸附对象')
        stand = [round(x-y, 2) for x, y in zip(stage['firstStand'], base, strict=True)]
        pitch, yaw = pose[-2:] if pose else (-4.5, 0)
        steps.append(dict(title=title, file=filename, sha256=rec['sha256'], anchor=rec['anchor'],
                          offset=rec['originDelta'], seconds=stage['elapsed'], count=rec['count'],
                          snapped=rec['snapped'], parent=parent, moves=rec['moves'], stand=stand,
                          pitch=pitch, yaw=yaw, hint=hint,
                          skinned=sum(e['skin'] != 'None' for e in part['template']['entries'])))
        previous.update({name: i for i, name, *_ in stage['comparison']['pairs']})
    return steps


def viewer(target, scenes, choices, first, second, start=0):
    """Write a small, offline viewer. Only the selected pair of photos is loaded."""
    target = Path(target)
    keys = {r['key'] for r in choices}
    if (len(keys) != len(choices) or not {first, second} <= keys or first == second
            or len(scenes) != 9 or not 0 <= start < len(scenes)):
        raise ValueError('照片索引或默认比较项不正确')
    for choice in choices:
        paths = choice['files']
        if len(paths) != 9 or len(set(paths)) != 9:
            raise ValueError('必须有 9 个机位')
        for name in paths:
            image = target.parent/name
            if not image.resolve().is_relative_to(target.parent.resolve()) or image.suffix != '.png':
                raise ValueError('仅支持同目录下的本地照片')
            with image.open('rb') as f:
                data = f.read(24)
            if (data[:8] != b'\x89PNG\r\n\x1a\n' or int.from_bytes(data[16:20], 'big') != 2228
                    or int.from_bytes(data[20:24], 'big') != 1213):
                raise ValueError('照片尺寸不一致')
    page_dir = ROOT/'work/devkit/rose-map'
    markup = (page_dir/'viewer.html').read_text('utf8')
    main = (page_dir/'index.html').read_text('utf8')
    mark = main[main.index('<svg'):main.index('</svg>')+6]
    payload = dict(choices=choices, scenes=scenes, first=first, second=second, start=start)
    data = json.dumps(payload, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    target.write_text(markup.replace('<!--SIGIL-->', mark).replace('/*STUDY*/null', data.replace('<', r'\u003c')),
                      encoding='utf8')


def probe_book(destination, sample, menu_dir, build_dir, preview, shapes):
    """Export photos only after checking the requested 17 unmodified entries."""
    import hashlib
    import shutil

    original = (menu_dir/'01.template').read_bytes()
    if not original or original != (build_dir/'01.template').read_bytes():
        raise ValueError('两组小样不是同一份原生文件')
    data, photos = {}, {}
    for key, folder, label in [('menu', menu_dir, 'native'), ('build', build_dir, 'native'),
                               ('wheel', build_dir, 'wheel')]:
        run = study.compare_probe(sample, folder, label, preview, shapes)
        if (run['method'] != ('menu' if key == 'menu' else 'build')
                or run['summary']['all']['exact'] != {'menu': 9, 'build': 0, 'wheel': 17}[key]
                or run['summary']['dyeDifferences']):
            raise ValueError('结果与小样图注不符，需重新核对')
        data[key] = dict(all=run['summary']['all'], items=run['items'], reference=run['reference'])
        for i in (1, 2):
            source, = (folder/'photos').glob(f'{label}-{i:02d}*.png')
            photos[f'{key}-{i}.png'] = source
    destination.mkdir(exist_ok=False, parents=True)
    (destination/'现场').mkdir()
    for target, source in photos.items():
        shutil.copyfile(source, destination/'现场'/target)
    (destination/'RoseCheck-17.template').write_bytes(original)
    data['sha256'] = hashlib.sha256(original).hexdigest()
    (destination/'逐件核对.json').write_text(
        json.dumps(data, ensure_ascii=False, indent=1, allow_nan=False), 'utf8')
    markup = (ROOT/'work/devkit/rose-map/probe.html').read_text('utf8')
    content = json.dumps(data, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    (destination/'17件小样对照.html').write_text(
        markup.replace('__PROBE_JSON__', content.replace('<', r'\u003c')), 'utf8')
    return data['sha256']


def handbook(root):
    """Use checked local evidence only. Scores for later wheel interactions stay separate."""
    import hashlib
    from zipfile import ZipFile

    catalog = (
        ('five', '03－五锤完整还原', 1947, 293),
        ('masonry', '05－主楼优先两锤', 1514, 0),
        ('frame', '04－石廊与花庭两锤', 1410, 284),
        ('facade', '06－拱窗与花廊两锤', 829, 284),
        ('lighting', '02－花廊与灯饰两锤', 425, 293),
        ('garden', '01－花廊优先两锤', 380, 284),
    )
    sources = ROOT/'work/devkit/rose-map'
    main = (sources/'index.html').read_text('utf8')
    mark = main[main.index('<svg'):main.index('</svg>')+6]
    page = (sources/'home.html').read_text('utf8')
    data = dict(plans=[], turned=[], wheel=None, probe=None, cpp=None)
    for key, title, count, boxes, sizes in (
            ('four', '07－八柱转向四锤', 1947, 293, [1073,449,246,380]),
            ('pairmax', '08－八柱转向两锤', 1522, 0, [1073,1075])):
        folder = root/title
        if not folder.exists():
            continue
        meta = study.read(folder/'施工核验.json')
        grade = meta['draftScore']
        short = title.split('－')[1]
        archive = root/f'绯蔷宫－{short}.zip'
        name = short[-2:]+'对位图.html'
        if (meta['revision'] != study.TURNED or meta['original'] != study.rose.STOCK
                or meta['ids'] != sorted(study.CAPS) or meta['readback']!=2148
                or meta['originalScore']['exact']!=count-8 or grade['all']['exact']!=count
                or grade['boxes']['exact']!=boxes or grade['all']['appearance']!=1947
                or meta['groups']['parts']!=1947-count
                or [s['count'] for s in meta['steps']]!=sizes):
            raise ValueError(f'转向稿核验不符 {short}')
        with ZipFile(archive) as z:
            if z.testzip() or any(Path(p).name != p or z.read(p)!=(folder/p).read_bytes() for p in z.namelist()):
                raise ValueError(f'转向稿压缩包内容不符 {short}')
            for item in meta['steps']:
                if (not item['file'].endswith('.template') or item.get('error')!=0
                        or hashlib.sha256(z.read(item['file'])).hexdigest()!=item['sha256']):
                    raise ValueError(f'转向稿文件或吸附不符 {short}')
            if name not in z.namelist() or '先读我.txt' not in z.namelist():
                raise ValueError(f'转向稿缺少对位信息 {short}')
        data['turned'].append(dict(key=key, title=short, steps=sizes, skins=count,
                                   original=count-8, boxes=boxes, zip=archive.name,
                                   map=f'{title}/{name}', guide=f'{title}/先读我.txt'))
    for key, title, count, boxes in catalog:
        folder = root/title
        if not folder.exists() and key == 'facade':
            continue
        meta = study.read(folder/'施工核验.json')
        result, grade, group = meta['result'], meta['result']['all'], meta['groups']
        short = title.split('－')[1]
        archive = root/f'绯蔷宫－{short}.zip'
        steps = [s['count'] for s in meta['alignment']]
        if (sum(steps) != 2148 or grade['total'] != 1947 or grade['exact'] != count
                or grade['appearance'] != 1947 or result['boxes']['exact'] != boxes
                or result['alteredBare'] or result['dyeDifferences'] or group['parts'] != 1947-count
                or meta['source'] != study.rose.STOCK):
            raise ValueError(f'分数与核验报告不符 {short}')
        with ZipFile(archive) as z:
            if z.testzip() or z.read('施工核验.json') != (folder/'施工核验.json').read_bytes():
                raise ValueError('压缩包和核验表不符')
            for r in meta['alignment']:
                if not (r['file'].endswith('.template') and Path(r['file']).name == r['file']
                        and hashlib.sha256(z.read(r['file'])).hexdigest() == r['sha256']
                        and z.read(r['file']) == (folder/r['file']).read_bytes() and r['error'] == 0):
                    raise ValueError(f'模板不一致 {short}')
        name = '五锤对位图.html' if key == 'five' else '构件对位图.html'
        entry = dict(key=key, title=short, steps=steps, skins=count, boxes=boxes,
                     left=group['parts'], groups=group['groups'], map=f'{title}/{name}',
                     zip=archive.name, guide=f'{title}/先读我.txt')
        for attr in ('map', 'zip', 'guide'):
            if not (root/entry[attr]).is_file():
                raise FileNotFoundError(entry[attr])
        data['plans'].append(entry)
        if key == 'masonry' and (folder/'轮盘另测.json').exists():
            later = study.read(folder/'轮盘另测.json')
            if (later['progress']['state'] != 'done' or later['progress']['done'] != 433
                    or later['result']['all']['exact'] != 1947 or later['result']['boxes']['exact'] != 293
                    or later['result']['alteredBare'] or later['result']['dyeDifferences']):
                raise ValueError('另测记录不完整')
            data['wheel'] = dict(skins=1947, boxes=293)
    mini = '菜单试件－17件/17件小样对照.html'
    if (root/mini).is_file():
        data['probe'] = mini
    detail = root/'代码核对/C++实测回放.json'
    if detail.is_file():
        pair = study.read(detail)
        run = pair['experiment']
        native = sorted((root.parent/'绯蔷宫').glob('*.template'))
        if (len(native)!=2 or pair['templates'] != [hashlib.sha256(p.read_bytes()).hexdigest() for p in native]
                or run['count'] != 2148 or run['sent'] != 1947 or run['untouched'] != 201
                or run.get('exact')!=1947 or run.get('boxes')!=293 or run.get('saved')!=2148
                or run.get('bareChanged')!=0 or run.get('changedRanks')!=0):
            raise ValueError('辅助实验与原稿或验收结果不符')
        data['cpp'] = dict(skins=run['exact'], boxes=run['boxes'])
    for key in ['before', 'masonry', 'five'] + [key for key in ('wheel','cpp') if data[key]]:
        for n in (1, 2, 4, 8):
            file = root/'同机位对照/对照照片'/f'{key}-{n:02d}.png'
            if not file.is_file():
                raise FileNotFoundError(file)
    text = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    dest = root/'绯蔷宫施工手册.html'
    dest.write_text(page.replace('<!--SIGIL-->', mark).replace('/*STUDY*/null', text.replace('<', r'\u003c')),
                    encoding='utf8')
    return dest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Original two-part job.json')
    parser.add_argument('folder', type=Path, help='Completed test folder')
    parser.add_argument('preview', type=Path, help='Actual workshop rendered.json')
    parser.add_argument('shapes', type=Path, help='Local all-shapes.json')
    parser.add_argument('output', type=Path, help='New evidence folder')
    parser.add_argument('--title', default='绯蔷宫')
    parser.add_argument('--wheel', help='Optional later snapshot label')
    args = parser.parse_args()
    source = study.read(args.source)
    preview, shapes = study.read(args.preview), study.read(args.shapes)
    job = study.read(args.folder/'job.json')
    native = study.evaluate(source, args.folder, 'native', preview, shapes)
    later = study.evaluate(source, args.folder, args.wheel, preview, shapes) if args.wheel else None
    payload = data(source, job, native, later)
    args.output.mkdir(parents=True, exist_ok=False)
    for item in (native, later):
        if item:
            (args.output/(item['summary']['label']+'.json')).write_text(
                json.dumps(item, ensure_ascii=False, allow_nan=False), 'utf-8')
    print(export(payload, args.output, args.title))


if __name__ == '__main__':
    main()
