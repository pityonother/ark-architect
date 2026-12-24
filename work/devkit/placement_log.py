"""Index actual DevKit placements, independently from the appearance score.

No Unreal or browser dependencies. Run after a worker or point at earlier
evidence folders. Unknown order, timing or material assignments remain NULL.
File, upload, BuiltIndices and global indices are zero-based. Stages, observation
windows, button presses and menu samples are one-based.
"""
import argparse
import base64
import csv
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import sqlite3
import struct
import sys
import zlib
import tempfile
from bisect import bisect_right
from collections import defaultdict

if __package__:
    from .verdict import match_upload, rotation_error, rpy, xyz
else:
    if __name__ == '__main__':
        sys.path.insert(0, str(Path(__file__).resolve().parent))
    from verdict import match_upload, rotation_error, rpy, xyz


def pack(v):
    return json.dumps(v, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(',', ':'))


def load(p, default=None):
    return json.loads(p.read_text('utf-8-sig')) if p.is_file() else default


def check(ok, message):
    if not ok:
        raise ValueError(message)


def parameters(strings=(), floats=(), names=(), objects=()):
    return pack(dict(stringParams=strings, floatParams=floats, nameParams=names, objectParams=objects))


EMPTY = parameters()


def params(e):
    v = e.get('skinData') or {}
    return parameters(*(v.get(k+'Params') or [] for k in ('string', 'float', 'name', 'object')))


def actor_skin(a):
    if not a:
        return (None,)*4
    if 'strings' in a:
        return (a['skin'], a['mod'], a['cosmetic'],
                parameters(a['strings'], a['floats'], a['extras'], a.get('objects', [])))
    return (a['skin'], a.get('cosmeticId'), a.get('cosmeticVariant'),
            parameters(a.get('skinStrings'), a.get('skinFloats', []),
                       a.get('skinNames', []), a.get('skinObjects', [])))


def vrt(p):
    if not p:
        return None
    values = [x for x in json.loads(p)['stringParams'] or [] if isinstance(x, str) and x.startswith('VRT^')]
    return ' '.join(values) or None


def short(asset):
    return asset.rsplit('.', 1)[-1].rsplit('/', 1)[-1]


def meshes(row):
    if not row:
        return None
    if 'visible' in row:
        return [m['asset'] for m in row['visible']]
    return row.get('visibleMeshes')


def materialize(xs, key):
    ix = {}
    for v in xs:
        check(v[key] not in ix, '重复的实体或记录 ' + str(v[key]))
        ix[v[key]] = v
    return ix


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


