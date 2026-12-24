"""Stock Rose Palace split and independent, read-only DevKit evidence checks.

This study does not change the desktop default, install cosmetics, or touch a save.
A separate label is required for results observed *after* any wheel interaction.
"""
from collections import Counter
from copy import deepcopy
from pathlib import Path
import hashlib
import json
import math
import re

if __package__:
    from . import rose_sequence as rose
    from . import verdict
else:
    import rose_sequence as rose
    import verdict


def read(path):
    return json.loads(Path(path).read_text('utf-8-sig'))


def entries(parts, deltas):
    """Undo only the documented translation of each hammer. IDs must be unique."""
    result = {}
    for p, delta in zip(parts, deltas, strict=True):
        template = p['template']
        if not 0 < len(p['ids']) <= 2000 or template['snapOverrides'] != [0]:
            raise ValueError('不符合单锤数量或吸附点约定')
        for i, e in zip(p['ids'], template['entries'], strict=True):
            if type(i) is not int or i in result:
                raise ValueError('构件编号重复或无效')
            if any(not abs(e['loc'][k]) <= high for k, high in zip('xyz', (4500, 4500, 6000))):
                raise ValueError('构件相对坐标超出游戏范围')
            result[i] = rose.translated(e, delta, 1)
    return result


def original(source):
    if (source.get('ledge') or rose.signature(source['parts']) != rose.STOCK):
        raise ValueError('只读试验仅支持未编辑的绯蔷宫原稿和平地')
    rows = entries(source['parts'], [(0, 0, 0)] * 2)
    if set(rows) != set(range(2148)):
        raise ValueError('缺失原始编号')
    return rows


def menu_probe(source):
    """Separate 2 x 3 sample. Do not add it to a full Palace build."""
    rows, parts = original(source), []

    def put(reference, x, y, z, yaw=0):
        entry = deepcopy(rows[reference])
        entry['loc'] = dict(x=x, y=y, z=z)
        entry['rot']['yaw'] = yaw
        parts.append(entry)

    for x in (150, 450):
        for y in (0, -300, 300):
            put(0, x, y, 0)
    for y in (-300, 0, 300):
        put(366 if y else 345, 600, y, 200)
        put(329 if y else 347, 600, y, 500)
        put(508, 450, y, 650)
    put(1682, 450, -300, 645)
    put(1685, 450, 300, 645)
    return dict(dataVersion=1, name='绯蔷宫 · 三系列小样', creator='ARK Architect',
                description='独立小样，6 件石地基、6 面石墙、3 件石天花板、2 个小装饰箱。用于确认完工菜单能否按外墙、基础、家具顺序套用三系列。',
                miscData='', snapOverrides=[0], entries=parts)


def source_pair(source, job_id):
    """Same two files as the desktop. Capture actual order without rewriting an entry."""
    original(source)
    job = deepcopy(source)
    job.update(id=job_id, dreamhouse=True, fingerprint=rose.STOCK, snapTest=True,
               anchors=[0, 7], how=['build', 'build'], version='stock-two')
    return job


def garden_pair(source, job_id):
    """Keep the mixed construction and single-family completion passes separate."""
    rows = original(source)
    job = deepcopy(source)
    job.update(id=job_id, dreamhouse=True, fingerprint=rose.STOCK, snapTest=True)
    first = job['parts'][0]
    garden = rose.prepare(job)['parts'][8]
    ids = [i for i in sorted(rows) if rose.phase(i, rows[i]) != 9]
    first['ids'] = ids
    first['template'].update(
        name='01 绯蔷宫 · 主楼与庭园基座',
        description='第一锤开自动建造、自动染色、施工时套皮肤。仅皮肤系列，需另选变体。',
        entries=[rows[i] for i in ids])
    garden['template'].update(
        name='02 绯蔷宫 · 玫瑰庭园',
        description='第二锤关闭施工时套皮肤，保留自动建造和染色。完工时只选模板皮肤。')
    job.update(parts=[first, garden], how=['build', 'menu'], version='mixed2')
    if (ids[0] != 0 or len(ids) != 1768 or garden['ids'][0] != 2066
            or {rows[i]['skinVariant'] for i in garden['ids']} != {48119}
            or entries(job['parts'], [(0, 0, 0)] * 2) != rows):
        raise ValueError('分锤后的构件或对位点发生变化')
    return job


