"""Build or refresh a verified Windows installation without touching the V1 editor or personal drafts."""
from pathlib import Path
import argparse,os,subprocess,sys,tempfile,json,shutil,uuid,hashlib
from local_data import ROOT, WORK, STORE, checked, digest
from verify_desktop import verify,library_of
OUT=WORK/'output/desktop'
THUMBS=OUT/'thumbs'
LIVE=ROOT/'outputs/ARK-Architect-V2'
LIBS=STORE/'libraries'
EXE='ARK Architect.exe'
PROJECTS=OUT/'projects'
WORKER=['DevKit/'+name+'.py' for name in ('report','scene','verdict','worker','dreamhouse','cosmetic_trial',
                                         'rose_sequence','finish_sequence','placement_log','inspection_mesh')]
INSPECTOR=['DevKit/inspector/'+name for name in ('placements.html','placements.css','placements.js','licenses.txt','mesh-paths.gz')]
EXAMPLES=['Projects/'+name for name in (
    'index.json','clock.arkwork','original.arkwork','rose.arkwork','clock.jpg','rose.jpg',
    'clock.json','original.json','clock.template','01-base.json','02-part.json','RoseWalk.zip',
    '01-base.template','02-part.template','alignment.json','读取说明.txt',
    'clock-site.jpg','clock-preview.jpg','rose-site.jpg','rose-preview.jpg','实测说明.md','备料表.md')]
PHOTO_SET=['rose-'+layer+'.png' for layer in ('rendered','mounted','menu')]
example_dir=PROJECTS if (PROJECTS/'index.json').is_file() else LIVE/'Projects'
if all((example_dir/n).is_file() for n in PHOTO_SET):
    EXAMPLES.extend('Projects/'+n for n in PHOTO_SET)
if (example_dir/'index.json').exists() and 'sequence' in json.loads((example_dir/'index.json').read_text('utf-8-sig'))['rose']:
    EXAMPLES.extend('Projects/'+n for n in ('RoseFinish.zip','rose-models.json','rose-sequence.png'))
    if (example_dir/'rose-five.json').is_file():
        EXAMPLES.extend(('Projects/rose-five.json','Projects/RoseFive.zip'))
        if (example_dir/'rose-choices.json').is_file():
            EXAMPLES.append('Projects/rose-choices.json')
FILES=[EXE,'App/index.html','App/bootstrap.js','App/editor.js','App/styles.css','App/viewer.js',
       'App/viewer.html','App/licenses.txt','从旧版迁移.html','刷新本机资源库.cmd','打开作品试阅.cmd','快速入门.md',
       *WORKER,*INSPECTOR,*EXAMPLES,'library.json']
PAIR=('catalog.db','resources.pack')

def call(*args,cwd=ROOT,env=None):
    print('+',*(str(x) for x in args),flush=True)
    subprocess.run(list(args),cwd=cwd,env=env,check=True)
