"""Content-addressed, local-only build snapshots. Never scan the user's game or drafts."""
from pathlib import Path
import argparse, hashlib, json, os, re, shutil, subprocess, tempfile
from datetime import datetime, timezone
ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'work'
STORE=ROOT/'local-data'
BUCKET=STORE/'objects'
MANIFESTS=STORE/'versions'

def read(path):
    return json.loads(path.read_bytes())

def digest(source):
    h=hashlib.sha256()
    with source.open('rb') as f:
        for b in iter(lambda:f.read(2**20),b''):
            h.update(b)
    return h.hexdigest()

def checked(root,name):
    if not name or Path(name).is_absolute() or ':' in name or '..' in Path(name).parts:
        raise ValueError('Invalid local name')
    p=(root/name).resolve()
    if not p.is_relative_to(root.resolve()) or p==root.resolve():raise ValueError('Not under local directory')
    return p

def tag(s):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,70}',s):raise ValueError('Invalid version name')
    return s

def obj(key):
    if not re.fullmatch('[a-f0-9]{64}',key):raise ValueError('Invalid checksum')
    return checked(BUCKET,key[:2]+'/'+key[2:])

def module_data():
    # Include JSON dependencies imported through the JS graph, not only
    # build.cjs's explicit reads. Never copy arbitrary untracked files.
    query="""const m=require('esbuild').buildSync({entryPoints:['src/app.js'],bundle:true,
        write:false,metafile:true,format:'iife',target:'chrome109'})
    console.log(JSON.stringify(Object.keys(m.metafile.inputs).filter(
        p=>!p.includes('node_modules/')&&p.endsWith('.json'))))"""
    observed=set(json.loads(subprocess.check_output(['node','-e',query],cwd=WORK)))
    allowed={'paint/palette.json','paint/regions.json','paint/skins.json',
             'tiers/placement.json','tiers/witnesses.json'}
    if observed-allowed:
        raise ValueError('New bundled data needs review: '+', '.join(sorted(observed-allowed)))
    return sorted(observed)

def comparison_photos(live):
    """Allow only local, camera-indexed Rose Palace frames from the installed build."""
    index=live/'Projects/index.json'
    if not index.is_file():return
    rows=read(index).get('rose',{}).get('cameras') or []
    if not rows:return
    if len(rows)!=9:raise ValueError('Unexpected camera list in installed example')
    gallery=live.parent/'方舟工坊实测/绯蔷宫皮肤复测/照片'
    if not gallery.is_dir():return  # The portable app still has its corridor pair.
    for i,row in enumerate(rows,1):
        for key,layer in [('mounted','native'),('menu','menu'),('rendered','preview'),('sequence','sequence')]:
            if key not in row:continue
            frame=gallery/f'{layer}-{i:02}.png'
            if not frame.is_file():continue
            if frame.resolve()!=frame or frame.stat().st_size>12*1024**2 or digest(frame)!=row[key]['sha256']:
                raise ValueError('Camera file differs from the installed example: '+frame.name)
            yield frame

