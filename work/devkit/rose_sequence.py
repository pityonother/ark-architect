"""Variant-safe sequence for the exact stock Rose Palace. No source entries are replaced.

This layout is in ASAscended centimetres. Layers are interleaved because pillars,
door frames and flat ceilings cannot all be built before the corresponding walls.
The camera positions are only used in the worker's isolated TestMapArea.
"""
from copy import deepcopy
from hashlib import sha256
import json


STOCK = "cdbb116f44558c21c9a430b7491e65986176a6edbfdf49f7b04218a4c923f3e2"
INSTRUCTIONS = "绯蔷宫 · 依 01 至 09 顺序。每段施工时关闭自动套皮肤，完工后选「应用皮肤 → 模板皮肤 → 完成」。保留染色。"


def signature(parts):
    """Match the desktop's canonical representation for this specific design."""
    def canonical(a):
        if isinstance(a, dict):
            return {k: canonical(v) for k, v in a.items()}
        if isinstance(a, list):
            return [canonical(v) for v in a]
        if isinstance(a, float) and a.is_integer():
            return int(a)
        return a
    content = json.dumps(canonical(parts), ensure_ascii=False, sort_keys=True,
                         separators=(',', ':'), allow_nan=False)
    return sha256(content.encode()).hexdigest()


def phase(i, row):
    x, y, z = (row['loc'][k] for k in 'xyz')
    kind = row['structure'].split('.')[-1]
    series = row['skinVariant']
    if series == 48119:
        return 9
    if series in (0, 48121):
        # Keep the metal roof corners ahead of the half pillars on the cornice.
        return 7
    if series == 48117:
        # Keep two unbuilt bays for snapping the upper tranches to the rear.
        if x == 3900 and y == 600:
            return 6
        if x == 3900 and y == 300:
            return 6 if z >= 1400 else 4
        return 2 if z <= 500 else 4 if z <= 1100 else 6
    if series != 48115:
        raise ValueError('未登记的系列')
    # Two paving stones from the actual walkway, reserved for the mid-level joins.
    if i == 1760:
        return 3
    if i == 1761:
        return 5
    if (i >= 1691 or (x == 4050 and abs(y) <= 600 and z == 0)
            or (kind == 'Railing_Wood_C' and x == 4200 and abs(y) <= 600)):
        return 8
    if kind == 'Floor_Stone_C':
        return 1
    if kind.startswith('BP_DoubleDoor'):
        return 1 if z == 200 else 3 if z == 800 else 5
    if kind == 'Pillar_Stone_C':
        return 3 if z <= 500 else 5 if z <= 1100 else 8
    if kind in ('Pillar_Half_Stone_C', 'Pillar_Flat_Stone_C'):
        return 5 if z < 1300 else 8
    if kind == 'Railing_Wood_C':
        return 1 if z == 100 else 8
    if kind == 'Ceiling_Stone_C':
        if x >= 3750 and y >= 300:
            return 8
        return 3 if z == 650 else 5
    if kind == 'BP_Ramp_Stone_C':
        return 3 if z < 650 else 5
    raise ValueError('无施工顺序的构件 '+str(i))


# Name, original ID of the join piece, local origin in the full model,
# standing offset in the first template's frame, pitch, yaw.
STEPS = (
    ('白石基座与首层门廊', 0, (0, 0, 0), None),
    ('首层立面', 366, (3900, -300, 0), (5833.249, -248, 118, -4.5, 180)),
    ('柱廊与二层平台', 1760, (0, -300, 0), (-1933.249, -248, 118, -4.5, 0)),
    ('二层立面', 379, (3900, 300, 0), (5833.249, 352, 118, -4.5, 180)),
    ('楼梯与塔楼平台', 1761, (0, 300, 0), (-1933.249, 352, 118, -4.5, 0)),
    ('塔楼与高窗', 385, (3900, 600, 0), (5833.249, 652, 118, -4.5, 180)),
    ('玻璃屋顶与灯饰', 603, (3900, 0, 1800), (5200, 52, 118, 52.5, 180)),
    ('檐饰与花园步道', 1691, (0, 0, 0), (-1933.249, 52, 118, -4.5, 0)),
    ('玫瑰花廊与庭园', 2066, (0, 0, 0), (-1700, 952, 180, -13.5, 0))
)


def translated(row, delta, sign=-1):
    result = deepcopy(row)
    for k, v in zip('xyz', delta):
        result['loc'][k] += sign * v
    return result


FIVE_GROUPS = ((1, 3, 5), (2, 4, 6), (7,), (8,), (9,))
FIVE_TITLES = ('基座与立体骨架', '三层立面', '玻璃屋顶与灯饰', '檐饰与花园步道', '玫瑰花廊与庭园')


def steps_for(job):
    if not job.get('roseCompact'):
        return STEPS
    return tuple((name, *STEPS[group[0]-1][1:]) for name, group in zip(FIVE_TITLES, FIVE_GROUPS))


