"""Create local game handoffs without logs, editor settings, or extracted mod assets."""
from pathlib import Path
import argparse
import hashlib
import json
import zipfile
import io

ROOT=Path(__file__).resolve().parents[1]
LABEL={'rose':'绯蔷宫','clock':'蒸汽朋克小屋'}


def package(source,records,output,key):
    index=json.loads((source/'index.json').read_bytes())[key]
    proof=index['summary']
    if not proof['verified']:
        raise ValueError('Require an actual successful weapon run')
    name=LABEL[key]
    target=output/name
    target.mkdir(parents=True,exist_ok=True)
    specs=(source/'实测说明.md').read_text(encoding='utf-8').split('## 从任意工程复测')[0]
    plan=(source/'备料表.md').read_text(encoding='utf-8')
    is_rose=key=='rose'
    segment=0 if is_rose else 1
    guide=specs.split('## 蒸汽朋克小屋')[segment]
    if not is_rose:
        guide='# 蒸汽朋克小屋'+guide
    lines=plan.split('## ')
    names=[key+'.arkwork',key+'-site.jpg',key+'-preview.jpg']
    names+=['01-base.json','02-part.json','01-base.template','02-part.template','alignment.json',
            '读取说明.txt','RoseWalk.zip'] if is_rose else ['clock.json','clock.template','original.arkwork','original.json']
    parts={k:(source/k).read_bytes() for k in names}
    if is_rose:
        extras={'花廊视角':'rose-camera','中殿':'inside-camera','正门':'entry-camera','工程全景':'panorama',
                '地基接缝':'join-view','DevKit花廊现场':'rosepie-2-00000','DevKit正面':'rosepie-6-00000'}
        with zipfile.ZipFile(io.BytesIO(parts['RoseWalk.zip'])) as z:
            for f in ('01-base.json','02-part.json','alignment.json'):
                assert z.read(f)==parts[f]
    else:
        extras={'DevKit屋面':'clockhouse3-00000','DevKit后侧':'clockhouse1-00000'}
    for label,k in extras.items():
        parts['照片/'+label+'.png']=(records/(k+'.png')).read_bytes()
    for s,stem in zip(proof['stages'],['01-base','02-part'] if is_rose else ['clock'],strict=True):
        assert hashlib.sha256(parts[stem+'.template']).hexdigest()==s['sha256']
        assert len(json.loads(parts[stem+'.json'])['entries'])==s['built']==s['count']
    parts['使用说明.md']=guide.encode('utf-8')
    parts['备料表.md']=(lines[0]+'## '+lines[segment+1]).encode('utf-8')
    parts['实测数据.json']=json.dumps(index,ensure_ascii=False,indent=2).encode('utf-8')
    parts['SHA256.txt']=''.join(hashlib.sha256(data).hexdigest()+'  '+n+'\n'
                                for n,data in sorted(parts.items())).encode('utf-8')
    for n,data in parts.items():
        f=target/n
        f.parent.mkdir(parents=True,exist_ok=True)
        if f.is_file() and f.read_bytes()!=data:
            raise FileExistsError('Previous handoff differs, use a new --output folder: '+str(f))
        if not f.exists(): f.write_bytes(data)
    dest=output/(name+'-完整工程.zip')
    if not dest.exists():
        with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for k in parts:
                z.write(target/k,k)
    with zipfile.ZipFile(dest) as z:
        assert set(z.namelist())==set(parts)
        for k,b in parts.items():
            assert z.read(k)==b==(target/k).read_bytes()
    print(name,len(parts),'files',dest.stat().st_size,'bytes',dest)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('records',type=Path)
    parser.add_argument('--source',type=Path,default=ROOT/'outputs/ARK-Architect-V2/Projects')
    parser.add_argument('--output',type=Path,default=ROOT/'outputs/方舟工坊实测')
    parser.add_argument('--only',choices=LABEL)
    opt=parser.parse_args()
    for k in ([opt.only] if opt.only else LABEL):
        package(opt.source,opt.records,opt.output,k)
