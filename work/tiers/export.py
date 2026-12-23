"""Independently check all raw JSON, build an inventory, and verify archives on readback."""
from pathlib import Path
import collections,csv,hashlib,json,zipfile,sys,subprocess
here=Path(__file__).resolve().parent
work=here.parent
out=work.parent/'outputs'/'Lookout-Materials'
read=lambda p:json.loads(p.read_bytes())
db=read(work/'snap/catalog.json')['classes']
r=read(here/'report.json')
mats=r['materials']
name='Lookout-original-161.json'
original=read(out/name)
a=original['entries']
sig=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sig(out/name)==r['sha256']
assert len(a)==1129
green={i for i,e in enumerate(a) if db[e['structure']]['material']=='温室'}
assert len(green)==166 and 398 in green
copies={};inventory=[]
base=read(out/'Lookout-base.json')
def sane(e):
 return e['skin']=='None' and e['skinId']==0 and e['skinVariant']==0 and e['skinData']==dict(floatParams=[],nameParams=[],stringParams=[],objectParams=[])
def stable(t):
 return {k:v for k,v in t.items()if k not in ['skin','skinId','skinVariant','skinData','structure']}
assert all((e==a[i] if i in green else sane(e)) for i,e in enumerate(base['entries']))
assert all(e['structure']==b['structure'] and stable(e)==stable(b) for e,b in zip(a,base['entries']))
for label,item in mats.items():
 fn='Lookout-'+item['id']+'.json'
 t=read(out/fn);changed=0
 assert len(t['entries'])==1129
 assert {k:v for k,v in t.items()if k!='entries'}=={k:v for k,v in base.items()if k!='entries'}
 for i,(old,new)in enumerate(zip(base['entries'],t['entries'])):
  assert stable(old)==stable(new)
  if i in green:assert old==new==a[i]
  else:
   assert sane(new)
   assert db[new['structure']]['material']==label
   assert db[old['structure']]['tag']==db[new['structure']]['tag']
   changed+=int(old['structure']!=new['structure'])
 assert changed==item['replaced']
 assert not item['added'] and not item['removed'] and not item['altered'] and not any(item['changes'].values())
 copies[label]=(fn,t['entries'])
 inventory.append([fn,label,changed,len(green),item['skipped'],1129,78,1051,15,0,226,0,sig(out/fn)])
def table(name,rows):
 with (out/name).open('w',encoding='utf-8-sig',newline='')as f:csv.writer(f).writerows(rows)
 with (out/name).open('r',encoding='utf-8-sig',newline='')as f:
  check=list(csv.reader(f))
  assert len(check)==len(rows)and all(len(line)==len(rows[0])for line in check)
table('Versions.csv',[['文件名','目标材质','实际替换','原温室保留','未匹配','吸附几何吻合','地基','支撑链连接','原有屋顶重叠对','新增重叠对','预演批次','未排入','SHA-256']]+inventory)
rows=[['构件编号（从 0 开始）','原件','保护原温室','坐标 X','坐标 Y','坐标 Z','Pitch','Yaw','Roll','翻面',*[l+'版' for l in mats]]]
for i,e in enumerate(a):
 rows.append([i,db[e['structure']]['zh'],'是' if i in green else '否',*[e['loc'][k]for k in 'xyz'],*[e['rot'][k]for k in ['pitch','yaw','roll']],'是'if e['bIsFlipped']else '否',*[db[t[i]['structure']]['zh']for fn,t in copies.values()]])
table('Changes.csv',rows)
note="""Lookout base Pve　·　Filo12　·　Wikily #161

六份 JSON 各自独立，选择一份导入。Stone 为原等级的基础建筑。可在预览中切换茅草、木制、黏土、石制、金属、泰克。
963 件普通建筑可以一起换材。166 件温室保留作者的全部原始字段。其他构件使用基础外观，保留染色、坐标、朝向、翻转标记、变体和对位点。
原有 15 对屋顶静态相交未新增。本机无指定地形推演为 226 批，未进行游戏实测。
作者原始模板可在主工坊示例库 #161 保存，或查看单独的 Wikily-Templates.zip。
"""
(out/'说明.txt').write_text(note,encoding='utf-8-sig')
names=[*[fn for fn,t in copies.values()],'说明.txt','Versions.csv','Changes.csv']
def pack(title,entries):
 dst=out.parent/(title+'.zip')
 tmp=dst.with_suffix('.partial')
 with zipfile.ZipFile(tmp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=5)as z:
  for f in entries:z.write(out/f,f)
 with zipfile.ZipFile(tmp)as z:
  assert z.namelist()==entries and len(set(entries))==len(entries)
  for f in entries:assert hashlib.sha256(z.read(f)).hexdigest()==sig(out/f)
 tmp.replace(dst);print(title,len(entries),'files',dst.stat().st_size,'bytes')
