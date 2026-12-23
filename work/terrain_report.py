"""Small local guide to the point-of-use workflow. No web assets are fetched."""
from pathlib import Path
from html import escape
import base64,json
here=Path(__file__).resolve().parent
out=here.parent/'outputs'
samples=json.loads((here/'terrain/study.json').read_bytes())['samples']
checks=json.loads((here/'terrain/examples.json').read_bytes())
downloads={}
def link(filename,label):
 assert (out/'GTP-Genesis'/filename).is_file(),filename
 downloads[filename]=base64.b64encode((out/'GTP-Genesis'/filename).read_bytes()).decode('ascii')
 return '<a class="file" download href="GTP-Genesis/'+filename+'">'+escape(label)+' ↓</a>'
def image(name,label):
 png=(here/'output/playwright'/(name+'.png')).read_bytes()
 return '<button class="shot" aria-label="放大'+label+'"><img alt="'+label+'" src="data:image/png;base64,'+base64.b64encode(png).decode('ascii')+'"><span>放大查看　⤢</span></button>'
def pos(r):
 return f'X {r["x"]:.0f}　Y {r["y"]:.0f}　Z {r["z"]:.2f} cm　{r["yaw"]:.0f}°'
page="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>原地建造检查 · 方舟建筑工坊</title>
<style>
*{box-sizing:border-box}html{color-scheme:dark;background:#0b141c;color:#edf5fa;font:15px/1.72 "Segoe UI","Microsoft YaHei UI",sans-serif}
body{margin:0;--sea:#70e4ce;--warn:#ffc089;--line:#2c414d;--faint:#a6bbc7}header,main,footer{width:min(1320px,94vw);margin:auto}
header,.bar,.tabs,.files,footer{display:flex;align-items:center;gap:10px;flex-wrap:wrap}header{padding:20px 0 16px;border-bottom:1px solid var(--line);justify-content:space-between}
header b{letter-spacing:.04em;font-size:16px}header b:before{content:"◇";color:var(--sea);font-size:24px;vertical-align:middle;margin-right:10px}header span,footer{color:var(--faint);font-size:13px}
a,button{color:var(--sea);font:inherit;cursor:pointer;text-decoration:none}a:hover{text-decoration:underline}
h1,h2,h3,p{margin:0}h1{font-size:clamp(24px,3vw,36px);line-height:1.35;letter-spacing:.02em}
h2{font-size:22px;line-height:1.45}h3{font-size:16px}p{color:var(--faint);margin-top:6px}
.intro{padding:30px 0 20px;display:flex;justify-content:space-between;align-items:center;gap:20px}
.open,.file,.tabs button,dialog button.close{display:inline-flex;align-items:center;justify-content:center;font-weight:600;font-size:14px;line-height:1.4;border-radius:7px;background:#192c39;border:1px solid #304653;color:#dbe8ed;padding:10px 16px}
a.open{background:#6be1ca;color:#092822;min-height:43px;border-color:#6be1ca}
.tabs{gap:6px;border-bottom:1px solid var(--line);padding-bottom:12px}
.tabs button{background:transparent;color:#a7bfcb;border:1px solid transparent}
.tabs button[aria-pressed=true]{background:#143b3e;border-color:#24625e;color:#82f0d4}
.tabs button:hover,.file:hover,.shot:hover{border-color:#73d8ce}
.tabs span{margin-left:auto;color:var(--faint);font-size:12px}
[hidden]{display:none!important}
.case{display:grid;grid-template-columns:minmax(0,1.95fr) minmax(320px,1fr);gap:26px;align-items:start;padding-top:20px}
.shot{position:relative;padding:0;border:1px solid #334958;background:#101b25;width:100%;border-radius:10px;overflow:hidden;display:block}
.shot img{width:100%;display:block}.shot span{position:absolute;bottom:10px;right:10px;padding:4px 10px;background:#06141ee3;color:white;border-radius:5px;font-size:12px}
figcaption{font-size:13px;color:#a0b6c4;margin-top:8px}
.choice{display:flex;gap:6px;margin-top:10px;flex-wrap:wrap}.choice button{padding:5px 10px;border-radius:5px;border:1px solid #354b5c;background:#142430;color:#c2d1dc;font-size:13px}
.choice button[aria-pressed=true]{color:var(--sea);border-color:#369581}
.kicker{display:block;color:#97b6c9;font-size:12px;letter-spacing:.08em;font-weight:600;margin:0 0 6px}
.case h2{color:var(--sea)}.case.problem h2{color:#ffb696}
.coords{color:#b6d0de;font:13px/1.65 Consolas,monospace;margin:8px 0 12px}
.rule{padding:14px 0;border-top:1px solid var(--line);margin-top:14px}
.rule p,.details p,.files,.summary,.instructions{font-size:14px}
.rule p{color:#c8d8df}strong{color:#eef7ff}.rule h3{color:var(--warn)}
.files{gap:6px;margin-top:12px}.file{font-size:13px;padding:7px 11px}
details{border:1px solid var(--line);border-radius:8px;margin-top:10px;padding:10px 15px;background:#101e29}
summary{cursor:pointer;color:#cee4ef;font-size:14px;font-weight:600}
details p,li{font-size:14px;color:#b5cfdb}
ol,ul{padding-left:1.6em;margin-bottom:6px}
li{margin-top:6px}li::marker{color:var(--sea)}
.steps{display:grid;grid-template-columns:repeat(3,1fr);gap:18px;margin:34px 0 24px;border-block:1px solid var(--line);padding:25px 0}
.steps p{font-size:14px}.steps b{color:var(--sea);margin-right:10px;font-size:14px}
dialog{border:1px solid #415d6c;border-radius:10px;background:#08111a;padding:4px;max-height:97vh;max-width:98vw}
dialog::backdrop{background:#02090ee8}dialog img{display:block;max-width:96vw;max-height:92vh}
dialog button.close{position:absolute;right:15px;top:15px;box-shadow:0 1px 12px #07111d75}
footer{justify-content:space-between;gap:8px;padding:24px 0 34px}
@media(max-width:900px){.case,.steps{grid-template-columns:1fr}.steps{gap:16px;margin:22px 0 18px}.intro{align-items:flex-start;flex-direction:column}
header,.intro{padding-block:17px}.tabs span{display:none}.tabs button{padding:7px 8px;font-size:13px}.tabs{gap:2px}.case{gap:18px}.files{margin-block:8px}header span{font-size:11px}main,header,footer{width:92vw}dialog img{max-width:92vw}}
</style>
<header><b>ARK Architect　方舟建筑工坊</b><span>创世纪 1　/　PvE 地表　/　离线版</span></header>
<main>
<section class="intro"><div><h1>这块地能放下我的建筑吗？</h1><p>打开工坊，在「地形」里点地图或输入坐标，直接看能否落地、要改哪块、哪些杂物可能挡住施工。</p></div><a class="open" id="start" href="ARK-Architect.html#terrain">检查自己的位置　↗</a></section>
<div class="tabs" aria-label="示例"><button data-case="clear" aria-pressed="true">原结构可用</button><button data-case="west" aria-pressed="false">换一块板</button><button data-case="rough" aria-pressed="false">多柱底座</button><span>GTP HQ 3.0　·　同一份原稿，三个位置</span></div>
"""
cases=[
 ('clear','clear','保留原结构','200 块地基和低层板的高度检查通过，无需换板或补柱。开工前仍要核对杂物和两根待确认支撑的细柱。',[
   ('verdict','地形结论','200 块地基含 12 块独立下沉地板。地形支持与清障提示分别显示。'),
   ('clutter','清障位置','橙色轮廓对应疑似杂物。点选名称可以查看它影响的构件。'),
   ('verdictmap','地图选点','点选地图会保留朝向，自动建议整栋高度。需要精确高度时用「输入坐标 / 朝向」。'),
   ('verdictcompare','实拍对照','左侧为本机预览，右侧是作者截图。星形轮廓与尖顶可对照，原作金色模组皮肤在本机以泰克基础材质代替。')]),
 ('west','westBase','顶面高度保持不变','将 #1064 改为泰克三角天花板，在下方加 #1999 泰克柱。调整后 199 块地基、1 个新增柱脚和下沉区通过，合计 2,000 件。',[
   ('verdictwest','问题位置','点击「定位 #1064」查看接地范围。橙色提示另列出疑似杂物。'),
   ('gtpsection','底部剖面','中心地面比允许下界低 57.7 cm，抬高或压低整个建筑无法兼顾所有支点。'),
   ('verdictfix','原地改法','只改三角地基并加柱，行走面不变。确认之前原始模板保留。'),
   ('verdictfixed','改后检查','原地重算得到 199 / 199 地基、1 / 1 新增柱脚。位置不变，低侧仍涉水。')]),
 ('rough','roughBase','保留位置，分三组导出','9 块地基改成等高天花板，在 10 个位置增加 14 段柱。合计 2,013 件，分为 14 段底柱、1,987 件主体、12 块下沉地板。',[
   ('multi-fix','修改清单','每个柱位都有对应编号和自下而上的柱段清单。'),
   ('gtpstage','分段对位','工坊可直接读回分段包。游戏模板锤只导入各段的编号 JSON。')])]
for key,output_key,title,subtitle,views in cases:
 q=samples[key]
 c=checks[key]
 a=samples[output_key]
 files=a['files']
 hidden='' if key=='clear' else 'hidden'
 page+=f'<section class="case {"problem" if hidden else ""}" data-panel="{key}" {hidden}><div>'
 for i,(name,tag,caption) in enumerate(views):
  page+='<div class="frame"'+(' hidden' if i else '')+'>'+image(name,tag)+'<figcaption>'+caption+'</figcaption></div>'
 page+='<div class="choice">'+''.join(f'<button aria-pressed="{str(i==0).lower()}" data-photo="{i}">{tag}</button>'for i,(name,tag,caption) in enumerate(views))+'</div></div>'
 page+=f'<div><span class="kicker">沼泽　 /　GTP HQ 3.0</span><h2>{c["title"]}</h2><div class="coords">{pos(q)}</div>'
 page+='<div class="summary">'+(c['reason'] if key!='clear' else '')+subtitle+'</div>'
 fix=c['fixes']
 if fix:
  page+='<details><summary>'+title+' · 查看构件编号</summary><ul>'+''.join('<li>'+escape(i['title']+'　'+i['action']+'　'+i['posts'])+'</li>' for i in fix)+'</ul></details>'
 summary=c['summary']
 page+='<div class="rule"><h3>'+summary['label']+'</h3><p>'+'　'.join(summary['types'])+'</p>'
 page+='<details><summary>从模板原点看方向和距离</summary><ol>'+''.join('<li>'+e['name']+'　'+e['dir']+'　·　关联 '+str(len(e['ids']))+' 件</li>'for e in c['items'])+'</ol><p>现场已采集的可略过。仅外框重叠、固定地貌和显示网格不在优先清理名单中。</p></details></div>'
 page+=f'<a class="open" href="ARK-Architect.html#{key}">在工坊打开原始组合　↗</a><div class="files">'+link(c['file'],'原地检查单')+link(files['project']['file'],'改后工程' if fix else '可编辑工程')
 if 'hammer' in files:page+=link(files['hammer']['file'],'改后模板锤 JSON' if fix else '模板锤 JSON')
 page+=link(files['groups']['file'],'按组分段包')+'</div>'
 page+='<details><summary>查看'+('改后' if fix else '')+'检测表与施工资料</summary><div class="files">'+''.join(link(files[a]['file'],b)for a,b in [('site','场地清障'),('ground','地面检测'),('plan','施工顺序'),('stress','位置偏差'),('batches','推演批次')])+'</div>'
 page+=f'<p>共 {a["entries"]:,} 件，离线推演可排入 {a["queued"]:,} 件。#735 和 #1000 只有反向连接证据，已保留在模板中。</p>'
 page+=f'<p>将 X、Y 各偏移 0 或 ±50 cm，Z 偏移 0 或 ±10 cm，朝向偏移 0 或 ±1°。81 种组合中有 {a["tolerance"]["marginPass"]} 种仍保留 10 cm 余量。改变落点后需要复查。</p></details></div></section>'
page+="""
<section class="steps">
<div><h3><b>01</b> 选定你要的位置</h3><p>先导入模板，打开「地形 → 选址」，选分区并载入。也可先选位置，导入 JSON 时勾选沿用落点。XY 和高度单位均为厘米。</p></div>
<div><h3><b>02</b> 看原地改法</h3><p>能整体升降时会给出厘米数。需要改动建筑时，先看构件编号和支撑数量。确认后才改动，可撤销。橙色清障提示可点选定位。</p></div>
<div><h3><b>03</b> 留下工程和模板</h3><p>「存工程」保留场地、朝向和分组。「存检查单」保存文字清单。模板锤 JSON 保留局部坐标，进游戏后仍需对准原点。超出 2,000 件时按组导出。</p></div>
</section>
<details><summary>下沉地板、原作者说明与离线检查范围</summary>
<p><a href="https://wikily.gg/zh-cn/ark-survival-ascended/building-templates/templates/452" rel="noopener" target="_blank">Gingarella · Wikily #452 ↗</a> 的组合包含 1,987 件主体和 12 块下沉地板。两份文件没有共同的垂直标尺，默认下沉量 60 cm 可调整。原有缺角没有自动补齐。原作者也说明有些构件可能需要手工处理。</p>
<p>地表源自本机 ASA DevKit 101.4 的创世纪 1 五个分区。地形判断不覆盖其他玩家建筑、服务器规则、现场采集状态和全部游戏回调。此版未进行游戏测试。</p>
<p>地形支持、清障和施工顺序分别计算。每个样例可查看单件记录。<a href="Placement-Evidence.md">查看读取依据及适用范围</a></p>
</details></main>
<footer><span>本地文件　·　请先完整解压，保持文件位置</span><span>工坊未连接游戏服务器</span></footer>
<dialog><button class="close" aria-label="关闭大图">关闭　×</button><img alt=""></dialog>
<script>
const all=(q,parent=document)=>Array.from(parent.querySelectorAll(q))
// Edge may open a file: link as plain text. A blob keeps its original name
// and downloads the verified bytes from the offline guide in either browser.
const files=__DOWNLOADS__
for(const file of all('a.file')){
 const path=file.getAttribute('href'),name=path.split('/').pop()
 file.addEventListener('click',()=>{
  if(!files[name]||file.hasAttribute('download')&&file.href.startsWith('blob:'))return
  const raw=atob(files[name]),bytes=new Uint8Array(raw.length)
  for(let i=0;i<raw.length;i++)bytes[i]=raw.charCodeAt(i)
  const url=URL.createObjectURL(new Blob([bytes],{type:'application/octet-stream'}))
  file.href=url;file.download=name
  setTimeout(()=>{file.setAttribute('href',path);URL.revokeObjectURL(url)},30000)
 })
}
const dlg=document.querySelector('dialog'),large=dlg.querySelector('img')
for(const btn of all('[data-case]'))btn.onclick=()=>{
 for(const b of all('[data-case]'))b.setAttribute('aria-pressed',b===btn)
 for(const p of all('[data-panel]'))p.hidden=p.dataset.panel!==btn.dataset.case
}
for(const p of all('[data-panel]')){
 for(const b of all('[data-photo]',p))b.onclick=()=>{
  for(const t of all('[data-photo]',p))t.setAttribute('aria-pressed',t===b)
  all('.frame',p).forEach((f,i)=>f.hidden=i!==+b.dataset.photo)
 }
}
for(const btn of all('.shot'))btn.onclick=()=>{
 const img=btn.querySelector('img')
 large.src=img.src;large.alt=img.alt;dlg.showModal()
}
dlg.onclick=()=>dlg.close()
</script></html>"""
page=page.replace('__DOWNLOADS__',json.dumps(downloads,separators=(',',':')))
(out/'Terrain-Review.html').write_text(page,encoding='utf8')
print('Location guide',len(page),'characters')
