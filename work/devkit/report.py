"""Input and results shared by the local worker, export packer, and offline tests."""
import hashlib
import json
import math
import re
import time

CLASS = re.compile(r"^/[\w-]+(?:/[\w-]+)+\.[\w-]+_C$")
TOKEN = re.compile(r"^[a-zA-Z0-9_-]{1,96}$")


def load(file):
    return json.loads(file.read_text(encoding='utf-8-sig'))


def dump(file, data):
    tmp = file.with_name(file.name+'.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':'), allow_nan=False),
                   encoding='utf-8')
    for delay in (0, .01, .03, .07, .15, .35):
        if delay:
            time.sleep(delay)
        try:
            tmp.replace(file)
            return
        except PermissionError:
            if delay==.35:
                raise


def validate(req):
    if not isinstance(req,dict) or not TOKEN.fullmatch(req.get('id','')):
        raise ValueError('缺少本机任务编号')
    if (type(req.get('ledge',False)) is not bool or type(req.get('snapTest',False)) is not bool
            or type(req.get('dreamhouse',False)) is not bool
            or type(req.get('roseCompact', False)) is not bool
            or req.get('roseCompact') and req.get('roseSequence') is not True
            or req.get('labSpeed', 'stock') not in ('stock', 'quick')
            or not 1 <= len(req['parts']) <= 64):
        raise ValueError('请先检查分段设置')
    all_ids = set()
    for q in req['parts']:
        t = q['template']
        es, ids = t['entries'], q['ids']
        if not isinstance(es,list) or t['dataVersion'] != 1 or not 1 <= len(es) <= 2000 or len(es)!=len(ids):
            raise ValueError('模板必须为版本 1，每段限 1 到 2,000 件，编号一一对应')
        if (any(type(i) is not int or not 0 <= i < 1_000_000 for i in ids) or
                len(set(ids)) != len(ids) or all_ids.intersection(ids)):
            raise ValueError('分段编号重复或无效')
        all_ids.update(ids)
        if any(type(i) is not int or i<0 or i>=len(es) for i in t.get('snapOverrides',[])):
            raise ValueError('分段吸附参考越界')
        for e in es:
            if not CLASS.fullmatch(e['structure']) or not e['structure'].startswith('/Game/'):
                raise ValueError('实测要求本机 DevKit 中的基础构件，可以附加外观模组')
            if e['skin']!='None' and not CLASS.fullmatch(e['skin']):
                raise ValueError('皮肤路径无效')
            v = [e['loc'][k] for k in 'xyz'] + [e['rot'][k] for k in ('roll','pitch','yaw')]
            if not all(type(k) in (float,int) and math.isfinite(k) and abs(k)<10_000_000 for k in v):
                raise ValueError('建筑位置或朝向无效')
            if (type(e['bIsFlipped']) is not bool or not isinstance(e['variant'],str)
                    or type(e['skinId']) is not int or type(e['skinVariant']) is not int
                    or not isinstance(e['skinData'],dict)):
                raise ValueError('建筑缺少完整的外观信息')
    # Disallow non-finite numbers even inside opaque customization fields.
    json.dumps(req,allow_nan=False)
    return len(all_ids)


def summarize(scene):
    root = {key:scene.get(key) for key in
            ('job','fingerprint','state','detail','engine','diagnostic','defaultCollision',
             'total','stageCount','start','stop')}
    root.update(built=0, stages=[], issues=[], skins=0, skinDifferences=[], flipDifferences=[],
                moves=len(scene.get('moves',[])), maxPosition=0, maxDegrees=0, unexpected=0,
                observedPaint=0,paintDifferences=[],observedVariants=0,variantDifferences=[],
                observedCosmetics=0,cosmeticDifferences=[],observedSkinVariants=0,skinVariantDifferences=[])
    if scene.get('roseSequence'):
        root['roseSequence'] = True
        root['roseCompact'] = bool(scene.get('roseCompact'))
        root['observedIndices'] = [p[0] for s in scene['stages']
                                   for p in s.get('comparison',{}).get('pairs',[])]
    for order,r in enumerate(scene['stages'],1):
        c = r.get('comparison',{})
        row = {key:r.get(key) for key in
               ('name','elapsed','count','origin','rotation','displacement','nativeRoundtrip',
                'invalidSkins','fireCount','autoObserved','interval','batchSize','weapon','ledge',
                'lateralTrial','snapped','parentLocation','snapParent','confirmed','remainingAfterComplete',
                'paintEnabled','nativeCount')}
        n = c.get('matched',0)
        changed = [r['ids'][i] for i in r.get('changedOnUpload',[])]
        row.update(built=n,steps=len(r.get('steps',[])),changed=changed,moves=len(r.get('moves',[])),
                   expectedSkins=c.get('expectedSkins',0),skinDifferences=len(c.get('skinDifferences',[])))
        root['stages'].append(row)
        root['built'] += n
        root['skins'] += row['expectedSkins']
        root['unexpected'] += len(c.get('unexpected',[]))
        for k in ('skinDifferences','flipDifferences','paintDifferences','variantDifferences',
                  'cosmeticDifferences','skinVariantDifferences'):
            root[k].extend(c.get(k,[]))
        for k in ('observedPaint','observedVariants','observedCosmetics','observedSkinVariants'):
            root[k] += c.get(k,0)
        for k in ('maxPosition','maxDegrees'):
            root[k] = max(root[k],c.get(k,0))
        by_id = {f['index']:f for f in r.get('issues',[])}
        for i in c.get('missing',[]):
            f = by_id.get(i,dict(index=i,reason='未找到位置、旋转与类型均相符的实体'))
            root['issues'].append(dict(f,stage=order))
    retained = 0
    all_retained = True
    for s in root['stages']:
        retained += s['count']
        if s['built'] != s['count'] or s['remainingAfterComplete'] != retained:
            all_retained = False
    root['verified'] = bool(root['state']=='complete' and not root['diagnostic'] and root['defaultCollision']
                        and len(root['stages'])==root['stageCount'] and root['built']==root['total']
                        and all_retained and retained and not root['unexpected'] and all(s['autoObserved'] or
                        (s['fireCount'] and s['count']<=5) for s in root['stages']))
    return root


def write_summary(folder):
    scene = load(folder/'scene.json')
    result = summarize(scene)
    for i,s in enumerate(result['stages'],1):
        f = folder/f'{i:02}.template'
        if f.is_file():
            s['bytes'] = f.stat().st_size
            s['sha256'] = hashlib.sha256(f.read_bytes()).hexdigest()
    dump(folder/'summary.json', result)
    return result