SCHEMA = """
PRAGMA user_version=2;
PRAGMA foreign_keys=ON;
CREATE TABLE run(
 run TEXT PRIMARY KEY, name TEXT NOT NULL, engine TEXT, phase TEXT, source TEXT, digest TEXT,
 state TEXT, automatic INTEGER, collision INTEGER, elapsed REAL, planned INTEGER, captured INTEGER, design TEXT);
CREATE TABLE stage(
 run TEXT, stage INTEGER, name TEXT, planned INTEGER, placed INTEGER, method TEXT, menu INTEGER,
 origin TEXT, rotation TEXT, timing TEXT, elapsed REAL, hash TEXT, order_source TEXT, press_source TEXT,
 press_count INTEGER, observed_count INTEGER, menu_count INTEGER,
 PRIMARY KEY(run,stage), FOREIGN KEY(run) REFERENCES run);
CREATE TABLE press(
 run TEXT, stage INTEGER, press INTEGER, at_count INTEGER, at_sec REAL, apply_skin INTEGER, paint INTEGER,
 auto INTEGER, material_mode INTEGER, PRIMARY KEY(run,stage,press), FOREIGN KEY(run,stage) REFERENCES stage);
CREATE TABLE placement(
 run TEXT, stage INTEGER, id INTEGER, file_idx INTEGER, upload_idx INTEGER,
 built_idx INTEGER, seq INTEGER, sample INTEGER, observed_sec REAL, press INTEGER,
 apply_skin INTEGER, paint INTEGER, visit_idx INTEGER, menu_sample INTEGER, menu_sec REAL, menu_series TEXT,
 spec TEXT, structure TEXT, variant TEXT, flipped INTEGER, colors TEXT,
 x REAL,y REAL,z REAL, roll REAL,pitch REAL,yaw REAL, target_x REAL,target_y REAL,target_z REAL,
 skin TEXT, mod INTEGER, series INTEGER, params TEXT, vrt TEXT,
 actor TEXT, structure_id INTEGER, created REAL, placed_stamp TEXT, link TEXT,
 wx REAL,wy REAL,wz REAL, wr REAL,wp REAL,wh REAL, rx REAL,ry REAL,rz REAL,
 pos_error REAL, rot_error REAL, actual_variant TEXT, actual_flip INTEGER, actual_colors TEXT,
 spawn_skin TEXT, spawn_mod INTEGER, spawn_series INTEGER, spawn_params TEXT, spawn_vrt TEXT, spawn_model TEXT,
 before_skin TEXT, before_mod INTEGER, before_series INTEGER, before_params TEXT, before_vrt TEXT, before_model TEXT,
 actual_skin TEXT, actual_mod INTEGER, actual_series INTEGER, actual_params TEXT, actual_vrt TEXT, actual_model TEXT,
 tag TEXT, label TEXT, expected_model TEXT, family_ok INTEGER, params_ok INTEGER,
 mesh_ok INTEGER, pose_ok INTEGER, exact INTEGER, corner_error REAL, resaved TEXT, save_ok INTEGER,
 status TEXT, param_coverage TEXT, copy_sec REAL, copied_vrt TEXT, copy_sent INTEGER,
 placement_code INTEGER, failure_reason TEXT, snapped INTEGER, snap_parent TEXT, failure TEXT,
 blueprint_idx INTEGER, blueprint_size INTEGER, blueprint_label TEXT, blueprint_tag TEXT,
 blueprint_models TEXT, blueprint_neighbors TEXT,
 PRIMARY KEY(run,id), UNIQUE(run,stage,file_idx),
 UNIQUE(run,stage,upload_idx), UNIQUE(run,stage,built_idx), UNIQUE(run,seq),
 FOREIGN KEY(run,stage) REFERENCES stage);
CREATE TABLE mesh(
 run TEXT, id INTEGER, component INTEGER, asset TEXT, model TEXT, materials TEXT, world TEXT, local TEXT,
 PRIMARY KEY(run,id,component), FOREIGN KEY(run,id) REFERENCES placement);
CREATE TABLE eligibility(
 structure TEXT, mod INTEGER, series INTEGER, applicable INTEGER, tag TEXT,
 PRIMARY KEY(structure,mod,series));
CREATE INDEX by_model ON mesh(model);
CREATE INDEX by_series ON placement(run,series,vrt);
CREATE INDEX by_status ON placement(run,status);
CREATE VIEW replay AS SELECT p.run,p.stage,p.id,p.built_idx,p.press,p.apply_skin,s.menu,
 p.structure,p.skin,p.mod,p.series,p.params,p.before_skin,p.before_mod,p.before_series,p.before_params,
 p.actual_skin,p.actual_mod,p.actual_series,p.actual_params
 FROM placement p JOIN stage s USING(run,stage) JOIN run r USING(run)
 WHERE r.phase='native' AND r.state='complete' AND r.automatic=1;
"""


def insert(db, table, *values):
    db.execute(f'INSERT INTO {table} VALUES ({",".join("?" for _ in values)})', values)


def order_map(stage):
    """Refuse to convert sorted BuiltIndices or a partial material list into a build order."""
    ids = set(stage['ids'])
    stock = [i for b in stage.get('stock', []) for i in b.get('builtIds', [])]
    order = stage.get('builtOrder', [])
    check(len(order) == len(set(order)) and set(order) <= ids, '建造顺序含重复或未知编号')
    check(len(stock) == len(set(stock)) and set(stock) <= ids, '备料记录含重复或未知编号')
    if order:
        check(not stock or order[:len(stock)] == stock, '备料和实际顺序不一致')
        return order, 'BuiltIndices'
    if stock:
        check(all(k == b['at'] for b, k in _stock_offsets(stage['stock']) if b.get('builtIds')),
              '备料记录不连续')
        return stock, 'stock.BuiltIndices'
    return [], None


def _stock_offsets(stock):
    offset = 0
    for b in stock:
        yield b, offset
        offset += len(b.get('builtIds', []))


