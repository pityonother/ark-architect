"""Build the local, read-back-verified Rose Palace stage package. No game content."""
from pathlib import Path
from collections import Counter
import argparse
import csv
import json
import math
import shutil
import sys
import zipfile

from rose_review import ROOT, OUT, EXAMPLES, read, dump, sha, photo, luminance
from work.devkit import report, rose_sequence as seq
from work.devkit.visual_compare import compare_snapshot, summarize
from work.devkit.verdict import compare, rotation_error


SAMPLES = {
    'deferred': '同锤 · 17 地基及混合箱',
    'first5': '首块地基带皮肤',
    'rotate5': '末块地基带皮肤',
    'decor-only': '无皮肤地基和 5 个花园箱',
    'boxes17': '无皮肤地基和两系列装饰箱',
    'lamp17': '同上，文件中灯具在前',
    'same19': '地基与花园箱同系列，另有两盏灯',
    'switch17': '先自动套皮肤，完工再选模板皮肤',
    'joinfull17': '同一设计按三系列分锤',
    'chain1': '原建筑九段衔接小样',
}
NATIVE = ROOT/'outputs/方舟工坊实测/绯蔷宫九锤'
SLUGS = ['plinth','walls','gallery','wings','towers','upper','glass','walkway','garden']
HINTS = [
    '选平地，先放主楼地基。保留门外花廊和两侧花园的空地。',
    '到主楼背面，瞄准中门旁第一块空地基的外沿，墙朝室外。',
    '回到正面，接门前第一排、紧邻中线的铺石。',
    '到主楼背面，换到中门另一边。首面新墙接地基外沿。',
    '回到正面，在中线另一侧补上入口铺石。',
    '到背面，瞄准第 04 锤旁下一格的地基外沿。',
    '在背面中门上方抬头瞄准最高一层石墙上沿，首片温室墙要接在上面。',
    '对准正面两块铺石之间的空格。若到 290 / 291 时停住，先从步道中央移开，给脚下的 #1732 地基留空再继续。',
    '站在花廊右侧的 #2053 地基，面朝主楼，稍向下看两格宽的缺口。确认花拱沿中轴排列。游戏会自动选择吸附对象，不必把准星移到主楼门口。',
]


def ids_of(job):
    return {i:e for p in job['parts'] for i,e in zip(p['ids'],p['template']['entries'])}


