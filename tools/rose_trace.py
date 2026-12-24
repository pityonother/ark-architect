"""Generate a local, read-only explainer from the input and *observed* Rose stages.

Do not infer build order from the file, upload order or sorted BuiltIndices.
An empty sample is different from an absent observation.
"""
from pathlib import Path
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tools import rose_map
from work.devkit import rose_research as study


def build_positions(folder, step, stage):
    """Accept only explicitly observed order, including partial captures in older runs."""
    expected = set(stage['ids'])
    seen = {}

    def remember(i, index):
        if (type(index) is not int or index < 0 or index >= len(expected)
                or i not in expected or seen.get(i, index) != index):
            raise ValueError(f'第 {step} 锤实际建造顺序冲突')
        seen[i] = index

    if 'builtOrder' in stage:
        for index, i in enumerate(stage['builtOrder']):
            remember(i, index)
        if len(seen) != len(expected):
            raise ValueError('已记录的完整建造顺序有缺失')
    for group in stage.get('stock', []):
        for index, i in enumerate(group.get('builtIds', []), group['at']):
            remember(i, index)
    for f in folder.glob('natural-order-%02d-*.json' % step):
        for index, i in enumerate(study.read(f)):
            remember(i, index)
    for f in folder.glob('id-*-*.json'):
        sample = study.read(f)
        if sample['stage'] == step and sample.get('builtIndex', -1) not in (-1, None):
            if ('indexInFile' in sample and stage['ids'][sample['indexInFile']] != sample['id']
                    or 'index' in sample and stage['ids'][stage['order'][sample['index']]] != sample['id']):
                raise ValueError('追踪下标与实测构件不匹配')
            remember(sample['id'], sample['builtIndex'])
    if len(set(seen.values())) != len(seen):
        raise ValueError('同一建造下标有多个构件')
    return seen


def menu_switch(stage, ids, pos):
    batches = stage.get('stock')
    if not batches:
        return dict.fromkeys(ids, stage['uploadFlags']['skin'])
    if batches[0]['at'] != 0 or len(batches) != len({b['at'] for b in batches}):
        raise ValueError('缺少首批记录或重复操作')
    # A partial capture can omit the tail after the final restock, never a middle batch.
    if set(range(batches[-1]['at'])) - set(pos.values()):
        raise ValueError('未记录切换时机')
    return {i: next(b['skin'] for b in reversed(batches) if pos.get(i, len(ids)) >= b['at']) for i in ids}


def record(source, folder, title, report):
    import hashlib
    folder = Path(folder)
    job, scene = (study.read(folder/f) for f in ('job.json', 'scene.json'))
    original_file = folder/'snapshot-native.json'
    if hashlib.sha256(original_file.read_bytes()).hexdigest() != report['summary']['nativeSha256']:
        raise ValueError('现场快照与报告来源不同')
    checked = study.check_build(source, job, scene)
    if report['summary']['label'] != 'native' or any(
            any(item[k] != saved[k] for k in item)
            for item, saved in zip(checked, report['summary']['steps'], strict=True)):
        raise ValueError('工地记录与原生报告不符')
    layout = rose_map.data(source, job, report)
    locations = {p[0]: p for p in layout['points']}
    facts = [None] * len(locations)
    detail = {}
    final = {a['id']: a for a in study.read(folder/'snapshot-native.json')}
    path = folder/'readback-native.json'
    saved = study.read(path)['items'] if path.exists() else {}
    for n, (part, stage) in enumerate(zip(job['parts'], scene['stages'], strict=True), 1):
        if (hashlib.sha256((folder / f'{n:02d}.template').read_bytes()).hexdigest()
                != report['summary']['steps'][n-1]['sha256']):
            raise ValueError('报告和施工模板不一致')
        ids = part['ids']
        order = stage['order']
        if sorted(order) != list(range(len(ids))):
            raise ValueError('上传索引不完整')
        uploaded = study.read(folder/('ordered-%02d.json' % n))['entries']
        if [part['template']['entries'][k] for k in order] != uploaded:
            raise ValueError('上传前后字段不一致')
        upload = {k: i for i, k in enumerate(order)}
        pos = build_positions(folder, n, stage)
        switches = menu_switch(stage, ids, pos)
        before = {a['name']: a for a in study.read(folder/('actors-%02d.json' % n))}
        names = {i: name for i, name, *_ in stage['comparison']['pairs']}
        for index, i in enumerate(ids):
            ob = final[i]
            actor = before[names[i]]
            if (ob['name'] != actor['name'] or ob['cl'] != actor['cl'] or ob['kind'] != actor['variant']
                    or ob['colors'] != actor['colors'] or ob['cosmetic'] != locations[i][9]
                    or ', '.join(ob['strings']) != locations[i][10]):
                raise ValueError(f'构件身份、皮肤或颜色不符 #{i}')
            if saved:
                cache = saved[str(i)]
                match = dict(family=ob['cosmetic'], params=ob['strings'], mod=ob['mod'],
                             s=None if ob['skin'] == 'None' else ob['skin'])
                if cache['resaved'] != match or not cache['actor'].endswith('.' + names[i]):
                    raise ValueError(f'原生保存接口读回差异 #{i}')
            meshes = sorted(m.split('.')[-1] for m in actor['visibleMeshes'])
            facts[i] = [n, index, upload[index], pos.get(i), switches[i],
                        actor['cosmeticVariant'], actor['skinStrings'], meshes, ob['cosmetic'], ob['strings'],
                        locations[i][7], actor['name'], stage['method'] == 'menu']
    for r in report['items']:
        facts[r['id']].append([w.rsplit('/', 1)[-1] for w in r['observed']])
        detail[r['id']] = [w.rsplit('/', 1)[-1] for w in r['wanted']]
    if any(p is None for p in facts):
        raise ValueError('记录缺失')
    target = [dict(type=layout['groups'][p[1]]['base'], cls=layout['groups'][p[1]]['actor'],
                   title=layout['groups'][p[1]]['title'], xyz=p[2:5], mesh=detail.get(p[0], []),
                   family=layout['groups'][p[1]]['kind'], vrt=layout['groups'][p[1]]['vrt'])
              for p in layout['points']]
    return target, dict(name=title, resaved=bool(saved), exact=report['summary']['all']['exact'], rows=facts)