def lighting_pair(source, job_id):
    """Hold the 45 interior pieces until the shell has completed on the same hammer."""
    job = garden_pair(source, job_id)
    first = dict(StoneFloor=357, WoodRailing=157, StoneWall=488, StoneDoor=19,
                 StoneCeiling=191, StonePillar=294, Ramp_Stone=16, GreenhouseWall=8,
                 GreenhouseRoof=36, GreenhouseCeiling=49, GreenhouseWall_Sloped_Left=8,
                 TriRoof_Metal=48, Ramp_Metal=52)
    job.update(how=['menu', 'menu'], supplies=[[[True, first], [False, 'all']], [[False, 'all']]],
               freeWalkway=True)
    job['parts'][0]['template'].update(
        name='01 绯蔷宫 · 主楼与水晶灯',
        description='开自动建造和染色。先开施工套皮肤建 1723 件。关施工套皮肤，再补 45 件家具与灯箱。完工选模板皮肤。主体变体需另选。')
    job['parts'][1]['template']['name'] = '02 绯蔷宫 · 花园与玫瑰廊'
    return job


def compact_five(source, job_id):
    """Use the same five template files as the desktop worker."""
    rows = original(source)
    strict = dict(source, id=job_id, fingerprint=rose.STOCK, dreamhouse=True,
                  roseSequence=True, roseCompact=True)
    parts = rose.prepare(strict)['parts']
    anchors = [g[0]-1 for g in rose.FIVE_GROUPS]
    if entries(parts, [rose.STEPS[i][2] for i in anchors]) != rows:
        raise ValueError('合并后无法还原原稿')
    return dict(id=job_id, parts=parts, fingerprint=rose.STOCK, dreamhouse=True, ledge=False,
                snapTest=True, how=['menu']*len(parts), version='compact', anchors=anchors)


def split_stock(source, job_id, facade):
    """Independent stock tests. Do not change any IDs, transforms or cosmetic payloads.

    Split the shared stone wall item from doorframes in the facade trial. The
    last garden foundation keeps the ordinary completion menu available after
    the higher pendant lights. Predictions must be checked against real actors.
    """
    rows = original(source)
    doors = {'BP_DoubleDoorframe_Stone_C', 'BP_DoubleDoor_Stone_C'}
    hold = {1517, 1519, 1632, 1634, 1682, 1683, 1684}
    if facade:
        hold.update([1516, 1518, 1631, 1633])
        hold.update(i for i, row in rows.items() if row['structure'].split('.')[-1] in doors)
    right = {i for i, row in rows.items() if row['skinVariant'] in (0, 48119)} | hold
    left = set(rows) - right
    core = dict(StoneFloor=357, StonePillar=286, StoneCeiling=191, Ramp_Stone=16)
    house = dict(Fabricator=2, AnvilBench=2, StorageBox_Huge=8, StorageBox_Large=4,
                 Bed_Simple=4, Furniture_WoodTable=4, Furniture_WoodChair=8,
                 Furniture_WoodBench=4, DecorBox=6)
    roof = dict(GreenhouseWall=8, GreenhouseRoof=36, GreenhouseCeiling=49,
                GreenhouseWall_Sloped_Left=8, TriRoof_Metal=48, Ramp_Metal=52)
    if facade:
        roof.update(StoneWall=39, StoneDoor=19)
        shell = [[True, dict(core, WoodRailing=157, **house)], [False, dict(StoneWall=449)]]
        name = '拱窗与主厅'
    else:
        shell = [[False, core], [True, dict(house, StoneWall=488)],
                 [False, dict(WoodRailing=157, StoneDoor=19, StonePillar=4)]]
        name = '石廊与主厅'
    garden = [[True, roof], [False, dict(StoneFloor=53, StonePillar=28)],
              [True, dict(StonePillar=8 if facade else 4)],
              [False, dict(StonePillar=14, DecorBox=284)], [True, dict(DecorBox=3)],
              [False, dict(StoneFloor=1)]]
    job = garden_pair(source, job_id)
    job.update(how=['menu', 'menu'], waves=[shell, garden])
    for n, (group, label) in enumerate(((left, name), (right, '天窗与花庭'))):
        part = job['parts'][n]
        anchor = part['ids'][0]
        ids = [anchor] + sorted(group-{anchor})
        if anchor not in group or len(ids) != sum(sum(w.values()) for _, w in job['waves'][n]):
            raise ValueError('试验备料件数或锚点异常')
        part.update(ids=ids)
        part['template'].update(name=f'{n+1:02} 绯蔷宫 · {label}',
                                entries=[rows[i] for i in ids],
                                description='分批备料的两锤试验，按随附分批表操作。全程自动建造与染色。完工选模板皮肤。仍有变体要另选。')
    if entries(job['parts'], [(0, 0, 0)] * 2) != rows:
        raise ValueError('分批备料不得改变任何构件')
    return job