def observations(s, order):
    result, visits = {}, {}
    history = s.get('orderEvents', [])
    if history:
        prefix = []
        for k, point in enumerate(history, 1):
            prefix += point['ids']
            check(len(prefix) == point['count'], '顺序采样数量不一致')
            result.update({i: (k, point['at']) for i in point['ids']})
        check(prefix == order, '顺序采样校验不通过')
    else:
        last = 0
        for k, (sec, count, delta) in enumerate(s.get('steps', []), 1):
            check(count-last == delta and count >= last, '已建数量不连续')
            result.update({i: (k, sec) for i in order[last:count]})
            last = count
    for k, group in enumerate(s.get('skinChecks', []), 1):
        for i in group['ids']:
            check(i not in visits and i in s['ids'], '完工扫描编号重复或超出范围')
            visits[i] = (len(visits), k, group.get('at'), pack(group['series']))
        check(len(visits) == group['visited'], '完工扫描数量不一致')
    return result, visits


def event_map(folder):
    events = defaultdict(dict)
    path = folder/'placement-events.jsonl'
    if path.exists():
        with path.open(encoding='utf8') as f:
            for line in f:
                group = json.loads(line)
                seq = events[group['stage']]
                for e in group['entries']:
                    check(e['id'] not in seq and e['built'] == len(seq), '实体事件顺序异常')
                    seq[e['id']] = e
                check(len(seq) == group['count'], '实体事件计数异常')
    return events


def live(folder):
    """Read complete event lines even when the writer is appending a batch."""
    job = load(folder/'job.json')
    journal = folder/'placement-events.jsonl'
    if not journal.is_file():
        return
    with journal.open('rb') as stream:
        for line in stream:
            if not line.endswith(b'\n'):
                break
            group = json.loads(line)
            part = job['parts'][group['stage']-1]
            for event in group['entries']:
                check(part['ids'][event['file']] == event['id'], '实录编号与原稿不符')
                row = part['template']['entries'][event['file']]
                yield dict(stage=group['stage'], press=group['press'], observed=group['observed'],
                           settings=group.get('settings'), origin=group.get('origin'),
                           target=row, **event)


def summary_status(actor, target, family, copied, mesh, pose, exact):
    if not actor:
        return '未对位'
    if family is False:
        return '系列有差异' if target != 'None' else '裸件被套皮肤'
    if copied is False:
        return '变体有差异'
    if mesh is False:
        return '模型有差异'
    if pose is False:
        return '模型姿态有差异'
    if exact is True:
        return '完整吻合'
    if target == 'None':
        return '无皮肤'
    if copied and family:
        return '参数吻合'
    return '缺少核对数据'


def trace_file(folder, k, which):
    a = folder/f'actors-{k:02}.json'
    if which == 'after':
        for path in (folder/f'final-{k:02}.json', folder/f'actors-{k:02}-after.json'):
            if path.exists():
                a = path
                break
    return materialize(load(a, []), 'name')


