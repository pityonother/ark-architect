"""Package the verified, optional five-hammer route for the Windows application."""
from pathlib import Path
import argparse
import hashlib
import json
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from work.devkit import report, rose_research, rose_sequence

STUDY = ROOT/'outputs/方舟工坊实测/绯蔷宫双锤研究'
PROJECTS = ROOT/'work/output/desktop/projects'


def index_variants(study, original):
    """Key the verified skin table by actual building class, never by palace index alone."""
    data = report.load(study/'代码核对/变体与蓝图下标.json')
    rows = rose_research.original(original)
    used, entries, keys = set(), [], set()
    for group in data['lookup']:
        v = group['value']
        spec = rows[group['ids'][0]]['structure']
        vrt = 'VRT^'+str(group['v'])
        k = (spec,group['skin'],group['s'],vrt)
        if (k in keys or group['v'] != v['variant'] or group['v'] != v['index']+1
                or not 0 <= v['index'] < group['total'] or v['title'].strip() != group['label'].strip()
                or any(abs(n['index']-v['index'])!=1 or n['variant']!=n['index']+1 or
                       not 0<=n['index']<group['total'] for n in group['neighbors'])):
            raise ValueError('无效的蓝图变体索引')
        for i in group['ids']:
            e = rows[i]
            if (i in used or e['skinId']!=1375642 or e['skinData']['stringParams'] != [vrt]
                    or (e['structure'],e['skin'],e['skinVariant'],vrt)!=k):
                raise ValueError(f'原稿 #{i} 与蓝图表不符')
            used.add(i)
        keys.add(k)
        entries.append(dict(spec=spec,skin=group['skin'],series=group['s'],vrt=vrt,
                            tag=group['tag'],size=group['total'],value=v,neighbors=group['neighbors']))
    if len(used)!=1947 or len(entries)!=52 or used!={i for i,e in rows.items() if e['skin']!='None'}:
        raise ValueError('蓝图变体表不全')
    return dict(version='1375642_9404233',choices=entries)


def build(folder, study=STUDY, projects=PROJECTS):
    book = study/'03－五锤完整还原'
    archive = study/'绯蔷宫－五锤完整还原.zip'
    index = report.load(book/'对位信息.json')
    original = report.load(folder/'source-job.json')
    job = report.load(folder/'job.json')
    scene = report.load(folder/'scene.json')
    summary = report.summarize(scene)
    actors = report.load(folder/'snapshot-native.json')
    if (not job.get('roseCompact') or not summary.get('roseCompact') or not summary['verified']
            or rose_sequence.prepare(original) != job or index['source'] != rose_sequence.STOCK
            or report.validate(job) != 2148 or len(job['parts']) != 5
            or index['ids'] != [q['ids'] for q in job['parts']]):
        raise ValueError('需要同一版原稿的五锤独立工坊实测记录')
    rose_research.check_build(original, job, scene)
    grade = rose_sequence.judge(job, scene, actors, report.load(projects/'rose-models.json'))
    if (grade['correct'] != grade['expected'] or grade['correct'] != 1947 or grade['decorMatches'] != 293
            or grade['changedBare'] or grade['joins'] != 4):
        raise ValueError('五锤外观或吸附未通过')
    summary['finishSkins'] = grade
    parents = {}
    with zipfile.ZipFile(archive) as z:
        keys = [v['file'] for v in index['steps']]
        if (z.testzip() or sorted(t for t in z.namelist() if t.endswith('.template')) != keys
                or json.loads(z.read('对位信息.json')) != index):
            raise ValueError('实测目录与发放的压缩包不一致')
        for i, (record, link, entry) in enumerate(zip(scene['stages'], index['steps'], job['parts'], strict=True), 1):
            data = (folder/f'{i:02d}.template').read_bytes()
            parent = parents.get((record.get('snapParent') or '').rsplit('.', 1)[-1])
            if (not record.get('nativeRoundtrip') or record['changedOnUpload']
                    or record['anchor'] != link['anchor'] or parent != link['parent'] or (i > 1 and parent is None)
                    or len(entry['ids']) != link['count'] or record['count'] != link['count']
                    or list(record['plannedDelta']) != link['offset'] or data != z.read(link['file'])
                    or hashlib.sha256(data).hexdigest() != link['sha256']):
                raise ValueError(f'第 {i} 锤的模板或吸附点与交付包不符')
            parents.update({actor: idx for idx, actor, *_ in record['comparison']['pairs']})
            quantities = {v['item']: v['per'][i-1] for v in index['materials'] if v['per'][i-1]}
            if quantities != {key: v['required'] for key,v in record['materials'].items()}:
                raise ValueError(f'第 {i} 锤的材料与记录不一致')
    body = archive.read_bytes()
    meta = dict(summary=summary, steps=index['steps'], materials=index['materials'],
                zipSha256=hashlib.sha256(body).hexdigest())
    report.dump(projects/'rose-choices.json', index_variants(study, original))
    (projects/'RoseFive.zip').write_bytes(body)
    report.dump(projects/'rose-five.json',meta)
    return meta


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path, help='Finished five-stage TestMapArea worker folder')
    config = build(parser.parse_args().folder)
    print(config['zipSha256'], config['summary']['finishSkins'])