def inputs(profile):
    # An explicit allowlist of the local assets read by build.cjs and its packs.
    if profile=='desktop':
        from desktop_build import FILES,PAIR,LIVE,THUMBS,LIBS
        from verify_desktop import library_of
        for src in inputs('all'):
            if src.is_relative_to(WORK):yield src
        yield WORK/'output/skins/index/deluxe-dyes.json'
        yield WORK/'output/skins/index/all-shapes.json'
        thumbnails=read(THUMBS/'index.json')
        yield THUMBS/'index.json'
        for thumb in sorted(set(thumbnails.values())):
            if not re.fullmatch('[a-f0-9]{24}',thumb):raise ValueError('Invalid thumbnail ID')
            yield THUMBS/(thumb+'.webp')
        for name in FILES:yield LIVE/name
        yield from comparison_photos(LIVE)
        from recording_assets import case_studies
        yield from case_studies(LIVE.parent/'方舟工坊实测')
        active=library_of(LIVE)
        if active.parent!=LIBS or not re.fullmatch('[a-f0-9]{24}',active.name):
            raise ValueError('Unexpected resource location')
        if digest(active/'catalog.db')[:24]!=active.name:raise ValueError('Invalid library revision')
        for name in PAIR:yield active/name
        return
    yield ROOT/'outputs/ARK-Architect.html'
    for name in module_data():yield WORK/name
    if profile!='baseline':
        for name in ('Open.html','Garden.html'):
            yield ROOT/'outputs/SkinStudio'/name
    for name in ['snap/catalog.json','snap/showcase.json','snap/starter.json','materials/library.json',
                 'mesh/meshes.json','mesh/meshes.bin','collision/shapes.json','tiers/fleet-index.json',
                 'terrain/atlas.json','terrain/clearing.json','terrain/foliage.json','terrain/hazards.json',
                 'terrain/context.json','terrain/cases.json','terrain/scenery.json','terrain/scenery.gz']:
        yield WORK/name
    if (WORK/'src/showcase.jpg').is_file():yield WORK/'src/showcase.jpg'
    for ident in ['405','2054','1459','452','452b']:
        yield WORK/('template-'+ident.rstrip('b')+'-building-'+str(int(ident.endswith('b')))+'.json')
        if ident!='452b':yield WORK/(ident+'.avif')
    for area in read(WORK/'terrain/atlas.json')['areas']:
        for prefix in ('','foliage-','scenery-'):yield WORK/('terrain/'+prefix+tag(area)+'.gz')
    for area in read(WORK/'terrain/context.json')['maps']:
        yield WORK/('terrain/map-'+tag(area)+'.png')
    cache=WORK/'wikily/cache'
    if (cache/'library.json').exists():
        yield cache/'library.json'
        yield cache/'resources.json'
        yield WORK/'tiers/eligible.json'
        rows={f['hash']:f for w in read(WORK/'tiers/eligible.json')['items'] for f in w['files']}
        resources=read(cache/'resources.json')
        for k,a in resources['binaries'].items():
            if not re.fullmatch(r'[0-9a-f]{64}',k):raise ValueError('Bad sample ID')
            yield cache/'gzip'/(k+'.gz')
            if a.get('model'):
                row=rows[k]
                base=cache/('unified-models' if row.get('skins') or row.get('from') else 'models')
                yield base/(k+'.json')
                yield base/(k+'.jpg')
        for k,a in resources['pictures'].items():
            if not re.fullmatch(r'(?:covers/[0-9a-f]{64}\.img|thumbs/[0-9a-f]{64}\.webp)',a['path']) or not re.fullmatch('[0-9a-f]{64}',k):raise ValueError('Unexpected cover name')
            yield checked(cache,a['path'])
    if profile=='baseline':return
    skins=WORK/'output/skins'
    for name in ['snap/catalog.json','meshes/meshes.bin','meshes/meshes.json','collision/shapes.json','boxes-mats.json']:
        yield skins/name
    cache=skins/'index'
    for name in ['inventory.json',profile+'-validation.json',profile+'-catalog.json']:
        yield cache/name
    cat=read(cache/(profile+'-catalog.json'))
    for kind,names,extension in [('shape',cat['models'],'.gz'),('maps2',cat['maps'],'.webp')]:
        for key in names:
            if not re.fullmatch('[0-9a-f]{26}',key):raise ValueError('Bad preview ID')
            yield cache/kind/(key+extension)