def measure_samples(source, out):
    result = []
    for key, label in SAMPLES.items():
        folder = source/'content3'/key
        scene, job = read(folder/'scene.json'), read(folder/'job.json')
        rows = ids_of(job)
        actors = read(folder/'snapshot-native.json')
        if (not report.summarize(scene)['verified'] or any(s['changedOnUpload'] or not s['nativeRoundtrip']
                for s in scene['stages']) or len(rows) != len(actors)
                or {a['id'] for a in actors} != set(rows)):
            raise ValueError('Incomplete sample '+key)
        expected = 0
        counts = Counter()
        details = []
        for a in actors:
            e = rows[a['id']]
            if a['cl'] != e['structure']:
                raise ValueError(key)
            if e['skin']=='None':
                counts['extra'] += int(a['skin']!='None')
                continue
            expected += 1
            if a['skin']=='None':
                flag = 'missing'
            elif e['skin']!=a['skin'] or e['skinId']!=a['mod'] or e['skinVariant']!=a['cosmetic']:
                flag = 'wrongSet'
            elif e['skinData']['stringParams']!=a['strings']:
                flag = 'lostVariant'
            else:
                flag = 'matched'
            counts[flag] += 1
            if '/DecorBox/' not in a['cl']:
                continue
            counts['boxes'] += 1
            counts['correct'] += int(flag=='matched')
            details.append(dict(id=a['id'], expected=e['skinVariant'],found=a['cosmetic'],
                                wanted=e['skinData']['stringParams'], read=a['strings'], outcome=flag,
                                visible=[v['asset'].split('.')[-1] for v in a['visible']]))
        row = dict(case=key, title=label, pieces=len(rows), requested=expected, stages=len(job['parts']),
                   joins=sum(s['snapped'] for s in scene['stages']), detail=details,
                   sha256=sha(folder/'snapshot-native.json'))
        row.update({k:counts[k] for k in ('matched','missing','wrongSet','lostVariant','extra','boxes','correct')})
        if expected != sum(counts[k] for k in ('matched','missing','wrongSet','lostVariant')):
            raise ValueError(key)
        result.append(row)
    by = {e['case']:e for e in result}
    assert by['deferred']['correct']==0 and by['boxes17']['wrongSet']==by['lamp17']['wrongSet']==2
    assert by['joinfull17']['correct']==17 and by['chain1']['matched']==85 and by['chain1']['joins']==8
    dump(out/'完工再应用.json', result)
    table = '\n'.join('| {title} | {stages} | {matched}/{requested} | {correct}/{boxes} | {missing} | {wrongSet} | {lostVariant} | {extra} |'.format(**x)
                      for x in result)
    (out/'完工再应用.md').write_text(f"""# 绯蔷宫 · 完工菜单对照

小样都在重新打开的独立 TestMapArea 中施工，使用同一挂载版本、默认碰撞、手持模板锤自动建造。在完成菜单选择「Apply Skins → Template Skins → Complete」，未调用逐件切换或保存变体的接口。除「先自动套皮肤」一组外，施工时先关闭自动套皮肤，保留自动建造和染色。

| 构件组合 | 锤数 | 系列及参数匹配 | 其中装饰箱匹配 | 完全没套 | 错系列 | 同系列缺变体 | 额外套用 |
|---|---:|---:|---:|---:|---:|---:|---:|
{table}

「系列及参数匹配」按皮肤类、模组编号、系列编号和变体字符串同时核对。中间三种失败互斥。「额外套用」只数原稿没有指定皮肤、却在完工后带上皮肤的其他构件。模型名见 [逐箱明细](完工再应用.json)。

## 为什么要分系列

- 17 个装饰箱混用两系列，游戏把两盏灯都变成了花园系列。VRT 数字 1 和 13 留下了，对应的形状却成了丘比特和迷宫柱。输入文件把灯饰排前仍然重现。游戏上传后会重排记录，不能依赖文件行号。
- 让基础装饰系列和花园箱同锤，即使只有一块地基带基础皮肤，17 个花箱与灯具仍然没套上皮肤。把一块地基从文件前面挪到后面也没有解决。已经随建造套上默认造型的 34 件，完工再选一次模板皮肤同样没有恢复变体。
- 把同一组构件拆成基础、花园、灯具三锤，按相同站位对位，17 个箱子都显示所选变体。这一步用 20 厘米的原点补偿，未使用原生吸附。后续用绯蔷宫原有 89 件做九锤衔接小样，8 次吸附全部成功，4 件温室构件保持原样。

这些是当前版本在编辑器里的观测。没有证据说明所有模组、所有地图或正式客户端都会按相同方式取舍皮肤。不同实验中的错配不应单独归因于授权或加载日志。

[完工界面](完工界面.png) · [模板皮肤选项](模板皮肤选项.png) · [返回同机位对照](绯蔷宫对照.html)
""", 'utf8')
    for stem, title in [('ready','完工界面'), ('selected','模板皮肤选项')]:
        shutil.copyfile(source/'content3/boxes17'/(stem+'00000.png'), out/(title+'.png'))
    return result


def source_reference(source, preview=None):
    rows = read((preview or source/'preview211')/'rendered.json')
    shapes = read(ROOT/'work/output/skins/index/all-shapes.json')
    expected = compare_snapshot(rows, [], shapes, (0,0,0))
    if len(expected)!=1947 or not all(x['wanted'] for x in expected):
        raise ValueError('Missing workshop reference mesh')
    return rows, shapes, dict(source=seq.STOCK, models={str(x['id']):seq.mesh_digest(x['wanted']) for x in expected})


def restore_parts(job):
    results = {}
    for part, (_, anchor, delta, _) in zip(job['parts'],seq.STEPS,strict=True):
        if part['ids'][0]!=anchor or part['template']['snapOverrides']!=[0]:
            raise ValueError('Missing native join anchor')
        for i, row in zip(part['ids'],part['template']['entries'],strict=True):
            if i in results:
                raise ValueError('Duplicate input row')
            results[i]=seq.translated(row,delta,1)
    return results