def write(target, trials, output):
    if not trials or len({t['name'] for t in trials}) != len(trials):
        raise ValueError('需要至少一组具名现场记录')
    tpl = (ROOT/'work/devkit/rose-map/trace.html').read_text('utf8')
    doc = (ROOT/'work/devkit/rose-map/index.html').read_text('utf8')
    logo = doc[doc.index('<svg'):doc.index('</svg>')+6]
    d = dict(target=target, trials=trials, packs=rose_map.PACKS, states=rose_map.STATUS)
    payload = json.dumps(d, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    output.write_text(tpl.replace('<!--SIGIL-->', logo).replace('/*RESULTS*/null', payload.replace('<', r'\u003c')),
                      encoding='utf8')


def menu_data(source, folder, targets, native):
    """Hold the measured second hammer fixed. Never treat the first as a live menu."""
    from work.devkit import skin_schedule as rules

    job = study.read(folder/'job.json')
    if job != study.frame_pair(source, job['id']):
        raise ValueError('菜单推演仅限石廊与花庭实测')
    actual = study.replay_study(source, folder, targets)
    if any(row['differences'] for row in actual):
        raise ValueError('必须先通过实测回放')
    observed = {row['id']: row for row in native['items']}
    ids = job['parts'][1]['ids']
    rest = [i for i in ids if i in observed and not observed[i]['exact']]
    stats = native['summary']
    if (stats['label'] != 'native' or stats['all']['exact'] != 1410 or stats['alteredBare']
            or stats['dyeDifferences'] or sorted(rest) != [1517, 1519, 1632, 1634, 1682, 1683, 1684]):
        raise ValueError('第二锤须有 380 件实测吻合，且 201 件原建筑未改')
    rows = study.original(source)
    known = {r['skinVariant']: rules.family(r) for r in rows.values() if r['skinVariant']}
    def allows(s, e):
        return targets[e['structure'].split('.')[-1]][str(s.series)]['event']

    stage = study.read(folder/'scene.json')['stages'][0]
    order = [i for b in stage['stock'] for i in b['builtIds']]
    during = [i for b in stage['stock'] if b['skin'] for i in b['builtIds']]
    part = {i: rows[i] for i in order}
    panels = {}
    for state in (False, True):
        items = rules.order_study(part, order, [known[k] for k in sorted(known)], allows,
                                  during=during if state else (), detailed=True)
        for test in items:
            key = str(int(state)) + '/' + ','.join(map(str, test['choices']))
            panels[key] = [test['errors'], test['resolved'], test['counts']]
    if len(panels) != 650 or panels['1/template'][0] != 530:
        raise ValueError('实测菜单数据与模型不符')
    return dict(panels=panels, after=380, total=1947)


def menu_page(source, folder, targets, native, output):
    d = menu_data(source, folder, targets, native)
    tpl = (ROOT/'work/devkit/rose-map/menu.html').read_text('utf8')
    doc = (ROOT/'work/devkit/rose-map/index.html').read_text('utf8')
    logo = doc[doc.index('<svg'):doc.index('</svg>')+6]
    payload = json.dumps(d, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    output.write_text(tpl.replace('<!--SIGIL-->', logo).replace('/*MENU*/null', payload.replace('<', r'\u003c')),
                      encoding='utf8')


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('source', type=Path)
    args.add_argument('output', type=Path)
    args.add_argument('--case', nargs=3, action='append', metavar=('TITLE', 'TRIAL', 'NATIVE_REPORT'), required=True)
    args.add_argument('--targets', type=Path, help='Optional native target-event matrix for the frame pair')
    a = args.parse_args()
    if a.targets and len(a.case) != 1:
        args.error('单独指定石廊与花庭实测生成菜单推演页')
    source, target, rows = study.read(a.source), None, []
    for label, folder, report in a.case:
        found, trial = record(source, folder, label, study.read(report))
        if target is not None and target != found:
            raise ValueError('原稿不一致')
        target = found
        rows.append(trial)
    if a.targets:
        menu_page(source, Path(folder), study.read(a.targets), study.read(report), a.output)
    else:
        write(target, rows, a.output)


if __name__ == '__main__':
    main()
