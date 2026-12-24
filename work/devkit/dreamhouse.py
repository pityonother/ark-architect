"""Opt-in local compatibility test for an installed, previously measured mod build.

Do not infer executable paths from a template. Use exactly the three known
cooked containers from the local game library. Never write to the game or
DevKit directories, or change cosmetic ownership/availability.
"""
import hashlib
import os
from pathlib import Path
import shutil
import tempfile
import time

PACK = 'DollhouseDeluxepakchunk0-Windows'
VERSION = '1375642_9404233'
DIGESTS = {
    'pak': '3b3fa79d720bd0e641a8eb460a22d2c54494d8c78a765d559188b39e0e76bd51',
    'ucas': 'd256f193edc1588bca88318d40e42458a4951d01e451b311927ad95371604139',
    'utoc': 'ad4f2d6ceca82d59a5b42d454fe1fc9cedc25f1609af0adf1dba78656b62df05',
}


def source_dir():
    base = os.environ.get('ARK_ARCHITECT_ASA') or str(
        Path(os.environ.get('ProgramFiles(x86)', 'C:/Program Files (x86)'))/
        'Steam/steamapps/common/ARK Survival Ascended')
    return (Path(base)/'ShooterGame/Binaries/Win64/ShooterGame/Mods/83374'/VERSION/
            'DollhouseDeluxe/Content/Paks/Windows')


def prepare(target, source=None):
    source = source or source_dir()
    for ext, digest in DIGESTS.items():
        name = PACK+'.'+ext
        if not (source/name).is_file():
            raise FileNotFoundError('未找到本机 Deluxe Dreamhouse 9404233。请关闭试验选项或检查游戏库目录。')
        file = target/name
        with (source/name).open('rb') as src, file.open('xb') as dst:
            shutil.copyfileobj(src,dst,1024*1024)
        with file.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=digest:
                raise RuntimeError('本机皮肤包不同于已验证的版本，未挂载。')
    if {p.name for p in target.iterdir()}!={PACK+'.'+k for k in DIGESTS}:
        raise RuntimeError('测试挂载路径有额外的文件')
    return ['-UsePaks','-pak','-UseIoStore','-LookLooseFirst','-pakdir="'+target.as_posix()+'"',
            '-ini:Engine:[/Script/UnrealEd.CookerSettings]:cook.AllowCookedDataInEditorBuilds=True,s.AllowUnversionedContentInEditor=1',
            '-ini:Engine:[ConsoleVariables]:cook.AllowCookedDataInEditorBuilds=1,s.AllowUnversionedContentInEditor=1',
            '-DisablePlugins=HoudiniEngine,HoudiniNiagara',
            '-ini:Engine:[SystemSettings]:s.AllowUnversionedContentInEditor=1,cook.AllowCookedDataInEditorBuilds=1']


REGISTER = """
u=unreal
u.SystemLibrary.execute_console_command(owned_world,
    'PackageName.RegisterMountPoint /DollhouseDeluxe/ ../../../ShooterGame/Mods/DollhouseDeluxe/Content/')
m=u.load_object(None,'/DollhouseDeluxe/ModDataAsset_DollhouseDeluxe.ModDataAsset_DollhouseDeluxe')
if not m or len(m.mod_custom_cosmetic_entries)!=11:
    raise RuntimeError('未从已挂载的模组读取到预期的皮肤列表')
items=[q.export_text() for q in m.mod_custom_cosmetic_entries]
counts={}
for key,name in [(48119,'GardenStructures'),(48121,'CraftingUtilities'),(48115,'DeluxeSet'),(48117,'DeluxeOrnExt')]:
    n='StructureBP_'+name
    ref='/DollhouseDeluxe/Blueprints/'+n+'.'+n+'_C'
    if not any('CosmeticID='+str(key)+',' in q and ref in q for q in items):
        raise RuntimeError('本地皮肤配置和登记编号不匹配')
    a=u.load_class(None,ref)
    fields=u.get_default_object(a).get_editor_property('SkinData') if a else []
    if not fields:
        raise RuntimeError('未能从皮肤蓝图读取变体')
    counts[str(key)]=len(fields)
RESULT=dict(registered=len(items),loaded=counts)
"""


