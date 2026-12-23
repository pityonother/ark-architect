"""Publish only measured offline results and exported visual comparisons, without local profiles."""
from pathlib import Path
import json,statistics,shutil
from desktop_build import WORK,ROOT,OUT,LIVE,PAIR,FILES
from verify_desktop import library_of,check
from local_data import digest,read

target=ROOT/'outputs/V2-Review'
assets=target/'motion'
shots=OUT/'eaves'

def send(src,name):
    dst=assets/name
    shutil.copyfile(src,dst)
    check(digest(src)==digest(dst),name)

def measures(screen):
    result=[]
    for ver in ['200','201']:
        file=OUT/f'motion-installed-{screen}-{ver}'/'profile.json'
        rows=read(file)
        check(len(rows)==6 and all(len([v for v in rows if v['light']==k])==3 for k in ('studio','day')),'missing trials')
        check(all(r['frames']==150 and r['readback'] and r['filters']==r['light'] and
                  r['requests']==r['bytes']==r['pending']==r['errors']==0 and r['dpr']==1 and
                  r['restored'][:2]==[r['w'],r['h']] for r in rows),'motion integrity')
        check(len({r['project'] for r in rows})==1,'project variation')
        if ver=='201':check(all(r['restored'][2]=='still' and 'moving' in r['mode'] and r['hint'] for r in rows),'recovery')
        r=rows[0]
        check(all(t['backbuffer']==r['backbuffer'] for t in rows),'mixed capture resolutions')
        send(file,f'{screen}-{ver}.json')
        result.append(dict(edition=ver,project=r['project'],viewport=[r['w'],r['h']],minimum=r['backbuffer'][0],
            fps=round(statistics.median(t['fps']for t in rows),2),
            wait=round(statistics.median(t['waitMs']for t in rows),2),
            tris=sorted({t['triangles']for t in rows}),calls=sorted({t['draws']for t in rows})))
    old,new=result
    for k in ['project','viewport','tris','calls']:check(old[k]==new[k],k)
    check(old['minimum']==old['viewport'][0] and new['minimum']<old['minimum'],'drag resolution')
    return result

def main():
    assets.mkdir(parents=True,exist_ok=True)
    result=read(shots/'response.json')
    quality=read(OUT/'resource-201.json')
    lib=library_of(LIVE)
    check(digest(lib/PAIR[1])==quality['packSha256'] and quality['v1']['payloadEquivalent'],'unverified resource pack')
    check(result['templateSame'] and len(result['before'])==len(result['after'])==10,'light comparison')
    meta=dict(standard=measures('standard'),large=measures('large'),audit=read(OUT/'tek-audit.json')['summary'],
              light=[round(statistics.median(result[k]),2)for k in ('before','after')])
    check(meta['standard'][0]['project']==meta['large'][0]['project'],'scene changed')
    check(meta['audit']['files']==quality['templates'],'template audit not current')
    for key in ('before','after'):
        for light in ('studio','day','night'):
            for power in (0,100):
                name=f'{key}-{light}-{power}.png'
                send(shots/name,name)
            if light!='night':
                for num in ('1082','1141'):
                    name=f'{key}-{num}-{light}.png'
                    send(shots/name,name)
    for name in ('response.json','status.json','drag.png','loading.png'):send(shots/name,name)
    for name in ('resource-201.json','tek-audit.json'):send(OUT/name,name)
    send(OUT/'share-hillside.html','山坡双层住宅-泰克.html')
    page=(WORK/'desktop/motion-review.html').read_text(encoding='utf8')
    check(page.count('@@DATA@@')==1,'report template')
    dst=target/'泰克屋檐与镜头.html'
    dst.write_text(page.replace('@@DATA@@',json.dumps(meta,ensure_ascii=False).replace('<',r'\u003c')),encoding='utf8')
    manifest={'app':{k:digest(LIVE/k)for k in FILES},'library':{k:digest(lib/k)for k in PAIR},
              'files':{f.name:digest(f) for f in sorted(assets.iterdir()) if f.is_file() and f.name!='checksums.json'},
              'report':digest(dst)}
    (assets/'checksums.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf8')
    print(dst,len(manifest['files']),'files','light switch',meta['light'])

if __name__=='__main__':main()
