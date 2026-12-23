import {gunzipSync,strFromU8} from 'fflate'
import {createIcons,LibraryBig,FolderInput,Columns2,Box,SunMedium,MoonStar,RotateCcw,Maximize,ChevronsLeftRight,Grid3x3,MousePointer2,Image,Expand,ArrowRight,LockKeyhole,ListFilter,ChevronRight,ScanSearch,Download,FileDown,X} from 'lucide'
import {View} from '../src/view.js'
import {parseTemplate,stringifyTemplate} from '../exchange/exchange.js'
import {stoneMap,planUpgrade,upgrade,verifyUpgrade} from './convert.js'
const $=id=>document.getElementById(id),txt=(id,s)=>$(id).textContent=s,on=(id,fn)=>$(id).onclick=fn
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const fmt=n=>Number(n).toLocaleString('en-US'),plural=n=>fmt(n)+' 件'
function unpack(id,remove=false){
 const el=$(id),s=el.textContent
 const bytes=Uint8Array.fromBase64?Uint8Array.fromBase64(s):Uint8Array.from(atob(s),c=>c.charCodeAt(0))
 if(remove)el.remove()
 return gunzipSync(bytes)
}
const config=JSON.parse(strFromU8(unpack('config',true))),{lib,report,overlaps}=config
const data=JSON.parse(strFromU8(unpack('data',true))),{catalog,meshes}=data,db=catalog.classes
const binary=unpack('mesh',true)
const mapping=stoneMap(catalog,meshes),lab=p=>db[p]?.zh||p.split('.').pop().replace(/_C$/,'')
const viewA=new View($('before'),data,binary.buffer),viewB=new View($('after'),data,binary.buffer),views=[viewA,viewB]
const byID=new Map(lib.items.map(w=>[w.id,w]))
const empty=new Set()
const cover=w=>{const el=w?.photo&&$('c-'+w.photo);return el?'data:'+el.dataset.mime+';base64,'+el.textContent:''}
let original,bytes,after,plan,work,part,enabled,locked,keep=false,picked=-1,popup='',light='studio',mode='split',split=46,viewMode='iso',warning=0
createIcons({nameAttr:'data-icon',icons:{LibraryBig,FolderInput,Columns2,Box,SunMedium,MoonStar,RotateCcw,Maximize,ChevronsLeftRight,Grid3x3,MousePointer2,Image,Expand,ArrowRight,LockKeyhole,ListFilter,ChevronRight,ScanSearch,Download,FileDown,X}})
for(const v of views){v.grid.visible=false;v.canvas.dataset.pending=0;v.canvas.dataset.failures=0}
function alertUser(text){
 $('message').hidden=false;txt('message',text)
 clearTimeout(warning);warning=setTimeout(()=>$('message').hidden=true,5200)
}
function lightSet(name){
 light=name
 for(const el of document.querySelectorAll('[data-preset]'))el.classList.toggle('on',name===el.dataset.preset)
 for(const v of views){
  v.surfaces.glow=light==='night'?1.15:1
  v.surfaces.level=light==='night'?1.37:1
  v.surfaces.lighting(name)
 }
 rebuild(true)
}
// A single OrbitControls drives two independent WebGL renderers. Both see
// precisely the same projection even when the new meshes have different bounds.
function syncView(){
 const a=viewA.cam,b=viewB.cam
 b.copy(a);b.updateMatrixWorld()
 viewB.controls.target.copy(viewA.controls.target)
 viewB.draw()
}
function frame(which='iso',indexes=null){
 viewMode=which
 const perspective=which==='iso'||which==='back'
 const dir=perspective?(work?.id==='161'?(which==='back'?[-1.55,.46,.63]:[1.54,.67,.75]):(which==='back'?[-1.14,.88,-1.35]:[1.14,.88,1.35])):null
 const margin=innerWidth<720?1.17:1.135
 viewA.frameView(perspective?'iso':which,indexes,dir,margin)
 viewB.setCamera(perspective?viewB.persp:viewB.ortho)
 viewB.mode=which
 viewB.controls.enabled=false
 viewA.controls.addEventListener('change',syncView)
 syncView()
 for(const k of ['iso','back','front','top'])$(k).classList.toggle('on',k===which)
}
function rebuild(both=false){
 if(both)viewA.rebuild(original.entries,empty,()=>true)
 viewB.rebuild(after.entries,empty,()=>true)
 viewB.floor.position.copy(viewA.floor.position)
 viewB.grid.position.copy(viewA.grid.position)
 viewB.sun.position.copy(viewA.sun.position)
 viewB.sun.target.position.copy(viewA.sun.target.position)
 for(const k of ['near','far','left','right','top','bottom'])viewB.sun.shadow.camera[k]=viewA.sun.shadow.camera[k]
 viewB.sun.shadow.camera.updateProjectionMatrix()
 viewB.draw(true)
 if(picked>=0)select(picked)
}
function select(i){
 picked=i
 for(const v of views)v.highlight(i<0?empty:new Set([i]),-1)
 $('picked').hidden=i<0
 if(i<0)return
 const p=original.entries[i].structure,q=after.entries[i].structure
 $('picked').firstElementChild.textContent='#'+i+'　'+lab(p)+(q!==p?' → '+lab(q):plan.green.has(i)?' · 温室保护':locked.has(i)?' · 工程锁定':' · 原样保留')
}
function setCurtain(){
 $('scene').dataset.mode=mode
 const f=mode==='split'?split:mode==='source'?100:0
 $('scene').style.setProperty('--curtain',f+'%')
 $('divider').setAttribute('aria-valuenow',Math.round(f))
 for(const el of document.querySelectorAll('[data-show]'))el.classList.toggle('on',el.dataset.show===mode)
}
function show(which){
 mode=which;setCurtain()
}
function close(){if($('popup').open)$('popup').close();popup=''}
function dialog(kind,title,content){
 popup=kind;txt('dialogName',title);$('content').innerHTML=content
 $('popup').dataset.kind=kind
 if(!$('popup').open)$('popup').showModal()
 $('content').scrollTop=0
}
function panel(){
 const total=original.entries.length,n=plan.swaps.size,sk=plan.skins,g=plan.green.size
 txt('changes',plural(n));txt('green',plural(g))
 $('bar').style.width=(100*n/total)+'%';$('locked').style.width=(100*g/total)+'%'
 const held=[...plan.protectedTypes].sort((a,b)=>b[1]-a[1]).map(([p,x])=>lab(p).replace(/^温室/,'')+' '+fmt(x))
 txt('protection',held.length?'温室原样保留 · '+held.join('、'):'温室保护已开启，当前文件未识别到温室构件。')
 const unmatched=after.entries.filter(e=>!meshes[e.structure]).length
 const notes=[]
 if(plan.held)notes.push(plural(plan.held)+'石制构件已锁定。')
 if(plan.skipped)notes.push(plural(plan.skipped)+'石制构件没有唯一对应，已跳过。')
 if(unmatched)notes.push(plural(unmatched)+'构件缺少基础模型，显示占位。')
 if(total>2000)notes.push('超过 2,000 件，请到工坊分段导出。')
 if(!plan.stone)notes.push('未找到已收录的石制构件。')
 $('warnings').hidden=!notes.length;txt('warnings',notes.join(''))
 const count=[...plan.types.values()].filter(x=>x.enabled).length
 txt('chooseText','选择构件类型　'+count+' / '+plan.types.size)
 $('choose').disabled=!plan.stone
 $('strip').classList.toggle('on',!keep);$('retain').classList.toggle('on',keep)
 $('strip').disabled=$('retain').disabled=!sk
 txt('skinInfo',sk?(keep?'保留 '+plural(sk)+'原有皮肤。游戏中皮肤可能盖住泰克材质。':'移除 '+plural(sk)+'石制构件的皮肤，保留染色和所有温室皮肤。'):'所选石制构件没有附加皮肤。')
 let unsupported=0
 for(const [i,q] of plan.swaps){
   const e=original.entries[i]
   if(e.skin&&e.skin!=='None'&&!(e.skinVariant===0&&meshes[e.skin+'|'+db[q]?.tag]))unsupported++
 }
 $('skinLimit').hidden=!unsupported
 if(unsupported)txt('skinLimit',work?.id==='161'?'本机未收录 SCIFITECH 皮肤。保留皮肤时，预览仍显示基础模型。':'有 '+plural(unsupported)+'皮肤未收录。即使保留，也只能看到基础模型。')
 $('save').disabled=!n
 $('audit').hidden=!(part?.hash===report.sha256&&n===report.stats.swaps)
}
function reapply(both=false){
 plan=planUpgrade(original,catalog,mapping,{enabled,locked})
 after=upgrade(original,plan,keep)
 verifyUpgrade(original,after,plan,db,keep)
 panel();rebuild(both)
}
function load(source,sourceBytes,w=null,file=null,locks=[]){
 if(!source.entries.length||source.entries.length>10000)throw Error('请选择 1 至 10,000 件的单个模板。')
 work=w;part=file;original=source;bytes=sourceBytes
 locked=new Set(locks.filter(i=>Number.isInteger(i)&&source.entries[i]))
 enabled=null;picked=-1;keep=false
 $('picked').hidden=true;$('message').hidden=true
 const title=w?.title||source.name||'本机模板'
 txt('name',title)
 document.title=title+' · 换材预览 | 方舟建筑工坊'
 txt('by',w?.by||source.creator||'本机导入')
 const a=$('link')
 if(w){a.href='https://wikily.gg/zh-cn/ark-survival-ascended/building-templates/templates/'+w.id;txt('link','Wikily #'+w.id+' ↗')}
 else{a.removeAttribute('href');txt('link','本地文件')}
 txt('summary',(w?(w.mode==='pve'?'PvE':'PvP')+'　·　':'')+'共 '+plural(source.entries.length)+(file&&w.files.length>1?'　·　第 '+file.order+' 份':''))
 $('photo').hidden=!w?.photo
 if(w?.photo)$('photo').querySelector('img').src=cover(w)
 reapply(true);frame();split=46;show('split');close()
}
function choose(w,f=w.files[0]){
 const buf=unpack('f-'+f.hash)
 const t=parseTemplate(strFromU8(buf))
 if(t.entries.length!==f.n)throw Error('模板件数与原始记录不符')
 load(t,buf,w,f)
}
async function localFile(file){
 if(!file)return
 try{
  if(file.size>40*1024*1024)throw Error('单个文件限 40 MB')
  const buf=new Uint8Array(await file.arrayBuffer()),s=new TextDecoder('utf-8',{fatal:true}).decode(buf)
  if(/\.arkwork$/i.test(file.name)){
   const p=JSON.parse(s)
   if(p.arkArchitect!==1||typeof p.templateText!=='string'||!Array.isArray(p.locked))throw Error('不支持这份工程')
   load(parseTemplate(p.templateText),p.templateText,null,null,p.locked)
   alertUser('已读取工程中的建筑。锁定件不会替换。导出 JSON 包含全部构件，不含地形和分组。')
  }else load(parseTemplate(s),buf)
 }catch(e){alertUser('未载入文件 · '+e.message)}
}
function download(content,filename){
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([content],{type:'application/json'}))
 a.download=filename.replace(/[\\/:*?"<>|\x00-\x1f]/g,'-');a.click()
 setTimeout(()=>URL.revokeObjectURL(a.href),15000)
}
function fileName(){
 return work?.id==='161'?'Lookout':(work?'Wikily-'+work.id+'-'+part.order:(original.name||'建筑').slice(0,70))
}
on('save',()=>{
 try{
  if(!plan.swaps.size)return
  const s=stringifyTemplate(after)
  verifyUpgrade(original,parseTemplate(s),plan,db,keep)
  download(s,fileName()+(keep&&plan.skins?'-TEK-keep-skins':'-TEK')+'.json')
  alertUser('已生成副本 · 替换 '+plural(plan.swaps.size)+' · 保留温室 '+plural(plan.green.size))
 }catch(e){alertUser(e.message)}
})
on('raw',()=>download(bytes,fileName()+'-original.json'))
on('strip',()=>{keep=false;reapply()})
on('retain',()=>{keep=true;reapply()})
on('close',close)
on('import',()=>$('local').click())
$('local').onchange=e=>{localFile(e.target.files[0]);e.target.value=''}
window.addEventListener('dragover',e=>e.preventDefault())
window.addEventListener('drop',e=>{e.preventDefault();localFile(e.dataTransfer.files[0])})
for(const el of document.querySelectorAll('[data-show]'))el.onclick=()=>show(el.dataset.show)
for(const el of document.querySelectorAll('[data-preset]'))el.onclick=()=>lightSet(el.dataset.preset)
for(const k of ['iso','back','front','top'])on(k,()=>frame(k))
on('reset',()=>{select(-1);frame();split=46;setCurtain()})
on('expand',()=>{
 const b=document.body.classList.toggle('expanded')
 $('expand').title=b?'展开侧栏':'收起侧栏'
 $('expand').setAttribute('aria-label',$('expand').title)
 for(const v of views)v.measure()
 frame(viewMode)
})
on('grid',()=>{
 const val=$('grid').classList.toggle('on')
 for(const v of views){v.grid.visible=val;v.draw()}
})
on('dismiss',()=>select(-1))
let start=null
$('before').addEventListener('pointerdown',e=>{start=e.button===0?[e.clientX,e.clientY]:null})
$('before').addEventListener('click',e=>{
 if(!start||Math.hypot(start[0]-e.clientX,start[1]-e.clientY)>4)return
 const r=$('scene').getBoundingClientRect(),ratio=100*(e.clientX-r.x)/r.width
 const hit=(mode==='source'||mode==='split'&&ratio<split?viewA:viewB).hit(e).result
 select(!hit||hit.i===picked?-1:hit.i)
})
const grip=$('divider')
function move(e){
 const b=$('scene').getBoundingClientRect()
 split=Math.max(2,Math.min(98,100*((e.clientX-b.x)/b.width)));setCurtain()
}
grip.onpointerdown=e=>{grip.setPointerCapture(e.pointerId);grip.classList.add('active');move(e)}
grip.onpointermove=e=>{if(grip.hasPointerCapture(e.pointerId))move(e)}
grip.onlostpointercapture=()=>grip.classList.remove('active')
grip.onkeydown=e=>{
 if(['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();split=Math.max(2,Math.min(98,split+(e.key==='ArrowLeft'?-3:3)));setCurtain()}
}
let previousMode=null
window.addEventListener('keydown',e=>{
 if($('popup').open||e.target.matches('input,select,textarea'))return
 if(e.key==='Escape'&&picked>=0)select(-1)
 if(e.code==='Space'&&!e.altKey&&!e.ctrlKey){
  if(e.target.matches('button:focus-visible'))return
  e.preventDefault()
  if(!previousMode){previousMode=mode;show('source')}
 }
})
function release(){if(previousMode){show(previousMode);previousMode=null}}
window.addEventListener('keyup',e=>{if(e.code==='Space'&&previousMode){e.preventDefault();release()}})
window.addEventListener('blur',release)


on('choose',()=>{
 const group=[...plan.types.values()].sort((a,b)=>b.count-a.count)
 const rows=group.map((r,i)=>'<label class="fields"><input type="checkbox" value="'+i+'" '+(r.enabled?'checked':'')+'><span>'+esc(lab(r.p))+'</span><i>→</i><span>'+esc(lab(r.q))+'</span><b>'+fmt(r.count)+'</b></label>').join('')
 const skipped=[...plan.unmatched].map(([p,n])=>esc(lab(p))+' × '+n)
 dialog('types','选择要升级的石制构件',
  '<div class="actionRow"><button id="all">全选</button><button id="none">全不选</button><span id="sum"></span></div><div class="typeList">'+rows+'</div>'+
  (skipped.length?'<p>未找到唯一的同型泰克类，保留 '+skipped.join('、')+'。</p>':'')+
  '<p>温室和锁定的构件始终保持原样。勾选仅影响预览和导出的副本。</p><button id="confirm">更新预览</button>')
 const checks=[...$('content').querySelectorAll('input')]
 const update=()=>txt('sum','已选 '+plural(checks.reduce((n,x,i)=>n+(x.checked?group[i].count:0),0)))
 checks.forEach(x=>x.onchange=update)
 for(const k of ['all','none'])on(k,()=>{checks.forEach(x=>x.checked=k==='all');update()})
 on('confirm',()=>{enabled=new Set(checks.filter(x=>x.checked).map(x=>group[x.value].p));close();reapply()});update()
})
on('photo',()=>{
 if(work?.photo)dialog('photo',work.title+' · 原作配图','<img class="big" alt="Wikily 作者配图" src="'+cover(work)+'"><p>由 '+esc(work.by)+' 发布　<a target="_blank" rel="noopener noreferrer" href="'+$('link').href+'">查看原作 ↗</a></p>')
})
on('audit',()=>{
 const a=report.before,b=report.after
 const rows=[['吸附几何吻合',a.snap.exact,b.snap.exact],['地基',a.support.foundation,b.support.foundation],['支撑链连接',a.support.linked,b.support.linked],['静态重叠对数',a.hits.overlap,b.hits.overlap],['预演批次',a.batches,b.batches],['未排入批次',a.pending,b.pending]]
 dialog('audit','Lookout · 离线结构检查',
  '<p>原模板共 '+plural(report.stats.total)+'。以下结果适用于全部 '+fmt(report.stats.swaps)+' 件石制构件换成泰克的方案。</p><table><thead><tr><th>检查项</th><th>原建筑</th><th>泰克版</th></tr></thead><tbody>'+
  rows.map(([s,l,r])=>'<tr><td>'+s+'</td><td>'+fmt(l)+'</td><td>'+fmt(r)+'</td></tr>').join('')+'</tbody></table>'+
  '<p>15 对重叠均在屋顶。涉及的构件编号和重叠深度均未变化，每对 10 厘米。点击编号可在模型中定位。</p>'+
  '<div class="pairs">'+overlaps.map((d,j)=>'<button data-pair="'+j+'">#'+d.i+' · #'+d.j+'</button>').join('')+'</div>'+
  '<p>检查采用本机工坊的吸附、支撑与碰撞数据，按无指定地形条件推演。未在游戏中测试。</p>')
 for(const b of $('content').querySelectorAll('[data-pair]'))b.onclick=()=>{
  const {i,j}=overlaps[b.dataset.pair],set=new Set([i,j]);close();frame('iso',set)
  for(const v of views)v.highlight(set,-1)
  picked=i;$('picked').hidden=false;$('picked').firstElementChild.textContent='屋顶 #'+i+' 与 #'+j+' · 10 厘米'
 }
})
on('browse',()=>{
 dialog('library','可换材的示例',
  '<div class="find"><input id="query" type="search" placeholder="搜索名称、作者或 #161" aria-label="搜索模板"><button id="pve">只看 PvE</button></div>'+
  '<p id="results"></p><div id="list"></div><div id="pages"></div>')
 let page=0,pve=false
 function display(){
  const query=$('query').value.trim().toLowerCase()
  const filtered=lib.items.filter(w=>(!pve||w.mode==='pve')&&(!query||(query.startsWith('#')?w.id===query.slice(1):[w.title,w.id,w.by,...w.files.map(f=>f.name)].join(' ').toLowerCase().includes(query))))
  txt('results',fmt(filtered.length)+' 个作品 · 仅列出有可替换石制构件的文件')
  const from=page*12
  $('list').innerHTML=filtered.slice(from,from+12).map(w=>'<article>'+
    (w.photo?'<img alt="" src="'+cover(w)+'">':'<div class="blank">#'+w.id+'</div>')+
    '<div><strong>'+esc(w.title)+'</strong><label>#'+w.id+' · '+esc(w.by)+' · '+w.mode.toUpperCase()+'</label>'+
    w.files.map((f,i)=>'<button data-work="'+w.id+'" data-pos="'+i+'" title="'+esc(f.name)+'">'+(w.files.length>1||f.order>1?'第 '+f.order+' 份 · ':'')+'可替换 '+fmt(f.change)+' / '+plural(f.n)+'</button>').join('')+'</div></article>').join('')||'<p>没有匹配的示例。试试作品编号或作者名。</p>'
  for(const el of $('list').querySelectorAll('button'))el.onclick=()=>{
   const w=byID.get(el.dataset.work)
   choose(w,w.files[+el.dataset.pos])
  }
  const n=Math.max(1,Math.ceil(filtered.length/12))
  $('pages').innerHTML='<button id="prev" '+(page?'':'disabled')+'>上一页</button><span>'+(page+1)+' / '+n+'</span><button id="next" '+(page+1<n?'':'disabled')+'>下一页</button>'
  on('prev',()=>{page--;display()});on('next',()=>{page++;display()})
  $('content').scrollTop=0
 }
 $('query').oninput=()=>{page=0;display()}
 on('pve',()=>{pve=!pve;$('pve').classList.toggle('on',pve);page=0;display()})
 display();$('query').focus()
})
$('popup').onclose=()=>{if(!$('popup').open)$('content').replaceChildren()}
choose(byID.get('161'))
$('loading').remove()