def save(version,profile,rev):
    path=MANIFESTS/(tag(version)+'.json')
    if path.exists():raise FileExistsError('That snapshot already exists. Choose another name.')
    source=subprocess.check_output(['git','rev-parse','--verify',tag(rev)+'^{commit}'],cwd=ROOT,text=True).strip()
    manifest={'schema':1,'name':version,'source':source,'time':datetime.now(timezone.utc).isoformat(),'profile':profile,'files':{}}
    records=manifest['files']
    stored=0
    for sourcefile in inputs(profile):
        key=sourcefile.relative_to(ROOT).as_posix()
        file=checked(ROOT,key)
        if not file.is_file() or file!=sourcefile:raise FileNotFoundError(key)
        sha=digest(file)
        size=file.stat().st_size
        dest=obj(sha)
        if not dest.exists():
            dest.parent.mkdir(parents=True,exist_ok=True)
            # Independent bytes, never hard links to the live editor or cache.
            with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False) as tmp:
                with file.open('rb') as fp:shutil.copyfileobj(fp,tmp,length=2**20)
            temp=Path(tmp.name)
            if digest(temp)!=sha:raise IOError('Input changed during snapshot: '+key)
            temp.replace(dest)
            stored+=size
        if dest.stat().st_size!=size:raise IOError('Object length mismatch')
        records[key]=[sha,size]
    if profile=='desktop':
        from desktop_build import LIVE
        import verify_desktop
        manifest['coverage']=verify_desktop.verify(verify_desktop.library_of(LIVE))
    elif profile!='baseline':
        manifest['coverage']=read(WORK/('output/skins/index/'+profile+'-validation.json'))['stats']
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x',encoding='utf8') as fp:json.dump(manifest,fp,ensure_ascii=False,indent=1)
    print('SAVED',version,len(records),'files',stored,'new bytes')
    verify(version)

def get(version):
    m=read(MANIFESTS/(tag(version)+'.json'))
    if m['schema']!=1 or m['name']!=version:raise ValueError('Mismatched version')
    return m

def verify(version,live=False):
    m=get(version)
    for k,(sha,size)in m['files'].items():
        p=checked(ROOT,k) if live else obj(sha)
        if not p.is_file() or p.stat().st_size!=size or digest(p)!=sha:raise IOError('Missing or changed: '+k)
    print('VERIFIED',version, 'live' if live else 'backup',len(m['files']),m['source'])

def restore(version,dest,app_only=False):
    target=checked(STORE,'restores/'+tag(dest))
    if target.exists():raise FileExistsError('Choose a new restore directory')
    verify(version)
    target.mkdir(parents=True)
    count=0
    manifest=get(version)
    for k,(sha,size)in manifest['files'].items():
        library=manifest['profile']=='desktop' and re.fullmatch(
            r'local-data/libraries/[a-f0-9]{24}/(catalog\.db|resources\.pack)',k)
        if app_only and not library and not k.startswith('outputs/'):continue
        if not library and not k.startswith(('work/','outputs/')):raise ValueError('Not an application asset')
        out=checked(target,k)
        out.parent.mkdir(parents=True,exist_ok=True)
        with obj(sha).open('rb') as fp,out.open('xb') as dst:shutil.copyfileobj(fp,dst,length=2**20)
        if digest(out)!=sha:raise IOError('Restore mismatch')
        count+=1
    print('RESTORED',count,target)

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    task=cli.add_subparsers(dest='action',required=True)
    task.add_parser('list')
    s=task.add_parser('snapshot');s.add_argument('version');s.add_argument('--profile',default='all',choices=['all','decor','baseline','desktop']);s.add_argument('--rev',default='HEAD')
    v=task.add_parser('verify');v.add_argument('version');v.add_argument('--live',action='store_true')
    r=task.add_parser('restore');r.add_argument('version');r.add_argument('name');r.add_argument('--app-only',action='store_true')
    a=cli.parse_args()
    if a.action=='list':
        for file in sorted(MANIFESTS.glob('*.json')):
            item=read(file);print(item['name'],item['time'],item['source'][:10],len(item['files']),'files')
    if a.action=='snapshot':save(a.version,a.profile,a.rev)
    if a.action=='verify':verify(a.version,a.live)
    if a.action=='restore':restore(a.version,a.name,a.app_only)