def add_run(db, folder, key, title, phase='native', report=None):
    folder = Path(folder)
    job, scene = load(folder/'job.json'), load(folder/'scene.json')
    check(scene and job and scene['job'] == job['id'], '任务与现场不一致')
    check((phase == 'cpp') == (scene.get('skinExperiment') == 'build-copy'),
          'C++ 辅助实验必须独立归档')
    snapshots = materialize(load(folder/f'snapshot-{phase}.json', []), 'id')
    if phase != 'native':
        check(bool(snapshots), '另测必须有独立快照')
    scores = materialize(load(Path(report), {})['items'], 'id') if report else {}
    resaves = load(folder/f'readback-{phase}.json', {}).get('items', {})
    events = event_map(folder)
    stages = scene['stages']
    if scene['state'] == 'complete':
        check(len(stages) == len(job['parts']), '完整记录缺少锤次')
    ids = [i for p in job['parts'] for i in p['ids']]
    check(len(ids) == len(set(ids)), '原稿编号在不同锤次中重复')
    if snapshots:
        check(set(snapshots) == set(ids), '本次快照件数或编号不对')
    started = scene['start']
    insert(db, 'run', key, title, scene['engine'], phase, scene['job'], digest(folder/'scene.json'),
           scene['state'], not scene['diagnostic'], scene['defaultCollision'],
           round(scene['stop']-started, 4), len(ids), len(snapshots), job.get('design'))
    offset, origin0 = 0, (stages[0].get('origin') if stages else None)
    for k, (part, s) in enumerate(zip(job['parts'], stages), 1):
        src = part['template']['entries']
        check(part['ids'] == s['ids'] and len(src) == len(s['ids']), '锤次原稿校验失败')
        ordered = load(folder/f'ordered-{k:02}.json')
        mapping = s.get('order', [])
        if ordered:
            matched, changes = match_upload(src, ordered['entries'])
            check(mapping == matched and s.get('changedOnUpload', []) == changes, '上传映射复算不一致')
        if mapping:
            check(sorted(mapping) == list(range(len(src))), '上传映射缺少条目')
        uploads = {i: n for n, i in enumerate(mapping)}
        order, how = order_map(s)
        built = {i: n for n, i in enumerate(order)}
        if events[k]:
            check(list(events[k]) == order, '实时事件与最终建造顺序不一致')
        seen, visits = observations(s, order)
        copies = materialize(s.get('copyEvents', []), 'id')
        blocked = materialize(s.get('issues', []), 'index')
        check(set(blocked).issubset(s['ids']), '放置检查引用了本锤不存在的构件')
        check(not copies or phase=='cpp', '原生实录中出现了额外变体操作')
        before = trace_file(folder, k, 'before')
        final = trace_file(folder, k, 'after')
        pairs = dict((i, name) for i, name, *_ in s.get('comparison', {}).get('pairs', []))
        press_source = next((f for f in ('pressTimeline', 'pressesAt') if s.get(f)), None)
        presses = s.get(press_source, [])
        starts = [p['at'] for p in presses]
        check(starts == sorted(starts), '开关记录时间倒置')
        flags = s.get('uploadFlags')
        if scene['state'] == 'complete' and how == 'BuiltIndices':
            check(len(order) == len(src), '完整任务缺少 BuiltIndices')
        method = s.get('method', 'menu' if s.get('accepted') else 'build')
        timing = s.get('timing', dict(observed=dict(build=s.get('interval'), buildSize=s.get('batchSize'))))
        insert(db, 'stage', key, k, s['name'], len(src), len(pairs), method, bool(s.get('accepted')),
               pack(s.get('origin')), pack(s.get('rotation')), pack(timing), s.get('elapsed'),
               digest(folder/f'{k:02}.template'), how, press_source, s.get('fireCount'),
               len(seen), len(visits))
        for p, v in enumerate(presses, 1):
            insert(db, 'press', key, k, p, v['at'], v.get('time'), v.get('skin'), v.get('paint'),
                   v.get('auto'), v.get('materialMode'))
        used = set()
        for f, (i, e) in enumerate(zip(s['ids'], src)):
            b, u = built.get(i), uploads.get(f)
            seq = offset+b if b is not None and offset is not None else None
            point = events[k].get(i)
            if point:
                check((b, u, f) == (point['built'], point['upload'], point['file']), '按键事件映射错误')
            born = point.get('actor') if point else None
            name = born['name'] if born else pairs.get(i)
            if name:
                check(name not in used, f'实体重复关联 #{i}')
                used.add(name)
            pref, post = before.get(name), final.get(name)
            a = snapshots.get(i, post)
            if a:
                check(a['name'] == name and a['cl'] == e['structure'], f'快照实体不同 #{i}')
            if born:
                check(born['cl'] == e['structure'] and post and post.get('structureId') == born['structureId'],
                      f'实时实体 ID 与完工不符 #{i}')
            check(not snapshots or a, f'快照缺少 #{i}')
            loc, rot = xyz(e), rpy(e)
            target = [x+y for x, y in zip(loc, s['origin'])] if s.get('origin') else [None]*3
            actual = a['location'] if a else [None]*3
            angles = a['rotation'] if a else [None]*3
            rel = [x-y for x, y in zip(actual, origin0)] if a and origin0 else [None]*3
            pos = math.dist(actual, target) if a else None
            deg = rotation_error(angles, rot) if a else None
            if a and not born:
                check(pos <= .1 and deg <= .05, f'实体与模板位姿不符 #{i}')
            if born:
                # For a direct map the actor ID is authoritative. Keep genuine
                # snap offsets in the evidence, even when the pose matcher failed.
                check(all(math.isfinite(v) for v in (*born['location'], *born['rotation'], pos, deg)),
                      f'建造时位姿无效 #{i}')
            source = 'BuiltStructures' if born else 'class+pose' if a else None
            p = bisect_right(starts, b) if b is not None and starts else 0
            flag = presses[p-1] if p else (flags if not s.get('stock') and a else None)
            sample, sec = seen.get(i, (None, None))
            visit = visits.get(i, (None,)*4)
            requested = e['skin'], e['skinId'], e['skinVariant'], params(e)
            current = actor_skin(a)
            family = requested[:3] == current[:3] if a and None not in current[:3] else None
            coverage = ('all' if a and ('objects' in a or 'skinObjects' in a) else
                        'except-objects' if a and 'strings' in a else 'strings' if a else None)
            copied = requested[3] == current[3] if a else None
            if copied and coverage != 'all':
                data = e.get('skinData') or {}
                unseen = ['objectParams'] + (['nameParams', 'floatParams'] if coverage == 'strings' else [])
                if any(data.get(n) for n in unseen):
                    copied = None
            result = scores.get(i, {})
            if result:
                check(e['skinVariant'] == result['cosmetic'] and a and
                      sorted(m.rsplit('.', 1)[0] for m in meshes(a)) == sorted(result['observed'])
                      and json.loads(current[3])['stringParams'] == result['found'],
                      f'模型评分与快照来源不一致 #{i}')
            save = resaves.get(str(i))
            reloaded = save.get('resaved') if save else None
            save_ok = None
            if reloaded:
                check(save['actor'].rsplit('.', 1)[-1] == name, '再保存的实体不一致')
                save_ok = (reloaded['s'] or 'None', reloaded['mod'], reloaded['family'], reloaded['params']) == (
                    *current[:3], json.loads(current[3])['stringParams'])
            def attrs(actor):
                values = actor_skin(actor)
                models = meshes(actor)
                return (*values, vrt(values[3]), pack([short(m) for m in models]) if models is not None else None)
            ok = result.get('mesh'), result.get('pose'), result.get('exact')
            meta = post or born or {}
            status = summary_status(a, e['skin'], family, copied, *ok)
            if status=='变体有差异' and vrt(requested[3])==vrt(current[3]):
                status='皮肤参数有差异'
            issue = blocked.get(i)
            if issue:
                check(not a and (issue.get('gameIndex') is None or issue['gameIndex'] == u),
                      f'未建原因关联错误 #{i}')
                status = '未建成'
            if a and (pos > .1 or deg > .05):
                status = '建筑位姿有差异'
            elif a and scene['state']=='partial' and method=='menu' and not s.get('accepted'):
                status = '已建 · 未完工'
            action = copies.get(i)
            if action:
                check(born and action['structureId']==born['structureId'] and b==action['built']
                      and u==action['upload'] and action['prior']==born['skinStrings']
                      and action['applied']==json.loads(current[3])['stringParams'],
                      '复制试验记录与实体不符')
            insert(db, 'placement', key, k, i, f, u, b, seq, sample, sec, p or None,
                   (flag or {}).get('skin'), (flag or {}).get('paint'), *visit,
                   e['structure'], short(e['structure']), e['variant'], e['bIsFlipped'], pack(e['colors']),
                   *loc, *rot, *target, *requested, vrt(requested[3]),
                   name, meta.get('structureId'), meta.get('created'), meta.get('placedStamp'), source,
                   *actual, *angles, *rel, pos, deg, meta.get('variant'), meta.get('flip'),
                   pack(a['colors']) if a else None, *attrs(born), *attrs(pref), *attrs(a),
                   result.get('tag'), result.get('label'),
                   pack([short(m) for m in result['wanted']]) if result else None,
                   family, copied, *ok, (result.get('delta') or {}).get('corner'),
                   pack(reloaded) if reloaded else None, save_ok, status, coverage,
                   action and action['at'], action and ' '.join(action['applied']), action and action['sent'],
                   issue and issue.get('code'), issue and issue.get('reason'), issue and issue.get('snap'),
                   issue and issue.get('parent'), pack(issue) if issue else None,
                   None, None, None, None, None, None)
            if not a:
                continue
            components = a.get('visible', [dict(asset=m) for m in meshes(a) or []])
            for idx, m in enumerate(components):
                insert(db, 'mesh', key, i, idx, m['asset'], short(m['asset']),
                       *[pack(m[f]) if f in m else None for f in ('materials','world','local')])
        offset = offset+len(order) if offset is not None and len(order) == len(src) else None


