"""Refresh local static cosmetics, validate, then optionally switch the offline editor."""
from pathlib import Path
import argparse, hashlib, os, shutil, subprocess, sys
from sources import ROOT, BASE, CACHE, KIT, read
cli=argparse.ArgumentParser(description=__doc__)
cli.add_argument('--from-catalog',action='store_true',help='Use a complete existing catalog and skip DevKit and mod reads')
cli.add_argument('--catalog-only',action='store_true',help='Refresh the local indexes without packaging or installing an HTML')
cli.add_argument('--install',action='store_true',help='Switch the main editor after verification, keeping its previous HTML')
cli.add_argument('--browser-test',action='store_true',help='Check every decoration card in local Chrome')
cli.add_argument('--profile',choices=['all','decor'],default='all')
args=cli.parse_args()
if args.catalog_only and (args.browser_test or args.install):cli.error('--catalog-only cannot install the V1 application')
os.chdir(ROOT)
BASE.mkdir(parents=True,exist_ok=True)
src=BASE/'candidate.html'
live=ROOT.parent/'outputs/ARK-Architect.html'
backup=ROOT.parent/'local-data/editor-history'
env={**os.environ,'ARK_CONTENT':str(KIT/'Projects/ShooterGame/Content'),
     'ARK_SKIN_PROFILE':args.profile,'ARK_HTML':str(src),'ARK_TEST_HTML':str(src),
     'ARK_SKIP_LIBRARY':'0','ARK_MATERIAL_SHELL':'1','PYTHONUTF8':'1'}
def run(*argv):
    print('+',' '.join(map(str,argv)),flush=True)
    subprocess.run(argv,env=env,check=True,cwd=ROOT)
def python(name,*argv):run(sys.executable,'-B',name,*argv)
def stamp(p):
    if not p.is_file():return None
    with p.open('rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()

start=stamp(live)
if not args.from_catalog:
    if not (KIT/'Projects/ShooterGame/Content').is_dir():raise SystemExit('Check ASA_DEVKIT')
    python('skins/boxes.py')
    python('skins/builtin.py')
    run('dotnet','run','--project','skins/indexer','--','scan')
    python('skins/sources.py','decor')
    if args.profile!='decor':python('skins/sources.py',args.profile)
    run('node','skins/evidence.mjs')
    python('skins/geometry.py',args.profile)
    python('skins/collection.py',args.profile)
run('node','skins/library.test.mjs')
if args.catalog_only:raise SystemExit(0)
run('node','build.cjs')
if args.browser_test:python('test_skin_cards.py')
result=stamp(src)
print('Local editor',src,'SHA-256',result)
if args.install:
    if not (ROOT/'wikily/cache/library.json').is_file():
        raise SystemExit('Local Wikily pack is missing. The live editor has been left unchanged.')
    if not read(CACHE/(args.profile+'-validation.json'))['stats']['boxChoices']:
        raise SystemExit('No decoration choices found. The live editor has been left unchanged.')
    if start and start!=result:
        backup.mkdir(parents=True,exist_ok=True)
        old=backup/(start+'.html')
        if not old.exists():
            tmp=old.with_suffix('.partial')
            shutil.copyfile(live,tmp)
            if stamp(tmp)!=start:raise SystemExit('The previous editor changed during backup')
            tmp.replace(old)
        if stamp(old)!=start:raise SystemExit('Previously saved backup is inconsistent')
        print('Previous application',old)
    if stamp(live)!=start:raise SystemExit('The editor changed during refresh. The new file is still in work/output/skins.')
    src.replace(live)
    if stamp(live)!=result:raise SystemExit('Readback failed')
    print('Installed',live)
    studio=live.parent/'SkinStudio'
    studio.mkdir(exist_ok=True)
    for name in ('Open.html','Garden.html','Refresh.cmd','Archive.cmd'):
        data=(ROOT/'skins'/name).read_bytes()
        if name.endswith('.cmd'):data=data.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
        tmp=studio/(name+'.part')
        tmp.write_bytes(data)
        tmp.replace(studio/name)
