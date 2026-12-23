"""Package only locally produced previews and the approved Lookout example."""
from pathlib import Path
from collections import Counter
import csv,io,zipfile,hashlib,json
here=Path(__file__).resolve().parent
work=here.parent
out=work.parent/'outputs'/'Lookout-Tek'
read=lambda f:json.loads(f.read_bytes())
sha=lambda b:hashlib.sha256(b).hexdigest()
db=read(work/'snap/catalog.json')['classes']
report=read(here/'report.json')
original,tek,keeping=[read(out/f)['entries']for f in ['Lookout-original-161.json','Lookout-TEK.json','Lookout-TEK-keep-skins.json']]
hits=read(here/'delta.json')['old']
assert hits==read(here/'delta.json')['new']
records=[['构件编号（从 0 开始）','处理','原建筑','副本建筑','类型','坐标 X','坐标 Y','坐标 Z','Pitch','Yaw','Roll','翻面','原皮肤 ID','本色版皮肤 ID','保留版皮肤 ID','位置和方向一致','吸附点集合一致','原有重叠对应编号','原类路径','副本类路径']]
for i,(a,b,c)in enumerate(zip(original,tek,keeping,strict=True)):
 p=a['structure'];q=b['structure'];dp=db[p];dq=db[q]
 green=dp['material']=='温室'
 if green:assert a==b==c
 else:assert dp['material']=='石制' and dq['material']=='泰克'
 assert dp['snaps']==dq['snaps']
 assert {**a,'structure':q}==c
 assert all(a[k]==b[k] for k in ['loc','rot','bIsFlipped','variant','colors','containerName','miscEntryData'])
 links=[x['j']if i==x['i']else x['i']for x in hits if i in (x['i'],x['j'])]
 records.append([i,'温室保留'if green else'石制换泰克',dp['zh'],dq['zh'],dp['tag'],*[a['loc'][k] for k in 'xyz'],*[a['rot'][k] for k in ['pitch','yaw','roll']],'是'if a['bIsFlipped']else'否',a['skinId'],b['skinId'],c['skinId'],'是','是',' / '.join('#'+str(n)for n in links),p,q])
with (out/'Changes.csv').open('w',encoding='utf-8-sig',newline='')as f:csv.writer(f).writerows(records)
with (out/'Changes.csv').open(encoding='utf-8-sig',newline='')as f:rows=list(csv.reader(f))
assert len(rows)==1130 and all(len(r)==len(rows[0])for r in rows)
assert Counter(r[1]for r in rows[1:])=={'温室保留':166,'石制换泰克':963}
note="""方舟建筑工坊 · Lookout base Pve 换材试览

使用桌面版 Edge 或 Chrome 打开 Preview.html。默认载入 Filo12 发布的 Wikily #161。
拖动中线查看同一角度的原建筑与换材后外观。中键滚轮缩放，左键拖动旋转，右键平移。
点击「反向」查看玻璃面。点「夜景」看泰克发光。点「选择构件类型」可以只改一部分。
示例库收录本机快照中可替换至少一件石制构件的 618 个作品、693 份不同文件。
可导入本机 JSON 或 .arkwork。换材副本导出为模板锤 JSON，含锁定件，保留原名称与坐标。工程落点、锁定和分组状态不属于模板锤 JSON。

Lookout-original-161.json 是未修改的 Wikily 原件。
Lookout-TEK.json 只把 963 件石制建筑换为同形泰克建筑，移除其中 906 件原有皮肤。
Lookout-TEK-keep-skins.json 保留皮肤，仅改变这 963 件的建筑类。
这两份副本都保持 166 件温室的全部原始字段。温室门框 #398 上的皮肤仍在。
三份文件使用不同文件名，内部沿用作者的模板名称。导入工坊后可通过「工程资料」改名。
Changes.csv 可按编号检查所有构件。原作者与配图来源见 https://wikily.gg/zh-cn/ark-survival-ascended/building-templates/templates/161

检查条件
本机 DevKit 基础模型及材质；未收录的 SCIFITECH 皮肤在预览中使用基础外观。
原作和整栋换材版的吸附几何检查均吻合 1,129 件，78 件地基与 1,051 件支撑链连接。
无指定地形的施工推演均为 226 批。15 对屋顶碰撞体重叠均为原有 10 厘米接缝。
以上为离线工坊检查，未在游戏或服务器上实测。未修改主工坊、示例库、DevKit 或游戏目录。
""".replace('；','，')
(out/'使用说明.txt').write_text(note,encoding='utf-8-sig')
names=['Preview.html','使用说明.txt','Lookout-original-161.json','Lookout-TEK.json','Lookout-TEK-keep-skins.json','Comparison.png','Tek.png','Night.png','Glass.png','Interface.png','Changes.csv']
zipfile_path=out.parent/'Lookout-Tek.zip'
tmp=zipfile_path.with_suffix('.partial')
with zipfile.ZipFile(tmp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
 for name in names:z.write(out/name,name)
with zipfile.ZipFile(tmp)as z:
 assert z.namelist()==names
 assert all(sha((out/name).read_bytes())==sha(z.read(name))for name in names)
tmp.replace(zipfile_path)
print(len(rows)-1,'rows, local package',len(names),'files, bytes',zipfile_path.stat().st_size)