def attach_variants(db, catalog):
    """Enrich the target only. Never fill an actual actor field from a lookup."""
    check(catalog.get('version') == '1375642_9404233', '蓝图表与实测版本不同')
    seen = set()
    for choice in catalog['choices']:
        v = choice['value']
        key = tuple(choice[k] for k in ('spec','skin','series','vrt'))
        check(key not in seen and 0 <= v['index'] < choice['size'] and
              v['index']+1 == v['variant'] and choice['vrt']=='VRT^'+str(v['variant']),
              '蓝图下标或系列重复')
        seen.add(key)
        db.execute('''UPDATE placement SET blueprint_idx=?,blueprint_size=?,blueprint_label=?,
                   blueprint_tag=?,blueprint_models=?,blueprint_neighbors=?
                   WHERE spec=? AND skin=? AND mod=1375642 AND series=? AND vrt=?''',
                   (v['index'],choice['size'],v['title'].strip(),choice['tag'],
                    pack(v['components']),pack(choice['neighbors']),*key))


def build(dest, entries, matrix=None, variants=None):
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(delete=False, dir=dest.parent, suffix='.part') as tmp:
        name = Path(tmp.name)
    db = sqlite3.connect(name)
    try:
        db.executescript(SCHEMA)
        with db:
            for kind, candidates in (matrix or {}).items():
                for series, value in candidates.items():
                    check(type(value['event']) is bool, '需要蓝图的实际适用判定')
                    insert(db, 'eligibility', kind, 1375642, int(series), value['event'], value['tag'])
            for args in entries:
                add_run(db, **args)
            if variants:
                attach_variants(db, variants)
        check(db.execute('PRAGMA integrity_check').fetchone() == ('ok',), '数据库完整性校验失败')
        check(not db.execute('PRAGMA foreign_key_check').fetchall(), '数据库关联校验失败')
        db.close()
        os.replace(name, dest)
    finally:
        db.close()
        name.unlink(missing_ok=True)