def facade_pair(source, job_id):
    return dict(split_stock(source, job_id, True), useExactItem=True)


def frame_pair(source, job_id):
    return split_stock(source, job_id, False)


def check_stock(job, stage, step):
    """Audit the held-back stock and actual auto-build presses separately from the model."""
    plans = job.get('waves') or job.get('supplies')
    if not plans or plans[step] == [[False, 'all']]:
        return
    wanted = plans[step]
    seen = stage.get('stock')
    if not seen or len(seen) != len(wanted):
        raise ValueError('未记录全部分批操作')
    totals = {k: v['required'] for k, v in stage['materials'].items()}
    if any(v['required'] != v['before'] or v['after'] for v in stage['materials'].values()):
        raise ValueError('施工消耗量与备料表不符')
    supplied, placed = Counter(), set()
    presses = stage['pressesAt']
    if job.get('useExactItem') and any(p.get('materialMode') != 2 for p in presses):
        raise ValueError('实测期间未锁定原稿材料')
    for batch, (enabled, quantities) in zip(seen, wanted, strict=True):
        start = sum(supplied.values())
        subset = Counter(totals) - supplied if quantities == 'all' else Counter(
            {'PrimalItemStructure_'+k+'_C': n for k, n in quantities.items()})
        stop = start + sum(subset.values())
        used = [r for r in presses if start <= r['at'] < stop]
        if (batch['at'] != start or batch['skin'] != enabled or batch['supplies'] != subset
                or not used or used[0]['at'] != start
                or not all(r['auto'] and r['paint'] and r['skin'] == enabled for r in used)):
            raise ValueError('分批供料或开关与计划不符')
        if 'builtIds' in batch:
            identifiers = batch['builtIds']
            if (batch.get('left') or len(identifiers) != stop-start or placed.intersection(identifiers)
                    or len(set(identifiers)) != len(identifiers)):
                raise ValueError('实测批次使用的构件不一致')
            placed.update(identifiers)
        supplied.update(subset)
    if supplied != totals or job.get('waves') and placed != set(stage['ids']):
        raise ValueError('分批实测无法还原整锤材料表')


CAPS = frozenset((1516,1517,1518,1519,1631,1632,1633,1634))
TURNED = 'caps-to-uprights-v1'


