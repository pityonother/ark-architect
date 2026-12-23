from pathlib import Path
import zipfile,shutil,json,hashlib,sys
here=Path(__file__).resolve().parent
out=here.parent/'outputs'
only_materials='--material-source' in sys.argv
src=out/('ARK-Architect-Materials-source.zip' if only_materials else 'ARK-Architect-source.zip')
with zipfile.ZipFile(src,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=8) as z:
 for mask in ('src/*','tiers/*.js','tiers/*.cjs','tiers/*.mjs','tiers/*.py','tiers/index.html','tiers/fleet.css','tiers/fleet-index.json','tiers/eligible.json','tiers/sequence_seeds.json','tiers/Roof-270.html','tiers/Steampunk-212.html','tiers/style.css','tiers/review.css','tiers/placement.json','tiers/witnesses.json','tiers/Construction-212.md','recording/*.py','recording/*.html','roof/bench.cjs','roof/scene.js','roof/proof.html','roof/proof.js','roof/verify.py','tiers/report.json','tiers/README.md','wikily/*.py','wikily/*.js','wikily/*.mjs','wikily/*.cjs','wikily/*.css','wikily/*.md','wikily/start.html','terrain/*.py','terrain/*.js','terrain/*.mjs','terrain/*.css','terrain/*.md','terrain/cases.json','terrain/verification.json','terrain/texture-check.json','terrain/study.json','terrain/examples.json','terrain/proof.json','terrain/scenery-check.json','terrain/foliage-check.json','snap/bundled-classes.json','order/*.py','order/*.mjs','order/*.js','order/*.md','order/study.json','support/*.py','support/*.md','support/*.mjs','support/*.js','support/*.json','paint/*.js','paint/*.mjs','paint/*.py','paint/README.md','paint/regions.json','paint/skins.json','paint/palette.json','paint/package.json','collision/*.py','collision/*.mjs','collision/*.js','collision/*.md','collision/*.json','snap/*.py','snap/*.mjs','snap/*.js','snap/starter.json','snap/showcase.json','snap/evidence.md','materials/read.py','materials/check.py','materials/bake.py','texture/*.py','native/*.py','materials/coverage.json','exchange/*','mesh/*.py','mesh/*.mjs','mesh/package*.json','*.avif','*.py','*.mjs','*.cjs','package*.json','template-*.json','results.json','README.md'):
  for f in sorted(here.glob(mask)):
   if f.is_file() and f.name!='baseline-audit.js':z.write(f,'work/'+f.relative_to(here).as_posix())
with zipfile.ZipFile(src) as z:
 assert z.testzip() is None
 assert 'work/src/app.js' in z.namelist() and 'work/mesh/mesh_cache.py' in z.namelist() and 'work/wikily/gallery.js' in z.namelist() and 'work/tiers/convert.js' in z.namelist()
 assert not any(k.lower().endswith(('.template','.dll','.pdb','.uasset','.log','.txt')) for k in z.namelist())
 assert all('work/'+k in z.namelist() for k in ['tiers/placement.json','tiers/witnesses.json','tiers/review.css','tiers/buildability.js','recording/Recorder.html','order/plan.js','order/simulate.js','order/fixtures.mjs','support/support.js','collision/shapes.json','paint/palette.json','src/finish.js','src/planning.js','snap/bundled-classes.json','terrain/verdict.js','terrain/site-ui.js','terrain/terrain.test.mjs','terrain/proof.py','terrain/examples.json','terrain/evidence.md','test_site.py','mesh/scene-reduce.mjs'])
 print('ZIP',len(z.namelist()),'files')
if only_materials or '--source-only' in sys.argv:sys.exit(0)
def install_extra(file,target):
 if '--library-only' in sys.argv and target.is_file():return
 shutil.copyfile(file,target)
install_extra(here/'output/playwright/court-night-ui.png',out/'Editor.png')
install_extra(here/'output/playwright/court-day.png',out/'Courtyard-Day.png')
install_extra(here/'output/playwright/court-night.png',out/'Courtyard-Night.png')
summary='# 方舟建筑工坊 · 静态证据与复核方法\n\n本页合并了地形、施工顺序、支撑、碰撞、染色和吸附六个模块的记录。源码包中文件名以 work 为根。各数字均来自本机静态检查与离线样本，没有运行游戏。\n\n'
for detail in ('terrain/evidence.md','order/evidence.md','support/evidence.md','collision/evidence.md','paint/README.md','snap/evidence.md'):
 summary+='\n\n---\n\n'+(here/detail).read_text('utf8')
if '--library-only' not in sys.argv or not (out/'Placement-Evidence.md').is_file():(out/'Placement-Evidence.md').write_text(summary,encoding='utf8')
install_extra(here/'output/playwright/plan.png',out/'Construction.png')
assert (out/'Tek-Courtyard.json').read_bytes()==(here/'snap/showcase.json').read_bytes()
install_extra(here/'output/playwright/report1459.png',out/'Night-Sky-comparison.png')
assert (out/'Tek-Glasshouse-3x3.json').read_bytes()==(here/'snap/starter.json').read_bytes()
s=(out/'ARK-Architect.html').read_text('utf8')
assert '@@DATA@@' not in s and '@@MESH@@' not in s and '<script src=' not in s and '@@WIKILY@@' not in s
full_library='id="wk-index"' in s
del s
if full_library:
 shutil.copyfile(here/'wikily/start.html',out/'Wikily.html')
 for name in ['Wikily-Index.csv','Wikily-Files.csv','Wikily-Templates.zip']:
  copy_from=here/'wikily/cache'/name
  if copy_from.is_file() and (not (out/name).is_file()or copy_from.read_bytes()!=(out/name).read_bytes()):
   shutil.copyfile(copy_from,out/name)
  assert (out/name).is_file()