def safe_cell(x):
    if isinstance(x, str) and x.lstrip().startswith(('=', '+', '-', '@')):
        return "'" + x
    return x


def export_csv(db, path, table='placement', run=None):
    check(table in ('placement', 'mesh', 'press', 'stage', 'run'), '导出表名无效')
    order = {'placement':'run,stage,built_idx IS NULL,built_idx,file_idx',
             'mesh':'run,id,component', 'press':'run,stage,press', 'stage':'run,stage', 'run':'run'}[table]
    sql = f'SELECT * FROM {table} ' + ('WHERE run=? ' if run else '') + 'ORDER BY '+order
    query = db.execute(sql, (run,) if run else ())
    with path.open('w', encoding='utf-8-sig', newline='') as out:
        writer = csv.writer(out)
        writer.writerow(k[0] for k in query.description)
        writer.writerows([safe_cell(v) for v in row] for row in query)


def payload(path, name, obj):
    raw = pack(obj).encode('utf8')
    zipped = gzip.compress(raw, compresslevel=4, mtime=0)
    path.write_text('window.'+name+'="'+base64.b64encode(zipped).decode('ascii')+'";\n', 'ascii')
    return len(zipped)


def write_view(db, folder, reference, files=None, unknown=None, *, local=None):
    """Load just one compressed run plus its reference. No external script inputs."""
    data = folder/'data'
    data.mkdir(exist_ok=True)
    db.row_factory = sqlite3.Row
    runs = [dict(s) for s in db.execute('SELECT * FROM run ORDER BY rowid')]
    total = 0
    for j, run in enumerate(runs):
        key = run['run']
        query = db.execute('SELECT * FROM placement WHERE run=? ORDER BY stage, built_idx IS NULL,built_idx,file_idx', (key,))
        cols = [x[0] for x in query.description]
        rows = [list(row) for row in query]
        components = {}
        for m in db.execute('SELECT * FROM mesh WHERE run=? ORDER BY id,component', (key,)):
            components.setdefault(m['id'], []).append([m['asset'], (files or {}).get(m['asset']),
                *(json.loads(m[f]) if m[f] else None for f in ('local','world','materials'))])
        stages = [dict(s) for s in db.execute('SELECT * FROM stage WHERE run=? ORDER BY stage', (key,))]
        presses = [dict(s) for s in db.execute('SELECT * FROM press WHERE run=? ORDER BY stage,press', (key,))]
        run.update(key=j, hammers=len(stages), linked=sum(1 for r in rows if r[cols.index('link')]=='BuiltStructures'))
        total += payload(data/f'run{j}.js','run'+str(j),dict(
            columns=cols, rows=rows, components=components, stages=stages, presses=presses))
    check(any(r['run']==reference for r in runs), '没有对应的参照版本')
    if len(runs)>1:
        across = defaultdict(list)
        for run in runs:
            for row in db.execute('''SELECT id,stage,file_idx,upload_idx,built_idx,actual_series,
                       actual_vrt,actual_model,status FROM placement WHERE run=? ORDER BY id''', (run['run'],)):
                across[row[0]].append([run['key'], *row[1:]])
        total += payload(data/'comparisons.js', 'comparisons', across)
    for table, name in (('placement','逐件实录'),('mesh','组件与材质'),('stage','每锤记录'),('press','按键与开关')):
        export_csv(db,folder/(name+'.csv'),table)
    (data/'index.js').write_text('window.recordingIndex='+pack(dict(
        runs=runs,reference=reference,models=len(files or {}),missing=unknown or [],
        local=files is None if local is None else local))+';\n','utf8')
    return dict(versions=len(runs),known=len(files or {}),missing=unknown or [],bytes=total)