def design_rows(source, job):
    """Optional, explicitly labelled revision. Never alter a source template in place."""
    rows = original(source)
    if 'design' not in job:
        return rows
    if job['design'] != TURNED:
        raise ValueError('未识别的设计修订')
    for i in CAPS:
        e = rows[i]
        if (e['rot'] != dict(pitch=0,roll=0,yaw=180) or not e['structure'].endswith('.Pillar_Half_Stone_C')
                or e['skinVariant']!=48115 or e['skinData']['stringParams']!=['VRT^42']):
            raise ValueError('檐部半柱的原稿发生变化')
        e['rot']['yaw']=0
    return rows


def turned_four(source, job_id):
    """Align eight half pillars to the upright below, giving each family one slot."""
    job = dict(id=job_id, dreamhouse=True, fingerprint=rose.STOCK, snapTest=True,
               parts=[], anchors=[0,1,6,8], how=['menu']*4, design=TURNED, useExactItem=True)
    rows = design_rows(source, job)
    labels = ('石构与步道','窗墙','玻璃与灯具','花园')
    for stage,(index,label,series) in enumerate(zip(job['anchors'], labels, (48115,48117,48121,48119)),1):
        _,anchor,offset,_=rose.STEPS[index]
        group={i for i,e in rows.items() if e['skinVariant']==series or (stage==3 and e['skin']=='None')}
        if anchor not in group:
            raise ValueError('对位件不在本段')
        ids = [anchor]+sorted(group-{anchor})
        template = dict(source['parts'][0]['template'],name=f'{stage:02} 绯蔷宫 · 四锤 · {label}',
                        entries=[rose.translated(rows[i],offset) for i in ids],snapOverrides=[0],
                        description='八根檐部半柱转向版。关闭施工套皮肤，保留染色，完工只选模板皮肤。')
        job['parts'].append(dict(ids=ids,template=template))
    if (entries(job['parts'], [rose.STEPS[i][2] for i in job['anchors']])!=rows
            or [len(p['ids']) for p in job['parts']]!=[1073,449,246,380]):
        raise ValueError('四锤与修订稿不符')
    return job


def masonry_pair(source, job_id, turned=False):
    """Give each of the two most common families its own completion.

    Build the glass gables before resolving the wall skin. The other types of
    bare roof cannot take that series. Four pairs of high caps need later
    supports. Keep a stone wall for the final switch back to the normal menu.
    """
    job = garden_pair(source, job_id)
    if turned:
        job['design']=TURNED
    rows = design_rows(source,job)
    caps = set() if turned else CAPS
    first = {i for i, e in rows.items() if e['skinVariant'] == 48115} - caps
    core = dict(StoneFloor=357, StonePillar=286, StoneCeiling=191, Ramp_Stone=16,
                WoodRailing=157, StoneWall=39, StoneDoor=19)
    gables = dict(GreenhouseWall=8, GreenhouseRoof=36, GreenhouseWall_Sloped_Left=8)
    remaining = dict(StonePillar=50, StoneFloor=54, DecorBox=293, Fabricator=2,
                     AnvilBench=2, StorageBox_Huge=8, StorageBox_Large=4, Bed_Simple=4,
                     Furniture_WoodTable=4, Furniture_WoodChair=8, Furniture_WoodBench=4,
                     GreenhouseCeiling=49, TriRoof_Metal=48, Ramp_Metal=52)
    waves = [[[False, core]],
             [[False, gables], [False, dict(StoneWall=448)], [True, remaining], [False, dict(StoneWall=1)]]]
    if turned:
        core['StonePillar']+=len(CAPS)
        remaining['StonePillar']-=len(CAPS)
    job.update(how=['menu', 'menu'], waves=waves, useExactItem=True)
    for n, (group, label) in enumerate(((first, '主楼石构'), (set(rows)-first, '外墙与庭院'))):
        part = job['parts'][n]
        anchor = part['ids'][0]
        ids = [anchor] + sorted(group-{anchor})
        if anchor not in group or len(ids) != sum(sum(w.values()) for _, w in waves[n]):
            raise ValueError('实测分批物品与原始编号不符')
        part.update(ids=ids)
        part['template'].update(name=f'{n+1:02} 绯蔷宫 · {label}',
                                entries=[rows[i] for i in ids],
                                description='主楼优先两锤，按分批表控制施工套皮肤。完工只选模板皮肤。花庭和装饰箱等另选变体。')
        if turned:
            part['template']['name']=f'{n+1:02} 绯蔷宫 · 转向双锤 · {label}'
            part['template']['description']='八根檐部半柱转向版。按表分批，完工只选模板皮肤。花园和家具灯具需另选变体。'
    if entries(job['parts'], [(0, 0, 0)] * 2) != rows:
        raise ValueError('主楼分组改变了原稿')
    return job


