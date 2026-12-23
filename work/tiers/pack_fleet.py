"""Publish checked copies only. Author archives and prior private projects stay intact."""
import csv,hashlib,json,zipfile,zlib,io,re
from pathlib import Path
from collections import defaultdict,Counter
from contextlib import ExitStack
project=Path(__file__).resolve().parents[1]
base=project/'output/fleet'
outputs=project.parent/'outputs'
out=outputs/'Wikily-Construction'
out.mkdir(exist_ok=True)
def load(path):return json.loads(path.read_text('utf-8'))
def sha(b):return hashlib.sha256(b).hexdigest()
index=project/'tiers/fleet-index.json'
assert load(base/'published.json')['manifest']==sha(index.read_bytes())
pressure=load(base/'pressure.json')
db=load(index);lib=load(project/'tiers/eligible.json');stats=db['stats']
by_id={w['id']:w for w in lib['items']}
assert len(by_id)==lib['stats']['works']
parts={f['hash']:f for w in lib['items'] for f in w['files']}
stocks=base/'stocks'
dest={'all':'Wikily-Construction','adjusted':'Wikily-Adjusted'}
files={k:[] for k in dest}
seen=set()
def safe(v):
    if isinstance(v,str) and re.match(r'^[\s\x00-\x1f]*[=+@-]',v):return "'"+v
    return v
def add_csv(folder,name,rows):
    with (folder/name).open('w',encoding='utf-8-sig',newline='') as handle:
        w=csv.writer(handle)
        for row in rows:w.writerow([safe(x) for x in row])
def make(k,header):
    tables[k]=[header.split('|')]
def tostr(seq):return ' '.join('#'+str(x) for x in seq)
def rf(v):return {'hit':'命中','clear':'未命中','unknown':'缺少依据','filtered':'规则过滤','pending':'未排入'}.get(v,v)
def how(x):return '消除' if x else '保留命中'
def yn(x):return '是' if x else '否'
def example(p):
    return ' / '.join('#'+str(x['id'])+' 第'+str(x['part'])+'份 '+str(x['i'])+'-'+str(x['j'])+(' 基础' if x['bare'] else ' 含皮肤') for x in p['examples'])
def aliases(h):
    return ' / '.join('#'+str(k)+'-'+str(p) for k,p in db['aliases'][h])
def choose(r):return r.get('fix',{}).get('mode')
def adjusted(r):return choose(r) in ('full','phase')
def mode(r):return {'full':'整份调序','phase':'分段后装','limit':'超长分段'}.get(choose(r),'保留原序' if r['swaps'] else '保持原件')
def which(r):
    if r['fresh']:return '常规新增'
    if r['ground']:return '仅假设底柱接地'
    if r['potential']:return '未排入构件存在接触'
    if not r['swaps']:return '无构件换材'
    return '未见新增放置命中'
def shape(r):return r.get('fix',{}).get('delay',[])
def did(r):return r.get('fix',{}).get('moved',0)
def mkpath(w,no,r,suffix):
    slot=list(db['tiers']).index(r['target'])+1
    return f"{slot:02d}-{r['target']}/Wikily-{w}-{no}-{r['id']}{suffix}"
def rowFor(h,code):
    return next(x for x in db['files'][h]['rows'] if x['id']==code)
def decompress(f,chunk):
    d=chunk[f['pos']:f['pos']+f['len']]
    b=d if f['z'] else zlib.decompress(d,-15)
    assert sha(b)==f['sha'] and len(b)==f['bytes']
    return b
def getdata(h):
    record=load(stocks/(h+'.json'));blob=(stocks/(h+'.bin')).read_bytes()
    assert sha(blob)==record['sha']
    return record['files'],blob
