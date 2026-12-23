"""Package verified, local-only examples from native UE jobs. Run from the repo root."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from work.devkit.report import dump, load, write_summary, validate
from work.design import rose,clockhouse


def stock(scene):
    labels={r['item'].split('.')[-1]:r.get('itemZh') or r.get('zh')
            for r in rose.CAT.values() if r.get('item')}
    counts=[s['materials'] for s in scene['stages']]
    uses=[]
    for item in sorted(set().union(*counts)):
        per=[]
        for stage in counts:
            entry=stage.get(item,dict(required=0,before=0,after=0))
            assert entry['required']==entry['before']-entry['after']
            per.append(entry['required'])
        uses.append(dict(name=labels.get(item) or item,item=item,per=per,total=sum(per)))
    assert sum(a['total'] for a in uses)==scene['total']
    return sorted(uses,key=lambda a:-a['total'])


def inventory(index):
    lines=['# 施工备料表','','按 DevKit 实测前后的物品堆叠数核对。共用同一放置物品的墙、门框等一并统计。'
           '这里列出需要备齐的成品件，染料、皮肤授权和制作原料另计。','']
    for key,title in [('rose','绯蔷宫'),('clock','蒸汽朋克小屋施工版')]:
        if 'materials' not in index[key]: continue
        rows=index[key]['materials']
        titles=['成品构件']+(['01 主楼','02 花廊'] if key=='rose' else [])+['合计','物品蓝图']
        def line(values):
            return '| '+' | '.join(map(str,values))+' |'
        lines+=['## '+title,'',line(titles),line(['---']+['---:']*(len(titles)-2)+['---'])]
        for row in rows:
            lines.append(line([row['name']]+(row['per'] if key=='rose' else [])+[row['total'],'`'+row['item']+'`']))
        sums=[sum(r['per'][i] for r in rows) for i in range(len(rows[0]['per']))]
        lines+=[line(['**合计**']+(sums if key=='rose' else [])+[sum(sums),'']),'']
    return '\n'.join(lines)


def checked_run(folder, example, output, preview):
    req=load(folder/'job.json')
    assert validate(req)==sum(len(p['ids']) for p in req['parts'])
    if preview and not (folder/'scene.json').exists():
        return req['parts'],None
    proof=write_summary(folder)
    assert proof['defaultCollision']
    if example!='original':
        assert proof['verified'] and proof['built']==proof['total']
        assert not proof['flipDifferences'] and not proof['paintDifferences']
        for i,stage in enumerate(proof['stages'],1):
            assert stage['nativeRoundtrip'] and not stage['changed']
            blob=(folder/f'{i:02}.template').read_bytes()
            assert hashlib.sha256(blob).hexdigest()==stage['sha256']
            name='clock' if example=='clock' else ['01-base','02-part'][i-1]
            (output/(name+'.template')).write_bytes(blob)
        if example=='clock':
            assert proof['skins']==583 and not proof['skinDifferences']
        if example=='rose':
            stage=proof['stages'][1]
            assert stage['snapped'] and stage['lateralTrial']==52 and stage['displacement']<.001
            assert stage['remainingAfterComplete']==proof['total']
            assert proof['observedPaint']==1624
    else:
        assert proof['built']==575 and len(proof['issues'])==40
    return req['parts'],proof


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('jobs',type=Path)
    ap.add_argument('out',type=Path)
    ap.add_argument('--rose',default='rose-final')
    ap.add_argument('--clock',default='stackStudy/clock-crest')
    ap.add_argument('--original',default='case0')
    ap.add_argument('--preview',action='store_true',help='Local UI check while a play session is still running')
    args=ap.parse_args()
    output=args.out.resolve()
    output.mkdir(parents=True,exist_ok=True)
    src=args.jobs/'input/steampunk.json'
    assert hashlib.sha256(src.read_bytes()).hexdigest()==clockhouse.SOURCE
    original=load(src)
    classes=load(ROOT/'work/collision/shapes.json')['classes']
    clock=clockhouse.repair(original,{k.split('.')[-1]:k for k in classes})
    builds=dict(rose=rose.designs(),clock=[clock],original=[original])
    index={}
    for key,templates in builds.items():
        job=(args.jobs/getattr(args,key)).resolve()
        parts,summary=checked_run(job,key,output,args.preview)
        assert [p['template'] for p in parts]==templates
        t=templates[0]
        layers=[]
        if key=='rose':
            rows=[e for part in templates for e in part['entries']]
            t=rose.tmpl(rose.HOUSE_NAME,rows)
            t['snapOverrides']=[0,len(templates[0]['entries'])]
            layers=[dict(name=rose.PARTS[i],role=['base','part'][i],ids=p['ids']) for i,p in enumerate(parts)]
        assert [i for p in parts for i in p['ids']]==list(range(len(t['entries'])))
        if key=='original':
            (output/'original.json').write_bytes(src.read_bytes())
        dump(output/(key+'.arkwork'),dict(arkArchitect=1,locked=[],ref=-1,survey=dict(layers=layers),
            templateText=json.dumps(t,ensure_ascii=False,separators=(',',':'))))
        index[key]=dict(summary=summary)
        if key!='original' and summary:
            index[key]['materials']=stock(load(job/'scene.json'))
        if key=='clock':
            index[key]['groups']=clockhouse.adjustments(original,clock)
        if key=='original':
            groups=[dict(label='木斜墙',ids=[i for i in clockhouse.SLOPES if i!=171]),
                    dict(label='茅草短门框',ids=clockhouse.FRAMES),dict(label='短木门',ids=[541,256])]
            assert {i for g in groups for i in g['ids']}=={r['index'] for r in summary['issues'] if
                r['gameIndex'] in (340,341,389,395,495,517,527,528,532,545,546,558,577,599)}
            index[key]['groups']=groups
    dump(output/'index.json',index)
    (output/'备料表.md').write_text(inventory(index),encoding='utf-8')
    (output/'实测说明.md').write_bytes((ROOT/'docs/construction.md').read_bytes())
    subprocess.run(['node',str(Path(__file__).with_name('proof.mjs')),str(output),
                    *[str((args.jobs/getattr(args,k)).resolve()) for k in builds]],check=True)
    print('Packaged',output)


if __name__=='__main__':
    main()