def turned_pair(source, job_id):
    return masonry_pair(source, job_id, turned=True)


def probe_reference(sample, preview):
    """Translate an actual desktop instance with identical settings and orientation.

    The 3D workshop matrices store world translation as X, Z, Y. A visual
    comparison must not inherit the DevKit actor transform being measured.
    """
    reference = []
    for i, entry in enumerate(sample['entries']):
        match = next((r for r in preview if dict(r['entry'], loc=entry['loc']) == entry), None)
        if not match or not match['look'] or len(match['mat']) != 16:
            raise ValueError(f'工坊缺少同款同方向的小样参照 #{i}')
        mat = list(match['mat'])
        if math.dist(mat[12:15], [match['entry']['loc'][k] for k in 'xzy']) > .1:
            raise ValueError('工坊参照矩阵平移异常')
        mat[12:15] = [entry['loc'][k] for k in 'xzy']
        reference.append(dict(i=i, entry=entry, mat=mat, look=match['look'], original=match['i']))
    return reference


def compare_probe(sample, folder, label, preview, shapes):
    """Compare a small control to existing full-build views, without editing either."""
    if __package__:
        from .visual_compare import compare_snapshot
    else:
        from visual_compare import compare_snapshot
    job, scene = read(folder/'job.json'), read(folder/'scene.json')
    ids = list(range(17))
    if (label not in ('native', 'wheel') or job.get('how') not in (['menu'], ['build'])
            or job.get('parts') != [dict(ids=ids, template=sample)] or len(sample['entries']) != 17
            or scene['state'] != 'complete' or not scene['defaultCollision'] or len(scene['stages']) != 1):
        raise ValueError('需要同一件 17 件小样的独立成功记录')
    stage, = scene['stages']
    pairs = {i: actor for i, actor, *_ in stage['comparison']['pairs']}
    if stage['comparison']['matched'] != len(ids) or set(pairs) != set(ids):
        raise ValueError('小样构件匹配不完整')
    rows = dict(enumerate(sample['entries']))
    expected = probe_reference(sample, preview)
    actual = read(folder/f'snapshot-{label}.json')
    original = {r['id']: r for r in read(folder/'snapshot-native.json')}
    saved = read(folder/f'readback-{label}.json')
    if saved['same'] != 17 or saved['rechecked'] != 17:
        raise ValueError('游戏再次保存的字段与现场有差异')
    for a in actual:
        i = a['id']
        if (a['name'] != pairs[i] or not verdict.rotation_error(verdict.rpy(rows[i]), a['rotation']) <= .1
                or any(a[k] != original[i][k] for k in
                       ('name', 'cl', 'location', 'rotation', 'skin', 'mod', 'cosmetic', 'kind', 'colors'))):
            raise ValueError(f'两次小样记录不一致 #{i}')
    vis = compare_snapshot(expected, actual, shapes, stage['origin'])
    summary = mark(rows, actual, vis)
    return dict(method=job['how'][0], label=label, summary=summary, items=vis,
                reference=[r['original'] for r in expected])