tables={}
first='作品ID|第几份|作品名|作者|模式|材质|原作文件SHA256'
head=first+'|默认施工文件|导出SHA256|原构件数|实际换件|已是目标材质|无安全同型|保护温室|普通固定件|处理|新增类型|默认结果|常规新增对数|常规剩余对数|预排序新增|原文件顺序新增|接地假设新增|接地假设剩余|未排入构件接触|新增静态相交|减少静态相交|原有待排|换材后待排|新增待排|原有命中_预排序|支撑或吸附数据缺口_件|碰撞数据缺口_件|静态交叉样本对数|改排索引数|后装件数|前件变化数|批次变化数|压力情景待排增量_预排序|压力情景待排增量_原文件顺序|压力情景待排增量_接地|补充说明'
for k in ['Versions','Adjusted','Remaining']:make(k,head)
make('Placement-Impact','同源作品及份号|材质|默认版本|压力情景|调序后剩余命中|此情景原有待排|假设拦截后待排|直接受阻件数|连带待排件数|原先未排入后恢复|直接受阻原编号|连带待排原编号|同批实放受阻原编号|导出SHA256')
make('Contacts','同源作品及份号|材质|先建件原ID|先建件|后建件原ID|后建件|预排序|文件顺序|底柱接地假设|反向检测|放置点命中|扫掠命中|涉及不完整规则|新增静态相交|其他原作数量|其中原始无皮肤|示例|处理|备注|原作文件SHA256')
make('Static-Pairs','同源作品及份号|材质|构件A|名称A|构件B|名称B|深度cm|几何关系|预排序放置检测|过滤或检测标识|含新增放置命中|其他原作数量|其中原始无皮肤|示例|原作文件SHA256')
make('Unscheduled','同源作品及份号|材质|构件A|名称A|构件B|名称B|假定先建至后建|反向检测|其他原作数量|示例|原作文件SHA256')
make('Sequence','同源作品及份号|材质|默认施工动作|原编号|施工段|段内编号|构件名称|参照原编号|参照构件|连接|参照阶段|原作文件SHA256')
make('Proof','同源作品及份号|材质|方案|检测次序|调序前全屋命中|调序后全屋命中|调序前后相同待排数量|调序后未知|调序后批次|消除的全屋命中_含既有|调序前换材SHA256|导出SHA256|原作文件SHA256')
left_by_work=defaultdict(list)
proof_names={'main':'预排序','saved':'文件顺序','ground':'接地假设+预排序','groundFile':'接地假设+文件顺序'}
combo_stats=Counter()
if __name__!='__main__':raise SystemExit('Run from work/')
last=None
for line in (base/'details.jsonl').open(encoding='utf-8'):
    d=json.loads(line);h=d['hash'];r=rowFor(h,d['id']);raw=d['raw'];f=parts[h]
    if last!=h:
        records,chunk=getdata(h);last=h
    asset=records[r['id']]
    assert asset['suffix']==d['suffix']
    assert (h,d['id']) not in seen
    seen.add((h,d['id']))
    shared=aliases(h);common=[shared,r['target']]
    for i,no in db['aliases'][h]:
        w=by_id[i];path=mkpath(i,no,r,d['suffix'])
        files['all'].append((h,r['id'],path,asset['sha']))
        if adjusted(r):files['adjusted'].append(files['all'][-1])
        row=[i,no,w['title'],w['by'],w['mode'],r['target'],h,path,asset['sha'],f['n'],r['swaps'],raw['same'],r['skipped'],f['green'],f['other'],mode(r),which(r),d['status'],r['fresh'],r['left'],r['main'],r['saved'],r['ground'],r['groundLeft'],r['potential'],r['add'],r['removed'],raw['main']['basePending'],r['pending'],len(raw['main']['wait']),r['old'],r['unknown'],r['missing'],sum(bool(p.get('static') and p['files']) for p in d['contacts']),did(r),len(shape(r)),raw['changes']['parent'],raw['changes']['phase']]+[len(d['stress'].get(k,{}).get('pending',[])) for k in ['main','saved','ground']]+[r.get('note','')]
        tables['Versions'].append(row)
        if adjusted(r):tables['Adjusted'].append(row)
        if r['left'] or r['groundLeft']:tables['Remaining'].append(row)
        if r['left']:left_by_work[(int(i),no)].append(r)
    for p in d['contacts']:
        info=common+[p['i'],p['name'][0],p['j'],p['name'][1]]
        if p.get('static'):
            tables['Static-Pairs'].append(info+[p['depth'],p['static'],rf(p['placement']),p['reason'],yn(p.get('fresh')),p['files'],p['bare'],example(p),h])
        if p.get('potential'):
            tables['Unscheduled'].append(info+[' / '.join(str(v['first'])+' → '+str(v['last']) for v in p['potential']),' / '.join(rf(v['reverse']) for v in p['potential']),p['files'],example(p),h])
        if p.get('fresh'):
            c=next(v for v in r['contacts'] if {v['first'],v['last']}=={p['i'],p['j']})
            hits=[x for k in c['paths'] for x in raw[k]['fresh'] if x['first']==c['first'] and x['last']==c['last']]
            assert hits
            a,b=c['names']
            if c['paths'].get('main') is False or c['paths'].get('saved') is False:combo_stats[c['reverse']]+=1
            tables['Contacts'].append(common+[c['first'],a,c['last'],b]+[how(c['paths'][k]) if k in c['paths'] else '' for k in ['main','saved','ground']]+[rf(c['reverse']),max(v['points'] for v in hits),max(v['sweeps'] for v in hits),yn(any(v['uncertain'] for v in hits)),yn(p.get('static')),p['files'],p['bare'],example(p),mode(r),r.get('note','') if not all(c['paths'].values()) else '',h])
    if r['left'] or r['groundLeft']:
        impact=pressure[h+'-'+r['id']]
        assert asset['sha']==impact['sha']
        for k,test in impact['scenarios'].items():
            direct=[v['source'] for v in test['added'] if v['blocker'] is not None]
            indirect=[v['source'] for v in test['added'] if v['blocker'] is None]
            commit=[v['source'] for v in test['added'] if v['batch']]
            assert test['hits']==sum(p['paths'].get(k) is False for p in r['contacts'])
            assert test['total']==test['base']+len(direct)+len(indirect)-len(test['lost'])
            tables['Placement-Impact'].append(common+[mode(r),proof_names[k],test['hits'],test['base'],test['total'],len(direct),len(indirect),tostr(test['lost']),tostr(direct),tostr(indirect),tostr(commit),asset['sha']])
    if adjusted(r):
        fix=r['fix']
        for k,x in d['selection']['proof'].items():
            tables['Proof'].append(common+[mode(r),proof_names[k],x['before'],x['after'],x['pending'],x['unknown'],x['batches'],' '.join(x['removed']),r['sha'],asset['sha'],h])
        order=list(range(f['n']))
        for destIndex,start,length in (fix.get('edits') or fix.get('frontEdits') or []):order[destIndex:destIndex+length]=range(start,start+length)
        assert sorted(order)==list(range(f['n']))
        for j,item in enumerate(order):
            if j!=item and item not in shape(r):
                pos=j-sum(k in shape(r) for k in order[:j])
                tables['Sequence'].append(common+['调序',item,1,pos,'','','','','',h])
        for a in fix.get('anchors',[]):
            tables['Sequence'].append(common+['后装',a['i'],2,fix['delay'].index(a['i']),a['label'],a['j'],a['parent'],a['name'],2 if a.get('later') else 1,h])
