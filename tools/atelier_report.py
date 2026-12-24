"""Build an offline Atelier PIE viewer. Usage: python tools/atelier_report.py ROOT OUT_DIR"""

import argparse
import json
import shutil
from datetime import datetime
from pathlib import Path


CASES = {
    "a1/a-control": "基础模型",
    "a1/b-dream": "Dreamhouse",
    "a2/cold": "首次冷启动",
    "a2/retry": "原文件重试",
    "a3/fixed": "调整后冷启动",
    "a2/both": "双包联测",
    "a3/rebuild": "回存重建",
    "a5/precision": "参数校正",
    "a5/resave": "校正后重建",
    "acceptance/both": "冷启动复测",
}


def read(path):
    return json.loads(path.read_text("utf-8-sig"))


def case_data(folder, output, key, title):
    # Use a coherent run. Never borrow a screenshot or material chain from a different retry.
    candidates = sorted(folder.rglob("checked.json"), key=lambda p: p.stat().st_mtime_ns, reverse=True)
    for check in candidates:
        run = check.parent
        if all((run / name).is_file() for name in ("job.json", "scene.json")):
            break
    else:
        return None
    checked, job, scene = read(check), read(run / "job.json"), read(run / "scene.json")
    stage, = scene["stages"]
    part, = job["parts"]
    entries = dict(zip(part["ids"], part["template"]["entries"], strict=True))
    measured = {row["id"]: row for row in checked["rows"]}
    if (len(measured) != len(checked["rows"]) or measured.keys() != entries.keys()
            or not all(type(i) is int for i in measured)):
        raise ValueError(f"{key} 的构件编号与输入不一致")
    order = {i: n for n, i in enumerate(stage.get("builtOrder", []), 1)}
    for i, row in measured.items():
        e = entries[i]
        row.update(base=e["structure"], series=e["skinVariant"], order=order.get(i), components=[])
        row["position"] = [e["loc"][k] for k in "xyz"] if e.get("loc") else []
        row["rotation"] = [e["rot"][k] for k in ("pitch","yaw","roll")] if e.get("rot") else []
    appearances = run / "appearances.json"
    if appearances.is_file():
        for record in read(appearances):
            measured[record["id"]]["offsets"] = [
                dict(mesh=component["asset"], local=component["local"])
                for component in record.get("actor", {}).get("visible", []) if component.get("local")
            ]
            skin = record.get("measured")
            if skin:
                measured[record["id"]]["actual"] = dict(
                    series=skin[2], params=skin[3].get("stringParams", []))
    slots = run / "slots.json"
    if slots.is_file():
        for component in read(slots):
            measured[component["id"]]["components"].append(component)
    capture = run / "front00000.png"
    photo = None
    if capture.is_file():
        photo = "captures/" + key.replace("/", "-") + ".png"
        (output / "captures").mkdir(exist_ok=True)
        shutil.copyfile(capture, output / photo)
    start = scene.get("start")
    return dict(
        start=start, stamp=datetime.fromtimestamp(start).strftime("%m-%d %H:%M:%S") if start else "",
        key=key, title=title, photo=photo, engine=scene.get("engine"),
        sample=part["template"]["name"], collision=scene.get("defaultCollision"),
        fire=stage.get("fireCount"), accepted=stage.get("accepted"),
        placed=stage.get("comparison", {}).get("matched"),
        summary=checked["summary"], rows=checked["rows"],
    )