def check_build(source, job, scene):
    """Validate origin, settings and actor IDs before attributing any skin error."""
    rows = design_rows(source,job)
    if (scene['job'] != job['id'] or scene['state'] != 'complete'
            or not scene['defaultCollision'] or scene['diagnostic'] or scene['total'] != len(rows)
            or len(scene['stages']) != len(job['parts']) or not scene['stages']):
        raise ValueError('需要默认碰撞下同一工程的自动建造结果')
    stages = scene['stages']
    base = stages[0]['origin']
    if len(base) != 3 or not all(math.isfinite(n) for n in base):
        raise ValueError('工程基准点无效')
    deltas, records = [], []
    for n, (s, part) in enumerate(zip(stages, job['parts'], strict=True)):
        d = [round(v-u) for u, v in zip(base, s['origin'], strict=True)]
        expected = part['ids']
        comparison = s['comparison']
        if (s['ids'] != expected or s['count'] != len(expected)
                or not 0 <= s['displacement'] <= .08
                or math.dist([u+v for u, v in zip(base, d)], s['origin']) > .08
                or not all(abs(v) < .01 for v in s['rotation'])
                or n and not s['snapped']
                or s['invalidSkins'] or not s['nativeRoundtrip'] or s['changedOnUpload']
                or not s['paintEnabled'] or s['issues']
                or comparison['missing'] or comparison['unexpected']
                or sorted(i for i, *_ in comparison['pairs']) != sorted(expected)
                or comparison['paintDifferences'] or comparison['variantDifferences']
                or comparison['flipDifferences']):
            raise ValueError(f'第 {n+1} 锤结构、模板或吸附核对失败')
        check_stock(job, s, n)
        mode = job.get('how', [None] * len(stages))[n]
        if mode and mode != s['method']:
            raise ValueError('施工模式与实际记录不一致')
        if mode == 'menu' or s.get('accepted'):
            if not (s.get('selected') and s.get('accepted')):
                raise ValueError('未确认只选中了模板皮肤')
        flags = s.get('uploadFlags')
        if flags and not s.get('stock') and (
                not flags['auto'] or not flags['paint'] or flags['skin'] != (mode == 'build')):
            raise ValueError('施工选项与计划不一致')
        deltas.append(d)
        records.append(dict(step=n+1, anchor=expected[0], count=len(expected), originDelta=d,
                            snapped=s['snapped'], error=s['displacement'], menu=bool(s.get('accepted')),
                            presses=s.get('fireCount'), mode=mode, skinToggle=flags,
                            built=comparison['matched'], moves=len(s['moves'])))
    if entries(job['parts'], deltas) != rows:
        raise ValueError('还原到原点后有构件被修改、遗漏或新增')
    return records