class LocalCosmetics:
    def __init__(self):
        self.mount = Path(tempfile.mkdtemp(prefix='ark-pie-dreamhouse-'))

    def cleanup(self):
        # Only called after the editor has exited. Do not descend into anything
        # else that could have been introduced into this private folder.
        for ext in DIGESTS:
            (self.mount/(PACK+'.'+ext)).unlink(missing_ok=True)
        self.mount.rmdir()

    def flags(self):
        return prepare(self.mount)

    def register(self, worker):
        worker.status('mount','正在从本机皮肤模组加载花园、室内和建筑蓝图')
        result=worker.server.t_run_python(code=worker.code()+REGISTER, timeout_s=320)['result']
        worker.info['cosmetics']=dict(version=VERSION, **result)

    @staticmethod
    def follow(worker, module, load, dump):
        """Report this experiment separately. Native verification stays immutable."""
        worker.status('variants','原生施工结束，正在记录未补应用的实体模型')
        source = worker.code(playing=True)+f"""module=Path({str(module)!r})
ns={{}}
exec(compile((module/'cosmetic_trial.py').read_text('utf-8'),'cosmetic_trial.py','exec'),ns)
trial=ns['Trial'](ops,folder)
before=trial.snapshot('native')
queue=trial.start('menu')
RESULT=dict(native=before,queue=queue)
"""
        initial = worker.server.t_run_python(code=source,timeout_s=180)['result']
        deadline = time.monotonic()+180+initial['queue']['planned']*1.5
        while True:
            worker.check()
            if time.monotonic()>deadline:
                (worker.folder/'cancel-follow').touch()
                raise TimeoutError('补应用超时，已保留原生结果')
            info=load(worker.folder/'menu-menu.json')
            if info['state']=='cancelled':
                worker.warnings.append('已停止变体补应用。原版施工仍可单独查看。')
                return
            if info['state']=='error':
                raise RuntimeError('补应用已停止。'+str(info.get('errors',''))[-140:])
            if info['state']=='complete':
                break
            worker.status('variants','原版建造结果已保存，正在用游戏的变体菜单逐件补应用。',
                          variantSent=info['sent'],variantTotal=info['sent']+info['pending'])
            time.sleep(1)
        data=compare_runs(load(worker.folder/'job.json'),load(worker.folder/'snapshot-native.json'),
                          load(worker.folder/'snapshot-menu.json'))
        worker.summary['appearanceTrial']=dict(data,version=VERSION,requests=info['sent'],
                                               skipped=len(info['skipped']),seconds=info['seconds'])
        dump(worker.folder/'summary.json',worker.summary)


def compare_runs(job, before, after):
    """Compare the two phases by original project ID. Never equate VRT with a model match."""
    plan={i:e for p in job['parts'] for i,e in zip(p['ids'],p['template']['entries'])}
    rows=[{r['id']:r for r in s} for s in (before,after)]
    if not (set(plan)==set(rows[0])==set(rows[1])) or len(plan)!=len(before) or len(plan)!=len(after):
        raise ValueError('实测两轮的实体编号不一致')
    result=dict(requested=0,boxes=0,native=0,menu=0,boxNative=0,boxMenu=0,changedModels=0)
    for i,e in plan.items():
        strings=(e.get('skinData') or {}).get('stringParams') or []
        if e.get('skinId')!=1375642 or not any(str(x).startswith('VRT^') for x in strings):
            continue
        isbox='/DecorBox/' in e['structure']
        result['requested']+=1
        result['boxes']+=int(isbox)
        meshes=[]
        for phase,table in zip(('native','menu'),rows):
            item=table[i]
            if item['cl']!=e['structure'] or item['name']!=rows[0][i]['name']:
                raise ValueError('实体已发生变化')
            if (item['skin']==e['skin'] and item['mod']==e['skinId'] and item['cosmetic']==e['skinVariant']
                    and item['strings']==strings):
                result[phase]+=1
                result['box'+phase.capitalize()]+=int(isbox)
            meshes.append(sorted(v['asset'] for v in item['visible']))
        result['changedModels']+=int(meshes[0]!=meshes[1])
    return result
