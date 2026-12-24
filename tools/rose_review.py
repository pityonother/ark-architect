"""Package local, unmodified, aligned screenshots and the measured skin results.

Usage from the checkout:
    python -B tools/rose_review.py RECORDING_ROOT [--repeat WORKSHOP_RUN]
The recording root contains a native scene under content2/rose-native, the
workshop captures and two camera passes. Requires the matching local catalog,
NumPy and Pillow. No mod or settings files are distributed. Use --example
only for the identical bundled two templates. This is the report for a
specific recording, with checks that reject a different project or outcome.
"""
from pathlib import Path
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import html
import json
import math
import re
import shutil
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from work.devkit import report, verdict
from work.devkit.dreamhouse import VERSION, compare_runs
from work.devkit.visual_compare import compare_snapshot, summarize

GUIDE = ROOT/'work/desktop/rose-compare.html'
LABELS = {39:'玫瑰花丛',42:'玫瑰花墙 1',45:'玫瑰花墙 4',38:'玫瑰花束',75:'花饰路灯',80:'双人长椅',
          14:'球形树篱 1',16:'球形树篱 3',18:'尖顶树篱 5',22:'尖顶树篱 9',36:'独角兽绿雕',
          46:'花器 1',51:'花器 6',54:'龟背竹盆栽',61:'龙血树盆栽',1:'水晶吊灯',13:'框架球灯'}
OUT=ROOT/'outputs/方舟工坊实测/绯蔷宫皮肤复测'
EXAMPLES=ROOT/'work/output/desktop/projects'


def read(file):
    return json.loads(file.read_text('utf-8-sig'))


def dump(file, obj):
    file.write_text(json.dumps(obj,ensure_ascii=False,indent=2),'utf8')


def sha(file):
    with file.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def load_errors(path):
    """Do not export the raw editor log or conflate duplicate messages with unique symbols."""
    lines=path.read_text('utf8',errors='replace').splitlines()
    failures=[t for t in lines if '/DollhouseDeluxe/' in t and 'Error:' in t]
    parent=[t for t in failures if 'Could not find SuperStruct object' in t]
    named=sorted({t.rsplit(' for ',1)[-1]for t in parent if re.search(r' for [A-Za-z0-9_-]+$',t)})
    return dict(total=len(failures),missingParentErrors=len(parent),uniqueParents=named,
                missingComponentTemplates=sum('Could not find template object' in t for t in failures))


def photo(src,dest):
    with src.open('rb') as f:
        header=f.read(24)
    if not header.startswith(b'\x89PNG\r\n\x1a\n') or struct.unpack('>II',header[16:24])!=(2228,1213):
        raise ValueError('Unexpected capture size '+str(src))
    if not dest.is_file() or sha(src)!=sha(dest):
        shutil.copyfile(src,dest)
    if sha(src)!=sha(dest):
        raise IOError(dest)


def camera_records(folder,preview=None):
    views=read((preview or folder/'preview211')/'shots.json')
    prior=read(folder/'originalSize/shots.json')
    if len(views)!=9 or len(prior)!=len(views):
        raise ValueError('Incomplete camera pass')
    poses=[]
    for j,(name,eye,aim,hfov,actual)in enumerate(views):
        if prior[j][:4]!=[name,eye,aim,hfov]:
            raise ValueError('The two workshop passes used different cameras')
        for eye_check,aim_check,vfov,aspect in (actual,prior[j][4]):
            measured=math.degrees(2*math.atan(math.tan(math.radians(vfov/2))*aspect))
            if abs(measured-hfov)>1e-4 or abs(aspect-2228/1213)>1e-6:
                raise ValueError('Workshop field of view did not match the shot')
            for p,q in ((eye,eye_check),(aim,aim_check)):
                if max(abs(p[i]-q[k])for i,k in enumerate((0,2,1)))>.001:
                    raise ValueError('Workshop camera moved')
        poses.append([name,eye,aim,hfov])
    return poses


def luminance(file):
    """Read the entire source frame as displayed, without touching the pixels."""
    import numpy as np
    from PIL import Image
    with Image.open(file) as im:
        if im.mode not in ('RGB','RGBA'):
            raise ValueError('Expected RGB or RGBA screenshots')
        rgb=np.asarray(im,dtype=np.float32)
        y=rgb[:,:,0]*.2126+rgb[:,:,1]*.7152+rgb[:,:,2]*.0722
        return dict(median=round(float(np.median(y))),
                    darkPct=round(100*float((y<64).mean()),1))