def replay_study(source, folder, targets):
    """Predict the native path from the recorded order and independent event matrix.

    Compare only the class, mod, series and string values. The formal mesh and
    transform score requires evaluate(). No prediction is substituted for it.
    """
    if __package__:
        from . import skin_schedule as rules
    else:
        import skin_schedule as rules
    folder = Path(folder)
    job, scene = read(folder/'job.json'), read(folder/'scene.json')
    check_build(source, job, scene)
    actors = {e['id']: e for e in read(folder/'snapshot-native.json')}
    original_rows = original(source)
    if actors.keys() != original_rows.keys():
        raise ValueError('实测快照不完整')

    def valid(skin, entry):
        key = entry['structure'].split('.')[-1]
        event = targets[key][str(skin.series)]['event']
        if type(event) is not bool:
            raise ValueError('缺少皮肤适用蓝图事件的观测结果')
        return event

    result = []
    for n, stage in enumerate(scene['stages'], 1):
        ids = stage['ids']
        part = {i: original_rows[i] for i in ids}
        supplies = stage.get('stock', [])
        stocked = [i for batch in supplies for i in batch.get('builtIds', [])]
        order = stage.get('builtOrder', stocked)
        if (not order or order[:len(stocked)] != stocked or len(order) != len(part)
                or set(order) != set(part)):
            raise ValueError('需采集完整建造顺序，禁止用上传顺序代替')
        presses = stage['pressesAt']
        during = {i for j, i in enumerate(order)
                  if next(p['skin'] for p in reversed(presses) if p['at'] <= j)}
        predicted, slots = rules.predict(part, order, during, valid,
                                          choices=(None,) if stage['method'] == 'menu' else ())
        seen = [i for i in order if predicted[i][0] != 'build']
        captures = stage.get('skinChecks', [])
        checked = []
        for snap in captures:
            checked.extend(snap['ids'])
            if len(checked) != snap['visited'] or checked != seen[:len(checked)]:
                raise ValueError('实测换肤扫描前缀与模型不符')
        mismatch = []
        for i in order:
            actor = actors[i]
            mode, choice, strings = predicted[i]
            actual = rules.Skin(actor['skin'], actor['mod'], actor['cosmetic'])
            if choice is None:
                choice = rules.Skin('None', 0, 0)
            if choice != actual or strings != tuple(actor['strings']):
                mismatch.append(i)
        result.append(dict(stage=n, total=len(ids), during=len(during), observedPrefix=len(checked),
                           selected=[x.series if x else None for x in slots],
                           samples=len(captures), modes=dict(Counter(r[0] for r in predicted.values())),
                           differences=mismatch))
    return result


def matching_skin(want, got):
    return (want['skin'] == got['skin'] and want['skinId'] == got['mod']
            and want['skinVariant'] == got['cosmetic'] and got['applied'])


def bare_unchanged(actor):
    return (actor['skin'] == 'None' and not actor.get('objects') and not any(actor[k] for k in
            ('mod', 'cosmetic', 'applied', 'strings', 'floats', 'extras')))


def mark(rows, actual, pose_rows):
    """A correct variant number in a wrong skin pack is never a match."""
    by_id = {x['id']: x for x in actual}
    check = {r['id']: r for r in pose_rows}
    if (len(by_id) != len(actual) or by_id.keys() != rows.keys() or len(check) != len(pose_rows)
            or check.keys() != {i for i in rows if rows[i]['skin'] != 'None'}):
        raise ValueError('观测编号与工程不一致')
    bare, wrong_dyes = [], []
    count = Counter()
    for i, e in rows.items():
        a = by_id[i]
        if e['structure'] != a['cl'] or e['variant'] != a['kind']:
            raise ValueError(f'结构类或基础样式不符 #{i}')
        if (e['colors'] or [0] * 6) != (a['colors'] or [0] * 6):
            wrong_dyes.append(i)
        if e['skin'] == 'None':
            if not bare_unchanged(a):
                bare.append(i)
            continue
        r = check[i]
        good = bool(matching_skin(e, a))
        r['appearance'] = good
        data = e['skinData']
        r['metadata'] = (good and a['strings'] == data['stringParams']
                         and a['floats'] == data['floatParams'] and a['extras'] == data['nameParams']
                         and a.get('objects',[]) == data['objectParams'])
        r['pose'] = bool(r['mesh'] and r['delta'] and 0 <= r['delta']['corner'] <= .1)
        r['exact'] = bool(r['metadata'] and r['pose'])
        r['decor'] = '/DecorBox/' in e['structure']
        r['family'] = a['cosmetic']
        if r['exact']:
            count['exact'] += 1
        elif not good:
            count['series'] += 1
        elif not r['metadata']:
            count['params'] += 1
        else:
            count['geometry'] += 1
    def stats(part):
        return dict(total=len(part), **{key: sum(bool(r[key]) for r in part)
                    for key in ('appearance', 'metadata', 'mesh', 'pose', 'exact')})
    return dict(total=len(rows), all=stats(pose_rows), boxes=stats([r for r in pose_rows if r['decor']]),
                series={str(k): stats([r for r in pose_rows if r['cosmetic'] == k])
                        for k in sorted({r['cosmetic'] for r in pose_rows})},
                bare=len(rows)-len(check), alteredBare=sorted(bare), dyeDifferences=sorted(wrong_dyes),
                causes=dict(count))


