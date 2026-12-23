"""Check every thumbnail in offline Chrome. Optionally audit other hosts or sizes."""
from browser import *
import argparse
cli=argparse.ArgumentParser(description=__doc__)
cli.add_argument('--scope',choices=['decor','building','Small','Medium','Large'],default='decor')
cli.add_argument('--label',default='',help='Use a separate local check result')
cli.add_argument('--find',default='',help='Limit to a local search, e.g. one glass series')
args=cli.parse_args()
scope=args.scope
if not args.label.replace('-','').isalnum() and args.label:cli.error('Bad label')
target=Path(os.environ.get('ARK_TEST_HTML',here.parent/'outputs/ARK-Architect.html')).resolve()
out=here/'output/skins'
out.mkdir(parents=True,exist_ok=True)
metrics=r"""imgs=>imgs.map(img=>{
 const w=img.naturalWidth,h=img.naturalHeight,c=document.createElement('canvas')
 c.width=w;c.height=h
 const ctx=c.getContext('2d')
 ctx.drawImage(img,0,0)
 const d=ctx.getImageData(0,0,w,h).data
 let painted=0,lit=0,edge=0,bright=0,translucent=0
 for(let i=0;i<w*h;i++){
  const a=d[i*4+3]
  if(a<10)continue
  const m=(d[i*4]+d[i*4+1]+d[i*4+2])/3
  painted++
  if(a<=239)translucent++
  if(m>8)lit++
  if(m>240)bright++
  if(i%w===0||i%w===w-1||i<w||i>=w*(h-1))edge++
 }
 return {title:img.closest('.skinTile').title,id:Number(img.dataset.thumb),painted,lit,edge,bright,translucent,glass:img.parentElement.classList.contains('glass')}
})"""
with sync_playwright() as pw:
    if desktop:b,p=native_page(pw,1540,942)
    else:
        b=pw.chromium.launch(channel=os.environ.get('ARK_CHANNEL','chrome'),headless=True,args=['--enable-webgl','--use-angle=d3d11','--enable-unsafe-swiftshader']+(['--disable-frame-rate-limit'] if scope=='building'else []))
        p=b.new_page(viewport={'width':1540,'height':942})
        p.context.set_offline(True)
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)[:180]))
    p.on('request',lambda r:errors.append(r.url[:80]) if external_request(r)else None)
    p.on('console',lambda m:errors.append(m.text[:170]) if m.type=='error'else None)
    p.set_default_timeout(35000)
    p.goto(url+'#skins',timeout=85000)
    p.wait_for_selector('.skinTile')
    if scope=='building':p.locator('#skinBuild').click()
    elif scope!='decor':p.locator('#skinFilter').select_option('DecorBox_'+scope)
    if args.find:
        if not args.label:cli.error('Supply a report label for a partial check')
        p.locator('#skinSearch').fill(args.find)
    report=out/('cards-check'+('-'+scope if scope!='decor' else '')+('-'+args.label if args.label else '')+'.json')
    expected=int(p.locator('#skinTotal').inner_text().split(' ')[0].replace(',',''))
    rows=[]
    while True:
        p.evaluate("""async()=>{const f=document.querySelector('#skinResults')
           for(let y=0;y<=f.scrollHeight+f.clientHeight;y+=Math.floor(f.clientHeight*.75)){
            f.scrollTop=y
            await new Promise(requestAnimationFrame)
            await new Promise(requestAnimationFrame)
           }}""")
        p.wait_for_function("Array.from(document.querySelectorAll('.skinTile')).every(x=>x.querySelector('img.loaded')?.naturalWidth>0)")
        rows+=p.locator('.skinTile img').evaluate_all(metrics)
        if scope!='building' or len(rows)%360==0 or len(rows)==expected:
            print(scope,len(rows),'of',expected,flush=True)
            report.write_text(json.dumps(rows,ensure_ascii=False),encoding='utf8')
        if p.locator('#skinNext').is_disabled():break
        p.locator('#skinNext').click()
    b.close()
    report.write_text(json.dumps(rows,ensure_ascii=False),encoding='utf8')
    blank=[v for v in rows if v['painted']<15]
    dark=[v for v in rows if v['lit']<v['painted']*.01]
    # Transparent black glass is a tint, not missing light. Require both a
    # visibly transparent image and an explicitly black, glass-only source.
    if dark:
        index=Path(os.getenv('ASA_STUDIO_CACHE',out/'index'))
        cat=json.loads((index/(os.getenv('ARK_SKIN_PROFILE','all')+'-catalog.json')).read_bytes())
        def source_black(row):
            slots=[cat['materials'][mats[slot]]for key,xf,mats in cat['looks'][row['id']]['parts']for _,_,slot in cat['models'][key]['groups']]
            return bool(row['glass'] and row['translucent']>.7*row['painted'] and slots and all(
                'glass' in m['name'].lower() and m.get('color')==[0,0,0] and not m.get('map') and 0<m.get('alpha',1)<1 for m in slots))
        tinted=[v for v in dark if source_black(v)]
        print('explicit transparent black glass',len(tinted),[v['title'] for v in tinted[:3]])
        dark=[v for v in dark if v not in tinted]
    print('unexplained black silhouettes',len(dark),dark[:3])
    clipped=[v for v in rows if v['edge']>10]
    print('visual coverage',len(rows),'blank',len(blank),blank[:5],'edge pixels',len(clipped),'errors',errors[:4])
    assert not errors and len(rows)==expected==len(set(v['id'] for v in rows)) and not blank and not dark and not clipped