def copy_reader(db, folder, phase, assets, warn=None):
    files = ('placements.html','placements.css','placements.js','licenses.txt')
    if not all((assets/name).is_file() for name in files):
        # Raw checkout without the optional desktop bundle.
        export_csv(db, folder/'placements.csv')
        export_csv(db, folder/'meshes.csv', 'mesh')
        return
    refs = {}
    names = [a for a, in db.execute('SELECT DISTINCT asset FROM mesh ORDER BY asset') if a]
    data = folder/'data'
    data.mkdir(exist_ok=True)
    def emit(asset,mesh):
        key = hashlib.sha256(asset.encode('utf8')).hexdigest()[:20]
        payload(data/(key+'.js'), 'mesh'+key, mesh)
        refs[asset] = key
    if names and (assets/'mesh-paths.gz').is_file():
        try:
            if __package__:
                from . import inspection_mesh
            else:
                import inspection_mesh
            inspection_mesh.resolve(assets, names, emit)
        except (ImportError, OSError, EOFError, ValueError, AttributeError, KeyError, IndexError,
                TypeError, ArithmeticError, sqlite3.Error, struct.error, zlib.error) as e:
            # An unavailable library must not hide the actual actor log.
            if warn:
                warn('展示网格未完整载入，仍可查看现场数据和位置图。'+type(e).__name__)
    write_view(db, folder, phase, refs, [a for a in names if a not in refs], local=True)
    for name in files:
        dest = '构件实录.html' if name=='placements.html' else name
        shutil.copyfile(assets/name, folder/dest)


def publish(folder, notices=None):
    dest = folder/'placements.sqlite'
    exp = load(folder/'scene.json').get('skinExperiment') == 'build-copy'
    phase = 'cpp' if exp else 'native'
    title = 'C++ 辅助实验' if exp else '原生自动建造'
    runs = [dict(folder=folder, key=phase, phase=phase, title=title)]
    # The optional straight-to-variant experiment is separate from both the
    # stock Template Skins choice and a sequence of individual wheel clicks.
    # It may end early. Never substitute an unfinished pass for the native run.
    def warn(message='补应用快照未通过实体核对，构件实录仅包含原生建造。'):
        if notices is not None:
            notices.append(message)
        else:
            import warnings
            warnings.warn(message, RuntimeWarning)
    if not exp and (folder/'snapshot-native.json').is_file() and (folder/'snapshot-menu.json').is_file():
        try:
            if load(folder/'menu-menu.json', {}).get('state') == 'complete':
                runs.append(dict(folder=folder, key='menu', phase='menu', title='完工后 · 补应用变体另测'))
        except (ValueError, AttributeError):
            warn()
    # Optional target data must never hide evidence of a completed run.
    errors = (ValueError, KeyError, TypeError, IndexError, AttributeError,
              OverflowError, sqlite3.IntegrityError, sqlite3.ProgrammingError)
    catalog = None
    if load(folder/'job.json').get('dreamhouse'):
        path = Path(__file__).resolve().parent.parent/'Projects/rose-choices.json'
        try:
            catalog = load(path)
            if catalog is not None:
                # Validate the entire table in isolation, including SQLite values.
                check(isinstance(catalog, dict) and catalog.get('choices'), '无可用变体')
                trial = sqlite3.connect(':memory:')
                try:
                    trial.executescript(SCHEMA)
                    attach_variants(trial, catalog)
                finally:
                    trial.close()
        except errors + (OSError,):
            catalog = None
            warn('蓝图对照表无效，保留模板与现场记录，已略过变体名称。')
    try:
        build(dest, runs, variants=catalog)
    except errors:
        if len(runs)==1:
            raise
        # A corrupt extra snapshot must not take the verified base record down.
        build(dest, runs[:1], variants=catalog)
        warn()
    db = sqlite3.connect(dest)
    try:
        copy_reader(db, folder, phase, Path(__file__).resolve().parent/'inspector', warn)
    finally:
        db.close()
    return dest