def inspect_trial(source, folder, reference=None):
    """Require all the physical checks and recompare the last state to the original editor."""
    scene, job = read(folder/'scene.json'), read(folder/'job.json')
    proof = report.summarize(dict(scene,roseSequence=True))
    if (not proof['verified'] or scene.get('probeOnly') or scene.get('futurePlanChosenAtStage')
            or not scene['defaultCollision'] or len(scene['stages'])!=9):
        raise ValueError('A full clean, non-diagnostic auto build is required')
    raw = read(source/'content2/rose-native/job.json')
    expected = seq.prepare(dict(raw,dreamhouse=True,fingerprint=seq.STOCK))
    original = ids_of(raw)
    if job['parts']!=expected['parts'] or restore_parts(job)!=original:
        raise ValueError('Different template or rebase')
    actors = read(folder/'snapshot-native.json')
    seen = {a['id']:a for a in actors}
    editor, shapes, model = reference or source_reference(source)
    if any(e['entry']!=original[e['i']] for e in editor):
        raise ValueError('Editor scene or project does not correspond to this capture')
    score = seq.judge(job,scene,actors,model)
    proof['finishSkins'] = score
    proof['fingerprint'] = seq.STOCK
    base = scene['stages'][0]['origin']
    visual = compare_snapshot(editor, actors, shapes, base)
    decor = [e for e in visual if '/DecorBox/' in original[e['id']]['structure']]
    detail = dict(all=summarize(visual), boxes=summarize(decor))
    steps = []
    membership = {}
    lookup = {a['name']:a['id'] for a in actors}
    for k,(s,p,config) in enumerate(zip(scene['stages'],job['parts'],seq.STEPS,strict=True),1):
        title, anchor, delta, _ = config
        section = proof['stages'][k-1]
        bits = folder/(f'{k:02}.template')
        with_skin = read(folder/(f'actors-{k:02}-after.json'))
        before = read(folder/(f'actors-{k:02}.json'))
        if len(before)!=len(p['ids']) or any(a['skin']!='None' or a['skinStrings'] for a in before):
            raise ValueError('Stage already had a skin before the menu')
        if (s['ids']!=p['ids'] or not s['paintEnabled'] or s['previewCode']!=1 or s['invalidSkins']
                or any(abs(v)>.01 for v in s['rotation']) or not bits.stat().st_size
                or math.dist(s['origin'],[a+b for a,b in zip(base,delta)])>.08):
            raise ValueError('Stage placement or native round trip changed')
        measured = compare(p['template']['entries'],s['origin'],with_skin,p['ids'])
        # UE's embedded Python and the desktop Python can round a unit
        # quaternion dot product to 1 or the float just below 1. 2*acos
        # converts that one ULP to 0.000001708 degrees. Match exact IDs,
        # names, distances and appearance. Only allow that rounding in angle.
        recorded=s['comparison']
        def facts(comp):
            return {name:v for name,v in comp.items() if name not in ('pairs','maxDegrees')}
        if (facts(measured)!=facts(recorded) or measured['missing'] or measured['unexpected']
                or not math.isclose(measured['maxDegrees'],recorded['maxDegrees'],abs_tol=2e-6)
                or any(m[:3]!=r[:3] or not math.isclose(m[3],r[3],abs_tol=2e-6)
                       for m,r in zip(measured['pairs'],recorded['pairs'],strict=True))):
            raise ValueError(f'Readback differs in segment {k}')
        parent = None
        if s['snapped']:
            name = s['snapParent'].rsplit('.',1)[-1]
            parent=lookup[name]
            if parent not in membership or math.dist(s['parentLocation'],seen[parent]['location'])>.1:
                raise ValueError('Snap did not refer to a previously built structure')
        section.update(bytes=bits.stat().st_size,sha256=sha(bits))
        for i, name, *_ in measured['pairs']:
            if seen[i]['name']!=name or i in membership:
                raise ValueError('Stale or duplicate world actor')
            membership[i]=k
        steps.append(dict(title=title, anchor=anchor, parent=parent, offset=delta, count=len(p['ids']),
                          hint=HINTS[k-1], file=f'{k:02}-{SLUGS[k-1]}.template',
                          snapped=s['snapped'], sha256=section['sha256'], seconds=s['elapsed'],
                          skinned=measured['expectedSkins'], moves=len(s['moves'])))
    if set(membership)!=set(original):
        raise ValueError('Incomplete identity mapping')
    for i,e in original.items():
        a=seen[i]
        if (math.dist(a['location'],[e['loc'][k]+o for k,o in zip('xyz',base)])>.1
             or rotation_error(a['rotation'],[e['rot'][k] for k in ('roll','pitch','yaw')])>.05
             or (e['colors'] and e['colors'] != a['colors']) or a['cl']!=e['structure']):
            raise ValueError(f'Actor {i} changed in subsequent stages')
    if (any(proof[k] for k in ('flipDifferences','skinDifferences','variantDifferences','skinVariantDifferences',
            'cosmeticDifferences','paintDifferences')) or score['changedBare'] or score['correct']!=1947
            or score['decorMatches']!=293 or detail['all']['complete']!=1947 or detail['boxes']['complete']!=293
            or detail['all']['corner']['maximum']>.01 or proof['observedPaint']!=1624):
        raise ValueError('Record the failed checks before distributing this layout')
    metrics = dict(source=seq.STOCK,engine=scene['engine'],elapsed=round(scene['stop']-scene['start'],1),
        total=proof['built'],paint=proof['observedPaint'],maxPosition=proof['maxPosition'],
        maxAngle=proof['maxDegrees'],joins=score['joins'],individualVariantRequests=0,
        initialSkinCount=0,decorVariants=len({(e['cosmetic'],tuple(e['requested'])) for e in decor}),
        appearance=score,worldModel=detail,steps=steps,
        retainedBare=sum(a['skin']=='None' for a in actors),sha256={p:sha(folder/p) for p in
        ('scene.json','snapshot-native.json','job.json')})
    return metrics,proof,visual,model,membership


