"""Read uncooked ASA DecorBox CDOs, named meshes, snap sets and collision geometry.
Run with python -B skins/boxes.py from work. All new caches stay in output/skins.
"""
from pathlib import Path
import sys,subprocess,json,os
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/x) for x in ('snap','mesh','collision')]
from catalog import DEFAULT_ROOT,Library,classpath
import extract
cache=root/'output/skins'
cache.mkdir(exist_ok=True,parents=True)
for sub in ['snap','collision','meshes']:(cache/sub).mkdir(exist_ok=True)
kit=Path(os.environ.get('ASA_DEVKIT',DEFAULT_ROOT.parents[2]))
content=kit/'Projects/ShooterGame/Content'
os.environ['ARK_CONTENT']=str(content)
extract.root=content
data=Library(content)
items=[]
for size,zh in [('Small','小型装饰箱'),('Medium','中型装饰箱'),('Large','大型装饰箱')]:
 path=classpath('/Game/PrimalEarth/Structures/DecorBox/StructureBP_DecorBox_'+size)
 data.add(path,True)
 c=data.classes[path]
 assert c['tag']=='DecorBox_'+size and c['mesh'].endswith('SM_DecorBox_'+size) and c['item'].endswith('PrimalItemStructure_DecorBox_C')
 items.append({'structure':path})
 c.update(zh=zh,material='其他',itemZh='装饰箱',name='Decorative Box '+size)
assert not data.errors,data.errors
out=cache/'snap/catalog.json'
out.write_text(json.dumps(dict(classes=data.classes,snaps=data.snapsets,ruleDefs=data.rule_definitions),ensure_ascii=False),encoding='utf8')
(cache/'snap/template-boxes.json').write_text(json.dumps(dict(entries=items)),encoding='utf8')
extract.HERE=cache/'collision'
extract.build(output=cache/'collision')
subprocess.run([sys.executable,'-B',str(root/'mesh/mesh_cache.py'),'--kit',str(kit),'--catalog',str(out),'--templates',str(cache/'snap'),'--out',str(cache/'meshes'),'--detail','2'],check=True,cwd=root)
mm=json.loads((cache/'meshes/meshes.json').read_bytes())
col=json.loads((cache/'collision/shapes.json').read_bytes())
assert set(mm)==set(col['classes'])==set(data.classes)
for k in mm:print(k.split('.')[-1],mm[k]['bounds'],mm[k]['materialPaths'],col['models'][col['classes'][k]]['kind'])
sys.path.insert(0,str(root/'materials'))
import bake
mats={p:bake.bake(p) for p in set(p for m in mm.values() for p in m['materialPaths'] if p)}
(cache/'boxes-mats.json').write_text(json.dumps({'definitions':mats,'maps':bake.maps}),encoding='utf8')