assert len(seen)==stats['runs']
for k,v in [('Versions','parts'),('Contacts','contacts'),('Unscheduled','potentialPairs'),('Static-Pairs','added'),('Adjusted','fixedAliases')]:assert len(tables[k])==1+stats[v],k
for k,rows in tables.items():
    assert all(len(x)==len(rows[0]) for x in rows),k
    add_csv(out,k+'.csv',rows)
def num(x):return f'{x:,}'
s=stats
impact_text=''
for k in ('main','saved','ground'):
    cases=[v['scenarios'][k] for v in pressure.values() if k in v['scenarios']]
    impact_text+=f"| {proof_names[k]} | {len(cases)} | {sum(x['direct'] for x in cases)} | {sum(x['downstream'] for x in cases)} | {max(len(x['added']) for x in cases)} |\n"
assert len(pressure)==stats['affected']
overview=f"""# 方舟建筑工坊 · Wikily 六材质施工版

以 {lib['date']} 的本机示例库为准。目录内还有 4 个只有介绍、没有可读模板数据的作品。#2642 缓存记录为文件链接失效，#625、#2702 和 #2748 未提供模板。不以同名作品代替。

覆盖 {num(lib['stats']['works'])} 个作品、{num(lib['stats']['templates'])} 份作者文件。相同文件只计算一次，共 {num(lib['stats']['read'])} 份不同内容和 {num(s['runs'])} 个材质组合。按原作编号发放 {num(s['parts'])} 份默认版本，包含同源作品和无可换件的情况。未运行游戏。

## 直接使用

- 每个作品、份号和目标材质只有一个默认输出。查找 Wikily-作品编号-份号-材质。Versions.csv 给出标题、作者、文件位置和实际替换件数。可从工坊示例库右侧选择施工版材质，点击「编辑此版」进入三维预览。独立多材质预览中的「施工版」可筛选全库。
- 普通 JSON 直接作为模板锤数据。Ordered 已调整施工顺序，自动更新了对位索引。未改动摆放坐标、朝向或尺寸。作者文件仍单独保存。
- Stages.zip 先解压。第一步使用 01-base.json，第二步按相同的原点和方向使用 02-part.json。两段互不重复。不要把 alignment.json 当成模板锤文件。游戏若重新确定中心，使用包内的对位补件表。分段包可在工坊重组成完整工程。
- Ground 表示只有在假设底柱能落地时才出现新增命中。Residual 标识已采用保守顺序后仍有检测命中的版本。所有文件均是默认交付版，无需再挑选修复分支。
- Split 是原作 #4294967343 超过单份 2,000 件的六个版本。按可排入的 1,203 件和原有未排入的 872 件拆开保存。此拆分仅用于文件容量管理，不表示第二段具备施工前提。
- 对相同的原文件逐一换材，普通构件采用基础外观。温室原件 {num(lib['stats']['protected'])} 件，含原有外观的 {num(lib['stats']['protectedSkins'])} 件，全部逐字段保留。其他设施、无同型或不满足吸附约束的部件保留原件。整份调序固定温室索引。分段中的温室都留在第一段，段内索引按完整映射更新。

## 离线结论

常规新增按 DevKit 预排序和模板文件顺序两种推演去重，分别涉及 {s['main']} 和 {s['saved']} 个版本。合并后涉及 {s['fresh']} 个版本，共 {s['regularPairs']} 对。全部采用默认施工方案后剩 {s['leftPairs']} 对，减少 {s['regularPairs']-s['leftPairs']} 对。

| 材质 | 实际换材版本 | 出现常规新增 | 新增全消除 | 仍有新增 | 常规命中对数变化 | 仅柱脚接地时出现 |
|---|---:|---:|---:|---:|---:|---:|
"""
for k,x in db['tiers'].items():
    overview+=f"| {k} | {x['changed']} | {x['fresh']} | {x['normalDone']} | {x['left']} | {x['regularPairs']} → {x['leftPairs']} | {x['groundOnly']} |\n"