pack('Lookout-JSON',names)
if '--full' in sys.argv:
 manual=(here/'README.md').read_text('utf-8').split('## 本机复核')[0].replace('打开 `outputs/Lookout-Materials/Preview.html`','解压到本机后，打开同目录下的 Preview.html').removeprefix('# ').replace('\n## ','\n')
 (out/'预览说明.txt').write_text(manual,encoding='utf-8-sig')
 import shutil
 # A previous release used another local entry point. Keep it on the same editor.
 legacy=out.parent/'Lookout-Tek'
 if legacy.is_dir():
  for f,target in [('Preview.html','Preview.html'),('Lookout-TEK.json','Lookout-TEK.json'),('Interface.png','Interface.png'),('Views/TEK.png','Tek.png'),('Night.png','Night.png')]:
   temp=legacy/(target+'.partial')
   shutil.copy2(out/f,temp)
   assert sig(temp)==sig(out/f)
   temp.replace(legacy/target)
 sample=out/'Steampunk-212'
 sample.mkdir(exist_ok=True)
 shots=work/'output/playwright/base-build'
 cases=[]
 for grade,d in mats.items():
  file='Steampunk-212-'+d['id']+'.json'
  content=read(shots/file)
  assert len(content['entries'])==615 and all(sane(e) for e in content['entries'])
  assert sum(db[e['structure']]['material']==grade and db[e['structure']]['tag']!='WaterTank' for e in content['entries'])==607
  shutil.copy2(shots/file,sample/file)
  cases.append('Steampunk-212/'+file)
 for file in ['default212.png','tek212.png','library212.png']:
  shutil.copy2(shots/file,sample/file);cases.append('Steampunk-212/'+file)
 subprocess.run(['node','tiers/steampunk_study.mjs'],cwd=work,check=True)
 for file in ['Steampunk-212-Metal-Review.csv','Steampunk-212-TEK-Review.csv','Steampunk-212-Metal-Order.csv','Steampunk-212-TEK-Order.csv','Steampunk-212-Metal-Body-614.json','Steampunk-212-Metal-Finish.csv']:
  assert (sample/file).is_file()
  cases.append('Steampunk-212/'+file)
 shutil.copy2(here/'Construction-212.md',sample/'Construction-212.md')
 cases.append('Steampunk-212/Construction-212.md')
 for source,dst in [('metal','Metal-Evidence'),('forward','Metal-Wall'),('reverse','Metal-Railing'),('roof','TEK-Roof')]:
  snap=work/'output/playwright/construction-check'/('msedge-'+source+'.png')
  if snap.is_file():
   shutil.copy2(snap,sample/(dst+'.png'))
   cases.append('Steampunk-212/'+dst+'.png')
 (sample/'说明.txt').write_text("""Epic Steampunk Starter House (LolsAtLance)　·　Wikily #212
默认石制。六种材质各有一份独立模板锤 JSON，选择一份导入即可。
615 件中 607 件可换，7 个普通蓄水池和 1 个金属蓄水池保留。
石制方案未新增静态相交。泰克版新增两对，涉及屋顶 #344 和斜栏杆 #449、#450。金属版新增 18 对静态相交或疑似相交。
打开 Construction-212.md 查看复核详情和附表。没有游戏实测。
常规使用 Metal.json 或 TEK.json 结尾的完整文件。金属版可另外选择 Metal-Body-614.json，先建主体，再手动把 #336 金属栏杆补在主体 #243 屋顶。详见 Metal-Finish.csv。切勿与完整版叠加。
点「施工复核」后可查看放置检测、支撑、预排和原文件实例。「定位」可隔离两件并交换放置先后。
""",encoding='utf-8-sig')
 cases.append('Steampunk-212/说明.txt')
 pack('Steampunk-212',cases)
 pack('Lookout-Materials',['Preview.html','Construction-Library.html','Steampunk-212.html','Steampunk-212-Metal-Check.html','Steampunk-212-TEK-Check.html','Roof-270.html','Roof-Comparison.html','Roof-Comparison.png','预览说明.txt','Compare.png','Interface.png','Night.png',*['Views/'+m['id']+'.png' for m in mats.values()],*cases,*names])
print('Verified six levels and protected greenhouse structures',len(green))