def other_skin_parameters(path):
    """Report non-VRT deltas separately from the established VRT score."""
    db = sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro', uri=True)
    try:
        rows = db.execute("""SELECT id,params,actual_params,param_coverage FROM placement
            WHERE run='native' AND skin!='None' AND actor IS NOT NULL AND status!='已建 · 未完工'
            ORDER BY id""")
        checked, mismatches = 0,[]
        for i,target,observed,coverage in rows:
            a,b = json.loads(target),json.loads(observed)
            fields = ['stringParams']
            if coverage in ('except-objects','all'):
                fields.extend(('floatParams','nameParams'))
            if coverage=='all':
                fields.append('objectParams')
            for values in (a,b):
                values['stringParams']=[x for x in values['stringParams'] or [] if not str(x).startswith('VRT^')]
            if not any(a[k] or b[k] for k in fields):
                continue
            checked+=1
            delta=[k for k in fields if a[k]!=b[k]]
            if delta:
                mismatches.append(dict(id=i,fields=delta))
        return dict(checked=checked, differences=mismatches)
    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser(description='按原稿编号、锤次、实际下标、模型或 VRT 查询施工记录')
    parser.add_argument('path', type=Path, help='现场目录或已生成的 sqlite 数据库')
    parser.add_argument('--index', action='store_true', help='根据现场目录生成或更新施工记录')
    parser.add_argument('--live', action='store_true', help='在建造过程中按实体表查询已建构件')
    parser.add_argument('--run')
    parser.add_argument('--stage', type=int)
    parser.add_argument('--id', type=int)
    parser.add_argument('--built', type=int)
    parser.add_argument('--model')
    parser.add_argument('--vrt')
    parser.add_argument('--errors', action='store_true')
    parser.add_argument('--limit', type=int, default=30)
    args = parser.parse_args()
    if args.live:
        if args.run or args.errors or args.index:
            parser.error('--live 只读取进行中任务的实录，不能同时查询已有数据库')
        left = max(1, args.limit)
        for event in live(args.path):
            actor = event['actor'] or {}
            if any(v is not None and event[k] != v for k,v in
                   [('id',args.id),('stage',args.stage),('built',args.built)]):
                continue
            if args.model and not any(args.model.lower() in m.lower() for m in actor.get('visibleMeshes', [])):
                continue
            if args.vrt and args.vrt not in (vrt(params(event['target'])), vrt(actor_skin(actor)[3])):
                continue
            print(pack(event))
            left -= 1
            if left == 0:
                break
        return
    path = publish(args.path) if args.index else args.path
    if path.is_dir():
        path = path/'placements.sqlite'
    db = sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True)
    db.row_factory = sqlite3.Row
    values, where = [], ['1']
    for k, v in [('id', args.id), ('run', args.run), ('stage', args.stage), ('built_idx', args.built)]:
        if v is not None:
            where.append(k+'=?')
            values.append(v)
    if args.vrt:
        where.append('(vrt=? OR actual_vrt=?)')
        values.extend([args.vrt]*2)
    if args.model:
        where.append('instr(lower(actual_model),lower(?))>0')
        values.append(args.model)
    if args.errors:
        where.append("status!='已建 · 未完工' AND (family_ok=0 OR params_ok=0 OR exact=0 OR actor IS NULL OR save_ok=0 "
                     'OR pos_error>0.1 OR rot_error>0.05)')
    for v in db.execute('SELECT * FROM placement WHERE '+' AND '.join(where)+
                        ' ORDER BY run,stage,built_idx,file_idx LIMIT ?', (*values, max(1, args.limit))):
        r = dict(v)
        r['meshes'] = [dict(m) for m in db.execute(
            'SELECT * FROM mesh WHERE run=? AND id=? ORDER BY component', (r['run'], r['id']))]
        print(pack(r))
    db.close()


if __name__ == '__main__':
    main()