overview+=f"""
- 常规情景有 {s['regularFixed']} 个版本采用调整，其中 {s['regularFull']} 个整份调序、{s['regularPhase']} 个分段。{s['normalDone']} 个版本消除了全部常规新增，{s['normalPartial']} 个消除一部分，{s['normalHeld']} 个原序保留。
- 另外 {s['groundOnly']} 个版本只在假设底柱接地时触发，其中 {s['groundOnly']-s['siteOnlyLeft']} 个通过调序消除，{s['siteOnlyLeft']} 个保留提示。接地推演合计覆盖 {s['ground']} 个有新增的版本，其中 {s['ground']-s['groundOnly']} 个与常规情景重合。避免把两组直接相加。
- 所有情景共交付 {s['fixed']} 个有调序的去重版本，{s['full']} 个整份、{s['phase']} 个分段。换材前后未新增支撑降级或待排编号。调序前后已排与未排入的构件集合不变，没有用新增的未知关系替换已知命中。所有自动方案都已重新读取导出文件并重算。
- 原作中的支撑、吸附和放置限制仍适用。{num(s['pending'])} 个组合在常规推演中本就包含排不进去的构件。对无法确定顺序的部分单独比对，在 {s['potential']} 个组合中发现 {s['potentialPairs']} 对假定方向的接触，未将其算为实际施工命中。
- {num(s['added'])} 对换材新增静态相交中，有 {num(s['witness'])} 对能在其他不同的原作文件中找到同类、同翻面与近似相对姿态的构件。已排程的三种情景合并后有 {s['contacts']} 对新增放置命中，其中 {s['contactWitness']} 对在其他作品有相同组合。原作记录说明曾有这种摆法，不能证明模板锤能够自动复建。
- 压力情景只施加换材新增放置命中作为假定拦截，会在同一批实放时再检查一次。表中的待排增量是模拟结果。实际地形、底柱落点、动态碰撞、服务器规则和现场障碍仍会影响施工。

## 使用最终导出文件模拟拦截

把余下的每个新增放置命中都视作拦截，保留正常的先行依赖、同批检查和候选重试。分段文件按导出的顺序执行，只有前一段已排入的构件可被后装件用作支撑。以下各行是互相独立的情景。同一版本可以出现在多行，不能累加。

| 推演 | 有残余命中的版本 | 直接受阻件数合计 | 连带受阻件数合计 | 单版最多新增待排件 |
|---|---:|---:|---:|---:|
{impact_text}
在 DevKit 预排序下，剩余信号集中在 #814 第 2 份木制与石制、#1356 石制、#2280 石制。此次推演没有产生额外的连带待排。它只检查新增接触造成的依赖影响，无法排除服务器遇到单件放置失败就停止整个任务的情况。

## 常规情景仍有命中的作品

| 原作与份号 | 材质及剩余对数 | 所采用的处理 |
|---|---|---|
"""
for (i,j),cases in sorted(left_by_work.items()):
    title=by_id[str(i)]['title'].replace('|','·').replace('\n',' ')
    overview+=f"| #{i} · 第{j}份 {title} | "+'、'.join(x['target']+' '+str(x['left']) for x in cases)+' | '+cases[0]['note']+' |\n'
