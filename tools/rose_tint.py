"""Compare actual UE material parameters with the workshop's bound draw materials.

The measurements are deliberately separate from the skin and variant grade.
There is no assumption that UE ColorN, a Three.js color multiplier, and the
output pixel are equivalent. Only the runtime value versus its own UE default
is tested numerically. Asset paths and game files stay in the local lab.
"""
from collections import Counter, defaultdict, deque
import csv
import hashlib
from pathlib import Path
import math

from rose_review import ROOT, read, sha, dump

INDEX = ROOT / 'work/output/skins/index'
CHANNELS = ('red', 'green', 'blue', 'cyan', 'magenta', 'yellow')
MASK = {f't_{label}_vt': i for i, label in enumerate(CHANNELS)}
COLUMNS = ('工程编号','网格','槽位','材质实例','遮罩','参数','实体染色编号','本机父材质 RGBA',
           'DevKit 九锤 RGBA','与默认值相同','两锤补应用 RGBA','工坊材质名','工坊基色乘数 RGB',
           '工坊金属度','工坊粗糙度','工坊可见绘制组使用')


def asset_name(value):
    return (value or '').rsplit('.', 1)[-1]


def close(a, b):
    return len(a) == len(b) and all(math.isclose(x, y, abs_tol=1e-5) for x, y in zip(a, b))


def pretty(f):
    return ' '.join(f'{v:.6g}' for v in f) if f else ''


def defaults(path, cache):
    """Read only explicit overrides of the original material instance."""
    path = path.rsplit('.', 1)[0]
    if path not in cache:
        result = {}
        key = hashlib.sha256((path + '@9404233').encode()).hexdigest()[:26]
        where = INDEX/'material'/(key+'.json')
        if path.startswith('/DollhouseDeluxe/Materials/') and where.is_file():
            raw = read(where)
            if raw['path'] != path:
                raise ValueError('Mismatched local material index')
            for c in raw.get('color') or []:
                name = c['ParameterInfo']['Name']
                if name in result:
                    raise ValueError('Ambiguous instance channel')
                result[name] = [c['ParameterValue'][ch] for ch in 'RGBA']
        cache[path] = result
    return cache[path]


def controls(file):
    # A pair of leaves can share a material slot. Keep the full multiplicity.
    result = defaultdict(deque)
    for item in read(file):
        for m in item['parts']:
            mask = asset_name(m.get('mask')).casefold()
            if mask not in MASK or not m.get('parent'):
                continue
            n = MASK[mask]
            value = (m['tint'] or {}).get(f'Color{n}')
            if value is None:
                continue
            result[item['id'], m['mesh'], m['index'], m['parent'], n].append(
                (item['colors'][n], value))
    return result


def bindings(preview):
    if sha(preview/'material-bindings.json') != read(preview/'renderer.json')['bindings']:
        raise ValueError('The active material recording has changed')
    shapes = read(INDEX/'all-shapes.json')
    paths = {m['key']: name for name, m in shapes.items()}
    seen = {}
    for value in read(preview/'material-bindings.json'):
        key = value['id'], paths[value['model']], value['slot']
        if key in seen and seen[key] != value:
            raise ValueError('Ambiguous workshop assignment')
        seen[key] = value
    return seen