def build(root, output):
    output.mkdir(parents=True, exist_ok=True)
    samples = [data for key, title in CASES.items()
               if (data := case_data(root / key, output, key, title))]
    # Preserve failed checks too. The newest completed replay, not the newest success,
    # is the default. The same session may also have been archived under acceptance/.
    replays = []
    for check in sorted((root / "replay").glob("*/both/checked.json")):
        folder = check.parent
        replay = case_data(folder, output, folder.relative_to(root).as_posix(), "冷启动复测")
        if replay:
            replays.append(replay)
    if replays:
        starts = {r["start"] for r in replays if r["start"]}
        samples = [s for s in samples if s["key"] != "acceptance/both" or s["start"] not in starts]
        replays.sort(key=lambda r: (r["start"] or 0, r["key"]))
        for i, replay in enumerate(replays, 1):
            replay["title"] = f"复测 {i:02d}"
        replays[-1]["title"] = "一键复测"
        samples.extend(replays)
    if not samples:
        raise ValueError("没有找到包含 checked.json、job.json 和 scene.json 的完整样本")
    payload = json.dumps(samples, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    target = output / "index.html"
    target.write_text(PAGE.replace("__SAMPLES__", payload.replace("<", "\\u003c")), encoding="utf-8")
    return target


PAGE = r"""<!doctype html>
<html lang="zh-CN"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' file:; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>统一主题皮肤 · 模板锤实测 | ARK Architect</title>
<style>
*{box-sizing:border-box}
:root{color-scheme:dark;--bg:#0d151a;--paper:#142128;--edge:#2c4048;--soft:#a6bbc2;--mint:#74e1c0;--warn:#ffb994;--light:#ecf5f5}
body{margin:0;background:var(--bg);color:var(--light);font:14px/1.6 "Segoe UI","Microsoft YaHei",sans-serif}
main{width:min(1416px,95%);margin:auto;padding:21px 0 40px}
header,nav,.line,figcaption,.controls,.sectionbar{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
header,.line,figcaption,.sectionbar{justify-content:space-between}
header{margin:0 0 17px}
nav{gap:7px}nav button{font-size:13px;padding:7px 11px}
nav button[data-issue]{border-color:#845744;color:var(--warn)}
nav button[data-issue][aria-pressed=true]{background:var(--warn);color:#321b11}
.brand{font:bold 11px/1.5 Consolas,monospace;color:var(--mint);letter-spacing:.18em}
h1,h2,h3,p,figure{margin:0}
h1{font-size:clamp(19px,2vw,26px);line-height:1.35;margin-top:4px;letter-spacing:.04em}
h2{font-size:18px}h3{font-size:15px}
button,input,select,.zoom{font:inherit;background:#1a2b33;color:var(--light);cursor:pointer;border:1px solid var(--edge);border-radius:7px;padding:7px 13px;transition:background .15s}
input{cursor:text;min-width:100px;width:220px}
button:hover,select:hover,.zoom:hover{background:#263c44}
button[aria-pressed=true]{background:var(--mint);color:#082721;font-weight:600;border-color:var(--mint)}
:focus-visible{outline:2px solid #f9d790;outline-offset:2px}
.hero,.inspector{display:grid;grid-template-columns:1.34fr 1fr;gap:16px;align-items:stretch}
.hero>* , .inspector>*{min-width:0;overflow:hidden;border-radius:12px;border:1px solid var(--edge);background:var(--paper)}
figure{display:flex;flex-direction:column}
.image{background:#070c10;display:grid;place-items:center;flex:1;position:relative;overflow:hidden;--split:57%}
.image img{width:100%;max-height:53vh;display:block;object-fit:contain}
.image img.compare{position:absolute;inset:0;margin:auto;clip-path:inset(0 calc(100% - var(--split)) 0 0)}
.compare[hidden]{display:none!important}
.image .marker{height:100%;position:absolute;top:0;left:var(--split);border-left:2px solid #effffb;pointer-events:none}
.marker:after{position:absolute;content:'↔';top:50%;transform:translate(-52%,-50%);background:var(--mint);color:#0c302e;font:bold 21px/31px Arial;width:31px;border-radius:50%;text-align:center}
.image .drag{position:absolute;inset:0;width:100%;height:100%;padding:0;margin:0;cursor:ew-resize;opacity:0}
.image:focus-within{outline:2px solid #ffe7a8;outline-offset:-2px}
.image .hint{position:absolute;top:10px;background:#071218db;color:white;border-radius:4px;font-size:12px;padding:3px 9px;pointer-events:none}
.hint.before{left:10px}.hint.after{right:10px}
.capActions{display:flex;gap:7px}
figcaption{color:var(--soft);padding:9px 14px;font-size:13px}
.zoom{text-decoration:none;padding:3px 10px;color:var(--mint)}
.zoom[aria-pressed=true]{background:var(--mint);color:#082721}
#focusPieces{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 12px;align-items:center}
#focusPieces:empty{display:none}
#focusPieces button{font-size:13px;padding:4px 10px}
aside{padding:16px 20px;display:flex;flex-direction:column;justify-content:space-between;gap:9px}
.good{color:var(--mint)}.warn{color:var(--warn)}.soft,small,footer{color:var(--soft)}
.mono,code,.num{font-family:Consolas,"Microsoft YaHei",monospace;font-variant-numeric:tabular-nums}
.num{font-size:23px;font-weight:600;white-space:nowrap}
.stat{border-top:1px solid var(--edge);padding:9px 0 3px}
.stat p,aside .meta,footer{font-size:13px;color:var(--soft)}
.stat .line{gap:4px}.stat .name{font-size:15px;font-weight:600}
.note{font-size:13px;color:#c2d9df;padding:9px 12px;border-left:2px solid #70b8c6;background:#1d313a}
.sectionbar{margin:22px 0 11px}
.controls{gap:8px}.controls>*{padding:6px 10px;font-size:13px}
.listing{align-self:start}
.head,.piece{display:grid;grid-template-columns:45px 52px minmax(70px,.9fr) 54px minmax(66px,1.55fr) repeat(3,44px);align-items:center;gap:4px;text-align:left}
.head{padding:10px 13px;color:var(--soft);font-size:12px;background:#1b2d35;border-bottom:1px solid var(--edge)}
.head span:nth-last-child(-n+3),.piece span:nth-last-child(-n+3){text-align:center}
.piece{width:100%;font-size:13px;padding:10px 13px;background:transparent;border:none;border-radius:0;border-bottom:1px solid #243840}
.piece[aria-current=true]{background:#24433f;box-shadow:inset 3px 0 var(--mint)}
.piece .short{overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
.piece .mark{font-size:15px}
#rows{overflow:auto;max-height:69vh;scrollbar-color:#46636c var(--paper)}
#detail{padding:16px 19px;align-self:start;max-height:calc(69vh + 42px);overflow:auto;scrollbar-color:#46636c var(--paper)}
code{overflow-wrap:anywhere;white-space:normal;font-size:12px;color:#cce5ef;display:block;line-height:1.5;margin:4px 0}
.kv{margin-top:13px;border-top:1px solid var(--edge);padding-top:10px}
.kv>div{margin:4px 0}.kv p{color:var(--soft);font-size:12px;margin-top:7px}
details{padding:9px 10px;border-radius:6px;background:#0f1d24;margin-top:7px}
summary{cursor:pointer;overflow-wrap:anywhere;font-size:13px}
summary::marker{color:var(--mint)}
.flag{border:1px solid currentColor;padding:2px 9px;border-radius:99px;font-size:12px}
.empty{padding:25px;color:var(--soft)}footer{margin-top:16px}
@media(max-width:1100px){.hero,.inspector{grid-template-columns:minmax(0,1.2fr) minmax(0,1fr);gap:10px}
 .head,.piece{grid-template-columns:36px 42px 67px 33px minmax(44px,1fr) repeat(3,32px);gap:3px;padding-left:9px;padding-right:9px}
 aside{padding:12px 14px}.num{font-size:19px}.image img{max-height:none}}
@media(max-width:880px){main{width:94%}.hero,.inspector{grid-template-columns:1fr}#rows{max-height:36vh}
 #detail{max-height:none}.note{font-size:12px}nav{gap:5px}nav button{padding:6px 9px;font-size:13px}.controls{width:100%}input{flex:1}}
@media(max-width:520px){.head,.piece{grid-template-columns:28px 29px 1fr 32px repeat(3,32px)}.head span:nth-child(5),.piece .short{display:none}
 nav{width:100%;display:grid;grid-template-columns:repeat(3,minmax(0,1fr))}nav button{padding:7px 1px;font-size:12px}
 .controls input{flex:1 0 100%}.stat .name{font-size:14px}.sectionbar{margin-top:16px}#detail{padding:12px}.zoom{margin-left:auto}}
</style>
</head><body><main>
<header><div><div class="brand">ARK ARCHITECT / ATELIER</div><h1>统一主题皮肤 · 模板锤实测</h1></div>
<nav id="cases" aria-label="选择实测样本"></nav></header>
<section class="hero"><figure id="capture"></figure><aside id="metrics"></aside></section>
<div class="sectionbar">
  <div><h2>构件核对 <small id="count"></small></h2></div>
  <div class="controls">
    <input id="query" type="search" placeholder="搜索模型、材质、贴图" aria-label="搜索路径或构件编号">
    <select id="tag" aria-label="构件类别"></select>
    <select id="provider" aria-label="材质来源"></select>
    <select id="state" aria-label="核对范围"><option value="">全部记录</option><option value="bad">有差异</option><option value="omitted">回存补选</option><option value="tex">有贴图记录</option></select>
  </div>
</div>
<div id="focusPieces"></div>
<section class="inspector">
  <div class="listing"><div class="head"><span>ID</span><span>顺序</span><span>构件</span><span>VRT</span><span>实测模型</span><span>参数</span><span>模型</span><span>材质</span></div><div id="rows"></div></div>
  <article id="detail" aria-live="polite"></article>
</section>
<footer>数据来自本机 DevKit 编辑器内运行记录。顺序列表示实建次序，VRT 列为目标变体编号。贴图仅列出查询到的参数。路径一致无法证明光照或渲染结果一致，云端烘焙与正式客户端需另行验证。</footer>
</main>
<script type="application/json" id="samples">__SAMPLES__</script>
<script>
const $=id=>document.getElementById(id), data=JSON.parse($('samples').textContent);
const esc=x=>String(x??'—').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const tagName=t=>({Floor_Square:'石地基',Wall:'石墙',Ceiling_Square:'石天花板',DecorBox_Small:'小装饰箱'}[t]||t);
const brand=t=>({Engine:'引擎基础材质',DollhouseDeluxe:'Dreamhouse',SkinKAWGreenHouse:'Klinger',Game:'游戏内置'}[t]||t);
const short=x=>(x||'—').split('/').pop().split('.')[0], code=x=>'<code>'+esc(x)+'</code>';
const yes=x=>x===true?'good':x===false?'warn':'soft', ratio=(a,b)=>a==null?'未记录':esc(a)+' / '+esc(b);
const mark=x=>'<span class="mark '+yes(x)+'">'+(x===true?'✓':x===false?'×':'–')+'</span>';
const matOK=r=>r.issues?.length?false:r.components.length?true:null;
const hasIssue=r=>r.geometry===false||r.parameters===false||matOK(r)===false;
let sample,selected;
function block(title,n,total,note){
  return '<div class="stat"><div class="line"><span class="name">'+title+'</span><b class="num '+yes(n==null?null:n===total)+'">'+ratio(n,total)+'</b></div><p>'+note+'</p></div>';
}
function showCase(c){
  sample=c;
  const s=c.summary,missing=s.autoOmitted||[],scan=c.rows.some(r=>r.components.length);
  const prev=s.parameterChecks&&c.photo&&data.find(d=>d.photo&&d.key.startsWith('replay/')&&d.summary.passed&&d.summary.total===43&&!d.summary.parameterChecks&&d.start<c.start);
  $('cases').innerHTML=data.map((d,i)=>'<button data-case="'+i+'" title="'+esc(d.stamp)+' · '+esc(d.summary.total)+' 件" aria-pressed="'+(c===d)+'"'+
      (d.summary.passed===false?' data-issue':'')+'>'+esc(d.title)+'</button>').join('');
  $('capture').innerHTML='<div class="image">'+(c.photo?'<img alt="DevKit 完工截图" src="'+esc(c.photo)+'">':'<span class="soft">该次实验未采集截图</span>')+'</div>'+
    '<figcaption><span>'+esc(c.sample)+'　·　DevKit '+esc(c.engine)+'　·　'+(c.collision?'默认碰撞':'碰撞设置待核实')+
    (c.stamp?'　·　'+esc(c.stamp):'')+'</span>'+
    '<span class="capActions">'+(prev?'<button class="zoom" id="toggleCompare" aria-pressed="false">对比校正前</button>':'')+
    (c.photo?'<a class="zoom" target="_blank" rel="noopener" href="'+esc(c.photo)+'">查看原图 ↗</a>':'')+'</span></figcaption>';
  if(prev){
    const box=$('capture').querySelector('.image'),button=$('toggleCompare');
    button.onclick=()=>{
      const active=button.getAttribute('aria-pressed')!=='true';
      if(!box.querySelector('.drag')){
        box.insertAdjacentHTML('beforeend','<img class="compare" alt="校正前实测" src="'+esc(prev.photo)+'">'+
          '<div class="compare marker"></div><input type="range" class="compare drag" min="0" max="100" value="57" aria-label="拖动分隔线，左边为校正前，右边为校正后">'+
          '<span class="compare hint before">校正前 · '+esc(prev.title)+'</span><span class="compare hint after">校正后 · 现场截图</span>');
        box.querySelector('.drag').oninput=e=>box.style.setProperty('--split',e.target.value+'%');
      }
      box.querySelectorAll('.compare').forEach(node=>node.hidden=!active);
      button.setAttribute('aria-pressed',String(active));
      button.textContent=active?'关闭对比':'对比校正前';
    };
  }
  const slots=scan?(s.checkedSlots??0):null, distinct=new Set(c.rows.map(r=>r.series));
  $('metrics').innerHTML='<div><div class="line"><h2>'+esc(c.title)+' · '+esc(s.total)+' 件</h2><span class="flag '+yes(s.passed)+'">'+(s.passed?'记录通过':s.passed===false?'存在差异':'未判定')+'</span></div>'+
    '<div class="meta">实建匹配 '+ratio(c.placed,s.total)+'　·　启动施工 '+esc(c.fire)+' 次　·　目标系列 '+esc([...distinct].join('、'))+
    (c.accepted?'　·　完工已确认':'')+'</div></div>'+
    block('01　系列与变体参数',s.matchedData,s.total,'样本指定 '+esc(s.unique)+' 种配置，系列共登记 '+esc(s.available)+' 种。'+
      (s.saveMatches==null?'未采集回存。':'原版回存匹配 '+ratio(s.saveMatches,s.total)+' 件。'))+
    block('02　可见模型',s.matchedModels,s.total,'场景中共 '+esc(s.meshes)+' 个可见网格。小装饰箱的模型及参数匹配 '+ratio(s.matchedBoxes,s.boxes)+' 件。')+
    block('03　材质槽逐项核对',slots,s.materialSlots,scan?
      '有贴图参数的槽 '+esc(s.slotsWithTextures??0)+' 个，指定覆盖材质匹配 '+ratio(s.matchedOverrides??0,s.overrides??0)+' 个。'+
      (s.parameterChecks?'来源参数 '+ratio(s.parameterMatches??0,s.parameterChecks)+' 项。':'此轮未校对来源参数。')+
      '材质异常 '+esc(s.materialFailures)+' 处。':
      '记录了 '+esc(s.materialSlots)+' 个材质槽，未采集逐槽引用链。'+
        (s.materialFailures?'已发现 '+esc(s.materialFailures)+' 处材质差异。':'材质列以短横线标记。'))+
    '<div class="note">材质来源　'+Object.entries(s.materialProviders||{}).map(([p,n])=>esc(brand(p))+' × '+esc(n)).join('　')+
      '<br>'+(s.visits?.length?'选肤累计检查 '+esc(s.visits.join(' → '))+' 件。':'未记录到选肤批次。')+
      (s.saveMatches==null?'没有回存结果。':missing.length?'回存时补选 '+missing.length+' 件。':'回存时未记录漏选。')+'</div>';
  const tags=[...new Set(c.rows.map(r=>r.tag))];
  $('tag').innerHTML='<option value="">全部构件</option>'+tags.map(t=>'<option value="'+esc(t)+'">'+esc(tagName(t))+'</option>').join('');
  $('provider').innerHTML='<option value="">全部材质来源</option>'+Object.keys(s.materialProviders||{}).map(t=>'<option value="'+esc(t)+'">'+esc(brand(t))+'</option>').join('');
  $('query').value=$('state').value='';
  const picks=[['草地地基','Source 48119 / 1'],['拱窗','Source 48117 / 54'],['水晶吊灯','Source 48121 / 1'],['玫瑰花丛','Source 48119 / 39'],['玻璃屋顶','Greenhouse'],['花瓣材质','RoseFlower_MI'],['木材质','Skin_KWood_Color_MIC']];
  const links=picks.map(([name,src])=>{
    const row=c.rows.find(r=>r.name===src||(r.name==='External surface'&&r.materials.some(m=>m?.endsWith('.'+src))));
    return row?'<button data-id="'+row.id+'">'+name+'　#'+row.id+'</button>':'';
  }).join('');
  $('focusPieces').innerHTML=links?'<small>快速定位　</small>'+links:'';
  selected=c.rows.find(hasIssue)?.id??c.rows[0]?.id;
  $('rows').scrollTop=0;
  list();
}
function filterRow(r){
  const q=$('query').value.trim().toLowerCase(),f=$('state').value,t=$('tag').value;
  if(t&&r.tag!==t)return false;
  const provider=$('provider').value;
  if(provider&&!r.materials.some(m=>(m?.split('/')[1]||'?')===provider))return false;
  if(f==='bad'&&!hasIssue(r))return false;
  if(f==='omitted'&&!sample.summary.autoOmitted?.includes(r.id))return false;
  if(f==='tex'&&!r.components.some(m=>m.slots.some(s=>Object.keys(s.textures||{}).length)))return false;
  return !q||('#'+r.id+' '+tagName(r.tag)+' VRT^'+r.number+' '+JSON.stringify(r)).toLowerCase().includes(q);
}
function list(){
  const rows=sample.rows.filter(filterRow);
  $('count').textContent=rows.length+' / '+sample.rows.length;
  const r=rows.find(r=>r.id===selected)??rows[0];
  selected=r?.id;
  $('rows').innerHTML=rows.map(v=>'<button class="piece" data-id="'+v.id+'" aria-current="'+(v===r)+'"><span class="mono">#'+v.id+
    '</span><span class="soft mono">'+esc(v.order)+'</span><span>'+esc(tagName(v.tag))+'</span><span class="mono">'+esc(v.number)+
    '</span><span class="short" title="'+esc(v.meshes.join(' / '))+'">'+esc(v.meshes.map(short).join(' + ')||'未显示')+'</span>'+
    mark(v.parameters)+mark(v.geometry)+mark(matOK(v))+'</button>').join('')||'<p class="empty">没有符合筛选条件的构件。</p>';
  const active=$('rows').querySelector('[aria-current=true]');
  $('rows').scrollTop=active?Math.max(0,active.getBoundingClientRect().top-$('rows').getBoundingClientRect().top+$('rows').scrollTop):0;
  detail(r);
}
function detail(r){
  const panel=$('detail');
  panel.scrollTop=0;
  if(!r){panel.innerHTML='<p class="soft">更换类别或清除筛选条件后重试。</p>';return;}
  const omitted=sample.summary.autoOmitted?.includes(r.id);
  const label=({Greenhouse:'Klinger 温室', 'External surface':'基础模型覆盖外部材质'}[r.name]||r.name)
    .replace(/^Source (\d+) \/ (\d+)$/,'来源系列 $1 · 原 VRT^$2');
  const observed=r.actual?'实测系列 '+esc(r.actual.series)+'　·　'+esc(r.actual.params.join('、')||'无变体参数'):'未记录实测编号';
  const fmt=values=>values.map(x=>Math.round(x*1000)/1000).join('，');
  panel.innerHTML='<div class="line"><h2>#'+r.id+'　'+esc(tagName(r.tag))+'　<span class="'+yes(r.parameters)+' mono">目标 VRT^'+esc(r.number)+'</span></h2>'+
    (omitted?'<span class="flag soft">回存补选</span>':'')+'</div><p class="soft">'+esc(label)+'</p>'+
    '<p class="'+yes(r.parameters)+'">'+observed+'</p>'+
    (r.position?.length?'<details><summary>模板坐标与现场组件变换</summary>'+
      '<p>模板 XYZ（厘米）</p>'+code(fmt(r.position))+'<p>俯仰、偏航、滚转（度）</p>'+code(fmt(r.rotation))+
      (r.offsets||[]).map(o=>'<p>'+esc(short(o.mesh))+'</p>'+code('局部 XYZ（厘米）　'+fmt(o.local[0]))+
        code('滚转、俯仰、偏航（度）　'+fmt(o.local[1]))+code('缩放　'+fmt(o.local[2]))).join('')+'</details>':'')+
    '<div class="kv"><p>底层建筑类</p>'+code(r.base)+'<p>目标模型</p>'+r.expected.map(code).join('')+
    '<p>实测模型</p>'+(r.meshes.map(code).join('')||'<span class="warn">没有可见模型</span>')+'</div>'+
    (r.issues?.length?'<div class="kv warn">材质差异'+r.issues.map(v=>code(JSON.stringify(v))).join('')+'</div>':'')+
    (r.parameterChecks?.length?'<div class="kv"><h3>来源参数与实测值</h3>'+
      r.parameterChecks.map(p=>'<p class="'+yes(p.matched)+'">槽 '+esc(p.slot)+' · '+esc(p.name)+(p.matched?'　匹配':'　有差异')+'</p>'+
        code('目标  '+JSON.stringify(p.target))+code('实测  '+JSON.stringify(p.actual))).join('')+'</div>':'')+
    '<div class="kv"><h3>材质与贴图</h3>'+
    (r.components.length?r.components.map(m=>'<p>'+esc(short(m.mesh))+'</p>'+m.slots.map((s,i)=>{
      const tex=Object.entries(s.textures||{});
      return '<details '+(i===0?'open':'')+'><summary>槽 '+esc(s.index)+'　'+esc(short(s.actual[0]))+'　<small>'+tex.length+' 个贴图参数</small></summary>'+
      '<p>模型默认材质</p>'+code(s.source[0])+'<p>现场材质与父级</p>'+(s.actual.map(code).join('')||'<span class="warn">无材质</span>')+
      tex.map(([k,v])=>'<p>'+esc(k)+'</p>'+code(v)).join('')+'</details>';
    }).join('')).join(''):'<p>仅有完工材质路径，未采集贴图参数。</p>'+r.materials.map(code).join(''))+'</div>';
}
$('cases').onclick=e=>{if(e.target.hasAttribute('data-case'))showCase(data[e.target.dataset.case])};
$('focusPieces').onclick=e=>{
  if(!e.target.hasAttribute('data-id'))return;
  $('query').value=$('state').value=$('tag').value=$('provider').value='';
  selected=Number(e.target.dataset.id);
  list();
  const row=$('rows').querySelector('button[aria-current="true"]');
  if(row)row.scrollIntoView({block:'nearest'});
  if(innerWidth<=880)$('detail').scrollIntoView({block:'start'});
};
$('rows').onclick=e=>{
  const btn=e.target.closest('button');if(!btn)return;
  selected=Number(btn.dataset.id);
  $('rows').querySelectorAll('button').forEach(b=>b.setAttribute('aria-current',String(b===btn)));
  detail(sample.rows.find(r=>r.id===selected));
};
$('tag').onchange=$('state').onchange=$('provider').onchange=$('query').oninput=list;
showCase(data.filter(c=>c.key.startsWith('replay/')||c.key==='a5/precision').sort((a,b)=>b.start-a.start)[0]||data.find(c=>c.key==='acceptance/both')||
  data.find(c=>c.key==='a3/rebuild')||data.find(c=>c.key==='a2/both')||data.find(c=>c.key==='a1/b-dream')||data[0]);
</script></body></html>"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(build(args.root.resolve(), args.output.resolve()))