def put(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    Path(f.name).replace(path)
    if digest(path)!=hashlib.sha256(data).hexdigest():raise IOError('Write verification failed '+path.name)
def config(base,lib):
    return (json.dumps({'directory':Path(os.path.relpath(lib,base)).as_posix(),
        'indexSha256':digest(lib/'catalog.db')},indent=2)+'\n').encode()

def library(rebuild,use=None):
    LIBS.mkdir(exist_ok=True,parents=True)
    if not use and (not THUMBS.joinpath('index.json').is_file() or rebuild):
        call('node','desktop/thumbs.cjs',THUMBS,cwd=WORK)
    with tempfile.TemporaryDirectory(prefix='.prepare-',dir=LIBS) as directory:
        stage=Path(directory)
        if use:
            src=Path(use).resolve(strict=True)
            for k in PAIR:shutil.copyfile(src/k,stage/k)
        else:
            env={**os.environ,'ARK_THUMB_DIR':str(THUMBS),'ARK_SKIN_PROFILE':'all'}
            call('node','--disable-warning=ExperimentalWarning','desktop/catalog.cjs',stage,cwd=WORK,env=env)
        summary=verify(stage)
        if not summary.get('thumbnails') or not summary['templates'] or not summary['decor']:
            raise ValueError('No valid local assets to publish')
        key=digest(stage/'catalog.db')[:24]
        dest=checked(LIBS,key)
        if dest.is_dir():
            if any(digest(dest/n)!=digest(stage/n)for n in PAIR):raise IOError('The existing library has changed')
        else:
            # Publish the pair only after the complete pack and SQLite relations are checked.
            dest.mkdir()
            for n in PAIR:
                shutil.copyfile(stage/n,dest/n)
                if digest(dest/n)!=digest(stage/n):raise IOError('Failed to verify '+n)
    return dest

def make(stage,lib,assets_only,reuse_host=False):
    if assets_only:
        for f in FILES[:-1]:
            target=stage/f
            target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(LIVE/f,target)
    else:
        if reuse_host:
            # UI-only patch. The installed host may still be in use. Reuse
            # exactly its bytes in staging, run the isolated checks as usual.
            shutil.copyfile(LIVE/EXE,stage/EXE)
        else:
            call('powershell.exe','-NoProfile','-NonInteractive','-File',ROOT/'tools/desktop_icon.ps1')
            call('dotnet','restore','desktop/ArkArchitect.csproj','--locked-mode','--nologo','-v','minimal')
            call('dotnet','publish','desktop/ArkArchitect.csproj','--no-restore','--nologo','-o',stage,'-c','Release','-v','minimal')
        call('node','desktop/bundle.cjs',stage/'App',cwd=WORK)
        for name in WORKER:
            put(stage/name,(WORK/'devkit'/Path(name).name).read_bytes())
        projects=PROJECTS if (PROJECTS/'index.json').is_file() else LIVE/'Projects'
        for name in EXAMPLES:
            put(stage/name,(projects/Path(name).name).read_bytes())
        shutil.copyfile(WORK/'desktop/migrate.html',stage/'从旧版迁移.html')
        shutil.copyfile(ROOT/'docs/desktop.md',stage/'快速入门.md')
        (stage/'刷新本机资源库.cmd').write_bytes((WORK/'desktop/Refresh.cmd').read_bytes().replace(b'\r\n',b'\n').replace(b'\n',b'\r\n'))
        (stage/'打开作品试阅.cmd').write_bytes((WORK/'desktop/Rose.cmd').read_bytes().replace(b'\r\n',b'\n').replace(b'\n',b'\r\n'))
    (stage/'library.json').write_bytes(config(stage,lib))
    for name in FILES:
        if not (stage/name).is_file():raise IOError('Missing compiled file: '+name)
    if (stage/'App/index.html').stat().st_size>200000:raise ValueError('Embedded assets in the desktop shell')
    if sum((stage/n).stat().st_size for n in FILES)>32*1024**2:raise ValueError('Desktop distribution grew unexpectedly')
    if library_of(stage)!=lib.resolve():raise ValueError('Invalid library path')

def install(stage,lib,assets_only):
    if LIVE.is_symlink() or LIVE.resolve().parent!=ROOT/'outputs':raise ValueError('Unexpected output path')
    LIVE.mkdir(parents=True,exist_ok=True)
    target=FILES[-1:] if assets_only else FILES
    old={};changes={}
    for k in target:
        path=checked(LIVE,k)
        b=config(LIVE,lib) if k=='library.json' else (stage/k).read_bytes()
        prior=path.read_bytes() if path.exists() else None
        if prior==b:continue
        changes[k]=b
        if prior is not None:old[k]=prior
    if old:
        history=STORE/'desktop-history'/uuid.uuid4().hex
        for n,content in old.items():put(history/n,content)
        print('Previous files',history)
    committed=[]
    try:
        for k,data in changes.items():
            p=checked(LIVE,k)
            if (p.read_bytes()if p.exists()else None)!=old.get(k):raise IOError('Concurrent update to '+k)
            put(p,data);committed.append(k)
        if library_of(LIVE)!=lib.resolve():raise ValueError('Install verification')
        for k in FILES[:-1]:
            if digest(LIVE/k)!=digest(stage/k):raise ValueError('Unexpected version: '+k)
    except BaseException:
        for k in reversed(committed):
            if k in old:put(checked(LIVE,k),old[k])
        raise
    print('INSTALLED',LIVE/EXE,'LIBRARY',lib,'changed',len(changes))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--install',action='store_true',help='Switch to verified files; default is build-only')
    parser.add_argument('--refresh',action='store_true',help='Read the installed mods and DevKit caches before publishing')
    parser.add_argument('--library-only',action='store_true',help='Reuse the installed executable and update only the library pointer')
    parser.add_argument('--reuse-host',action='store_true',help='Rebuild the UI with the unchanged installed native host')
    parser.add_argument('--from-library',type=Path,help='Use a verified pack/index pair, skip source extraction')
    parser.add_argument('--verify-v1',action='store_true',help='Compare every V1 block when publishing the same dataset')
    parser.add_argument('--thumbnails',action='store_true',help='Re-render every basic piece thumbnail')
    args=parser.parse_args()
    if args.refresh and args.from_library:parser.error('Choose either --refresh or --from-library')
    if args.reuse_host and args.library_only:parser.error('--reuse-host makes a client update, choose one mode')
    if (args.library_only or args.reuse_host) and not (LIVE/EXE).is_file():parser.error('No previous desktop installation')
    if args.refresh:
        call(sys.executable,'-B','skins/rebuild.py','--catalog-only',cwd=WORK)
        call(sys.executable,'-B','skins/frontier_colors.py',cwd=WORK)
    OUT.mkdir(parents=True,exist_ok=True)
    lib=library(args.thumbnails or args.refresh,args.from_library)
    if args.verify_v1:print('V1',verify(lib,ROOT/'outputs/ARK-Architect.html')['v1'])
    stage=OUT/'publish'
    stage.mkdir(exist_ok=True)
    make(stage,lib,args.library_only,args.reuse_host)
    # A change in local mod availability can change both the counters and the
    # thumbnail. Render in the isolated candidate before switching the live app.
    if args.refresh and (STORE/'collections/changqing/index.json').is_file():
        call(sys.executable,'-B',ROOT/'tools/group_templates.py','--refresh-covers','--exe',stage/EXE)
        lib=library(False)
        (stage/'library.json').write_bytes(config(stage,lib))
        if library_of(stage)!=lib.resolve():raise ValueError('Invalid library after cover refresh')
    # Launch the real packaged EXE in an isolated disposable workspace first.
    env={**os.environ,'ARK_V2_EXE':str(stage/EXE)}
    call(sys.executable,'-B','desktop/host_test.py','--empty',cwd=WORK,env=env)
    call(sys.executable,'-B','desktop/host_test.py',cwd=WORK,env=env)
    if not args.library_only:
        call(sys.executable,'-B','desktop/lab_test.py',cwd=WORK,env=env)
        call(sys.executable,'-B','desktop/hammer_roundtrip.py',stage/'Projects',
             '--exe',stage/EXE,'--exact-bytes',
             *(['--rose-sequence'] if 'Projects/RoseFinish.zip' in EXAMPLES else []),cwd=WORK,env=env)
    print('VERIFIED DESKTOP',stage/EXE)
    if args.install:install(stage,lib,args.library_only)
if __name__=='__main__':main()