def save_tables(target, metrics, original, seen, membership, visual):
    target.mkdir(exist_ok=True,parents=True)
    byid={e['id']:e for e in visual}
    with (target/'九锤逐件记录.csv').open('w',encoding='utf-8-sig',newline='') as fp:
        writer=csv.writer(fp)
        writer.writerow(['原稿ID（从0开始）','第几锤','原结构','X厘米','Y厘米','Z厘米','要求系列','完工系列',
                         '要求变体','完工变体','工坊可见模型','实测可见模型','角点偏差厘米','原稿指定染色','实测染色'])
        for i,e in original.items():
            a=seen[i]
            v=byid.get(i)
            def models(tag):
                return ' | '.join(x.rsplit('/',1)[-1] for x in v[tag]) if v else ''
            writer.writerow([i,membership[i],e['structure'].split('.')[-1],*[e['loc'][k] for k in 'xyz'],
                    e['skinVariant'],a['cosmetic'],' '.join(e['skinData']['stringParams']),' '.join(a['strings']),
                    models('wanted'),models('observed'),round(v['delta']['corner'],8) if v else '',
                    ','.join(map(str,e['colors'])),','.join(map(str,a['colors']))])
    dump(target/'九锤核对摘要.json',metrics)


def create_zip(name, folder, wanted):
    """Select only the instructions and templates. Preserve originals and verify every byte."""
    tmp=name.with_suffix('.building')
    with zipfile.ZipFile(tmp,'w',compression=zipfile.ZIP_DEFLATED) as archive:
        for k in wanted:
            entry=zipfile.ZipInfo(k, (2026,12,24,0,0,0))
            archive.writestr(entry,(folder/k).read_bytes(),compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(tmp) as archive:
        if archive.namelist()!=wanted or any(archive.read(k)!=(folder/k).read_bytes() for k in wanted):
            raise IOError('Package readback failed')
    tmp.replace(name)
    return sha(name)


def site_guide(target, original, steps, membership, materials):
    def point(i):
        e=original[i]
        cls=e['structure'].split('.')[-1]
        if cls=='Floor_Stone_C':
            key, label='f','石制地基'
        elif cls in ('Wall_Stone_C','Greenhouse_Wall_C') or 'Door' in cls:
            key,label='w','石墙' if cls=='Wall_Stone_C' else '温室墙' if cls=='Greenhouse_Wall_C' else '门或门框'
        elif 'Pillar' in cls:
            key,label='p','石柱'
        elif 'DecorBox' in cls:
            key,label='b','装饰箱'
        elif 'Railing' in cls:
            key,label='r','栏杆'
        else:
            key,label='t','上层结构'
        return [*(round(e['loc'][k],2) for k in 'xyz'),membership[i],key,e['rot']['yaw'],label]

    data = dict(steps=steps,rows=[point(i) for i in range(len(original))])
    guide = (ROOT/'work/desktop/rose-positions.html').read_text('utf8')
    payload = json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    count = len(steps)
    if count < 1 or len(membership) != len(original) or any(len(m['per']) != count for m in materials):
        raise ValueError('对位图与分段清单不一致')
    numeral = {2: '两', 3: '三', 4: '四', 5: '五', 6: '六', 7: '七', 8: '八', 9: '九'}.get(count, str(count))
    guide = guide.replace('九锤', numeral+'锤').replace('九个施工阶段', numeral+'个施工阶段')
    (target/(numeral+'锤对位图.html')).write_text(guide.replace('__STAGE_MODEL__',payload),'utf8')
    with (target/'逐锤备料.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['游戏成品件']+[x['title'] for x in steps]+['总计','物品类名'])
        for m in materials:
            writer.writerow([m['name'],*m['per'],sum(m['per']),m['item']])


def build_pack(folder, target, job, metadata, source, membership, catalog):
    original=ids_of(source)
    record=read(folder/'scene.json')
    phase_data=record['stages']
    steps=metadata['steps']
    previous={m['item']:m for m in catalog['rose']['materials']}
    if set(previous)!={k for s in phase_data for k in s['materials']}:
        raise ValueError('Expected finished items changed')
    materials=[]
    for key,m in previous.items():
        used=[]
        for s in phase_data:
            row=s['materials'].get(key)
            n=row['before']-row['after'] if row else 0
            if row and n!=row['required']:
                raise ValueError('Unexpected item use '+key)
            used.append(n)
        if sum(used)!=m['total']:
            raise ValueError(key)
        materials.append(dict(name=m['name'],per=used,total=sum(used),item=key))
    target.mkdir(exist_ok=True,parents=True)
    names=[]
    for i,s in enumerate(steps,1):
        stage=phase_data[i-1]
        pose=seq.STEPS[i-1][3]
        pitch,yaw=pose[-2:] if pose else (-4.5,0)
        xyz,look=stage.get('aimSuccess',[stage['firstStand'],[0,pitch,yaw]])
        origin=phase_data[0]['origin']
        s['stand']=[round(v-o,2) for v,o in zip(xyz,origin)]
        s['pitch'],s['yaw']=look[-2:]
        src=folder/(f'{i:02}.template')
        dest=target/s['file']
        if dest.exists() and sha(dest)!=sha(src):
            raise FileExistsError('A different local template already exists')
        shutil.copyfile(src,dest)
        if sha(src)!=s['sha256'] or sha(dest)!=s['sha256']:
            raise ValueError(s['file'])
        names.append(s['file'])
    site_guide(target,original,steps,membership,materials)
    stage_list='\n'.join(f"{i:02}  {s['title']}　{s['count']} 件　{s['hint']}" for i,s in enumerate(steps,1))
    (target/'先读我.txt').write_text(f"""绯蔷宫 · 原版模板锤分系列施工

解压后双击「九锤对位图.html」，可离线查看每段的接缝和站位。各锤的成品件需求在「逐锤备料.csv」中。材料统计基于本次实际背包用量，不包含染料和外观模组。

本套 01 至 09 合计 2,148 件，与工坊原版「绯蔷宫 · 玫瑰花走廊」完全相同。九锤和原稿两锤是同一栋建筑的两种施工方式。请从空地开始，不能叠加使用。
请先复制备份已有同名模板。把九个 .template 作为独立模板导入游戏。模组为 Deluxe Dreamhouse（1375642），本机测试的文件版本为 9404233。请确认客户端、服务器和皮肤授权允许使用该模组。

1. 选取整片可建的平地，先放 01。其他各锤按顺序接到指定位置，放置前检查方向、落点与高差。各锤的原点不完全相同，请用吸附对位。若未对齐就取消预览，不要强行施工。
2. 每锤选择全部自动建造，保持自动染色，关闭施工时直接应用皮肤。不要让它在建造时先套上默认造型。
3. 每次自动建完，选择 APPLY SKINS（应用皮肤），仅选择 Template Skins（模板皮肤），再按 COMPLETE（完成）。等皮肤分批变化结束，再进入下一锤。直接完成会错过本锤的皮肤选择。
4. 如果没有模板皮肤选项，先检查模组是否可用。已套上错误默认造型的构件，事后再点一次不一定会恢复变体。

{stage_list}

实测范围为 Windows 本机 ARK DevKit 5.8 单机 TestMapArea，默认碰撞。9 次完工选择由测试工具操作游戏菜单，所有装饰箱的皮肤与变体由游戏自身应用，未调用工坊逐件补应用。该地图上的实测不能保证在不同地形、正式客户端、不同服务器和重登后仍得到相同结果。
""",'utf-8-sig')
    dump(target/'对位信息.json',dict(source=seq.STOCK,steps=steps,
         ids=[p['ids'] for p in job['parts']],units='cm',materials=materials))
    info=['先读我.txt','九锤对位图.html','逐锤备料.csv','对位信息.json']
    files=info+names
    (target/'SHA256.txt').write_text(''.join(sha(target/file)+'  '+file+'\n'for file in files),'utf8')
    package=target.parent/'绯蔷宫-九锤与对位图.zip'
    checksum=create_zip(package,target,files+['SHA256.txt'])
    return package,checksum,materials


def snaps(source, folder, out):
    import subprocess
    first=source/'content3'/'roses-9a'
    before=read(first/'scene.json')['stages'][-1]
    failures=sorted(q['index'] for q in before['issues'])
    if failures!=[1517,1519,1632,1634] or before['comparison']['matched']!=287:
        raise ValueError('Not the measured four-pillar stop')
    report_data=json.loads(subprocess.check_output(
        ['node',str(ROOT/'work/design/rose-check.mjs'),str(source/'content2/rose-native/job.json'),
         str(first/'job.json'),str(folder/'job.json')],cwd=ROOT))
    if ([a['id'] for a in report_data['original']['blocked']]!=failures or
            report_data['candidate']['blocked'] or report_data['tested']!=1408):
        raise ValueError('Geometry dependency results changed')
    evidence=read(source/'content3/nine7-pending.json')
    report_data['failedTrial']=dict(built=before['comparison']['matched'],total=before['count'],
            reason=evidence['reason'],eligible=evidence['eligible'],id=failures,
            remaining=evidence['materials']['PrimalItemStructure_StonePillar_C']['after'])
    world=read(folder/'final-links.json')
    linked={r['id']:r for r in world['pieces']}
    if world['observed']!=2148:
        raise ValueError('The final snap sample was taken in an incomplete world')
    for old in report_data['original']['blocked']:
        i=old['id']
        if (len(old['matches'])!=1 or i not in linked[old['matches'][0]]['links'] or
                abs((linked[i]['rotation'][-1]-old['required']+180)%360-180)>.01):
            raise ValueError('Final snap links disagree with the stock geometry')
    report_data['completedTrial']=world
    dump(out/'四根半柱吸附核对.json',report_data)


def deliver(source, folder, out, frames, install, replay=None, preview=None):
    samples=measure_samples(source,out)
    if install and out!=OUT:
        raise ValueError('Only install from the fixed local report path')
    reference=source_reference(source,preview)
    metrics,proof,visual,refs,order=inspect_trial(source,folder,reference)
    original=read(source/'content2/rose-native/job.json')
    inputs=read(folder/'job.json')
    actors={s['id']:s for s in read(folder/'snapshot-native.json')}
    for stable in (folder/'snapshot-stable.json',folder/'snapshot-last.json'):
        if not stable.exists():
            continue
        later=read(stable)
        keep=('cl','location','rotation','skin','mod','cosmetic','kind','strings','floats','extras','colors')
        def geometry(x):
            return [(a['asset'],a['world']) for a in x['visible']]
        if (len(later)!=len(actors) or any(any(x[k]!=actors[x['id']][k] for k in keep)
                or geometry(x)!=geometry(actors[x['id']]) for x in later)):
            raise ValueError('Differences after the first snapshot')
        span=int(stable.stat().st_mtime-(folder/'snapshot-native.json').stat().st_mtime)
        metrics.setdefault('snapshotChecks',[]).append(dict(seconds=span,sha256=sha(stable)))
        metrics['stableWorldSeconds']=max(span,metrics.get('stableWorldSeconds',0))
    lamps=read(folder/'final-lights.json')
    components={int(i):l for i,l in lamps.items() if l['real'] or l['particles']}
    if (len(lamps)!=293 or len(components)!=25 or any(
            actors[i]['strings']!=l['params'] or actors[i]['cosmetic']!=l['skin']
            for i,l in components.items())):
        raise ValueError('Changed lighting sample')
    metrics['boxLights']=components
    catalog=read(EXAMPLES/'index.json')
    target=out.parent/NATIVE.name
    package,check,materials=build_pack(folder,target,inputs,metrics,original,order,catalog)
    if package.stat().st_size>4*1024**2:
        raise ValueError('Unexpectedly large archive')
    sequence=dict(summary=proof,steps=metrics['steps'],materials=materials,zipSha256=check)
    snaps(source,folder,out)
    cameras=read(folder/'camera-sequence.json')
    poses=read((preview or source/'preview211')/'shots.json')
    if cameras['status']!='done' or len(cameras['records'])!=9:
        raise ValueError('Missing aligned views')
    base=proof['stages'][0]['origin']
    for c,pose in zip(cameras['records'],poses,strict=True):
        name,eye,aim,hfov=pose[:4]
        if (c['name']!=name or c['relativeEye']!=eye or c['aim']!=aim or abs(c['fov']-hfov)>.02
                or math.dist(c['eye'],[a+b for a,b in zip(eye,base)])>.1):
            raise ValueError('Unexpected camera position or field of view')
    metrics['cameras']=cameras['records']
    stages=read(folder/'scene.json')['stages']
    metrics['relocations']=[dict(stage=i,at=x['built'],offset=x['offset'],
        eligibleIds=[s['ids'][s['order'][k]] for k in x['eligible']])
        for i,s in enumerate(stages,1) for x in s.get('moves',[])]
    ui=out/'对位实拍'
    ui.mkdir(exist_ok=True)
    for i,step in enumerate(metrics['steps'],1):
        label='aim' if i>1 else 'ready'
        src=folder/f'{i:02}-{label}00000.png'
        dest=ui/f'{i:02}.png'
        if not dest.is_file() or sha(src)!=sha(dest):
            shutil.copyfile(src,dest)
        if sha(src)!=sha(dest):
            raise IOError(dest)
        step['screen']=dest.relative_to(out).as_posix()
    for n,p in enumerate(frames,1):
        src=folder/f'sequence-{n}-00000.png'
        photo(src,out/'照片'/f'sequence-{n:02}.png')
        p['sequence']=luminance(src)
    metrics['photos']=[dict(name=f['name'],native=f['sequence'],preview=f['preview']) for f in frames]
    metrics['packageSha256']=check
    if replay:
        follow,other,_,_,_=inspect_trial(source,replay,reference)
        worker=read(replay/'worker.json')
        ui=read(replay/'summary.json')
        if (not worker['editorExited'] or not worker['configUnchanged'] or worker['warnings']
                or not worker.get('roseSequence') or not worker.get('done') or not ui.get('verified')
                or ui.get('finishSkins')!=follow['appearance'] or
                any(a['sha256']!=b['sha256'] for a,b in zip(metrics['steps'],follow['steps']))):
            raise ValueError('Independent workshop replay incomplete or changed')
        follow.update(templatesIdentical=True,settingsUnchanged=worker['configUnchanged'],
                      editorExited=worker['editorExited'],mod=worker.get('cosmetics'))
        dump(out/'工坊九锤复测.json',follow)
    save_tables(out,metrics,ids_of(original),actors,order,visual)
    if install:
        dump(EXAMPLES/'rose-models.json',refs)
        shutil.copyfile(package,EXAMPLES/'RoseFinish.zip')
        photo(out/'照片'/'sequence-02.png',EXAMPLES/'rose-sequence.png')
        for n,frame in enumerate(frames,1):
            layer=dict(**frame['sequence'],sha256=sha(out/'照片'/f'sequence-{n:02}.png'))
            catalog['rose']['cameras'][n-1]['sequence']=layer
        catalog['rose']['sequence']=sequence
        dump(EXAMPLES/'index.json',catalog)
    return dict(metrics=metrics,visual={e['id']:e for e in visual},order=order,
                replay=bool(replay),samples=samples)
