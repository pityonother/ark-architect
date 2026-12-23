"""Package a replayable local report, leaving the browser profiles and user projects out."""
from pathlib import Path
from local_data import ROOT, WORK, digest, read
from desktop_build import FILES, OUT, LIVE, EXE, PAIR
from verify_desktop import library_of
import json, shutil, statistics

REPORT=ROOT/'outputs/V2-Review'
DATA=OUT/'benchmark'
V1=ROOT/'outputs/ARK-Architect.html'

def check(ok,reason):
    if not ok:raise ValueError(reason)

def publish(source,name):
    dest=REPORT/name
    shutil.copyfile(source,dest)
    check(digest(dest)==digest(source),name)

def main():
    result=read(DATA/'results.json')
    quality=read(OUT/'resource-validation.json')
    lib=library_of(LIVE)
    check(digest(lib/PAIR[1])==quality['packSha256'],'Run verify_desktop on the installed library')
    check(quality['v1']['payloadEquivalent'],'Unverified V1 equivalence')
    check(result['trials']>=3 and len(result['data'])==8*result['trials'],'Trial count')
    REPORT.mkdir(exist_ok=True)
    meta={'trials':result['trials'],'scenes':result['scenes'],'time':result['time'],
          'v1':V1.stat().st_size,'desktop':sum((LIVE/k).stat().st_size for k in FILES),
          'exe':(LIVE/EXE).stat().st_size,'lib':sum((lib/k).stat().st_size for k in PAIR),
          'assets':quality['assets'],'counts':quality['counts'],'objects':quality['objects']}
    rows=[]
    versions=set()
    for scene in ('starter','steampunk','garden','empty'):
        v=meta['scenes'][scene]
        records=[r for r in result['data']if r['scene']==scene]
        check(len({r['template']for r in records})==1,'Different templates')
        check(len({r['gpu']for r in records})==1,'Different GPU')
        check(all(not r.get('sync')and not r.get('texErrors')for r in records),'Cold synchronous reads or missing textures')
        versions.update(r['engine']for r in records)
        v['distinct']=int(statistics.median(sum(g['count']for g in r['groups'].values())for r in records if r['version']=='V2'))
        for version in ('V1','V2'):
            a=v[version]
            ms=[r['launchMs']for r in records if r['version']==version]
            check(len(ms)==result['trials'],'Missing trial')
            a['range']=[min(ms),max(ms)]
            shot=version+'-'+scene+'.png'
            first=next(r for r in records if r['version']==version and r['iteration']==1)
            check(digest(DATA/shot)==first['viewportHash'],'Screenshot mismatch')
            publish(DATA/shot,shot)
        rows.append([scene,v['V1']['launchMs'],v['V2']['launchMs'],v['V1']['totalMiB'],v['V2']['totalMiB']])
    meta['engine']=' / '.join(sorted(versions))
    meta['gpu']=result['data'][0]['gpu']
    for s in ('garden','steampunk'):
        publish(OUT/('share-'+s+'.html'),s+'.html')
    for image in ('workspace.png','garden.png','steampunk.png'):
        publish(OUT/image,image)
    publish(DATA/'results.json','performance.json')
    publish(OUT/'resource-validation.json','resources.json')
    manifest={'v1':digest(V1),'program':{k:digest(LIVE/k)for k in FILES},
              'library':{k:digest(lib/k)for k in PAIR},'measurements':digest(REPORT/'performance.json')}
    (REPORT/'checksums.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    page=(WORK/'desktop/review.html').read_text(encoding='utf-8')
    check(page.count('@@RESULTS@@')==1,'Report template')
    (REPORT/'对照报告.html').write_text(page.replace('@@RESULTS@@',json.dumps(meta,ensure_ascii=False).replace('<',r'\u003c')),encoding='utf-8')
    print('Desktop',meta['desktop'],'Library',meta['lib'])
    for row in rows:print(*row)
    print(REPORT/'对照报告.html')

if __name__=='__main__':main()