def prepare(original):
    """Convert only a known, untouched stock job. All coordinates round-trip."""
    if (original.get('fingerprint') != STOCK or signature(original['parts']) != STOCK
            or original.get('ledge') or original.get('dreamhouse') is not True):
        raise ValueError('分系列实测仅支持原版绯蔷宫、平地和已验证的 Dreamhouse 外观。')
    source = {i: e for part in original['parts'] for i, e in zip(part['ids'], part['template']['entries'])}
    if sorted(source) != list(range(2148)):
        raise ValueError('绯蔷宫构件编号不完整')
    groups = [[] for _ in STEPS]
    for i, e in source.items():
        groups[phase(i, e)-1].append(i)
    job = dict(id=original['id'], fingerprint=STOCK, ledge=False, dreamhouse=True,
               roseSequence=True, snapTest=True, parts=[])
    if 'labSpeed' in original:
        if original['labSpeed'] not in ('quick', 'stock'):
            raise ValueError('不支持的试验速度')
        job['labSpeed'] = original['labSpeed']
    if original.get('roseCompact') is True:
        job['roseCompact'] = True
    # Keep each source section's first anchor in place even when it becomes
    # an interior row. Otherwise the five measured files change on re-export.
    for (_, anchor, _, _), ids in zip(STEPS, groups, strict=True):
        ids.remove(anchor)
        ids.insert(0, anchor)
    instructions = INSTRUCTIONS
    if job.get('roseCompact'):
        groups = [[i for g in cluster for i in groups[g-1]] for cluster in FIVE_GROUPS]
        instructions = '绯蔷宫 · 按 01 至 05 顺序，施工时关闭自动套皮肤，保留染色。完工选模板皮肤。'
    for number, ((title, anchor, offset, _), ids) in enumerate(zip(steps_for(job), groups, strict=True), 1):
        rows = [translated(source[i], offset) for i in ids]
        if (not 0 < len(rows) <= 2000 or ids[0] != anchor or len({e['skinVariant'] for e in rows} - {0}) != 1
                or any(translated(row, offset, 1) != source[i] for row, i in zip(rows, ids))
                or any(abs(row['loc'][k]) > limit for row in rows
                       for k, limit in zip('xyz', (4500, 4500, 6000)))):
            raise ValueError('分段、坐标或系列有误，第 %d 锤' % number)
        template = dict(original['parts'][0]['template'], name=f'{number:02} 绯蔷宫 · {title}',
                        entries=rows, description=instructions, snapOverrides=[0])
        job['parts'].append(dict(ids=ids, template=template))
    return job


def mesh_digest(paths):
    # Sorted names preserve multiplicity, including the two matching door leaves.
    return sha256('\n'.join(sorted(paths)).encode('utf8')).hexdigest()


def judge(job, scene, actors, reference):
    """Score every entity against its original slot. Unskinned rows matter too."""
    if reference['source'] != STOCK or scene['job'] != job['id']:
        raise ValueError('外观核对基准和施工记录不属于同一工程')
    wanted = {i: row for p in job['parts'] for i, row in zip(p['ids'], p['template']['entries'])}
    actual = {s['id']: s for s in actors}
    stages = scene['stages']
    if (len(wanted) != 2148 or len(actors) != len(wanted) or actual.keys() != wanted.keys()
            or len(stages) != len(steps_for(job)) or not all(s.get('accepted') and s.get('selected')
            and s.get('flags') == dict(build=True, apply=False, paint=True, resolve=False) and s['nativeRoundtrip']
            and not s['changedOnUpload'] and (not n or (s['snapped'] and s['displacement'] <= .08))
            for n, s in enumerate(stages))):
        raise ValueError('未能核对全部分段、吸附、模板原件和完成菜单')
    params, meshes, extras, decor = [], [], [], []
    for i, row in wanted.items():
        seen = actual[i]
        if row['structure'] != seen['cl']:
            raise ValueError('结构类型与工程不符')
        if row['skin'] == 'None':
            if (seen['skin'] != 'None' or seen['mod'] or seen['cosmetic'] or seen['applied']
                    or seen['strings'] or seen['floats'] or seen['extras'] or seen.get('objects')):
                extras.append(i)
            continue
        if '/DecorBox/' in row['structure']:
            decor.append(i)
        if (seen['skin'] != row['skin'] or seen['mod'] != row['skinId']
                or seen['cosmetic'] != row['skinVariant'] or not seen['applied']
                or seen['strings'] != row['skinData']['stringParams']
                or seen['floats'] or seen['extras'] or seen.get('objects')):
            params.append(i)
        digest = mesh_digest(c['asset'].rsplit('.', 1)[0] for c in seen['visible'])
        if reference['models'][str(i)] != digest:
            meshes.append(i)
    missing = set(params) | set(meshes)
    total = sum(row['skin'] != 'None' for row in wanted.values())
    return dict(expected=total, correct=total-len(missing), decor=len(decor),
                decorMatches=len(set(decor)-missing), changedBare=extras,
                parameterDifferences=params, meshDifferences=meshes,
                joins=sum(bool(s['snapped']) for s in stages[1:]), menuCount=len(stages))


def verify_finished(worker, module, load, dump):
    """Read a final world snapshot only. Never call the supplemental variant pass."""
    worker.status('variants', '逐件核对模板皮肤参数和原版建成后的可见模型')
    source = worker.code(playing=True) + f"""module=Path({str(module)!r})
ns={{}}
exec(compile((module/'cosmetic_trial.py').read_text('utf8'),'cosmetic_trial.py','exec'),ns)
RESULT=ns['Trial'](ops,folder).snapshot('native')
"""
    worker.server.t_run_python(code=source, timeout_s=240)
    folder = worker.folder
    scores = judge(load(folder/'job.json'), load(folder/'scene.json'), load(folder/'snapshot-native.json'),
                   load(module.parent/'Projects'/'rose-models.json'))
    worker.summary['finishSkins'] = scores
    if scores['correct'] != scores['expected'] or scores['changedBare']:
        worker.warnings.append('实体已建成，外观还有差异，请查看完工检查。')
    dump(folder/'summary.json', worker.summary)
