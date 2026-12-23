import {gzipSync,gunzipSync,strFromU8,strToU8} from 'fflate'
import {createIcons,SquarePen,LayoutGrid,Package,LibraryBig,FolderInput,Columns2,Box,SunMedium,MoonStar,RotateCcw,Maximize,ChevronsLeftRight,Grid3x3,MousePointer2,Image,Expand,ArrowRight,LockKeyhole,ListFilter,ChevronRight,ScanSearch,Download,FileDown,X} from 'lucide'
import {View} from '../src/view.js'
import {checkCollisions} from '../collision/collision.js'
import {staticDelta,probePair} from './buildability.js'
import {probeWire} from './placement.js'
import {labelFor,versionPack,versioned} from './fleet_export.js'
import {makeFleet,versionDetails} from './fleet_ui.js'
import {mountReview} from './review.js'
import {verdict} from './review_text.js'
import {parseTemplate,stringifyTemplate} from '../exchange/exchange.js'
import {baseTemplate} from '../exchange/base.js'
import {makeCatalog,profile,defaultSource,unifiedTier,tiers,ids,ALL,plansFor,upgrade,verifyUpgrade,archive,serialize,suffix} from './convert.js'
const $=id=>document.getElementById(id),txt=(id,s)=>$(id).textContent=s,on=(id,fn)=>$(id).onclick=fn
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const fmt=n=>Number(n).toLocaleString('en-US'),plural=n=>fmt(n)+' 件'
function unpack(id,remove=false){
 const el=$(id),s=el.textContent
 const bytes=Uint8Array.fromBase64?Uint8Array.fromBase64(s):Uint8Array.from(atob(s),c=>c.charCodeAt(0))
 if(remove)el.remove()
 return gunzipSync(bytes)
}
const config=JSON.parse(strFromU8(unpack('config',true))),{lib,report}=config
const data=JSON.parse(strFromU8(unpack('data'))),{catalog,meshes}=data,db=catalog.classes
const binary=unpack('mesh')
const index=makeCatalog(catalog,meshes),lab=p=>db[p]?.zh||p.split('.').pop().replace(/_C$/,'')
const viewA=new View($('before'),data,binary.buffer),viewB=new View($('after'),data,binary.buffer),views=[viewA,viewB]
const byID=new Map(lib.items.map(w=>[w.id,w]))
const empty=new Set()
let baseHits=null,delta=null,constructionCache={},focusPair=null
const cover=w=>{const el=w?.photo&&$('c-'+w.photo);return el?'data:'+el.dataset.mime+';base64,'+el.textContent:''}
let projectSurvey=null,target="泰克",source=ALL,original,inventory,preferred,after,plan,plans,work,part,enabled,locked,picked=-1,popup='',light='studio',mode='split',split=46,viewMode='iso',warning=0
createIcons({nameAttr:'data-icon',icons:{SquarePen,LayoutGrid,Package,LibraryBig,FolderInput,Columns2,Box,SunMedium,MoonStar,RotateCcw,Maximize,ChevronsLeftRight,Grid3x3,MousePointer2,Image,Expand,ArrowRight,LockKeyhole,ListFilter,ChevronRight,ScanSearch,Download,FileDown,X}})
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
 if(focusPair){drawPair(false);return}
 if(both)viewA.rebuild(original.entries,empty,()=>true)
 viewB.rebuild(after.entries,empty,()=>true)
 alignAfter()
 if(picked>=0)select(picked)
}
function alignAfter(){
 viewB.floor.position.copy(viewA.floor.position)
 viewB.grid.position.copy(viewA.grid.position)
 viewB.sun.position.copy(viewA.sun.position)
 viewB.sun.target.position.copy(viewA.sun.target.position)
 for(const k of ['near','far','left','right','top','bottom'])viewB.sun.shadow.camera[k]=viewA.sun.shadow.camera[k]
 viewB.sun.shadow.camera.updateProjectionMatrix()
 viewB.draw(true)
}
function select(i){
 clearPair()
 picked=i
 for(const v of views)v.highlight(i<0?empty:new Set([i]),-1)
 $('picked').hidden=i<0
 if(i<0)return
 const p=original.entries[i].structure,q=after.entries[i].structure
 $('picked').firstElementChild.textContent='#'+i+'　'+lab(p)+(q!==p?' → '+lab(q):plan.green.has(i)?' · 温室保护':locked.has(i)?' · 工程锁定':plan.reasons.has(i)?' · '+plan.reasons.get(i):!index.sources.has(p)?' · 无跨等级替换':db[p].material===target?' · 已是目标材质':' · 未选中')
}
function setCurtain(){
 $('scene').dataset.mode=mode
 txt('editLabel',mode==='source'?'编辑原搭配':'在工坊编辑')
 $('edit').setAttribute('aria-label',$('editLabel').textContent)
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
const chip={}
for(const name of tiers){
 const b=document.createElement('button')
 b.dataset.tier=ids[name]
 b.innerHTML='<i class="texture"></i><span>'+name+'</span>'
 const wall=Object.keys(db).find(p=>db[p].tag==='Wall'&&db[p].material===name&&!/Secret|Scaffolding/.test(p))
 const map=viewB.surfaces.definitions(wall)[0]?.d?.map
 if(map)b.firstElementChild.style.backgroundImage='url('+data.materials.maps[map]+')'
 b.onclick=()=>switchTo(name)
 chip[name]=b
 $('palette').insertBefore(b,$('compareAll'))
}
function switchTo(name){
 target=name
 if(mode==='source')show('split')
 reapply()
}
function sourceList(){
 inventory=profile(original,index,locked)
 const options=inventory.sources
 source=defaultSource(options)
 $('scope').innerHTML=(options.length!==1?'<option value="'+ALL+'">'+(options.length?'全部可换':'仅查看')+'</option>':'')+
  options.map(([n,count])=>'<option value="'+n+'">'+n+' · '+fmt(count)+' 件</option>').join('')
 $('scope').value=source
 $('scope').disabled=options.length<2
}
$('scope').onchange=()=>{source=$('scope').value;enabled=null;reapply(false,true)}
const tierName=t=>t
const readable=map=>[...map].sort((a,b)=>b[1]-a[1]).map(([p,n])=>lab(p)+' × '+fmt(n)).join('、')
function edition(){
 if(!part?.hash||enabled||locked.size||source!==defaultSource(inventory.sources))return null
 const r=data.fleet?.files[part.hash]?.rows.find(x=>x.target===target)
 return r&&plan.replaced===r.swaps&&plan.skipped===r.skipped?r:null
}
function panel(){
 const total=original.entries.length,n=plan.replaced,g=inventory.green
 const countAll=tiers.filter(k=>plans[k].replaced).length
 const mix=inventory.sources.length>1,whole=!enabled&&source===defaultSource(inventory.sources)
 txt('beforeLabel',mix?'混合':inventory.sources[0]?.[0]||'基础版')
 txt('afterLabel',inventory.count?target:'基础版')
 txt('changeTitle','实际替换')
 txt('changes',plural(n));txt('green',plural(g))
 txt('saveLabel',n?'导出'+target+'副本':'导出基础版')
 txt('packLabel','打包全套'+(countAll?' · '+countAll:''))
 $('zip').disabled=!countAll
 $('zip').title='按当前范围导出 '+countAll+' 份换材副本和一份基础版。相同的方案不重复打包。'
 $('compareAll').disabled=!countAll
 for(const name of tiers){
  const b=chip[name],candidate=plans[name]
  b.setAttribute('aria-pressed',String(name===target&&!!inventory.count))
  b.classList.toggle('on',name===target&&!!inventory.count)
  b.classList.toggle('empty',candidate.replaced===0)
  b.disabled=!inventory.count
  b.title=name+' · 可替换 '+plural(candidate.replaced)+(candidate.same?'，已经是该材质 '+plural(candidate.same):'')+(candidate.skipped?'，无法匹配 '+plural(candidate.skipped):'')
 }
 const complete=plan.same+n
 $('bar').style.width=(100*complete/total)+'%';$('locked').style.width=(100*g/total)+'%'
 txt('protection',inventory.count?'目标材质共 '+plural(complete)+'，其中已有 '+plural(plan.same)+'。':'当前模板仅含保护件、设施、锁定件或无同型的构件。')
 txt('mixInfo',inventory.sources.map(([k,c])=>k+' '+fmt(c)).join('　')||'无可升级构件')
 txt('mixTitle',mix?'原建筑混用 '+inventory.sources.length+' 种材质':'原建筑')
 txt('uniform',mix?(whole&&target===preferred&&!plan.skipped?'已统一为':'统一为')+preferred:'恢复整栋范围')
 $('uniform').hidden=!mix&&whole
 $('uniform').disabled=whole&&target===preferred
 txt('coverage',inventory.count?'可换 '+plural(inventory.count):'基础版')
 const info=[]
 if(inventory.green)info.push('温室原样保留 '+plural(g))
 if(inventory.held)info.push('工程锁定 '+plural(inventory.held))
 if(inventory.other)info.push('其他保留 '+plural(inventory.other))
 if(plan.skipped)info.push('未匹配 '+plural(plan.skipped))
 $('kept').hidden=!info.length
 txt('keptSummary',info.join(' · '))
 const reasons=new Map()
 for(const [i,why]of plan.reasons){
  const key=lab(original.entries[i].structure)+' · '+why
  reasons.set(key,(reasons.get(key)||0)+1)
 }
 txt('keptList',[g?'温室导出保留全部原始字段，预览显示基础模型。'+readable(plan.protectedTypes):'',readable(inventory.fixed),...[...reasons].map(([k,c])=>k+' × '+fmt(c))].filter(Boolean).join('。')||'锁定件保留当前建筑类型。')
 const notes=[]
 if(plan.skipped)notes.push(plural(plan.skipped)+'未通过同型或吸附检查，保留原建筑。')
 if(plan.filtered)notes.push('已按类型排除 '+plural(plan.filtered)+'。')
 if(source!==ALL&&mix)notes.push('只换'+source+'，其他材质保持原样。')
 if(!n&&plan.same&&!plan.skipped)notes.push('所选范围已是'+target+'。')
 const unmatched=after.entries.filter(e=>!meshes[e.structure]).length
 if(unmatched)notes.push(plural(unmatched)+'缺少基础模型，显示占位。')
 const version=edition()
 $('fleetHint').hidden=!version
 if(version){
  txt('fleetHint','施工版 · '+labelFor(version)+'　›')
  $('fleetHint').classList.toggle('caution',!!(version.left||version.groundLeft))
  if(version.fix)txt('saveLabel',version.fix.mode==='full'?'导出调序版 JSON':'导出分段 ZIP')
 }
 if(total>2000&&!version?.fix)notes.push('超过 2,000 件，请到工坊分段导出。')
 $('warnings').hidden=!notes.length;txt('warnings',notes.join(''))
 const count=[...plan.types.values()].filter(x=>x.enabled).length
 txt('chooseText','选择构件类型　'+count+' / '+plan.types.size)
 $('choose').disabled=!(plan.types.size||plan.unmatched.size||enabled)
 const audited=report.materials[target]
 $('audit').hidden=!(part?.hash===report.sha256&&source==='石制'&&whole&&audited&&n===audited.total)
 delta=null
 constructionCache={baseline:constructionCache.baseline}
 $('diff').hidden=!$('audit').hidden||!n
 if(!$('diff').hidden){
  if(total<=2000)delta=compareHits()
  $('diff').classList.toggle('warn',!!delta?.added.length)
  txt('diffLabel',!delta?'检查换材前后碰撞':delta.limited?'碰撞检查不完整 · 查看详情':
     delta.added.length?'施工复核 · 新增相交 '+fmt(delta.added.length)+' 对':'施工复核 · 未新增相交')
 }
}
function compareHits(){
 const before=baseHits??=checkCollisions(catalog,original.entries)
 return staticDelta(catalog,original.entries,after.entries,before)
}
function clearPair(reset=true){
 if(!focusPair)return
 focusPair=null;picked=-1;$('pairTools').hidden=$('picked').hidden=true
 for(const v of views)v.clear(v.overlay)
 rebuild(true)
 if(reset)frame()
}
function drawPair(reframe=true){
 const {first,last,report:r,isolated}=focusPair
 const pair=new Set([first,last])
 const filter=(_,i)=>!isolated||pair.has(i)
 const parent=r?.after.plan.rows[last].parent??-1
 const test=probePair(catalog,after.entries[last],after.entries[first],after.entries[parent])
 for(const [v,doc,base] of [[viewA,original,true],[viewB,after,false]]){
  const es=doc.entries,j=base?r?.before.plan.rows[last].parent:parent
  v.clear(v.overlay)
  v.rebuild(es,empty,filter)
  v.highlight(new Set([last]),first)
  v.evidence(es,[],[first],probeWire(catalog,es[last],es[first],es[j]))
 }
 alignAfter()
 if(reframe)frame('iso',isolated?pair:null)
 picked=last
 $('pairTools').hidden=$('picked').hidden=false
 txt('pairOrder',(focusPair.hypothetical?'假定 ':'')+'先 #'+first+' → 后 #'+last+'　换材后 · '+verdict[test.state])
 txt('pairIsolate',isolated?'查看整栋':'只看两件')
 $('picked').firstElementChild.textContent='#'+first+' '+lab(after.entries[first].structure)+' × #'+last+' '+lab(after.entries[last].structure)
}
function inspectPair(p,r){
 close();show('target');focusPair={first:p.first,last:p.last,report:r,hypothetical:!r||p.placed===false,isolated:true};drawPair()
}
function openReview(){
 clearPair()
 const current=after,src=original
 dialog('diff',target+' · 施工兼容性','<div id="flSummary"></div><section id="constructionReview"></section>')
 const v=edition()
 if(v)versionDetails($('flSummary'),v,p=>inspectPair(p,p.paths.main!=null?constructionCache.report:null),()=>{$('save').click()})
 if(!plan.swaps.size&&v)return
 mountReview($('constructionReview'),{cat:catalog,src,dst:current,fixed:locked,label:lab,locate:inspectPair,download,
  prefix:fileName()+'-'+ids[target],delta:delta??=compareHits(),target,cache:constructionCache,
  alive:()=>popup==='diff'&&$('popup').open&&after===current&&src===original})
}
on('diff',openReview)
on('fleetHint',openReview)
on('pairReverse',()=>{
 const {first,last}=focusPair
 Object.assign(focusPair,{first:last,last:first});drawPair(false)
})
on('pairIsolate',()=>{focusPair.isolated=!focusPair.isolated;drawPair()})
on('pairBack',openReview)
function reapply(both=false,auto=false){
 clearPair()
 $('message').hidden=true;clearTimeout(warning)
 plans=plansFor(original,index,{source,enabled,locked})
 if(both&&!enabled&&source===defaultSource(inventory.sources))preferred=unifiedTier(inventory.sources,plans)
 if(auto&&source===ALL&&inventory.sources.length>1)target=preferred
 else if(auto&&!plans[target].replaced){
  const order=[...tiers].reverse()
  target=order.sort((a,b)=>plans[b].replaced-plans[a].replaced)[0]
 }
 plan=plans[target]
 after=upgrade(original,plan)
 verifyUpgrade(original,after,plan,index)
 panel();rebuild(both)
}
on('uniform',()=>{
 enabled=null;source=defaultSource(inventory.sources);$('scope').value=source
 if(preferred&&inventory.sources.length>1)target=preferred
 reapply();show('target')
})
function load(source,w=null,file=null,locks=[],survey=null){
 if(!source.entries.length||source.entries.length>10000)throw Error('请选择 1 至 10,000 件的单个模板。')
 clearPair(false)
 baseHits=null;delta=null;constructionCache={};$('kept').open=false
 projectSurvey=survey;work=w;part=file;original=baseTemplate(source)
 locked=new Set(locks.filter(i=>Number.isInteger(i)&&source.entries[i]))
 enabled=null;picked=-1
 $('picked').hidden=true;$('message').hidden=true
 const title=w?.title||source.name||'本机模板'
 txt('name',title)
 document.title=title+' · 多材质预览 | 方舟建筑工坊'
 txt('by',w?.by||source.creator||'本机导入')
 const a=$('link')
 if(w){a.href='https://wikily.gg/zh-cn/ark-survival-ascended/building-templates/templates/'+w.id;txt('link','Wikily #'+w.id+' ↗')}
 else{a.removeAttribute('href');txt('link','本地文件')}
 txt('summary',(w?(w.mode==='pve'?'PvE':'PvP')+'　·　':'')+'共 '+plural(source.entries.length)+(file&&w.files.length>1?'　·　第 '+file.order+' 份':''))
 $('photo').hidden=!w?.photo
 if(w?.photo)$('photo').querySelector('img').src=cover(w)
 target='泰克';sourceList();reapply(true,true);frame();split=46;show(inventory.sources.length>1?'target':inventory.count?'split':'source');close();$('scroll').scrollTop=0
}
function choose(w,f=w.files[0]){
 const buf=unpack('f-'+f.hash)
 const t=parseTemplate(strFromU8(buf))
 if(t.entries.length!==f.n)throw Error('模板件数与原始记录不符')
 load(t,w,f)
}
async function localFile(file){
 if(!file)return
 try{
  if(file.size>40*1024*1024)throw Error('单个文件限 40 MB')
  const buf=new Uint8Array(await file.arrayBuffer()),s=new TextDecoder('utf-8',{fatal:true}).decode(buf)
  if(/\.arkwork$/i.test(file.name)){
   const p=JSON.parse(s)
   if(p.arkArchitect!==1||typeof p.templateText!=='string'||!Array.isArray(p.locked))throw Error('不支持这份工程')
   load(parseTemplate(p.templateText),null,null,p.locked,p.survey)
   alertUser('已读取工程，锁定件不会替换。点「在工坊编辑」可带上场地和分组，JSON 仅含建筑。')
  }else load(parseTemplate(s))
 }catch(e){alertUser('未载入文件 · '+e.message)}
}
function download(content,filename,type='application/json'){
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([content],{type}))
 a.download=filename.replace(/[\\/:*?"<>|\x00-\x1f]/g,'-');a.click()
 setTimeout(()=>URL.revokeObjectURL(a.href),15000)
}
function fileName(){
 return work?.id==='161'?'Lookout':(work?'Wikily-'+work.id+'-'+part.order:(original.name||'建筑').slice(0,70))
}
async function saveEdition(template,pl,base,r=null){
 const text=pl.swaps.size?serialize(template,pl,index):stringifyTemplate(template)
 const v=await versioned(data.fleet,text,base+suffix(pl),r)
 download(v.content,v.filename,v.type)
 return v
}
on('save',async()=>{
 try{
  const pl=plan,v=edition()
  if(!pl.swaps.size&&!v?.fix)return saveBase()
  if(!v&&(enabled||locked.size||source!==defaultSource(inventory.sources))){
   download(serialize(original,pl,index),fileName()+suffix(pl))
   return alertUser('已导出自定义范围，保留当前构件顺序。')
  }
  const out=await saveEdition(original,pl,fileName(),v)
  alertUser('已生成'+pl.target+'副本 · '+(out.r?.fix?labelFor(out.r)+' · ':'')+'改动 '+plural(pl.swaps.size)+' · 保留原温室 '+plural(pl.green.size))
 }catch(e){alertUser(e.message)}
})
on('zip',async()=>{
 try{
  const base=archive(original,plans,index,fileName()),name=fileName()
  const files=enabled||locked.size||source!==defaultSource(inventory.sources)?base:await versionPack(data.fleet,base)
  download(files.bytes,name+'-Materials.zip','application/zip')
  alertUser('已打包 '+files.copies+' 份副本与基础版。所有版本均保留原温室。')
 }catch(e){alertUser(e.message)}
})
const showFleet=makeFleet({db:data.fleet,lib,tiers,cover,dialog,
 open:({w,f,r})=>{choose(w,f);switchTo(r.target);show('target');$('fleetHint').scrollIntoView({block:'nearest'})},
 save:async({w,f,r})=>{
  const t=baseTemplate(parseTemplate(strFromU8(unpack('f-'+f.hash))))
  await saveEdition(t,plansFor(t,index)[r.target],'Wikily-'+w.id+'-'+f.order,r)
 }
})
$('fleet').hidden=!showFleet
if(showFleet)on('fleet',showFleet)
// No external server or shared draft. Only trusted local code enters the editor
// HTML. Template metadata and user text travel as inert gzip/base64 data.
const editorShell=JSON.parse(strFromU8(unpack('shell',true)))
let editorBase=null
function toBase64(buf){
 if(buf.toBase64)return buf.toBase64()
 let s=''
 for(let i=0;i<buf.length;i+=24576)s+=String.fromCharCode(...buf.subarray(i,i+24576))
 return btoa(s)
}
function octets(key,b64){return '<script type="application/octet-stream" id="'+key+'">'+b64+'<\/script>'}
on('edit',()=>{
 try{
  const text=mode==='source'?stringifyTemplate(original):serialize(original,plan,index)
  const encoded=toBase64(gzipSync(strToU8(JSON.stringify({text,label:mode!=='source'&&plan.swaps.size?tierName(target):'原建筑',locked:[...locked],survey:projectSurvey}))))
  if(!editorBase)editorBase=new Blob([editorShell.header,$('worldData').innerHTML,octets('payload',$('data').textContent),octets('meshdata',$('mesh').textContent)])
  const doc=new Blob([editorBase,octets('materialSeed',encoded),editorShell.footer],{type:'text/html;charset=utf-8'})
  const link=document.createElement('a')
  link.target='_blank';link.rel='noopener noreferrer'
  link.href=URL.createObjectURL(doc);link.click()
  // The new tab can reload its starting point during the initial editing session.
  setTimeout(()=>URL.revokeObjectURL(link.href),30*60*1000)
  alertUser('已请求打开独立工坊。修改后请在新窗口存工程。')
 }catch(e){alertUser('无法打开工坊 · '+e.message)}
})

function saveBase(){download(stringifyTemplate(original),fileName()+'-base.json')}
on('raw',saveBase)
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
on('dismiss',()=>{select(-1);$('before').focus({preventScroll:true})})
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
let previousMode=null,buttonKeyboardFocus=false
window.addEventListener('pointerdown',()=>{buttonKeyboardFocus=false;$('message').hidden=true},true)
window.addEventListener('keydown',e=>{
 if(e.key==='Tab')buttonKeyboardFocus=true
 if($('popup').open||e.target.matches('input,select,textarea'))return
 if(e.key==='Escape'&&picked>=0)select(-1)
 if(e.code==='Space'&&!e.altKey&&!e.ctrlKey){
  if(buttonKeyboardFocus&&e.target.matches('button'))return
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
 dialog('types','选择构件 · '+source+' → '+target,
  '<div class="actionRow"><button id="all">全选</button><button id="none">全不选</button><span id="sum"></span></div><div class="typeList">'+rows+'</div>'+
  (skipped.length?'<p>没有通过同型匹配，保留 '+skipped.join('、')+'。</p>':'')+
  '<p>温室和锁定的构件始终保持原样。勾选仅影响预览和导出的副本。</p><button id="confirm">更新预览</button>')
 const checks=[...$('content').querySelectorAll('input')]
 const update=()=>txt('sum','已选 '+plural(checks.reduce((n,x,i)=>n+(x.checked?group[i].count:0),0)))
 checks.forEach(x=>x.onchange=update)
 for(const k of ['all','none'])on(k,()=>{checks.forEach(x=>x.checked=k==='all');update()})
 on('confirm',()=>{enabled=checks.every(x=>x.checked)&&!skipped.length?null:new Set(checks.filter(x=>x.checked).map(x=>group[x.value].p));close();reapply()});update()
})
on('photo',()=>{
 if(work?.photo)dialog('photo',work.title+' · 原作配图','<img class="big" alt="Wikily 作者配图" src="'+cover(work)+'"><p>由 '+esc(work.by)+' 发布　<a target="_blank" rel="noopener noreferrer" href="'+$('link').href+'">查看原作 ↗</a></p>')
})
on('audit',()=>{
 const a=report.before,record=report.materials[target],b=record.after,overlaps=record.hits
 const rows=[['吸附几何吻合',a.snap.exact,b.snap.exact],['地基',a.support.foundation,b.support.foundation],['支撑链连接',a.support.linked,b.support.linked],['静态重叠对数',a.hits.overlap,b.hits.overlap],['预演批次',a.batches,b.batches],['未排入批次',a.pending,b.pending]]
 dialog('audit','Lookout · 离线结构检查',
  '<p>原模板共 '+plural(report.stats.total)+'。本方案改变 '+fmt(record.replaced)+' 件建筑类，原有 '+fmt(report.stats.green)+' 件温室全部保留。</p><table><thead><tr><th>检查项</th><th>原建筑</th><th>'+tierName(target)+'</th></tr></thead><tbody>'+
  rows.map(([s,l,r])=>'<tr><td>'+s+'</td><td>'+fmt(l)+'</td><td>'+fmt(r)+'</td></tr>').join('')+'</tbody></table>'+
  '<p>15 对重叠均在屋顶。涉及的构件编号和重叠深度均未变化，每对 10 厘米。点击编号可在模型中定位。</p>'+
  '<div class="pairs">'+overlaps.map((d,j)=>'<button data-pair="'+j+'">#'+d.i+' · #'+d.j+'</button>').join('')+'</div>'+
  '<p>检查采用本机工坊的吸附、支撑与碰撞数据，按无指定地形条件推演。未在游戏中测试。</p><button id="auditFull">进一步复核施工顺序与放置命中</button>')
 on('auditFull',openReview)
 for(const b of $('content').querySelectorAll('[data-pair]'))b.onclick=()=>{
  const {i,j}=overlaps[b.dataset.pair],set=new Set([i,j]);close();frame('iso',set)
  for(const v of views)v.highlight(set,-1)
  picked=i;$('picked').hidden=false;$('picked').firstElementChild.textContent='屋顶 #'+i+' 与 #'+j+' · 10 厘米'
 }
})
on('browse',()=>{
 dialog('library','模板示例库',
  '<div class="find"><input id="query" type="search" placeholder="搜索名称、作者或 #161" aria-label="搜索模板"><button id="mixed">混合材质</button><button id="pve">只看 PvE</button></div>'+
  '<p id="results"></p><div id="list"></div><div id="pages"></div>')
 let page=0,pve=false,mixed=false
 function display(){
  const query=$('query').value.trim().toLowerCase()
  const filtered=lib.items.filter(w=>(!mixed||w.files.some(f=>f.sources.length>1))&&(!pve||w.mode==='pve')&&(!query||(query.startsWith('#')?w.id===query.slice(1):[w.title,w.id,w.by,...w.files.map(f=>f.name)].join(' ').toLowerCase().includes(query))))
  txt('results',fmt(filtered.length)+' 个作品 · 混搭自动统一，温室和其他保留件不参与换材')
  const from=page*12
  $('list').innerHTML=filtered.slice(from,from+12).map(w=>'<article>'+
    (w.photo?'<img alt="" src="'+cover(w)+'">':'<div class="blank">#'+w.id+'</div>')+
    '<div><strong>'+esc(w.title)+'</strong><label>#'+w.id+' · '+esc(w.by)+' · '+w.mode.toUpperCase()+'</label>'+
    w.files.map((f,i)=>{
     if(mixed&&f.sources.length<2)return ''
     const role=f.sources.length>1?(f.left?'优先':'统一为')+f.level:f.level||'基础版'
     const kept=[f.green?'温室 '+fmt(f.green):'',f.other?'其他保留 '+fmt(f.other):'',f.left?'未匹配 '+fmt(f.left):''].filter(Boolean)
     return '<button data-work="'+w.id+'" data-pos="'+i+'" title="'+esc(f.name)+'"><b>'+(w.files.length>1||f.order>1?'第 '+f.order+' 份 · ':'')+role+(f.count?' · 可换 '+plural(f.count):' · 仅查看')+'</b><small>共 '+plural(f.n)+(kept.length?'　'+kept.join(' · '):'　全部可换')+'</small></button>'
    }).join('')+'</div></article>').join('')||'<p>没有匹配的示例。试试作品编号或作者名。</p>'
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
 on('mixed',()=>{mixed=!mixed;$('mixed').classList.toggle('on',mixed);page=0;display()})
 on('pve',()=>{pve=!pve;$('pve').classList.toggle('on',pve);page=0;display()})
 display();$('query').focus()
})
$('popup').onclose=()=>{if(!$('popup').open)$('content').replaceChildren()}
// Render each version from the same camera without touching the source.
let renderToken=0
async function comparison(){
 const token=++renderToken
 const list=[null,...tiers.filter(t=>plans[t].swaps.size)]
 const active=()=>token===renderToken&&$('popup').open&&popup==='compare'
 const frameDone=()=>new Promise(r=>requestAnimationFrame(r))
 const old=after
 dialog('compare','全套材质 · '+(work?.title||original.name||'本机模板'),
  '<div class="compareNote"><span id="progress" aria-live="polite">准备模型…</span><button id="compareZip" disabled>导出全套 ZIP</button></div>'+
  '<div class="samples">'+list.map((t,i)=>'<button class="sample" data-card="'+i+'" disabled><span class="samplepic">渲染中</span><span class="sampletext"><strong>'+
   (t?tierName(t):'原建筑')+'</strong><span>'+(t?'替换 '+plural(plans[t].swaps.size):'共 '+plural(original.entries.length))+'</span></span></button>').join('')+'</div>'+
  '<p>同一视角与光照。点击任一方案可在三维视图中查看。原温室始终保留。相同的材质方案只显示一次。</p>')
 const cards=[...document.querySelectorAll('[data-card]')]
 const choose=(t)=>{close();if(t){switchTo(t);show('target')}else show('source')}
 try{
  for(let i=0;i<list.length;i++){
   if(!active())return
   const t=list[i],card=cards[i],v=t?viewB:viewA
   txt('progress','正在比较 '+(i+1)+' / '+list.length+'　'+(t||'原建筑'))
   if(t){
    const trial=upgrade(original,plans[t])
    viewB.rebuild(trial.entries,empty,()=>true)
    alignAfter()
   }
   v.highlight(empty,-1)
   await Promise.all([...v.surfaces.tex.values()].map(t=>t.userData.ready))
   await frameDone()
   if(!active())return
   v.r.shadowMap.needsUpdate=true;v.render()
   const can=document.createElement('canvas'),c=can.getContext('2d')
   can.width=Math.min(850,v.canvas.width)
   can.height=Math.round(can.width*v.canvas.height/v.canvas.width)
   c.imageSmoothingQuality='high';c.drawImage(v.canvas,0,0,can.width,can.height)
   card.firstElementChild.replaceChildren(can)
   card.disabled=false;card.onclick=()=>choose(t)
   await frameDone()
  }
  txt('progress','点击画面进入三维视图 · 基础建筑')
  $('compareZip').disabled=false
  on('compareZip',()=>{$('zip').click()})
 }catch(e){if(active())txt('progress','预览中断 · '+e.message)}
 finally{
  if(renderToken===token&&after===old)rebuild()
  if(picked>=0)select(picked)
 }
}
on('compareAll',comparison)

choose(byID.get('161'))
// Reopen a particular component without changing any saved file or draft.
// Only accept the in-bundle ID and material table. Keep the default homepage.
function openTarget(){
 const opts=new URLSearchParams(location.hash.slice(1)),id=opts.get('id')
 if(opts.get('fleet')==='1'&&showFleet){showFleet();return}
 if(!id||!byID.has(id))return
 const w=byID.get(id),f=w.files.find(item=>String(item.order)===(opts.get('part')||'1'))
 if(!f)return
 if(work!==w||part!==f)choose(w,f)
 const name=tiers.find(k=>ids[k]===opts.get('material'))
 if(name){switchTo(name);show('target')}
 if(opts.get('review')==='1'&&plan.swaps.size){openReview();return}
 if(!/^\d+$/.test(opts.get('piece')||''))return
 const i=Number(opts.get('piece')),p=original.entries[i]?.loc
 if(!p)return
 const near=new Set()
 original.entries.forEach(({loc:q},j)=>{if(Math.hypot(p.x-q.x,p.y-q.y,p.z-q.z)<=460)near.add(j)})
 frame('iso',near);select(i)
}
openTarget()
$('loading').remove()
