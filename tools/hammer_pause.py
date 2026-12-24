"""Verify four normal, single-player TestMapArea runs on one 12-part control.

Input must have control-build-all, control-build-pause, control-menu-all and
control-menu-pause in one folder. No path in the measured files is opened.
"""
from collections import Counter
from pathlib import Path
import argparse
import hashlib
import json
import math


FILE_SHA256 = 'a9c818e89e9923f62d76f409c887e1c51a9cfc9b336ad1b6146fb3fabba93719'


def read(path):
    return json.loads(path.read_text('utf-8-sig'))


def require(ok, why):
    if not ok:
        raise ValueError(why)


def angles_match(yaw, wanted):
    return math.isfinite(yaw) and abs((yaw-wanted+180) % 360-180) <= .1


def transitions(timeline, method, stopped, wanted):
    """Never infer intent from the result. Compare serialized rows at every observed boundary."""
    require(method in ('build', 'menu') and type(stopped) is bool, '未知启动方式')
    require(len(timeline) >= 4, '采样不完整')
    expected = [('start', 0), ('batch', 5)]
    if stopped:
        expected.extend([('stop', 5), ('resume', 5)])
    expected.append(('batch', 10))
    if stopped:
        expected.extend([('stop', 10), ('resume', 10)])
    expected.append(('batch', 12))
    checkpoints, order, prior, actors = [], [], {}, {}
    tool, preview = timeline[0]['ref'], timeline[0]['preview']
    require(tool and preview, '无模板引用')
    for t in timeline:
        require((t['ref'], t['preview']) == (tool, preview), '停工期间重放了模板')
        require(t['skin'] == (method == 'build') and t['paint'] and t['enabled'], '施工开关有变化')
        require(t['rows'] == wanted, '模板内原始系列或参数数组有改变')
        ids = t['built']
        require(len(set(ids)) == len(ids) and ids[:len(order)] == order, '已建数组未保留前缀')
        order = ids
        n = len(ids)
        now = {v['name']: (v['skin'], v['strings']) for v in t['actors']}
        require(len(now) == len(t['actors']), '实体重复')
        if t['event'] == 'batch' and n not in (5, 10, 12):
            # Intermediate ticks are not client batch boundaries.
            continue
        if t['event'] == 'stop':
            require(not t['auto'] and t['available'] == 0 and len(now) == n, '未确认停工与耗尽')
            prior = now
        if t['event'] == 'resume':
            require(not t['auto'] and prior and prior == now, '补料后启动前实体已改变')
            require(t['available'] == (5 if n == 5 else 2), '补料件数有误')
        for k, v in actors.items():
            require(now.get(k) == v, '前一批的已建实体在下一批之前发生改变')
        actors = now
        checkpoints.append(dict(event=t['event'], elapsed=t['at'], placed=n, currentMaterial=t['available'],
                                input=len(t['rows']), namedActors=len(now),
                                actorsWithArgs=sum(bool(v[1]) for v in now.values())))
    require([(r['event'], r['placed']) for r in checkpoints] == expected and sorted(order) == list(range(12)),
            '缺失预定的 5、10、12 件采样或停工点')
    return checkpoints, order


def grade(folder, method, stopped):
    require(hashlib.sha256((folder/'01.template').read_bytes()).hexdigest() == FILE_SHA256, '原生模板不同')
    scene = read(folder/'scene.json')
    require(scene['state'] == 'complete' and scene['defaultCollision'] and not scene['diagnostic']
            and len(scene['stages']) == 1, '需要默认碰撞的完整单机实测')
    stage, = scene['stages']
    require(stage['method'] == method and stage['autoObserved'] and stage['fireCount'] == (3 if stopped else 1)
            and not stage['moves'] and stage['batchSize'] == 5 and stage['nativeRoundtrip']
            and not stage['changedOnUpload'] and bool(stage.get('accepted')) == (method == 'menu')
            and stage['comparison']['matched'] == 12, '实际输入或完工方法不符')
    entries = read(folder/'job.json')['parts'][0]['template']['entries']
    order = stage['order']
    require(len(entries) == 12 and sorted(order) == list(range(12)), '件数或上传映射不符')
    rows = [dict(idx=i, ref=k, cls=entries[k]['skin'], family=entries[k]['skinVariant'],
                 strings=entries[k]['skinData']['stringParams']) for i, k in enumerate(order)]
    require(Counter(tuple(r['strings']) for r in rows) == {('VRT^0',): 6, ('VRT^1',): 6}, '不是规定的变体对照')
    records = read(folder/'stops.json')
    points, built = transitions(records, method, stopped, rows)
    after = {a['name']: a for a in read(folder/'final-01.json')}
    pairs = {k: name for k, name, *_ in stage['comparison']['pairs']}
    require(len(after) == len(set(pairs.values())) == 12 and set(pairs) == set(range(12)), '终态实体映射不唯一')
    matches = []
    for i in range(12):
        a, e = after[pairs[i]], entries[i]
        want = e['skinData']['stringParams']
        require(a['cl'] == e['structure'] and a['skin'] == e['skin'] and len(a['visible']) == 1,
                '皮肤系列、建筑或网格发生变化')
        mesh, = a['visible']
        yaw = mesh['local'][1][2]
        target = 90 if want == ['VRT^1'] else 0
        matches.append(dict(id=i, expected=want, observed=a['skinStrings'], model=mesh['asset'].split('.')[-1],
                            localYaw=round(yaw, 4), correct=want == a['skinStrings'],
                            angleOk=angles_match(yaw, target)))
    return dict(method=method, stops=2 if stopped else 0, presses=stage['fireCount'], engine=scene['engine'],
                supply=stage['instalments'], upload=order, build=built, series=len(matches),
                values=sum(r['correct'] for r in matches), orientation=sum(r['angleOk'] for r in matches),
                observations=points, final=matches)


def audit(root):
    reports = []
    for method in ('build', 'menu'):
        for stopped in (False, True):
            extension = 'pause' if stopped else 'all'
            d = root/f'control-{method}-{extension}'
            reports.append(grade(d, method, stopped))
    identical_order = all((v['upload'], v['build']) == (reports[0]['upload'], reports[0]['build'])
                          for v in reports[1:])
    return dict(sha256=FILE_SHA256, sameOrder=identical_order,
                sameAfterStops=all(reports[k]['final'] == reports[k+1]['final'] for k in (0, 2)),
                cases=reports)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('report', type=Path)
    args = parser.parse_args()
    result = audit(args.folder)
    with args.report.open('x', encoding='utf8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2, allow_nan=False)
    for q in result['cases']:
        print(q['method'], q['stops'], q['values'], q['orientation'])


if __name__ == '__main__':
    main()