def evaluate(source, folder, label, preview, shapes):
    """Keep the original snapshot for wheel comparisons. Score separate test worlds independently."""
    if label not in ('native','cpp') and not re.fullmatch(r'wheel[-a-z0-9]*', label):
        raise ValueError('必须区分纯模板和轮盘试验')
    if __package__:
        from .visual_compare import compare_snapshot
    else:
        from visual_compare import compare_snapshot
    folder = Path(folder)
    job, scene = read(folder/'job.json'), read(folder/'scene.json')
    steps = check_build(source, job, scene)
    rows = original(source)
    if len(preview) != len(rows) or {r['i']: r['entry'] for r in preview} != rows:
        raise ValueError('工坊参照与原稿内容不符')
    requested = design_rows(source,job)
    if (label == 'cpp') != (scene.get('skinExperiment') == 'build-copy'):
        raise ValueError('C++ 辅助实验与纯模板必须使用不同记录')
    baseline = folder/('snapshot-cpp.json' if label == 'cpp' else 'snapshot-native.json')
    native = read(baseline)
    actors = native if label in ('native','cpp') else read(folder/f'snapshot-{label}.json')
    pairs = {i: name for stage in scene['stages'] for i, name, *_ in stage['comparison']['pairs']}
    seen = {a['id']: a for a in native}
    if seen.keys() != rows.keys() or len(seen) != len(native):
        raise ValueError('原生快照不完整')
    base = scene['stages'][0]['origin']
    for a in actors:
        i = a['id']
        e = requested[i]
        if (a['name'] != pairs[i] or any(a[k] != seen[i][k] for k in
                ('name', 'cl', 'kind', 'colors', 'location', 'rotation', 'skin', 'mod', 'cosmetic'))
                or not math.dist([e['loc'][k]+b for k, b in zip('xyz', base)], a['location']) <= .1
                or not verdict.rotation_error(verdict.rpy(e), a['rotation']) <= .1):
            raise ValueError(f'场景或构件发生变化 #{i}')
    vis = compare_snapshot(preview, actors, shapes, base)
    summary = mark(rows, actors, vis)
    # The main score *always* compares with the unchanged workshop reference.
    # For the turned-cap experiment also compare with its explicitly revised
    # target, keeping the original error and the score of all eight caps.
    if job.get('design') == TURNED:
        adjusted = []
        for v in preview:
            if v['i'] not in CAPS:
                adjusted.append(v)
                continue
            e = requested[v['i']]
            x,y,z = (e['loc'][c] for c in 'xyz')
            adjusted.append(dict(v,entry=e,mat=[1,0,0,0, 0,1,0,0, 0,0,1,0, x,z,y,1]))
        parts = compare_snapshot(adjusted, actors, shapes, base)
        revised = mark(requested, actors, parts)
        summary['revision'] = dict(design=TURNED, ids=sorted(CAPS), yaw=[180,0], result=revised,
                                   caps=[p for p in parts if p['id'] in CAPS])
    for step in steps:
        f = folder / ('%02d.template' % step['step'])
        step['sha256'] = hashlib.sha256(f.read_bytes()).hexdigest()
    summary.update(label=label, engine=scene['engine'], steps=steps,
                   elapsed=round(scene['stop']-scene['start'], 1),
                     nativeSha256=hashlib.sha256(baseline.read_bytes()).hexdigest() if label!='cpp' else None)
    if label == 'cpp':
        summary.update(experiment='build-copy', testSha256=hashlib.sha256(baseline.read_bytes()).hexdigest())
    return dict(summary=summary, items=vis)