install_extra(here/'output/playwright/verdictwest.png',out/'Site-Check.png')
install_extra(here/'output/playwright/clutter.png',out/'Site-Clearance.png')
study=json.loads((here/'terrain/study.json').read_bytes())
examples=json.loads((here/'terrain/examples.json').read_bytes())
members={o['file'] for r in study['samples'].values() for o in r['files'].values()}
members.update(o['file'] for o in examples.values())
package=out/'ARK-Architect-PVE.zip'
top=['ARK-Architect.html','Terrain-Review.html','Placement-Evidence.md']
readme="""方舟建筑工坊　·　PvE 地表检查

请完整解压，打开 Terrain-Review.html 看用法和示例，或双击 ARK-Architect.html 直接编辑。
建议使用桌面版 Edge 或 Chrome。模型和地形已在 HTML 内，可以离线使用。

1. 从右侧「地形」载入 GTP HQ 3.0 或在顶部导入自己的模板。
2. 打开「选址」，点地图或输入坐标。查看地形结论。点「查看原地改法」预览改动，确认后可以撤销。
3. 点「疑似杂物」查看位置与关联构件，点「存检查单」把建议保存为文字。
4. 「存工程」保留落点与分组。「导出模板锤」生成局部坐标 JSON。游戏内仍需手动对准位置。
5. 可将 .arkwork 文件拖入工坊直接检查。07-Bog-PVE 为原结构样例。03-West-supported 和 05-Slope-supported 是改造后版本。
6. 分段压缩包可直接拖入工坊。游戏只使用各段编号开头的 JSON，勿导入 alignment.json。整包中的工程、文字与 CSV 留作对照。

本版仅做离线分析。尚未进行游戏实测。GTP 下沉 60 cm 为可调起点，原作的两份模板未给出唯一落差。
"""
if full_library:
 top.extend(['Wikily.html','Wikily-Index.csv','Wikily-Files.csv','Wikily-Check.csv'])
 for detail in ['说明.md','Versions.csv','Summary.json','Adjusted.csv','Placement-Impact.csv','Remaining.csv']:
  relative='Wikily-Construction/'+detail
  if (out/relative).is_file():top.append(relative)
 readme+="""
Wikily 离线示例库

打开 Wikily.html 直接查看作品，试阅草稿单独保存。也可从编辑器左上角进入示例库。
按作者、标题或 #452 这样的编号搜索。点卡片查看配图和模型，双击打开编辑。
多文件请逐份选择。可以沿用落点或叠加到工程。不同作品可能使用同一份模板。
「保存原件」下载未修改的 JSON。打开、叠加和换材使用基础外观，保留染色与温室的完整原始记录。
混搭模板会自动统一可换建筑的等级，撤销一步可恢复原搭配。工程与施工分段包保留手动搭配。
编辑后使用「导出模板锤」另存。六材质的默认施工数据另存于 Wikily-Construction.zip。包内 Wikily-Construction 目录提供版本索引及离线结果。Wikily-Unified.zip 仍保留初次统一材质的版本。
Wikily-Index.csv 列出所有作品，Wikily-Files.csv 标注原件路径、指纹和链接。
Wikily-Check.csv 列出缺文件或涉及占位模型的作品。将第一列搜索词粘贴到示例库可准确定位。
完整原件已嵌入主 HTML。另行交付的 Wikily-Templates.zip 提供按编号整理的文件夹。
配图与作品归原作者所有，保留来源供本机核对。少量原站无文件或失效的记录仅供查阅。
"""
readme+="""
默认施工版
在示例库右侧选择施工版材质，点击「编辑此版」或直接下载。整份调序导出一个 JSON。分段包解压后按原点及朝向依次导入 01-base.json 和 02-part.json。alignment.json 仅供工坊重组。底柱接地假设与常规检查分开，温室完整保留。\n
换材质的施工复核

在「换材质」对话框中选择方案，点击「复核换材后的施工兼容性」。可下载复核 CSV 并按构件编号查看。按支撑条件预排成功只表示当前假设下有候选顺序，未验证游戏服务器实际放置。原搭配与当前工程可能不同，开图时自动统一的材质可撤销。
"""
temp=package.with_suffix('.partial')
with zipfile.ZipFile(temp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=4) as z:
 z.writestr('使用说明.txt',readme.encode('utf-8-sig'))
 for name in top:z.write(out/name,name)
 for name in sorted(members):
  assert Path(name).name==name
  z.write(out/'GTP-Genesis'/name,'GTP-Genesis/'+name)
with zipfile.ZipFile(temp) as z:
 assert z.testzip() is None and len(z.namelist())==len(top)+1+len(members)
temp.replace(package)
print('Offline package',len(members),'GTP files. Wikily:',full_library)
for f in sorted(out.iterdir()):
 if f.is_file():print(f.name,f.stat().st_size,hashlib.sha256(f.read_bytes()).hexdigest()[:16])