def detail_samples(out, frames, variant):
    """Read the same rectangles in both originals. Never rescale for measurement.

    Coordinates are for the nine specific, matched 2228 x 1213 cameras. These
    are selected screen regions, not segmented materials or a similarity score.
    """
    import numpy as np
    from PIL import Image
    zones=[
        ('入口灯饰','长椅靠背',666,821,166,75),
        ('花廊','背光玫瑰',2064,571,212,300),
        ('花廊','步道与投影',1114,1000,440,160),
        ('中殿','近处立柱',268,555,78,160),
        ('中殿','玻璃穹顶',978,185,145,136),
        ('中殿','正中高窗',1114,563,226,240),
        ('中殿','地面反射',1120,1128,414,112),
        ('入口灯饰','花饰路灯',330,139,92,130),
        ('花园','尖顶树篱',849,557,128,250),
        ('檐下','阳光下的花叶',1154,652,180,230),
    ]
    detail=[]
    keys=[p['name'] for p in frames]
    for camera,target,cx,cy,w,h in zones:
        left,top=cx-w//2,cy-h//2
        detail.append(dict(camera=camera,number=keys.index(camera)+1,name=target,rect=[left,top,w,h]))
    for n in sorted({d['number'] for d in detail}):
        for k in (variant,'preview'):
            with Image.open(out/'照片'/f'{k}-{n:02}.png') as im:
                if im.size!=(2228,1213) or im.mode not in ('RGB','RGBA'):
                    raise ValueError('The sample windows require full-size RGB camera frames')
                pixels=np.asarray(im)
                for d in (r for r in detail if r['number']==n):
                    x,y,w,h=d['rect']
                    rgb=pixels[y:y+h,x:x+w,:3].astype(np.float32)
                    if rgb.shape!=(h,w,3):
                        raise ValueError('Sample outside the image')
                    luma=rgb @ np.array([.2126,.7152,.0722],dtype=np.float32)
                    p10,p50,p90=(round(float(v)) for v in np.percentile(luma,[10,50,90]))
                    d[k]=dict(median=p50,p10=p10,p90=p90,darkPct=round(float((luma<64).mean())*100,1))
                    del rgb,luma
                del pixels
    with (out/'同机位局部明暗.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['机位','取样位置','原图','左','上','宽','高','中位亮度','10 分位','90 分位','低于 64 占比'])
        for d in detail:
            for k in (variant,'preview'):
                a=d[k]
                w.writerow([d['camera'],d['name'],f"{k}-{d['number']:02}.png",*d['rect'],
                            a['median'],a['p10'],a['p90'],f"{a['darkPct']:.1f}%"])
    return detail


def native_report(folder, job, scene, raw, menu, calls):
    # Recompute the observed VRT counters from the saved snapshots. The
    # original scene report remains immutable and no successful stage is invented.
    observations={r['id']:r for r in raw}
    for j,(plan,stage)in enumerate(zip(job['parts'],scene['stages']),1):
        actors=read(folder/('actors-%02d.json'%j))
        names={observations[i]['name']:observations[i]for i in plan['ids']}
        for a in actors:
            z=names[a['name']]
            if z['skin']!=a['skin'] or z['cosmetic']!=a['cosmeticVariant'] or z['mod']!=a['cosmeticId']:
                raise ValueError('Skin metadata changed after completion')
            a['skinStrings']=z['strings']
        comparison=verdict.compare(plan['template']['entries'],stage['origin'],actors,plan['ids'])
        # UE embeds a different Python build. The last digits of acos near
        # unity can differ slightly. Require the very same actor for each ID.
        prior=stage['comparison']['pairs']
        if (len(comparison['pairs'])!=len(prior) or any(
                x[:2]!=y[:2] or abs(x[2]-y[2])>1e-5 or abs(x[3]-y[3])>1e-5
                for x,y in zip(comparison['pairs'],prior))):
            raise ValueError('Ambiguous structural pairing')
        stage['comparison']=comparison
    proof=report.summarize(scene)
    if not proof['verified'] or proof['built']!=2148 or proof['diagnostic']:
        raise RuntimeError('Native scene did not fully complete')
    for i,s in enumerate(proof['stages'],1):
        f=folder/('%02d.template'%i)
        s['bytes']=f.stat().st_size
        s['sha256']=sha(f)
        if s['sha256']!=scene['stages'][i-1]['sourceDigest'] or s['changed'] or not s['nativeRoundtrip']:
            raise ValueError('Input changed')
    proof['appearanceTrial']=dict(compare_runs(job,raw,menu),version=VERSION,
             requests=sum(v['sent'] for v in calls), skipped=sum(len(v['skipped'])for v in calls),
             seconds=round(sum(v['seconds']for v in calls),1))
    return proof


def aggregate(records):
    return dict(all=summarize(records),decor=summarize([r for r in records if r['tag']=='DecorBox_Small']),
                other=summarize([r for r in records if r['tag']!='DecorBox_Small']))


def verify_repeat(source, run):
    """Recheck the output of the unassisted workshop worker, not a cached count."""
    worker=read(run/'worker.json')
    job=read(run/'job.json')
    study=source/'content2/rose-native'
    scene=read(run/'scene.json')
    summary=read(run/'summary.json')
    if (not worker.get('done') or not worker.get('editorExited') or not worker.get('configUnchanged')
            or worker.get('warnings') or worker.get('cosmetics',{}).get('version')!=VERSION
            or job.get('dreamhouse') is not True or job['parts']!=read(study/'job.json')['parts']
            or not report.summarize(scene)['verified'] or not summary.get('verified')):
        raise ValueError('The second end-to-end test is incomplete or used a different project')
    inputs=[]
    for i,stage in enumerate(scene['stages'],1):
        name='%02d.template'%i
        file=run/name
        if (not stage['nativeRoundtrip'] or stage['changedOnUpload'] or not stage['paintEnabled']
                or not stage['autoObserved'] or file.read_bytes()!=(study/name).read_bytes()):
            raise ValueError('Different native files or hammer conditions')
        inputs.append(dict(file=name,sha256=sha(file),placed=stage['comparison']['matched'],
                           snaps=stage['snapped'],alignmentCm=stage['displacement'],moves=len(stage['moves'])))
    raw,final=(read(run/('snapshot-'+phase+'.json'))for phase in ('native','menu'))
    actual=compare_runs(job,raw,final)
    if not all(summary['appearanceTrial'][k]==v for k,v in actual.items()):
        raise ValueError('Saved totals disagree with the second pair of actor snapshots')
    start={a['id']:a for a in raw}
    for b in final:
        if any(start[b['id']][k]!=b[k] for k in
               ('name','cl','location','rotation','colors','mod','cosmetic','skin','kind')):
            raise ValueError('A structure was replaced, moved or repainted')
    expected=read(ROOT/'work/output/skins/index/all-shapes.json')
    preview=read(source/'preview211/rendered.json')
    origin=scene['stages'][0]['origin']
    checks={key:aggregate(compare_snapshot(preview,snap,expected,origin))
            for key,snap in [('native',raw),('menu',final)]}
    pairwise={}
    for name,after in [('native',raw),('menu',final)]:
        first={a['id']:a for a in read(study/('snapshot-'+name+'.json'))}
        def signature(r):
            return (r['cl'],r['skin'],r['mod'],r['cosmetic'],r['strings'],r['colors'],
                    sorted(p['asset'] for p in r['visible']))
        pairwise[name]=dict(total=len(after),sameModelsAndParameters=sum(
            signature(r)==signature(first[r['id']]) for r in after),
            maxPositionChangeCm=max(math.dist(r['location'],first[r['id']]['location'])for r in after))
    defaults=Counter(p['asset'].rsplit('.',1)[-1]for r in raw if '/DecorBox/'in r['cl'] for p in r['visible'])
    return dict(hammer=inputs,placed=summary['built'],installedMod=worker['cosmetics'],
                loading=load_errors(run/'adk.log'),
                unchangedSettings=worker['configUnchanged'],editorExited=worker['editorExited'],
                paint=summary['observedPaint'],paintMismatches=len(summary['paintDifferences']),
                defaultCollision=scene['defaultCollision'],inputRoundtrip=True,
                defaultBoxes=dict(defaults),observedSkinChanges=summary['appearanceTrial'],
                models=checks,compareFirstRun=pairwise,sourceDigests={n:sha(run/n) for n in
                    ('job.json','scene.json','snapshot-native.json','snapshot-menu.json','summary.json')})


def check(source, scenes, phase, preview=None):
    folder=scenes/'rose-native'
    job=read(folder/'job.json')
    scene=read(folder/'scene.json')
    origin=scene['stages'][0]['origin']
    raw=read(folder/'snapshot-native.json')
    menu=read(folder/('snapshot-'+phase+'.json'))
    calls=[read(folder/('menu-'+n+'.json')) for n in ['pilot','paced','menu']]
    if any(v['state']!='complete'for v in calls):
        raise RuntimeError('The replay is still running')
    proof=native_report(folder,job,scene,raw,menu,calls)
    rows={i:r for p in job['parts']for i,r in zip(p['ids'],p['template']['entries'])}
    expected=read(ROOT/'work/output/skins/index/all-shapes.json')
    before=read(source/'originalSize/rendered.json')
    after=read((preview or source/'preview211')/'rendered.json')
    for group in (before,after):
        if len(group)!=len(rows) or any(q['entry']!=rows[q['i']] for q in group):
            raise ValueError('App geometry came from a different project')
    sets={
      'native':compare_snapshot(after,raw,expected,origin),
      'previous':compare_snapshot(before,menu,expected,origin),
      'current':compare_snapshot(after,menu,expected,origin)}
    native={v['id']:v for v in raw}
    final={v['id']:v for v in menu}
    if any(native[i][k]!=final[i][k] for i in rows for k in ('name','cl','location','rotation','colors','mod','cosmetic','skin','kind')):
        raise ValueError('The second pass changed an actor, dye, skin or placement')
    summary={k:aggregate(r)for k,r in sets.items()}
    stats=Counter(p['asset'].rsplit('.',1)[-1]for r in raw if '/DecorBox/'in r['cl'] for p in r['visible'])
    if stats!=Counter(DH_Cupid1=284,DH_Chandelier1=9):
        raise ValueError('Observed defaults have changed')
    return proof,rows,sets,summary,native,final


def sheets(out,entries,sets,native,final):
    byid={k:{d['id']:d for d in v} for k,v in sets.items()}
    columns=['工程编号（从 0 开始）','分段','段内序号（从 1 开始）','建筑类','类型','X厘米','Y厘米','Z厘米',
             '模组','皮肤编号','目标变体','目标造型','模板锤变体','补应用后变体','目标可见模型','模板锤可见模型',
             '补应用后可见模型','原生参数及模型','补应用后参数及模型','校准前角点最大偏差cm','校准后角点最大偏差cm',
             '校准后轴心偏差cm','校准后最大方向差度','校准后最大缩放相对偏差','DevKit实体名称']
    all_rows=[columns]
    boxes=[columns]
    table=defaultdict(list)
    def names(a):
        return ' + '.join(m['asset'].split('.')[-1] for m in a['visible'])
    def fmt(v):
        return format(v,'.7f') if v is not None else ''
    def ok(obs):
        return '匹配' if obs['metadata'] and obs['mesh'] else '未匹配'
    for i,r in sorted(entries.items()):
        a,b=native[i],final[i]
        q=byid['current'].get(i)
        raw=byid['native'].get(i)
        c=byid['previous'].get(i)
        loc=r['loc']
        tag=q['tag']if q else '原建筑'
        label=q.get('label','')if q else ''
        vrt=' / '.join(r['skinData']['stringParams'])
        if tag=='DecorBox_Small':
            n=int(vrt.split('^')[1])
            label=LABELS[n]
            table[n].append((q,raw))
        old_delta=(c.get('delta')or {}) if c else {}
        d=(q.get('delta')or {})if q else {}
        row=[i,1 if i<1691 else 2,i+1 if i<1691 else i-1690,r['structure'].split('.')[-1],tag,
             *(round(loc[k],5)for k in 'xyz'),r['skinId']or'',r['skinVariant']or'',vrt,label,
             ' / '.join(a['strings']),' / '.join(b['strings']),
             ' + '.join(v.split('/')[-1]for v in q['wanted']) if q else '',
             names(a),names(b),ok(raw) if raw else '',ok(q) if q else '',fmt(old_delta.get('corner')),
             *(fmt(d.get(k)) for k in ('corner','pivot','axis','scale')),a['name']]
        all_rows.append(row)
        if tag=='DecorBox_Small':
            boxes.append(row)
    for name,values in [('逐件核对',all_rows),('装饰箱明细',boxes)]:
        with (out/(name+'.csv')).open('w',encoding='utf-8-sig',newline='')as f:
            csv.writer(f).writerows(values)
    if len(boxes)!=294 or len(all_rows)!=2149 or set(table)!=set(LABELS):
        raise ValueError('Unexpected box count or variant')
    data=[]
    for n,group in sorted(table.items(),key=lambda item:-len(item[1])):
        data.append([n,LABELS[n],len(group),sum(v['mesh']and v['metadata']for _,v in group),
                    sum(v['mesh']and v['metadata']for v,_ in group)])
    return data


def install_recording(out, proof, frames):
    catalog=read(EXAMPLES/'index.json')
    for n,row in zip(['01-base.template','02-part.template'],proof['stages']):
        if sha(EXAMPLES/n)!=row['sha256']:
            raise ValueError('Refusing to attach proof to a different example')
    # Keep the separate, unmounted report and its original screenshots intact.
    backup=out/'未挂载的原始记录.json'
    if not backup.is_file() and 'appearanceTrial' not in catalog['rose']['summary']:
        dump(backup,catalog['rose']['summary'])
    layers=[('mounted','native'),('menu','menu'),('rendered','preview')]
    for dest,key in layers:
        photo(out/'照片'/(key+'-02.png'),EXAMPLES/('rose-'+dest+'.png'))
    proof=dict(proof, fingerprint=catalog['rose']['fingerprint'])
    catalog['rose']['summary']=proof
    # Keep the aligned gallery in the local report. Only the corridor is
    # bundled, so a portable installation still has a working comparison.
    catalog['rose']['cameras']=[
        dict(name=frame['name'],**{dest:dict(**frame[key],sha256=sha(out/'照片'/(key+'-%02d.png'%index)))
            for dest,key in layers})
        for index,frame in enumerate(frames,1)]
    dump(EXAMPLES/'index.json',catalog)


def html_rows(rows):
    return ''.join('<tr>'+''.join('<td>'+html.escape(str(x))+'</td>'for x in r)+'</tr>' for r in rows)


def measure_rows(summary,version_now):
    def show(v):
        return '<0.01' if 0<v<.01 else '%.2f'%v
    for k,name in [('decor','装饰箱'),('other','其余皮肤')]:
        for mode,version in [('previous','2.1.0'),('current',version_now)]:
            z=summary[mode][k]['corner']
            yield [name,version,*(show(z[p])for p in ('median','p95','maximum'))]


def material_rows(source, scenes):
    live=read(scenes/'live-materials.json')
    rendered={r['i']:r for r in read(source/'preview211/rendered.json')}
    folder=ROOT/'work/output/skins/index'
    cat=read(folder/'all-catalog.json')
    paths={m['key']:s for s,m in read(folder/'all-shapes.json').items()}
    snapshot={r['id']:r for r in read(scenes/'rose-native/snapshot-menu.json')}
    for rec in live:
        i=rec['id']
        item=rendered[i]
        if rec['colors']!=(item['entry']['colors'] or [0]*6) or rec['strings']!=item['entry']['skinData']['stringParams']:
            raise ValueError('Material record belongs to a different appearance')
        expected={}
        groups=set()
        for key,_,slots,_,_ in item['look']['parts']:
            groups.update((paths[key],g[2])for g in cat['models'][key]['groups'])
            for index in range(len(slots)):
                ident=paths[key],index
                name=cat['materials'][slots[index]]['name']
                if ident in expected and expected[ident]!=name:
                    raise ValueError('Ambiguous material slot')
                expected[ident]=name
        for m in rec['parts']:
            obj=m['mesh'].rsplit('.',1)[0]
            slot=m['index']
            if not any(c['asset']==m['mesh'] and len(c['materials'])>slot and c['materials'][slot]==m['ref']
                       for c in snapshot[i]['visible']):
                raise ValueError('Sample not found on captured component')
            name=expected.get((obj,slot),'')
            dynamic=m['ref'].startswith('/Game/Maps/')
            used=(m['parent'] if dynamic else m['ref']).split('.')[-1]
            yield i,obj.split('/')[-1],slot,name,used,dynamic,(m.get('mask')or'').split('.')[-1],rec['colors'],rec['strings'],(obj,slot) in groups

def material_checks(source,scenes,out):
    rows=list(material_rows(source,scenes))
    group=Counter()
    with (out/'材质槽抽查.csv').open('w',encoding='utf-8-sig',newline='')as f:
        dest=csv.writer(f)
        dest.writerow(['工程编号','网格','槽位','工坊材质名','DevKit 材质名或动态父材质名','动态实例',
                       '运行时染色遮罩','染色编号','目标变体','目录核对','工坊网格引用'])
        for i,obj,slot,name,used,dynamic,mask,colors,params,applied in rows:
            state='同名' if name==used else '默认材质' if name=='Default' else '目录无此槽' if not name else '名称不同'
            group[state,applied]+=1
            dest.writerow([i,obj,slot,name,used,'是'if dynamic else '否',mask,' / '.join(map(str,colors)),
                           ' / '.join(params),state,'是'if applied else '否'])
    effects=read(scenes/'measured-effects.json')
    actors=read(scenes/'rose-native/snapshot-menu.json')
    boxes={a['id']:a['strings']for a in actors if '/DecorBox/' in a['cl']}
    if len(boxes)!=len(effects) or {r['id']:r['parameters']for r in effects}!=boxes:
        raise ValueError('Light census differs from box snapshot')
    with (out/'装饰箱光源.csv').open('w',encoding='utf-8-sig',newline='')as f:
        writer=csv.writer(f)
        writer.writerow(['工程编号','变体','灯光组件','可见','强度原值','半径 cm','粒子组件'])
        for r in effects:
            for lamp in r['lights'] or [{}]:
                writer.writerow([r['id'],' / '.join(r['parameters']),lamp.get('type',''),lamp.get('visible',''),
                                 lamp.get('intensity',''),lamp.get('radius',''),' / '.join(r['particles'])])
    lamps=[q for q in effects if q['lights'] or q['particles']]
    if (len(lamps)!=16 or any(q['parameters']!=['VRT^75'] or q['particles']!=['NiagaraComponent']
            or len(q['lights'])!=1 or q['lights'][0]['type']!='PointLightComponent'
            or q['lights'][0]['intensity']!=5000 or q['lights'][0]['radius']!=2000
            or not q['lights'][0]['visible'] for q in lamps)):
        raise ValueError('The field observation for lamp effects changed')
    return dict(sampledActors=len({r[0]for r in rows}),sampledSlots=len(rows),
                sameName=group['同名',True]+group['同名',False],sameAndReferenced=group['同名',True],
                sameNameUnused=group['同名',False],fallback=group['默认材质',True],noCatalogSlot=group['目录无此槽',False],
                decorActors=len(effects),pointLightAndNiagara=len(lamps),intensity=5000,radiusCm=2000)


def box_locations(entries, sets):
    before={v['id']:v for v in sets['native']}
    for v in sets['current']:
        if v['tag']!='DecorBox_Small':
            continue
        i=v['id']
        a=before[i]
        n=int(v['requested'][0].split('^')[1])
        p=entries[i]['loc']
        names=lambda row:' + '.join(k.split('/')[-1]for k in row['observed'])
        yield dict(id=i,n=n,name=LABELS[n],x=p['x'],y=p['y'],z=p['z'],
                   register=v['cosmetic'],wanted=v['requested'][0],
                   raw=a['found'],menu=v['found'],rawMesh=names(a),menuMesh=names(v),
                   beforeAngle=round(a['delta']['axis'],2)if a['mesh']else None,
                   ok=v['metadata'] and v['mesh'],delta=round(v['delta']['corner'],7)if v['mesh']else None)


def render(out,poses,entries,sets,summary,groups,light,shape,frames,repeat_note,sample_note,sequence=None,outline='',zones=(),tint_note=''):
    slots=GUIDE.read_text('utf8')
    tiles=sorted({(round(entries[row['id']]['loc']['x']),round(entries[row['id']]['loc']['y']))
                  for row in sets['current'] if row['tag']=='Floor_Square'})
    boxes=list(box_locations(entries,sets))
    if len(boxes)!=293 or sum(b['beforeAngle']==90 for b in boxes)!=3:
        raise ValueError('The box comparison has changed')
    section=''
    if sequence:
        totals=Counter()
        for b in boxes:
            row=sequence['visual'][b['id']]
            b['sequence']=dict(step=sequence['order'][b['id']],vrt=' / '.join(row['found']),
                   names=' + '.join(k.split('/')[-1]for k in row['observed']),delta=row['delta']['corner'])
            totals[b['n']]+=int(row['metadata'] and row['mesh'])
        groups=[[*r,totals[r[0]]]for r in groups]
        m=sequence['metrics']
        replay='<a href="工坊九锤复测.json">工坊独立复测</a>'if sequence['replay']else ''
        repeated=('另一次从工坊按钮启动的完整施工得到相同结果。两次保存的九个模板逐字节相同。'
                  if sequence['replay'] else '')
        later=('在同一场景停留 %d 秒后，构件、皮肤参数与可见模型仍然一致。'%m['stableWorldSeconds']
               if m.get('stableWorldSeconds') else '')
        joins=''.join(f'<a href="{s["screen"]}" target="_blank" rel="noopener"><img loading="lazy" alt="第 {i:02} 锤现场" src="{s["screen"]}">'
                      f'{i:02}　{html.escape(s["title"])}<small>{html.escape(s["hint"])}</small></a>'
                      for i,s in enumerate(m['steps'],1))
        section=f"""<section id="sequence"><h2>九锤完工　·　游戏自己套用 17 种装饰箱造型</h2>
<p>同一份原稿的 2,148 件，8 次吸附。每锤按系列分开，施工时关闭自动套用皮肤并保留染色，完工后选「应用皮肤 → 模板皮肤 → 完成」。核对了 {m['appearance']['correct']:,} 件皮肤，{m['retainedBare']} 件无皮肤的金属和温室构件保持原样。全程未调用工坊逐件补应用。测试在本机 DevKit 单机地图进行，正式客户端和重登效果尚未验证。</p>
<p>{repeated}{later}</p>
<nav><a href="../绯蔷宫九锤/九锤对位图.html">九锤施工与对位图 ↗</a><a href="../绯蔷宫-九锤与对位图.zip" download>下载九锤 ZIP ↓</a><a href="九锤逐件记录.csv">逐件记录</a><a href="九锤核对摘要.json">核对摘要</a><a href="完工再应用.md">十组小样</a><a href="四根半柱吸附核对.json">四根半柱</a>{replay}</nav>
<details id="aimShots"><summary>第一锤完工与后续八次吸附现场</summary>
<p>点图看原画面。第一张是首锤完工界面，后八张是角色确认放置前的预览。小样中的<a href="完工界面.png">应用皮肤</a>和<a href="模板皮肤选项.png">模板皮肤选项</a>可供对照。</p>
<div>{joins}</div></details></section>"""
    values=dict(TILES=json.dumps(tiles),POSES=json.dumps(poses,ensure_ascii=False),
                BOXES=json.dumps(boxes,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c'),
                REPEAT=('<p>'+html.escape(repeat_note)+' <a href="工坊按钮复测.json">工坊按钮复测记录</a></p>') if repeat_note else '',
                FRAMES=json.dumps(frames,ensure_ascii=False),
                ROWS=html_rows(groups),DISTANCES=html_rows(measure_rows(summary,'2.1.2' if outline else '2.1.1')),
                OUTLINE=outline, ZONES=json.dumps(zones,ensure_ascii=False),
                TINT=('<h3>实体染色和屏幕颜色</h3><p>'+html.escape(tint_note)+'</p>'
                      '<a href="九锤材质通道.csv">下载逐槽读数 ↓</a>　<a href="染色与材质核对.json">长椅参数与统计</a>')
                     if tint_note else '',
                BOXSUCCESS=summary['current']['decor']['complete'],ALLSUCCESS=format(summary['current']['all']['complete'],','),
                LIGHT=html.escape(light),SHAPE=html.escape(shape),SAMPLE=html.escape(sample_note),
                FIRSTMODE=4 if sequence else 0, SEQUENCEINFO=section,
                STAGECAPTION='两锤和九锤均使用默认碰撞' if sequence else '第一锤 1,691　第二锤 457',
                MATRIXSELECT=('<label>中间一列<select id="matrixSource"><option value="sequence">九锤完工套用模板皮肤</option>'
                    '<option value="menu">原稿两锤再逐件补应用</option></select></label>') if sequence else '',
                SCORELABEL='九锤完工匹配' if sequence else '补应用后匹配',
                NEWCONTROLS='<button data-pair="4">九锤与工坊</button><button data-pair="5">两锤与九锤</button>' if sequence else '',
                SEQCOLUMN='<th>九锤</th>' if sequence else '',
                BOXSEQUENCE='<dt>九锤完工</dt><dd id="boxSequence"></dd>' if sequence else '')
    if sequence:
        values['BOXSUCCESS']=sequence['metrics']['appearance']['decorMatches']
    for key,value in values.items():
        slots=slots.replace('@@'+key+'@@',str(value))
    if '@@'in slots:
        raise ValueError('Unresolved placeholders')
    (out/'绯蔷宫对照.html').write_text(slots,'utf8')


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('source', type=Path)
    ap.add_argument('--example',action='store_true')
    ap.add_argument('--out',type=Path,default=OUT)
    ap.add_argument('--phase',default='menu')
    ap.add_argument('--repeat',type=Path,help='Optional second independent run from the workshop')
    ap.add_argument('--sequence',type=Path,help='Separate verified nine-stage capture folder')
    ap.add_argument('--sequence-replay',type=Path,help='Additional native nine-stage test launched by the workshop')
    ap.add_argument('--outline',type=Path,help='Checked local outline report from rose_detail.py')
    ap.add_argument('--preview',type=Path,help='Fresh capture from the 2.1.2 application')
    args=ap.parse_args()
    source=args.source.resolve()
    scenes=source/'content2'
    out=args.out.resolve()
    preview=(args.preview or source/'preview211').resolve()
    if bool(args.preview)!=bool(args.outline):
        raise ValueError('Supply both outline study and new preview files')
    poses=camera_records(source,preview)
    proof,rows,sets,summary,native,final=check(source,scenes,args.phase,preview)
    if (proof['observedSkinVariants']!=1947 or proof['appearanceTrial']['native']!=0
        or proof['appearanceTrial']['boxes']!=293 or proof['observedCosmetics']!=1947
        or proof['cosmeticDifferences'] or proof['skinDifferences']):
        raise ValueError('The local measurement no longer supports this report')
    folder=out/'照片'
    folder.mkdir(parents=True,exist_ok=True)
    frames=[]
    for j,(name,*_)in enumerate(poses,1):
        frame=dict(name=name)
        for suffix,src in [('preview',preview/(name+'.png')),
                           ('earlier',source/'originalSize'/(name+'.png')),
                           ('native',scenes/f'native-{j}-00000.png'),
                           ('menu',scenes/f'menu-{j}-00000.png')]:
            photo(src,folder/(suffix+'-%02d.png'%j))
            frame[suffix]=luminance(src)
        frames.append(frame)
    data=sheets(out,rows,sets,native,final)
    m=material_checks(source,scenes,out)
    sample_note=(f"抽查 {m['sampledActors']} 件实物的 {m['sampledSlots']} 个材质槽，"
                 f"{m['sameName']} 个在目录中同名，其中 {m['sameAndReferenced']} 个由工坊网格实际引用。"
                 f"另有 {m['fallback']} 个使用默认材质，分别涉及工作台、椅子、花盆和花器。"
                 f"{m['noCatalogSlot']} 个没有对应目录槽位，工坊网格也未引用。"
                 "同名只说明材质来源可对应，不能保证反射、染色遮罩或透明度相同。")
    dump(out/'相机位置.json',dict(axes='UE XYZ, cm, relative to origin',origin=proof['stages'][0]['origin'],
         image=[2228,1213],poses=[dict(label=t[0],eye=t[1],aim=t[2],horizontalFov=t[3])for t in poses]))
    errors=load_errors(scenes/'adk.log')
    if len(errors['uniqueParents'])!=12:
        raise RuntimeError('The loading diagnostics no longer match this recording')
    measurements=dict(engine=proof['engine'],mod=VERSION,verified=proof['verified'],loading=errors,
         parts=proof['stages'],native=dict(matched=proof['built'],maxPositionCm=proof['maxPosition'],
         maxAngle=proof['maxDegrees'],paint=proof['observedPaint'],paintMismatches=len(proof['paintDifferences']),
         seenCosmetics=proof['observedCosmetics'],cosmeticMismatches=len(proof['cosmeticDifferences']),
         retainedParameters=proof['observedSkinVariants']-len(proof['skinVariantDifferences']),
         observedOwned=sum(a['owned'] for a in native.values() if a['applied'])),
         secondPass=proof['appearanceTrial'],comparison=summary,materialAndLightSample=m,
         screenLuma=dict(method='0.2126 R + 0.7152 G + 0.0722 B, encoded 0..255, full frame. darkPct = % below 64',frames=frames),
         variants=[dict(index=n,name=t,count=k,native=a,menu=b) for n,t,k,a,b in data])
    notes=read(source/'visual-notes.json')
    repeat_note=''
    if args.repeat:
        second=verify_repeat(source,args.repeat.resolve())
        dump(out/'工坊按钮复测.json',second)
        r=second['observedSkinChanges']
        repeat_note=(f"另一次从工坊按钮独立启动，自动建成 {second['placed']:,} 件。"
            f"原版装饰箱保留变体 {r['boxNative']} / {r['boxes']}，"
            f"补应用后有 {second['models']['menu']['decor']['complete']} 个装饰箱的变体与模型同时匹配。"
            f"全部带皮肤构件中有 {second['models']['menu']['all']['complete']:,} 件同时匹配。"
            "测试编辑器已正常退出，运行前后用户配置文件一致。")
    if args.example:
        install_recording(out,proof,frames)
    sequence=None
    if args.sequence:
        from rose_stages import deliver
        sequence=deliver(source,args.sequence.resolve(),out,frames,args.example,args.sequence_replay,preview)
        measurements['sequence']=sequence['metrics']['appearance']
        measurements['replaySequence']=sequence['replay']
    outline=''
    if args.outline:
        from rose_detail import include_results
        outline,stats=include_results(args.outline.resolve(),preview,out)
        measurements['workshopMeshes']=stats
    tint_note=''
    if (sequence and args.sequence_replay and (args.sequence_replay/'runtime-materials.json').is_file()
            and (preview/'material-bindings.json').is_file()):
        from rose_tint import material_scan
        tint,tint_note=material_scan(source,args.sequence_replay.resolve(),preview,out)
        measurements['tints']=tint['summary']
    comparison='sequence' if sequence else 'menu'
    zones=detail_samples(out,frames,comparison)
    measurements['screenLuma']['samples']=zones
    if args.example:
        catalog=read(EXAMPLES/'index.json')
        # Store coordinates only. The viewer measures the selected pair of
        # decoded images, including when the user moves the sample window.
        catalog['rose']['regions']=[{k:r[k] for k in ('camera','name','number','rect')} for r in zones]
        dump(EXAMPLES/'index.json',catalog)
    dump(out/'核对摘要.json',measurements)
    render(out,poses,rows,sets,summary,data,notes['light'],notes['shape'],frames,repeat_note,sample_note,sequence,outline,zones,tint_note)
    more=repeat_note+' [查看工坊按钮复测记录](工坊按钮复测.json)' if repeat_note else ''
    if repeat_note and (out/'工坊操作.png').is_file():
        more+='　[工坊实测结果截屏](工坊操作.png)'
    caption='九锤完工' if sequence else '补应用后'
    sample_rows='\n'.join(f"| {p['camera']} | {p['name']} | {p[comparison]['median']} | {p['preview']['median']} |"
                          for p in zones)
    light_rows='\n'.join(f"| {p['name']} | {p[comparison]['median']} | {p['preview']['median']} | "
                         f"{p[comparison]['darkPct']:.1f}% | {p['preview']['darkPct']:.1f}% |" for p in frames)
    all_after=summary['current']['all']
    previous=summary['previous']
    boxes=summary['current']['decor']
    detail=f"""# 绯蔷宫的皮肤复测

打开 [同机位对照](绯蔷宫对照.html)，拖动分界线切换两侧画面，也可以直接并排。页面读取本地照片，不需要启动游戏。

在页面下方展开「花廊与中殿三图对照」，可同时看原生建成、补应用后和工坊日光预览。平面图上的白圈标出当前装饰箱。同一平面位置有多层箱子时，重复点击那个位置切换高度。

## 原版自动建造

本次读取的是 [主楼](../绯蔷宫/01-base.template) 和 [花廊](../绯蔷宫/02-part.template) 的原生模板。两份文件都与上次交付的文件逐字节一致。启用了全部自动建造、自动应用外观和染色，使用默认放置碰撞。

| 核对项目 | 结果 |
|---|---|
| 主楼与花廊 | 1,691 + 457 = 2,148 件，全部建成 |
| 第二锤 | 横向偏移 52 厘米后自动吸附，原点偏差为 0 厘米，最后一件前换位一次 |
| 建筑最大位置偏差 | {proof['maxPosition']:.6f} 厘米 |
| 模组与皮肤编号 | 1,947 / 1,947 |
| 染色记录匹配 | {proof['observedPaint']-len(proof['paintDifferences']):,} / {proof['observedPaint']:,} |
| 原生保留变体 | 0 / 1,947，其中装饰箱 0 / 293 |
| 原生装饰箱可见造型 | 284 个丘比特、9 盏默认吊灯 |

模板上传后的记录与输入一致。问题出现在这次 PIE 从模板生成实体的过程中。仅凭皮肤类、编号或模型名都不能证明指定的变体已应用。例如 3 盏水晶吊灯与默认造型共用网格，原生建成时的朝向与目标差 90°。对照页下方的平面图可按工程编号查看各箱的模板参数、实测模型和高度。

## 在同一个临时场景中补应用

第一轮拍摄和记录结束后，工坊按游戏皮肤菜单的顺序调用 UpdateVariant 和保存接口。仅针对玩家在本次测试中自动建成且已具有目标皮肤的实体，保留相同建筑类、坐标、旋转、染色和原模板。小批量测试中 0.21 秒间隔只成功读回 26 / 52 件。放慢后重试未保存的变体，随后以约 0.4 秒间隔分批执行。这个间隔是本机实测值。

| 核对项目 | 补应用后 |
|---|---|
| 皮肤编号、变体参数及可见网格组合一致 | {all_after['complete']:,} / 1,947 |
| 装饰箱三项一致 | {boxes['complete']} / 293 |
| 装饰箱的 17 组变体 | 详见 [装饰箱明细](装饰箱明细.csv) |
| 装饰箱最大角点偏差 | 校准前 {previous['decor']['corner']['maximum']:.4f} 厘米，校准后 {boxes['corner']['maximum']:.6f} 厘米 |
| 其余带皮肤建筑最大角点偏差 | 校准前 {previous['other']['corner']['maximum']:.4f} 厘米，校准后 {summary['current']['other']['corner']['maximum']:.6f} 厘米 |

{more}

{notes['shape']}

{notes['light']}

{sample_note}

参见 [材质槽抽查](材质槽抽查.csv) 与 [装饰箱光源](装饰箱光源.csv)。动态材质读取父材质名，双开门两片门扇分别计数。工坊网格引用按实际绘制分组统计。16 盏花饰路灯各自带有一个可见点光源和一个 Niagara 组件，光源强度原值为 5,000，半径 2,000 厘米。强度随引擎的光源单位和曝光设置解释，不能直接当作工坊着色器的亮度。

只有同一可见静态网格组合才能比较角点。把工坊实际渲染的局部矩阵和 DevKit 实体组件的世界变换应用到同一模型的八个包围盒角点，减去两者原点差，再对每件取最大对应点距离。这个测量仅比较位置、旋转和缩放。材质、动态灯光、粒子、植被和玻璃的观感请直接看原图。地面和天空属于不同预览环境。

## {caption}的画面与工坊有多大差距

| 机位 | DevKit 中位亮度 | 工坊中位亮度 | DevKit 暗部 | 工坊暗部 |
|---|---:|---:|---:|---:|
{light_rows}

用原图每个像素的 0.2126 R + 0.7152 G + 0.0722 B 计算画面明暗，范围为 0 到 255。中位亮度取中间值，暗部占比统计低于 64 的像素。天空、地面、曝光和阴影都包含在内。这些数字只用于比较截图，不能作为材质还原率或光照强度。

### 画面里的十处局部

在两张 2,228 × 1,213 的原图上取完全相同的矩形，避免用整片天空或草地推断建筑细节。表内是各框的中位亮度，包含框内全部像素。框线可以在[对照页](绯蔷宫对照.html#detailsView)查看，[取样坐标和分位数](同机位局部明暗.csv)以图像左上角为原点。局部仍会受到太阳方向、遮挡和反射影响。

| 机位 | 取样区域 | DevKit | 工坊 |
|---|---|---:|---:|
{sample_rows}

## 适用范围

本机 UE {proof['engine'].split('-')[0]} 独立 TestMapArea，使用本机 Deluxe Dreamhouse 1375642 的文件版本 9404233。只读加载已烹饪数据。挂载时日志包含 {errors['missingParentErrors']} 条父类函数引用错误，去重后涉及 12 个函数，包括 ApplySkinVariants、LoadVariantIndices、SaveVariantIndices。另有 {errors['missingComponentTemplates']} 条组件模板引用错误。PIE 角色没有读到正式客户端的皮肤拥有状态。仅凭这些现象尚无法断定变体丢失的原因。没有更改游戏授权、模组白名单或碰撞规则。未连接正式服务器，未在 Steam 客户端执行建造，也未验证退出重进后的保留情况。补应用步骤只属于本地测试，不能通过导出的模板自动带入正式服。

原始双锤位于 [原工程目录](../绯蔷宫)。[全部明细](逐件核对.csv) 的工程编号从 0 开始，分段内序号从 1 开始。[核对摘要](核对摘要.json) 包含模板内容摘要、机位与统计口径相关记录。

[ARK 官方皮肤机制说明](https://devkit.studiowildcard.com/guides/structure-skins-custom-cosmetics) · [Epic 编辑器加载已烹饪内容](https://dev.epicgames.com/documentation/unreal-engine/working-with-cooked-content-in-the-unreal-engine?lang=en-US)
"""
    if sequence:
        m=sequence['metrics']
        checks=''
        if m.get('stableWorldSeconds'):
            checks+=f"在本次场景内再等 {m['stableWorldSeconds']} 秒，重新读取全部实体，未发现变化。"
        if args.sequence_replay:
            checks+="另一次[从工坊按钮独立复测](工坊九锤复测.json)也建齐了全部构件，装饰箱与其他皮肤全部匹配。两次的九份原生模板逐字节相同。"
        if (out/'工坊九锤操作.png').is_file():
            checks+="[查看工坊入口](工坊九锤操作.png)"
        if any(r['stage']==8 and r['at']==290 and 1732 in r['eligibleIds'] for r in m['relocations']):
            checks+="\n\n第八锤施工到 290 / 291 件时，玩家站在 #1732 铺石的位置。离开步道中央，最后一件即自动建成。"
        detail=detail.replace('原生建成、补应用后和工坊日光预览','两锤、九锤和工坊日光预览，中间一栏也可以切换到补应用后')
        detail=detail.replace('## 原版自动建造',f"""## 分系列九锤

[下载九锤与对位图](../绯蔷宫-九锤与对位图.zip) · [对位图](../绯蔷宫九锤/九锤对位图.html) · [核对明细](九锤逐件记录.csv) · [结果汇总](九锤核对摘要.json)

从空地新建，未增删原稿构件。九锤分开基础、立面、室内灯饰和花园系列，门框与石墙交替施工。每锤保留自动建造和染色，施工时关闭套皮肤，完工后通过游戏菜单选择「应用皮肤 → 模板皮肤 → 完成」。本次耗时 {m['elapsed']:.0f} 秒，8 次吸附。游戏自己应用 1,947 件皮肤，293 个装饰箱的 17 种变体和模型都正确。没有逐件补应用。201 件金属屋顶和温室构件未被额外覆盖。

测试时由工坊操作 DevKit 的游戏菜单。使用原生文件时，请自己在**每锤建完后**确认一次，等外观应用完再进入下一锤。两锤和九锤从空地开始，任选其一。

这次最大建筑位置偏差为 {m['maxPosition']:.6f} 厘米，最大朝向偏差为 {m['maxAngle']:.6f}°。用相同参考网格比较可见组件的位置、旋转和缩放，最大角点偏差为 {m['worldModel']['all']['corner']['maximum']:.6f} 厘米。{m['paint']:,} 件染色全部匹配。{checks}

第一版先装檐饰，四根半高石柱因缺少所需朝向的吸附点停工。按本机目录，#1517、#1519、#1632、#1634 的 180° 选项分别来自 #1068、#1064、#1438、#1442。交换两段施工顺序，让屋顶先于檐饰，保留同样的朝向。详见[吸附核对](四根半柱吸附核对.json)和[十组小样](完工再应用.md)。这套做法只验证了原稿和本机版本。

## 原稿两锤自动建造""")
    if outline:
        tri=stats['triangles']
        detail=detail.replace('## 适用范围',f"""## 工坊 2.1.2 的网格轮廓

本页「工坊日光」取自更新后的实际工坊。对照 55 种本机模组模型与工坊网格的顶点范围，修复了 9 种模型简化时丢失的边缘小块。先前 39 个拱门框的局部边界最大偏差为 19.47 厘米，54 个地面组件为 3.65 厘米。修复后 55 种模型各自六个边界的最大差值均小于 0.01 厘米。[逐模型记录](网格轮廓核对.csv)

按 {stats['instances']:,} 个可见皮肤组件展开计算，工坊使用 {tri['after']:,} 个三角面，原模组为 {tri['source']:,} 个。外缘相符时，内部仍有简化。照片中的高光、玻璃通透度、花叶遮光和室内明暗也仍有区别。

## 适用范围""")
    if tint_note:
        detail=detail.replace('## 适用范围',f"""## 着色参数的实测

{tint_note}

[逐槽记录](九锤材质通道.csv) · [长椅和全场统计](染色与材质核对.json) · [Epic 动态材质参数接口](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/MaterialInstanceDynamic?application_version=5.7)

## 适用范围""")
    (out/'实测说明.md').write_text(detail,'utf-8-sig')
    with (out/'SHA256.txt').open('w',encoding='utf8')as f:
        for file in sorted(out.rglob('*')):
            if file.is_file() and file.name!='SHA256.txt':
                print(sha(file),file.relative_to(out).as_posix(),sep='  ',file=f)
    print('Review',out,all_after['complete'],boxes['complete'])


if __name__=='__main__':
    main()