def material_scan(source, folder, preview, out):
    slots = read(folder/'runtime-materials.json')['slots']
    actors = {a['id']: a for a in read(folder/'snapshot-native.json')}
    expected = Counter((i, c['asset'], k, m) for i, actor in actors.items()
                       if actor['skin'] != 'None' for c in actor['visible']
                       for k,m in enumerate(c['materials']))
    if expected != Counter((r['id'],r['mesh'],r['slot'],r['material']) for r in slots):
        raise ValueError('Material readback does not describe this scene')
    reference = controls(source/'content2/live-materials.json')
    available = sum(map(len, reference.values()))
    desktop = bindings(preview)
    stat = Counter(observations=len(slots), sourceControls=available, matchedControls=0,
                   unchanged=0, changed=0, noDefault=0, sameAsControl=0, uniformMask=0,
                   unavailable=0, comparedWithDye=0, linked=0, exactName=0)
    cache = {}
    benches, all_rows = [], []
    for r in slots:
        if 'unavailable' in r:
            stat['unavailable'] += 1
        if 'rgba' not in r:
            continue
        stat['uniformMask'] += 1
        i, mesh, k, region = r['id'], r['mesh'], r['slot'], r['region']
        actor = actors[i]
        mask = asset_name(r['mask'])
        if actor['colors'][region] != r['dye'] or MASK[mask.casefold()] != region:
            raise ValueError('Inconsistent slot or mask')
        tag = 'Color' + str(region)
        parent = r['parent']
        name = asset_name(parent)
        default = defaults(parent, cache).get(tag)
        value = r['rgba']
        base = reference.get((i, mesh, k, parent, region))
        previous = None
        if base:
            dye, previous = base.popleft()
            if dye != r['dye']:
                raise ValueError('Different actor dye in the two scenes')
            stat['matchedControls'] += 1
            stat['sameAsControl'] += int(close(previous, value))
        mark = ''
        if not default:
            stat['noDefault'] += 1
        else:
            same = close(default, value)
            mark = '是' if same else '否'
            if r['dye']:
                stat['comparedWithDye'] += 1
                stat['unchanged' if same else 'changed'] += 1
        a = desktop.get((i, mesh.rsplit('.',1)[0], k), {})
        if a.get('referenced'):
            stat['linked'] += 1
            stat['exactName'] += int(a['name'] == name)
        if asset_name(mesh) == 'DH_GardenBench3':
            benches.append(dict(id=i, name=name, dye=r['dye'], parameter=tag,
                                default=default, runtime=value, control=previous, workshop=a.get('rgb'),
                                assigned=a.get('name'), referenced=a.get('referenced')))
        all_rows.append([i,asset_name(mesh),k,name,mask,tag,r['dye'],pretty(default),
                         pretty(value),mark,pretty(previous),a.get('name',''),pretty(a.get('rgb')),
                         a.get('metal',''),a.get('rough',''),'是' if a.get('referenced') else '否'])
    if not stat['matchedControls'] or not stat['comparedWithDye']:
        raise ValueError('Missing uniform parameter observations')
    with (out/'九锤材质通道.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer = csv.writer(f)
        writer.writerow(COLUMNS)
        writer.writerows(sorted(all_rows))
    data = dict(source='UE 5.8.3 PIE, Deluxe Dreamhouse 1375642_9404233',
                tolerance=1e-5, summary=dict(stat), gardenBench=benches,
                runtimeSha256=sha(folder/'runtime-materials.json'),
                workshopSha256=sha(preview/'material-bindings.json'))
    dump(out/'染色与材质核对.json',data)
    note=(f"九锤独立复测后又读取了 {len(slots):,} 个材质槽。在实体有染色编号、遮罩为单一通道、"
          f"本机文件明确记录默认参数的 {stat['comparedWithDye']:,} 个槽中，有 {stat['unchanged']:,} 个"
          f"运行时 Color 参数与父材质的预设值相同。两锤补应用时另有 {available} 个单色遮罩样本，"
          f"九锤中对应到 {stat['matchedControls']} 个，其中 {stat['sameAsControl']} 个读数相同。")
    sample = next((s for s in benches if s['id']==1838 and s['name']=='Wood_MI8'),None)
    if sample and sample['referenced'] and sample['workshop'] and sample['default']:
        note += (f"以 #1838 长椅木板为例，实体染色编号 {sample['dye']}。"
                 f"DevKit 的 {sample['parameter']} 前三项为 {pretty(sample['runtime'][:3])}，"
                 f"工坊的基色乘数为 {pretty(sample['workshop'])}。")
    note += ("两套着色器对这些参数的使用方式有区别。参数还要经过贴图、遮罩、照明和曝光计算，"
             "不能用它们直接推算屏幕颜色，也不能据此认定游戏丢弃了染色。")
    return data, note