overview+=f"""
常规剩余的 {s['leftPairs']} 对中，{combo_stats['hit']} 对在两个方向都命中，{combo_stats['filtered']} 对壁挂需要已建的栏杆作依托，另 {combo_stats['unknown']} 对倒置件没有可靠的反向检测依据。保留这些构件及其依赖。\n
## 随附明细

- Versions.csv 按原作编号展开所有版本。Adjusted.csv 列出采用自动调序的版本。Remaining.csv 仅列有残余信号的默认版本，包括接地假设。
- Placement-Impact.csv 列出最终版各情景下直接与连带待排的原编号。Versions.csv 的压力情景列为调序前基线。
- Contacts.csv 记录换材新增的放置方向、消除状态和独立原作样本。Static-Pairs.csv 只记录新增静态相交。Unscheduled.csv 记录缺少施工顺序的接触。
- Sequence.csv 可追溯重排和后装构件。Proof.csv 对比每种顺序下整栋的放置命中，包含原先就存在的命中，因此不等于新增对数。构件编号从 0 算起，作品第几份从 1 算起。
- 规则数据来自本机 DevKit 的构件类别、真实吸附点、碰撞体和放置规则。检测包含点和扫掠，并对过滤、已有命中、缺失数据与方向变化分别处理。跨作品匹配按类、翻面、变体、相对位置和旋转比对。没有把游戏外推演当作服务器验收。
"""
(out/'说明.md').write_text(overview,'utf-8')
(out/'Summary.json').write_text(json.dumps({'library':lib['date'],'inputs':db['version'],'stats':stats,'tiers':db['tiers'],'worksWithResidual':len(left_by_work),'residualReverse':dict(combo_stats)},ensure_ascii=False,indent=2),'utf-8')
with ExitStack() as ctx:
    zips={k:ctx.enter_context(zipfile.ZipFile(outputs/(name+'.zip.tmp'),'w',compression=zipfile.ZIP_DEFLATED,compresslevel=5)) for k,name in dest.items()}
    for k,z in zips.items():
        z.write(out/'说明.md','说明.md')
        for name in tables:
            if k=='adjusted' and name not in ('Adjusted','Sequence','Proof'):continue
            z.write(out/(name+'.csv'),name+'.csv')
        z.write(out/'Summary.json','Summary.json')
        if k=='adjusted':
            z.writestr('本包范围.txt','\ufeff只含已自动调整的版本。各材质目录与完整包一致。按 Adjusted.csv 查编号。说明.md 内的汇总数字按全库统计。')
    adjusted_names={a[2] for a in files['adjusted']}
    last=None
    for h,code,path,expected in files['all']:
        if last!=h:
            records,chunk=getdata(h);last=h
        asset=records[code];b=decompress(asset,chunk)
        assert sha(b)==expected
        modezip=zipfile.ZIP_STORED if asset['z'] else zipfile.ZIP_DEFLATED
        zips['all'].writestr(path,b,compress_type=modezip)
        if path in adjusted_names:zips['adjusted'].writestr(path,b,compress_type=modezip)
for k,key in dest.items():
    file=outputs/(key+'.zip.tmp')
    count=0
    with zipfile.ZipFile(file) as z:
        assert len(z.namelist())==len(set(z.namelist()))
        assert len(files[k])==(stats['parts'] if k=='all' else stats['fixedAliases'])
        for h,code,path,expected in files[k]:
            b=z.read(path)
            assert sha(b)==expected
            if path.endswith('.zip'):
                with zipfile.ZipFile(io.BytesIO(b)) as sub:
                    assert sub.testzip() is None
                    plan=json.loads(sub.read('alignment.json'))
                    assert plan['entryCount']==parts[h]['n']
                    assert sorted(i for t in plan['stages'] for i in t['ids'])==list(range(parts[h]['n']))
                    assert all(0<len(t['ids'])<=2000 for t in plan['stages'])
                    assert len(plan['stages'])==2
            count+=1
        assert z.testzip() is None
    file.replace(outputs/(key+'.zip'))
    print(key,count,'deliverables verified', (outputs/(key+'.zip')).stat().st_size,flush=True)
print('Regular residual by reverse direction',combo_stats, 'works',len(left_by_work))
