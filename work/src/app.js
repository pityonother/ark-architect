import {baseEntry,baseTemplate,hasSkin} from '../exchange/base.js'
import {Workbench} from '../atelier/workbench.js'
import {encodeNative} from '../exchange/writer.js'
import {Studio} from '../skins/studio.js'
import {Appearances} from '../skins/render.js'
import {boxTag} from '../skins/library.js'
import {parameters} from '../skins/parameters.js'
import {payload} from '../skins/presets.js'
import {garden,gardenName} from '../skins/garden.js'
import {surfacePose,offsetLabel} from '../skins/placement.js'
import {makeCatalog,available,defaultSource,unify,unifiedTier,plansFor,upgrade,verifyUpgrade,serialize,suffix,archive,tiers as materialTiers,ALL,isProtected} from '../tiers/convert.js'
import {matchedPlan,labelFor,describePlan,versioned,versionPack} from '../tiers/fleet_export.js'
import {createGallery} from '../wikily/gallery.js'
import {readStages,validLayers,gtpLayersFromText} from '../terrain/assembly.js'
import {TerrainDesk} from '../terrain/desk.js'
import {gunzipSync,strFromU8} from 'fflate'
import {createIcons,FolderOpen,ChevronDown,Undo2,Redo2,CircleHelp,Plus,FolderInput,Save,Hammer,Search,MousePointer2,Box,Move,Grid2X2,RotateCw,Trash2,Scan,Images,House,ScanLine,Grid3X3,Maximize,Camera,Layers,Boxes,Palette,SunMedium,X} from 'lucide'
import {checkPlacement} from '../collision/collision.js'
import {simulate} from '../order/simulate.js'
import {analyze} from '../order/analyze.js'
import {review,inspection,construction,downloadPlan} from './planning.js'
import {appearance} from './finish.js'
import {room} from '../snap/room.js'
import {mountReview} from '../tiers/review.js'
import {View,materialTier} from './view.js'
import {parseTemplate,stringifyTemplate,makeEntry,newTemplate,checkTemplate,subsetTemplate} from '../exchange/exchange.js'
import {parseBinary} from '../exchange/native.js'
import {solve} from '../snap/solve.js'
import {gableAlignment} from '../snap/gable.js'
import {audit} from '../snap/audit.js'
import {inspectPlacement,summarizeRules} from '../snap/diagnostics.js'
import {inspector,lightingPanel} from './info.js'
const $=id=>document.getElementById(id),on=(id,fn)=>$(id).onclick=fn
const html=(id,s)=>$(id).innerHTML=s, txt=(id,s)=>$(id).textContent=s
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const desktop=globalThis.arkAssets
const decode=id=>{if(desktop)return desktop.decode(id)
 const el=$(id);const text=el.textContent;el.remove();if(!text)return new Uint8Array()
 const bytes=Uint8Array.fromBase64?Uint8Array.fromBase64(text):(()=>{const s=atob(text),b=new Uint8Array(s.length);for(let i=0;i<s.length;i++)b[i]=s.charCodeAt(i);return b})()
 return gunzipSync(bytes)
}
const data=desktop?.core??JSON.parse(strFromU8(decode('payload'))),{catalog,meshes,examples,pics}=data, db=catalog.classes
const binary=desktop?new Uint8Array():decode('meshdata')
const view=new View($('world'),data,binary.buffer)
window.addEventListener('error',e=>{if(!$('loading'))toast(e.message)})
for(let b of document.querySelectorAll('button[data-ico]')){const i=document.createElement('i');i.dataset.ico=b.dataset.ico;b.removeAttribute('data-ico');b.classList.add('iconbutton');b.append(i)}
for(const el of document.querySelectorAll('[data-ico]'))el.dataset.ico=el.dataset.ico.replace(/([a-z0-9])([A-Z])/g,'$1-$2')
createIcons({nameAttr:'data-ico',icons:{FolderOpen,ChevronDown,Undo2,Redo2,CircleHelp,Plus,FolderInput,Save,Hammer,Search,MousePointer2,Box,Move,Grid2X2,RotateCw,Trash2,Scan,Images,House,ScanLine,Grid3X3,Maximize,Camera,Layers,Boxes,Palette,SunMedium,X}})
const sampleIds=[405,2054,1459,452,452],names=['海岸木屋与温室','山坡双层住宅','星形交易中心','GTP HQ 3.0','GTP 下沉地板','棱光庭院'],authors=['Minena','Mitchell.o','Night Sky Trading','Gingarella','Gingarella']
const sampleURL=i=>'https://wikily.gg/zh-cn/ark-survival-ascended/building-templates/templates/'+(gallery?.lookup(i)?.w.id||sampleIds[i])
const validRef=r=>Number.isInteger(r)&&names[r]||gallery?.lookup(r)?r:-1
const refPhoto=r=>gallery?.photo(gallery.lookup(r)?.w)||pics[r]||''
const tierList=['泰克','金属','石制','木制','温室','黏土','茅草','其他']
const categories=['地基','墙体','顶板','门窗','屋顶','楼梯','栏杆','立柱','设施']
const cat=p=>{
 const t=db[p]?.tag||''
 return /^Floor|^Fence/.test(t)?'地基':/^Wall_(Door|Window)|^Door|Gate|Garage/.test(t)?'门窗':/^Wall/.test(t)?'墙体':/^Ceiling/.test(t)?'顶板':/^Roof/.test(t)?'屋顶':/^Ramp|Stair|Ladder/.test(t)?'楼梯':/^Railing/.test(t)?'栏杆':/^Pillar/.test(t)?'立柱':'设施'
}
const short=p=>(p||'').split('.').pop().replace(/_C$/,'')
const label=p=>db[p]?.zh||short(p)
const uniq=arr=>[...new Set(arr)],freq=arr=>{const m=new Map();for(let x of arr)m.set(x,(m.get(x)||0)+1);return [...m].sort((a,b)=>b[1]-a[1])}
const tierName=p=>db[p]?.material||materialTier(p)
const paths=Object.keys(db).filter(p=>db[p].item)
const priority=['Floor_Square','Wall','Ceiling_Square','Floor_Triangle','Ceiling_Triangle','Pillar','Wall_Doorway','Door_Single','Wall_Window','Roof','Ramp','Railing','Wall_Quarter','Ceiling_Quarter']
const rank=p=>(meshes[p]?0:10000)+(priority.includes(db[p].tag)?priority.indexOf(db[p].tag):100+categories.indexOf(cat(p)))+tierList.indexOf(materialTier(p))*.01
paths.sort((a,b)=>rank(a)-rank(b))
const known=new Set(Object.keys(db)),step=()=>+$('step').value
const kv=(a,b)=>'<div class="kv"><span>'+esc(a)+'</span><b>'+esc(b)+'</b></div>'
const row=content=>'<div class="row">'+content+'</div>'
const btn=(id,name,cl='')=>'<button id="'+id+'" class="'+cl+'">'+esc(name)+'</button>'
const block=(name,content)=>'<div class="block">'+(name?'<h3>'+esc(name)+'</h3>':'')+content+'</div>'
const note=s=>'<p>'+esc(s)+'</p>',opt=(a,b=a)=>'<option value="'+esc(a)+'">'+esc(b)+'</option>'
const active=(id,b)=>$(id).classList.toggle('on',b), is=id=>$(id).classList.contains('on')
const modal=(title,s)=>{txt('modalTitle',title);html('modal',s);if(!$('dialog').open)$('dialog').showModal();$('dialog').scrollTop=0}
const close=()=>$('dialog').close()
on('close',close)
let timer
function toast(s){txt('toast',s);clearTimeout(timer);timer=setTimeout(()=>txt('toast',''),3300)}
const num=n=>+n.toFixed(3)
const materialSeed=$('materialSeed')?JSON.parse(strFromU8(decode('materialSeed'))):null
const browsing=new URLSearchParams(location.search).get('library')==='1'
const showroom=!!data.skinStats&&new URLSearchParams(location.search).get('showroom')==='1'
const storageKey=desktop?.storage??(showroom?'ark-architect:showroom:1':browsing?'ark-architect:library-draft:1':'ark-architect:local:1')
const ruleStats=summarizeRules(catalog)
let t,ref=-1,locked=new Set(),selected=new Set(),history=[],future=[],tool='pick',panel='properties',brush=paths.find(p=>db[p].tag==='Floor_Square'&&materialTier(p)==='泰克'),brushAngle=0
let hovering=-1,cycle=0,prevHit=-1,placement=null,lastEv,report=null,revision=0,showSnaps=false,byItem=false,stash=null
let analysis=null,phase=null,trace=false,wire=[],clock=null,running=null
const E=()=>t.entries, head=()=>[...selected][0],editable=()=>[...selected].filter(i=>!locked.has(i)),jumps=()=>t.snapOverrides||[]
const clamp=(x,l,h)=>Math.max(l,Math.min(h,x))
const clone=t=>parseTemplate(stringifyTemplate(t))
let skinBrush=null,brushSource=null
let boxMode='surface',boxOffset=0,overBox=false,lastPlaced=-1
const skins=data.skinStats?new Appearances(view):null
if(skins)view.appearances=skins
$('skinOpen').hidden=!skins
if(!skins)$('skinOpen').style.display='none'
const isBox=p=>boxTag(db[p]?.tag)
const activeBox=()=>tool==='build'&&isBox(brush)
const withLooks=template=>skins&&template.entries.some(e=>e.skin&&e.skin!=='None'&&!isProtected(e.structure,db[e.structure]))
let atelier=null
const skinStudio=skins?new Studio(skins,{
 toast,
 inAtelier:()=>atelier?.editing,
 selection:()=>atelier?.editing?atelier.selection():editable().map(i=>E()[i]),
 start:a=>{
  if(atelier?.editing)return atelier.changeLook(a)
  const host=skins.lib.paths(a)
  const path=host.find(p=>p===E()[head()]?.structure)||host.find(p=>tierName(p)===$('tier').value&&meshes[p])||host.find(p=>meshes[p])||host[0]
  if(!path)return toast('该皮肤缺少适配构件')
  skins.enabled=true;selectPath(path,a);$('world').focus()
  toast(a.decor?'已匹配'+label(path)+' · 在画面中单击摆放':'已匹配'+label(path)+' · 指向吸附点放置')
 },
 apply:a=>{
  if(atelier?.editing)return atelier.changeLook(a)
  const lib=skins.lib,ids=editable().filter(i=>lib.can(a,E()[i])||a.decor&&lib.box(E()[i]))
  if(!ids.length)return toast('所选构件没有匹配的可编辑对象')
  skins.enabled=true
  edit(()=>{for(const i of ids)E()[i]=lib.apply(E()[i],a,true)})
  rebuild();renderPanel()
  toast('已应用 '+ids.length+' 件'+(selected.size>ids.length?' · 已跳过 '+(selected.size-ids.length)+' 件':'')+' · 保留原位置和旋转')
 }
}):null
if(!skins)$('atelierOpen').style.display='none'
else on('atelierOpen',()=>{
 if(clock){stopPlay();planning()}
 atelier??=new Workbench({
  view,skins,studio:skinStudio,
  source:()=>({t,locked:new Set(locked),picked:[...selected]}),
  commit:(next,demo)=>{
   skins.enabled=true
   if(demo)load(next)
   else{choose([]);setTool('pick');edit(()=>{t=next})}
   toast('已应用 '+next.name+' · 可撤销，示例库原件不变')
  }
 })
 atelier.open()
})
function brushEntry(loc,rot){
 const e=makeEntry(brush,loc,rot)
 if(tool==='build'&&skinBrush&&brushSource?.structure===brush&&skins.lib.resolve(brushSource)===skinBrush)
  return {...e,...structuredClone(payload(brushSource)),colors:[...brushSource.colors]}
 return tool==='build'&&skinBrush?skins.lib.apply(e,skinBrush):e
}
function selectSame(e){
 if(!db[e.structure])return toast('此构件未收录，可以平移复制')
 selectPath(e.structure,skins?.lib.resolve(e),e)
}
function placementControls(){
 const a=skinBrush,lib=skins.lib,s=a&&lib.sets[a.s],name=a?lib.meta(a.group).name:label(brush)
 const preview=a?skins.thumbs.get(a.id):view.thumb(brush)
 const box=isBox(brush)
 html('info',block('正在放置','<div class="skBrush">'+(preview?'<img alt="" src="'+preview+'">':'<span>3D</span>')+'<div><b title="'+esc(name)+'">'+esc(name)+'</b><small>'+esc(label(brush))+'</small></div></div>'+
 (s?kv('模组',s.pack)+kv('皮肤变体',s.title+' · '+(a.n?'V'+a.n:'默认')):'')+
 btn('skChange','继续挑选外观 · K','whole')+
 (a&&a.group.family.length>1?row(btn('skPrev','上个变体')+btn('skNext','下个变体')):'')+
 (box?'<div class="skFree"><select id="skMode" title="装饰箱放置方式">'+opt('surface','贴合表面 · 地面 / 墙面 / 顶面')+opt('exact','贴合表面 · 跟随细微坡度')+opt('up','落在表面 · 保持直立')+opt('plane','忽略建筑 · 使用水平面 Z')+'</select>'+
 row('<label>旋转 °<input type="number" id="skAngle" step="15" value="'+num(brushAngle)+'"></label><label>偏移 cm<input type="number" id="skOffset" step="1" value="'+num(boxOffset)+'"></label>')+
 row(btn('skLeft','−15°')+btn('turn','+90°')+btn('skRight','+15°'))+
 '<label><input id="skStack" type="checkbox" '+(overBox?'checked':'')+'> 允许在装饰造型表面叠放</label>'+
 '<p id="skHint">单击连续摆放，R 旋转，Q / E 微调偏移。按住 Shift 时每次调整 10 cm。Esc 返回选择。</p><p>外观由装饰箱承载。施工检查使用箱体的碰撞和支撑信息。</p></div>':
 row(btn('turn','旋转 90°')+btn('next','下个吸附点'))+note('指向已有构件寻找吸附点，Q / E 切换。'))+
 btn('fill','矩形铺设 / 阵列','whole')+btn('done','退出放置 · Esc','primary whole')))
 on('skChange',()=>skinStudio.open(a))
 if($('skPrev')){
  const step=d=>{
   const g=a.group,ls=g.family,n=ls[(ls.indexOf(g)+d+ls.length)%ls.length]
   skinBrush=n.choices.find(x=>x.tag===a.tag)||n.first
   if(skinBrush.decor)brush=lib.paths(skinBrush)[0]
   renderPanel();refreshStatus()
  }
  on('skPrev',()=>step(-1));on('skNext',()=>step(1))
 }
 if(box){
  $('skMode').value=boxMode
  $('skMode').onchange=()=>{boxMode=$('skMode').value}
  $('skAngle').onchange=()=>adjustBox(($('skAngle').valueAsNumber||0)-brushAngle,0)
  $('skOffset').onchange=()=>adjustBox(0,($('skOffset').valueAsNumber||0)-boxOffset)
  $('skStack').onchange=()=>{overBox=$('skStack').checked}
  on('skLeft',()=>adjustBox(-15,0));on('skRight',()=>adjustBox(15,0))
 }else on('next',()=>cyclePoint(1))
 on('turn',turn);on('fill',arrayDialog);on('done',cancelTool)
}
function adjustBox(angle,height){
 brushAngle=num(((brushAngle+angle)%360+360)%360);boxOffset=clamp(num(boxOffset+height),-100000,100000)
 if($('skAngle')){$('skAngle').value=brushAngle;$('skOffset').value=boxOffset}
 refreshStatus();if(lastEv)hover(lastEv)
}
function showLooks(){
 skins.enabled=!skins.enabled;rebuild();renderPanel()
 toast(skins.enabled?'显示已选皮肤':'仅显示底层构件，已保留皮肤数据')
}
function skinInfo(e){
 const preview=skins.lib.preview(e),a=preview?.look
 const settings=preview||parameters(e,{}),b=settings?.bse
 let html=a?kv('外观',skins.lib.meta(a.group).name):note('当前显示基础构件，原始皮肤记录已保留。')
 if(e.skinId)html+=kv('模组 / 系列',e.skinId+' / '+e.skinVariant)
 if(settings)html+=kv('变体',settings.variant?'V'+settings.variant:'默认')
 if(b){
  html+=kv(a?'外观缩放':'记录缩放',b.scale+' ×'+(b.requested!==b.scale?'（原值 '+b.requested+'）':''))
  if(b.axes.length)html+=kv('局部翻转',b.axes.join(' / '))
  if(b.rotation.some(Boolean))html+=kv('旋转 X / Y / Z',b.rotation.join('° / ')+'°')
 }
 if(settings?.opacity!=null)html+=kv('最小不透明度',Math.round(settings.opacity*10000)/100+'%')
 if(a?.parts.some(p=>skins.lib.cat.models[p[0]].foliage))html+=kv('花冠预览','本机花片 · 降低密度')
 if(a?.fx)html+=kv('特效预览',a.fx.some(f=>f.kind==='lamp')?'暖光 · 近似':'飘落叶片 · 近似')
 else if(a?.partial)html+=note('静态预览，部分材质或粒子特效未还原。')
 const strings=e.skinData?.stringParams||[]
 if(strings.length||preview?.generic)html+='<details class="proof"><summary>模板皮肤参数</summary>'+
  (preview?.generic?note('通用皮肤路径，已按模组和系列匹配。'):'')+
  strings.map(v=>'<code>'+esc(v)+'</code>').join('')+'</details>'
 return html
}
// Show one representative in place, even if its mesh is missing. This keeps
// the whole template in context without selecting hundreds of pieces to edit.
function skinLocations(){
 const groups=new Map()
 E().forEach((e,i)=>{
  if(!e.skinId||!e.skin||e.skin==='None'||skins.lib.protected(e))return
  const look=skins.lib.preview(e),p=look||parameters(e,{}),b=p?.bse
  const key=[e.skinId,e.skinVariant,p?.variant,!!look,b?.scale,b?.axes.join(''),b?.rotation.join('/')].join('|')
  if(!groups.has(key))groups.set(key,{e,i,look,p,n:0})
  groups.get(key).n++
 })
 if(!groups.size)return ''
 const sorted=[...groups.values()].sort((a,b)=>Number(!!b.look)-Number(!!a.look)||Number(!!b.p?.bse)-Number(!!a.p?.bse)||b.n-a.n)
 return '<details class="proof" id="skinLocations"><summary>按皮肤定位 · '+groups.size+' 组</summary>'+
  note('点击定位该组首件。取消选择后可继续查看其他组。')+
  sorted.map(({e,i,p,look,n})=>{
   const label=[e.skinId+' / '+e.skinVariant,p?.variant?'V'+p.variant:'',p?.bse?p.bse.scale+'×':'',p?.bse?.axes.join('')].filter(Boolean).join(' · ')
   return '<button type="button" data-skin-at="'+i+'" class="skinLocate'+(look?'':' fallback')+'"><span><b>'+
    esc(look?look.set.title:'暂用原建筑')+'</b><small>'+esc(label)+'</small></span><em>'+n+' 件</em></button>'
  }).join('')+'</details>'
}
function entryLooks(ids){
 if(!skins||!ids.length||ids.every(i=>isProtected(E()[i].structure,db[E()[i].structure])))return ''
 const e=E()[ids[0]],seen=ids.filter(i=>E()[i].skin&&E()[i].skin!=='None'&&!isProtected(E()[i].structure,db[E()[i].structure])).length
 const a=seen?skins.lib.resolve(e):null
 return block('皮肤与装饰箱',(seen?ids.length===1?skinInfo(e):note('其中 '+seen+' 件已有皮肤。'):'')+
 row(btn('skNew',seen?'更换皮肤':'选择皮肤')+(seen?btn('skClear','移除皮肤'):''))+
 (seen?btn('skShow',skins.enabled?'查看原建筑与箱体':'恢复显示皮肤','whole'):'')+
 (a&&a.decor&&ids.length===1?row(btn('skAnother','放置同款 · B')+btn('skPosition','移动至光标')):''))
}
function bindLooks(ids){
 if(!$('skNew'))return
 on('skNew',()=>skinStudio.open(null,true))
 if($('skClear'))on('skClear',()=>edit(()=>{for(const i of ids)if(!isProtected(E()[i].structure,db[E()[i].structure]))E()[i]=baseEntry(E()[i])}))
 if($('skShow'))on('skShow',showLooks)
 if($('skAnother')){on('skAnother',()=>selectSame(E()[ids[0]]));on('skPosition',moveTool)}
}
const terrain=new TerrainDesk(data,()=>({...ui(),t,locked,selected,analysis,panel,choose,setPanel,edit,fit,load,importDialog,rebuild,audit:runAudit,
 replace:other=>{t=other;selected.clear()},
 downloadLayer:g=>{
  const ids=g.ids.filter(i=>!locked.has(i))
  if(!ids.length)return toast('此组没有未锁定的构件')
  if(ids.length>2000)return toast('该组超过 2,000 件，请按分组导出 ZIP')
  const part=subsetTemplate(t,ids);part.name=String(g.name).slice(0,64)
  download(stringifyTemplate(part),'-'+String(g.name).replace(/[^\w\u4e00-\u9fa5-]/g,'_')+'.json')
 }}))
const snapshot=()=>JSON.stringify({arkArchitect:1,templateText:JSON.stringify(t),locked:[...locked],ref,survey:terrain.save()})
function restore(s){
 let raw=JSON.parse(s)
 if(raw.arkArchitect!==1||!Array.isArray(raw.locked))throw Error('无法打开这份工程')
 t=parseTemplate(raw.templateText??JSON.stringify(raw.template));locked=new Set(raw.locked.filter(i=>Number.isInteger(i)&&E()[i]));ref=validRef(raw.ref);selected.clear();terrain.restore(raw.survey)
}
function saveDraft(){
 if(materialSeed){txt('draft','换材副本 · 请手动存工程');return}
 const body=snapshot()
 try{localStorage.setItem(storageKey,body);txt('draft',showroom?'样板草稿已保存':browsing?'试阅草稿已保存':'草稿已保存')}catch{txt('draft','请手动存工程')}
 desktop?.mirror(body)
}
function updateButtons(){
 $('undo').disabled=!history.length;$('redo').disabled=!future.length
 for(let id of ['rotate','remove','move'])$(id).disabled=!editable().length&&!(id==='rotate'&&tool==='build')
 for(let id of ['pick','build','move'])active(id,tool===id)
 for(let id of ['properties','list','checks','terrain','plan'])active(id,panel===id)
 for(let id of ['iso','top','front','side'])active(id,view.mode===id)
 $('compare').disabled=!refPhoto(ref)
}
function refreshStatus(){
 txt('count',E().length+' 件'+(selected.size?' · 已选 '+selected.size:'')+(locked.size?' · 锁定 '+locked.size:''))
 txt('status',tool==='pick'?(hovering>=0&&E()[hovering]?label(E()[hovering].structure)+'  #'+hovering:'选择模式'):tool==='move'?'移动 · 单击确认 / Esc 取消':label(brush)+' · '+brushAngle+'°')
 txt('nav',activeBox()?'单击放置　R 旋转　Q / E 偏移　Esc 退出':tool==='pick'?'左拖环绕　右拖平移　滚轮缩放　Shift 多选 / 框选':'Q / E 切换吸附　R 旋转　Esc 退出')
 updateButtons()
}
function sectionMatch(e,kind){
 if(!kind)return true
 if(kind==='bare')return !e.skin||e.skin==='None'
 const tag=db[e.structure]?.tag||''
 const base=/^Floor_/i.test(tag),beam=tag==='Ceiling_Quarter'&&/\/Beam_/i.test(e.structure)
 const deck=/^Ceiling_/i.test(tag)&&!beam
 return kind==='base'?base:kind==='deck'?deck:kind==='beam'?beam:base||deck||beam
}
function clearSection(){
 $('sectionKind').value=''
 $('slice').value=$('slice').max
 active('noRoof',false)
}
function filter(e,i){if(panel==='terrain'&&!terrain.visible(i??E().indexOf(e),e))return false;if(phase!==null&&analysis){const r=analysis.plan.rows[i??E().indexOf(e)];return !!r&&r.phase>=0&&r.phase<=phase}return sectionMatch(e,$('sectionKind').value)&&(+$('slice').value===+$('slice').max||e.loc.z<=+$('slice').value)&&(!is('noRoof')||!/^Roof/.test(db[e.structure]?.tag||''))}
function showSelection(){
 view.highlight(phase===null?selected:new Set(analysis.plan.batches[phase-1]||[]),hovering)
 const def=db[E()[head()]?.structure]
 view.showSnaps(head(),showSnaps?(catalog.snaps[def?.snaps]||[]).filter(a=>a.to):[])
 if(trace||wire.length)toggleEvidence()
 refreshStatus()
}
function rebuild(){
 let low=Infinity,high=-Infinity
 for(let e of E()){low=Math.min(low,e.loc.z);high=Math.max(high,e.loc.z)}
 let full=$('slice').value===$('slice').max,old=+$('slice').value
 $('slice').min=E().length?Math.floor(low)-1:-1;$('slice').max=E().length?Math.ceil(high)+1:1
 $('slice').value=full?$('slice').max:old
 txt('sliceAll',$('slice').value===$('slice').max?'全部':'Z '+$('slice').value)
 view.rebuild(E(),locked,filter);showSelection()
}
function refresh(){
 stopPlay();phase=null;analysis=null;trace=false;wire=[];revision++;report=null;hovering=-1;placement=null;view.preview([]);txt('hint','')
 txt('project',t.name||'未命名建筑')
 terrain.sync();rebuild();renderPanel();saveDraft();desktop?.syncTour?.()
}
function edit(cb){
 const s=snapshot()
 try{cb();if(s===snapshot())return;history.push(s);let sum=0;for(let i=history.length-1;i>=0;i--){sum+=history[i].length;if(sum>20000000||history.length-i>65){history.splice(0,i+1);break}}future=[];refresh()}
 catch(err){restore(s);refresh();toast(err.message);console.error(err)}
}
function travel(a,b){if(!a.length)return;const old=ref,oldName=t.name;b.push(snapshot());restore(a.pop());const switchProject=old!==ref||oldName!==t.name
 if(switchProject){if(is('compare'))split(false);clearSection()}
 setTool('pick');refresh();if(switchProject)fit('iso')}
on('undo',()=>travel(history,future));on('redo',()=>travel(future,history))
// Only fresh templates are standardized. Restore projects, stages, user-edited
// copies and history with all user-authored cosmetics intact.
function load(template,i=-1,lock=[],remember=true,survey=null,autoTier=false){
 clearTimeout(timer);txt('toast','')
 if(t&&remember){history.push(snapshot());history=history.slice(-12);future=[]}
 t=autoTier?baseTemplate(template):template;ref=i;selected.clear();locked=new Set(lock);panel='properties';showSnaps=false;terrain.restore(survey)
 if(terrain.site&&remember)panel='terrain'
 let changed=null
 if(autoTier){
  const result=unify(t,materialIndex,locked)
  if(result.plan?.replaced){
   history.push(snapshot());future=[];t=result.t;changed=result
  }
 }
 $('info').scrollTop=0
 if(is('compare'))split(false)
 clearSection();setTool('pick');close();refresh();fit('iso')
 if(changed)toast('已统一为'+changed.level+' · 替换 '+changed.plan.replaced+' 件'+(changed.plan.skipped?' · 未匹配 '+changed.plan.skipped+' 件':'')+' · 撤销可恢复原搭配')
 return changed
}
function openSample(i){load(clone(examples[i]),i,[],true,null,i<5)}
function fit(mode='iso',sel){
 const entry=gallery?.lookup(ref),angle=entry?sampleIds.indexOf(Number(entry.w.id))+(entry.w.id==='452'&&entry.f.order===2?1:0):ref
 const dirs=[[1.65,.44,-.66],[-1.6,.56,-.77],[.04,.6,-1.5],[-.69,.58,-1.55],null,[-.47,.24,1]]
 const terrace=showroom&&t.name===gardenName&&!sel
 const dir=terrace?[.43,.62,1.56]:dirs[angle]
 view.frameView(mode,sel,mode==='iso'&&!sel?dir:null,terrace?1.1:ref===5&&!sel?1.16:1.29);refreshStatus()
}
function setTool(v){
 if(v==='build'&&$('sectionKind').value){clearSection();rebuild()}
 if(v!=='build')skinBrush=null
 if(v!=='pick'){resetStage();trace=false;wire=[];if(panel==='plan')panel='properties';if(panel==='terrain'){panel='properties';terrain.isolate=null;terrain.cut=false;terrain.step=null;terrain.draw();rebuild()}}
 tool=v;prevHit=-1;cycle=0;placement=null;hovering=-1;txt('hint','');view.preview([]);$('world').style.cursor=v==='pick'?'default':'crosshair'
 document.querySelectorAll('.card').forEach(b=>b.classList.toggle('on',v==='build'&&b.dataset.path===brush))
 if(t)showSelection()
}
function choose(indexes,focus=false){
 if(panel==='terrain'){panel='properties';terrain.isolate=null;terrain.cut=false;terrain.step=null;terrain.draw();rebuild()}
 trace=false;wire=[];resetStage();$('info').scrollTop=0
 if(indexes.some(i=>E()[i]&&!filter(E()[i]))){clearSection();rebuild()}
 selected=new Set(indexes.filter(i=>E()[i]));panel='properties';showSnaps=false;setTool('pick');renderPanel()
 if(focus&&selected.size)fit(view.mode,selected)
}
function setPanel(p){
 if(p!=='plan')resetStage()
 if(p==='plan'&&panel!=='plan'){selected.clear();showSnaps=false;trace=false;wire=[];setTool('pick');clearSection();rebuild();fit('iso')}
 const was=panel;panel=p
 if(was==='terrain'||p==='terrain'){
  if(p==='terrain'){setTool('pick');clearSection()}
  else{terrain.cut=false;terrain.isolate=null;terrain.step=null}
  terrain.draw();rebuild()
 }
 renderPanel();$('info').scrollTop=0;updateButtons()
}
function selectPath(path,a=null,source=null){
 brushSource=source
 skinBrush=a;boxOffset=0;lastPlaced=-1
 if(a&&skins&&!skins.enabled){skins.enabled=true;rebuild()}
 brush=path;brushAngle=0;selected.clear();setTool('build');setPanel('properties')
}
html('tier',opt('','全部材质')+tierList.map(x=>opt(x)).join(''))
html('cat',opt('','全部构件')+categories.map(x=>opt(x)).join(''))
$('tier').value='泰克'
const observer=new IntersectionObserver(entries=>{
 for(const e of entries)if(e.isIntersecting){let el=e.target;observer.unobserve(el);if(el.isConnected)el.src=view.thumb(el.parentNode.dataset.path)}
},{root:$('cards'),rootMargin:'60px'})
function library(){
 const q=$('find').value.toLowerCase().trim(),tier=$('tier').value,c=$('cat').value
 let filtered=paths.filter(p=>(!tier||tier===tierName(p)||q)&&(!c||cat(p)===c)&&(!q||[label(p),short(p),db[p].tag,db[p].mesh].join(' ').toLowerCase().includes(q)))
 observer.disconnect()
 html('cards',filtered.map(p=>'<button class="card'+(tool==='build'&&p===brush?' on':'')+'" data-path="'+esc(p)+'" title="'+esc(label(p)+' · '+short(p)+(meshes[p]?'':' · 占位模型'))+'"><img alt=""><span>'+esc(label(p))+'</span>'+(meshes[p]?'':'<small>占位</small>')+'</button>').join('')||note('没有找到构件'))
 txt('libCount',filtered.length+' / '+paths.length)
 $('cards').scrollTop=0
 for(let b of $('cards').children)if(b.dataset.path){observer.observe(b.firstChild);b.onclick=()=>selectPath(b.dataset.path)}
}
$('find').oninput=$('cat').onchange=$('tier').onchange=library
$('db').title='ARK Architect v'+document.querySelector('meta[name="application-version"]').content+' · 本机离线版'
txt('db','DevKit 101.4 · '+Object.keys(meshes).filter(k=>db[k]).length+' 构件模型')
const materialIndex=makeCatalog(catalog,meshes)
const initGallery=()=>createGallery({esc,decode,cosmetics:!!skins,quick:openSample,hasSite:()=>!!terrain.site,editions:data.fleet,
 prepare:desktop?async(t,original)=>{
  const v=original?t:unify(baseTemplate(t),materialIndex).t
  await desktop.prepare(v,null,original)
 }:null,
 makeEdition:async(raw,r,filename)=>{
  const src=baseTemplate(raw),choice=plansFor(src,materialIndex)[r.target]
  const text=serialize(src,choice,materialIndex)
  const v=await versioned(data.fleet,text,filename,r)
  return {...v,t:parseTemplate(text)}
 },
 presets:(data.exampleCounts||examples.map(s=>s.entries.length)).map((n,i)=>({title:names[i],slug:sampleIds[i],n,image:pics[i]||(i===5?data.poster:i===4?pics[3]:'')})),
 highlights:Object.fromEntries(pics.map((v,i)=>[sampleIds[i],v])),
 open:(template,id,keep,version=false,original=false)=>{
  const site=keep?terrain.site:null
  if(original&&skins)skins.enabled=true
  const changed=load(template,id,[],true,{site,layers:[]},!version)
  if(original&&skins){
   const stat=skins.lib.summary(E())
   toast('已匹配 '+stat.resolved+' / '+stat.total+' 件皮肤，缺失外观显示原建筑，温室不变')
  }else if(site&&!changed)toast('已沿用当前落点、朝向和高度')
 },
 append:(part,original=false)=>addTemplate(part,null,!original)
})
let gallery=desktop?null:initGallery()
function ensureGallery(){return gallery??=initGallery()}
async function samplePicker(){
 if(desktop&&!gallery){
  try{await desktop.warm(['wk-index','wk-levels','detail-fleet']);ensureGallery()}
  catch(e){toast(e.message);return}
 }
 if(gallery){stopPlay();gallery.show();return}
 modal('示例建筑', '<div class="shelf">'+examples.map((s,i)=>'<button class="sample" id="ex'+i+'">'+(pics[i]?'<img class="cover" src="'+pics[i]+'">':i===5&&data.poster?'<img class="cover" src="'+data.poster+'">':'<div class="note">'+(i===5?'11 × 7　泰克玻璃别墅':'3 × 4　泰克地基')+'</div>')+'<b>'+names[i]+'</b><small>'+(i===5?'工坊原创':'Wikily #'+sampleIds[i])+'　·　'+s.entries.length+' 件</small></button>').join('')+'</div>'+note('作品归原作者所有。载入示例可撤销，需长期保留当前设计请先存工程。'))
 examples.forEach((s,i)=>on('ex'+i,()=>openSample(i)))
}
on('samples',samplePicker)
on('reset',()=>{modal('新建工程','<label>工程名称<input id="name" value="我的方舟建筑"></label>'+note('创建空白场地后，从左边选择地基放置第一块。可撤销返回上一个工程。')+btn('yes','创建空白场地','primary whole'));on('yes',()=>{load(newTemplate($('name').value||'未命名建筑'));$('plane').value=0;$('snap').value='ark';selectPath(paths.find(p=>db[p].tag==='Floor_Square'&&materialTier(p)===($('tier').value||'泰克'))||paths[0])})})
function split(enabled){
 if(enabled&&!refPhoto(ref))return
 active('compare',enabled);$('stage').classList.toggle('split',enabled)
 if(enabled){$('compareImg').src=refPhoto(ref);$('credit').href=sampleURL(ref);txt('credit','Wikily #'+(gallery?.lookup(ref)?.w.id||sampleIds[ref])+'　·　查看原作 ↗')}
 view.measure();fit(view.mode)
}
on('compare',()=>split(!is('compare')))

const snapsFor=p=>catalog.snaps[db[p]?.snaps]||[]
const itemName=p=>isBox(p)?'装饰箱':db[p]?.itemZh||short(db[p]?.item)||label(p)
function tally(by,limit=1e6){
 const counts=freq(E().map(e=>by?db[e.structure]?.item||e.structure:e.structure))
 return counts.slice(0,limit).map(([p,n])=>{
  const real=by?E().find(e=>(db[e.structure]?.item||e.structure)===p).structure:p
  const name=by?itemName(real):label(real)
  return '<button class="flat" data-match="'+esc(p)+'" data-compare="'+Number(by)+'" title="'+esc(name+' · '+short(p))+'"><span>'+esc(name)+'</span><samp>× '+n+'</samp></button>'
 }).join('')
}
function bindMatches(){
 document.querySelectorAll('[data-match]').forEach(b=>b.onclick=()=>choose(E().flatMap((e,i)=>(+b.dataset.compare?db[e.structure]?.item||e.structure:e.structure)===b.dataset.match?[i]:[])))
}
function renderPanel(){
 const pivot=head(),entry=E()[pivot],n=E().length
 if(panel==='list'){
  html('info',block('工程用量',row(btn('byPart','按形态',byItem?'':'on')+btn('byMat','按备料',byItem?'on':''))+note('点击一行，选中场景内的全部同类构件。包含锁定件。')+btn('csv','下载备料清单 · CSV','whole'))+tally(byItem))
  on('byPart',()=>{byItem=false;renderPanel()});on('byMat',()=>{byItem=true;renderPanel()})
  on('csv',()=>{let s='建筑物品,数量,蓝图路径\r\n'
   for(let [p,n] of freq(E().map(e=>db[e.structure]?.item||e.structure))){
    const path=E().find(e=>(db[e.structure]?.item||e.structure)===p).structure
    s+=[itemName(path),n,p].map(x=>'"'+String(x).replace(/^[=+@-]/,"'$&").replaceAll('"','""')+'"').join(',')+'\r\n'
   }download('\uFEFF'+s,'-备料.csv','text/csv')})
  bindMatches();return
 }
 if(panel==='checks'){checks();return}
 if(panel==='terrain'){terrain.render();return}
 if(panel==='plan'){planning();return}
 if(tool==='build'){
  if(skins&&(skinBrush||isBox(brush)))return placementControls()
  let a=db[brush]
  html('info',block('正在放置','<img id="selectedThumb" data-path="'+esc(brush)+'" style="height:110px;width:100%;object-fit:contain" src="'+view.thumb(brush)+'"><h2>'+esc(label(brush))+'</h2><code>'+esc(short(brush))+'</code>'+kv('背包物品',itemName(brush))+kv('模型',meshes[brush]?'DevKit · 简化网格':'占位示意')+kv('材质来源',view.surfaces.definitions(brush).some(x=>x.d)?'DevKit · 实例参数':'素模')+kv('静态吸附记录',snapsFor(brush).length)+kv('优先朝向',brushAngle+'°')+row(btn('turn','旋转 90°')+btn('next','下个吸附点'))+btn('fill','矩形铺设 / 阵列','whole'))+block('放置方式',note(terrain.site?.draw?'方舟吸附会让空地上的常规地基和柱脚贴合当前地表。连接已有件使用真实吸附点。需要指定高度时切换到网格。':'指向已有构件寻找吸附位置，Q / E 切换。空地按左下角的网格和高度落点。对于精细调整可切换自由模式。')+note('橙色点是连接位置。黄色预览提示条件待复核。红色代表没有匹配点或发生冲突，单击不会放置。')+(a.requiresSnap?'<p class="amber">此构件标记为需要吸附。空地放置仅供规划。</p>':'')+btn('done','退出放置 · Esc','whole')))
  on('turn',turn);on('next',()=>cyclePoint(1));on('fill',arrayDialog);on('done',cancelTool);return
 }
 if(!entry){
  const used=E().filter(e=>meshes[e.structure]||view.model(e).startsWith('@skin/')).length
  const looks=withLooks(t)?skins.lib.summary(E()):null
  const record=gallery?.lookup(ref),shot=refPhoto(ref)
  const title=record?.w.title||(ref>=0?names[ref]:t.name)
  const credit=record?.w.collection?'长情群分享  /  模板署名 '+record.w.by:record?'Wikily #'+record.w.id+'  /  '+record.w.by+(record.w.files.length>1?'  /  第 '+record.f.order+' 份':''):ref===5?'工坊原创  /  11 × 7 格':ref>=0?'Wikily #'+sampleIds[ref]+'  /  '+t.creator:t.creator||'Player'
  html('info',block('',(shot?'<img class="cover" id="pic" src="'+shot+'" title="查看作者配图对照">':ref===5?'<button class="whole" id="switchLight">切换日光与夜景</button>':'')+'<h2>'+esc(title)+'</h2><samp>'+(record&&!record.w.collection?'<a href="'+sampleURL(ref)+'" target="_blank" rel="noopener noreferrer">'+esc(credit)+' ↗</a>':esc(credit))+'</samp>'+row(btn('rename','工程资料')+btn('example','示例库'))+btn('wholeTier','整栋换材质 · 导出全套','whole'))+
  block('建筑概览',kv('构件总数',n+' / 2,000')+'<div class="bar"><div style="width:'+Math.min(n/20,100)+'%"></div></div>'+kv('结构类型',uniq(E().map(e=>e.structure)).length)+kv('本机模型匹配',used+' / '+n)+kv('有本机材质数据',E().filter(e=>{const m=view.model(e);return m.startsWith('@skin/')?skins.hasMaterial(m):view.surfaces.definitions(m).some(x=>x.d)}).length+' / '+n)+kv('对位点',jumps().length)+kv('锁定底图',locked.size)+(looks?.total?kv('已匹配皮肤',looks.resolved+' / '+looks.total)+kv('装饰箱',looks.boxes+' 件')+btn('skShow',skins.enabled?'查看原建筑与箱体':'恢复显示皮肤','whole'):'<p>按 K 打开本机皮肤库，按 L 调整材质与光照。温室保持原样。</p>'))+
  (looks?.total?skinLocations():'')+
  (showroom?block('独立试摆',note('单击装饰换变体，按 B 继续摆同款。按 K 打开皮肤库。这里的改动单独保存，不影响常用工程。')+btn('skRestart','恢复初始庭院 · 可撤销','whole')):'')+
  block('常用构件',tally(false,5)+btn('more','查看完整清单','whole'))+
  block('工程操作',row(btn('all','全选可见')+btn('unlock','解锁全部'))+btn('layer','叠加另一个模板','whole')))
  if($('skShow'))on('skShow',showLooks)
  if($('skinLocations'))on('skinLocations',event=>{
   const pick=event.target.closest('[data-skin-at]')
   if(!pick)return
   if(!skins.enabled){skins.enabled=true;rebuild()}
   const i=Number(pick.dataset.skinAt)
   choose([i])
   view.frameView('iso',new Set([i]),null,2.2)
  })
  if($('pic'))on('pic',()=>split(!is('compare')))
  if($('skRestart'))on('skRestart',()=>{
   const demo=garden(skins.lib)
   if(!demo)return toast('当前资源库缺少庭院所需的本机模组')
   skins.enabled=true;load(demo)
  })
  if($('switchLight'))on('switchLight',()=>$(view.surfaces.preset==='night'?'day':'night').click())
  on('wholeTier',tierDialog);on('example',samplePicker);on('rename',metadata);on('more',()=>setPanel('list'));on('all',allVisible);on('unlock',()=>edit(()=>locked.clear()));on('layer',()=>importDialog(true));bindMatches();return
 }
 const p=entry.structure,a=db[p],sn=snapsFor(p),one=selected.size===1,ids=editable()
 let content=block('',row('<em>'+(one?'构件 #'+pivot:'已选 '+selected.size+' 件')+'</em><span class="spacer"></span>'+btn('deselect','取消选择'))+'<h2>'+esc(one?label(p):uniq([...selected].map(i=>E()[i].structure)).length+' 种形态')+'</h2>'+(one?'<code title="'+esc(p)+'">'+esc(short(p))+'</code>'+kv('消耗物品',itemName(p))+kv('模型来源',meshes[p]?'DevKit · 简化网格':'未知 / 占位'):'')+kv('可编辑',ids.length+' 件')+
 row(btn('lock',ids.length?'锁定为底图':'解锁所选')+btn('same','选择同类')))
 content+=entryLooks(ids)
 const fields=(group,names,labels)=>row(names.map((key,i)=>'<label>'+labels[i]+'<input data-group="'+group+'" data-key="'+key+'" id="input_'+key+'" type="number" step="any" value="'+(one?entry[group][key]:0)+'" '+(!ids.length?'disabled':'')+'></label>').join(''))
 content+=block(one?'位置 · UE 单位':'相对移动 · UE 单位',fields('loc',['x','y','z'],['X','Y','Z'])+fields('rot',['pitch','yaw','roll'],['俯仰 P','朝向 Y','翻滚 R'])+
  row(btn('copy','平移复制')+btn('flip','翻转标记',one&&entry.bIsFlipped?'on':''))+row(btn('swap','替换构件')+btn('nudge','移动至光标'))+row(btn('changeTier','换材质等级')+btn('symmetry','镜像 / 环形')))
 content+=btn('finish','六区染色','whole')
 if(one){
  content+=inspection(ui(),pivot,analysis,trace,wire)
  content+=block('连接与对位',kv('静态吸附点',sn.filter(x=>x.to).length+' 个目标点')+row(btn('socket',showSnaps?'隐藏点位':'显示点位',showSnaps?'on':'')+btn('anchor',jumps().includes(pivot)?'取消对位点':'设为对位点',jumps().includes(pivot)?'on':''))+
  (report?note(report[pivot].parent>=0?'可匹配邻件 #'+report[pivot].parent+' · '+report[pivot].name:'未找到可解释的邻件'):'')+btn('paint','放置同款 · B','whole'))
  content+=terrain.details(pivot)+inspector({esc,kv,note,block},view,E(),pivot,report,analysis?.support[pivot])
  content+=block('模板数据',kv('变体',entry.variant||'None')+kv('染色区域',entry.colors?.join(' / ')||'无')+kv('容器名',entry.containerName||'—')+btn('raw','查看 / 编辑此件 JSON','whole'))
 }
 html('info',content)
 bindLooks(ids)
 $('finish').disabled=!ids.length
 on('finish',()=>appearance(ui(),ids,edit,()=>{view.highlight(new Set());$('info').scrollTop=0}))
 if(one)bindInspect(pivot)
 on('deselect',()=>choose([]))
 on('lock',()=>edit(()=>{for(const i of selected)ids.length?locked.add(i):locked.delete(i)}))
 on('same',()=>choose(E().flatMap((e,i)=>e.structure===p?[i]:[])))
 for(let key of ['copy','flip','swap','nudge','changeTier','symmetry'])$(key).disabled=!ids.length
 for(const input of document.querySelectorAll('[data-key]'))input.onchange=()=>{
   const v=input.valueAsNumber;if(!Number.isFinite(v))return renderPanel()
   edit(()=>{for(const i of ids){let o=E()[i][input.dataset.group];o[input.dataset.key]=one?v:o[input.dataset.key]+v}})
 }
 on('copy',()=>arrayDialog(true));on('flip',()=>{edit(()=>ids.forEach(i=>E()[i].bIsFlipped=!E()[i].bIsFlipped));toast('已切换 bIsFlipped，按本地 X 轴近似翻面')})
 on('symmetry',symmetryDialog);on('changeTier',tierDialog);on('swap',replaceDialog);on('nudge',moveTool)
 if(!one)return
 if($('cutFocus'))on('cutFocus',()=>terrain.crossFocus(head()))
  if($('toFoot'))on('toFoot',()=>{terrain.page='foot';setPanel('terrain')})
 on('socket',()=>{showSnaps=!showSnaps;showSelection();renderPanel()})
 on('anchor',()=>edit(()=>{t.snapOverrides=jumps().includes(pivot)?jumps().filter(i=>i!==pivot):[...jumps(),pivot]}))
 on('paint',()=>selectSame(entry))
 on('raw',()=>{
  modal('构件 #'+pivot,'<textarea id="rawEntry" style="height:43vh"></textarea>'+note('保留原始精度。可修改翻转标记和染色。同时保留有效的皮肤记录。')+(ids.length?btn('applyRaw','校验并应用','primary whole'):''))
  $('rawEntry').value=JSON.stringify(entry,null,2);$('rawEntry').readOnly=!ids.length
  if(ids.length)on('applyRaw',()=>{try{
   const modified=parseTemplate('{"dataVersion":1,"entries":['+$('rawEntry').value+']}')
   if(modified.entries.length!==1)throw Error('一次只能编辑一个构件')
   edit(()=>E()[pivot]=modified.entries[0]);close()
  }catch(e){alert(e.message)}})
 })
}
function checks(){
 const fmt=checkTemplate(t,known),n=E().length
 const used=new Set(),dup=[]
 E().forEach((e,i)=>{const k=e.structure+[e.loc.x,e.loc.y,e.loc.z,e.rot.pitch,e.rot.yaw,e.rot.roll].map(num).join('|');if(used.has(k))dup.push(i);used.add(k)})
 const issue=(i,labelText)=>'<button class="flat" data-index="'+i+'"><span>#'+i+' '+esc(label(E()[i].structure))+'</span><samp>'+labelText+'</samp></button>'
 let content=block('模板锤格式',kv('格式校验',fmt.errors.length?'存在错误':'通过')+kv('疑似重复',dup.length)+fmt.errors.concat(fmt.warnings).map(note).join('')+dup.slice(0,40).map(i=>issue(i,'重复')).join(''))
 content+=block('整栋复核',note('按双方吸附点的最远距离筛选邻件。位置误差 ≤ 1 UE、各轴角差 < 0.25° 视为吻合。')+btn('audit',report?'重新计算':'检查 '+n+' 件','primary whole')+note('同时检查支撑链和碰撞体，按模板锤规则推演候选顺序。实际地形与服务器规则仍需现场核对。'))
 if(analysis)content+=review(ui(),analysis)
 if(report){
  const count=s=>report.filter(r=>r.state===s).length
  content+=block('检查结果',kv('位置与角度吻合',count('exact'))+kv('仅位置吻合',count('angle'))+kv('位置未匹配',count('none'))+kv('无法判断',count('unknown'))+report.map((r,i)=>r.state==='exact'?'':issue(i,({angle:'角度',none:'位置',unknown:'未知'})[r.state])).join(''))
 }
 if(report&&n>4000)content+=note('超过 4,000 件时仅在选中单件后复核放置条件。')
 if(report&&n<=4000){
  const problems=report.map((x,i)=>({i,...(x.diagnostic||{})})).filter(d=>d.state==='conflict'||d.state==='review')
  content+=block('放置条件复核',kv('同位冲突',problems.filter(x=>x.state==='conflict').length)+kv('需要复核',problems.filter(x=>x.state==='review').length)+problems.slice(0,80).map(d=>issue(d.i,d.state==='conflict'?'冲突':'待查')).join('')+(problems.length>80?note('列出前 80 件'):'')+note('单击构件查看原因和蓝图来源。条件柱接地、仅靠外部基础支撑和蓝图回调均需另行核对。'))
 }
 content+=block('DevKit 放置数据',kv('带放置字段的结构类',ruleStats.withRules)+kv('吸附点记录',ruleStats.points)+kv('有吸附点的结构类',ruleStats.withSnaps)+kv('蓝图字段种类',ruleStats.distinctFields)+note('原生规则部分已核对匹配组和类型位掩码。单件属性中可展开源字段。'))
 html('info',content);candidates()
 on('audit',runAudit)
 if($('goPlan'))on('goPlan',()=>setPanel('plan'))
}
function ui(){
 return {block,kv,note,row,btn,entries:E(),catalog,esc,download,view,label,opt,modal,on,$,close,toast,html,
  issue:(i,h)=>'<button class="flat" data-index="'+i+'"><span>#'+i+' '+esc(label(E()[i].structure))+'</span><samp>'+esc(h)+'</samp></button>'}
}
function toggleEvidence(){
 const s=analysis?.support[head()]
 view.evidence(E(),trace&&s?s.chain:[],wire)
}
function bindInspect(i){
 if(!$('trace'))return
 const s=analysis?.support[i]
 $('trace').disabled=!!s&&s.chain.length<2||E().length>4000
 on('trace',async()=>{
  if(!analysis){
   const rev=revision
   await runAudit()
   if(revision!==rev||head()!==i||!analysis)return
   trace=analysis.support[i]?.chain.length>1
   if(!trace)toast(analysis.support[i]?.summary||'未找到可确认的支撑链')
  }else trace=!trace
  showSelection();renderPanel()
  if(trace)fit('iso',new Set(analysis.support[i].chain))
 })
 on('jumpPlan',()=>{const batch=analysis?.plan.rows[i].phase;setPanel('plan');fit('iso');if(batch>0)seek(batch)})
 if($('collisionBox'))on('collisionBox',()=>{wire=wire.length?[]:[i];showSelection();renderPanel()})
 $('info').querySelectorAll('[data-other]').forEach(el=>el.onclick=()=>showPair(i,+el.dataset.other))
 $('info').querySelectorAll('[data-link]').forEach(el=>el.onclick=()=>{choose([+el.dataset.link]);trace=true;showSelection();renderPanel()})
}
function showPair(i,j){
 choose([i]);wire=[i,j];clearSection();rebuild()
 renderPanel();fit('iso',new Set(wire))
 $('collisionBox')?.scrollIntoView({block:'center'})
}
function candidates(){
 $('info').querySelectorAll('[data-index]').forEach(el=>el.onclick=()=>{choose([+el.dataset.index],true);$('info').scrollTop=0})
 $('info').querySelectorAll('[data-pair]').forEach(el=>el.onclick=()=>showPair(...el.dataset.pair.split(',').map(Number)))
}
function stopPlay(){
 clearInterval(clock);clock=null
}
function resetStage(){
 stopPlay()
 if(phase===null)return
 phase=null
 rebuild()
}
function seek(k,update=true){
 const p=analysis?.plan
 if(!p||panel!=='plan')return
 phase=k===null?null:clamp(k,0,p.batches.length)
 clearSection()
 if(phase===null||phase===p.batches.length)stopPlay()
 rebuild()
 if(update)planning()
}
function planning(){
 if(E().length>4000||!E().length){
  html('info',block('施工预演',note(E().length?'请先按范围拆分工程，单次预演上限 4,000 件。':'请先放置构件或载入建筑。')));return
 }
 if(!analysis){
  html('info',block('施工预演',note('正在核对吸附、支撑和碰撞体。')+'<p id="progress"></p>'))
  runAudit();return
 }
 const p=analysis.plan,n=p.batches.length
 const top=$('info').scrollTop
 html('info',construction(ui(),analysis,phase,!!clock))
 $('info').scrollTop=top
 candidates()
 $('avoidOverlap').onchange=$('assume').onchange=()=>{
  const v=$('assume').value,pillars=v==='bottom'?'bottom':v==='all'
  analysis.plan=simulate(catalog,E(),analysis,{...terrain.options(),fixed:locked,pillars,avoidOverlap:$('avoidOverlap').checked})
  seek(null)
 }
 on('batchCsv',()=>downloadPlan(ui(),analysis))
 on('locateEntry',()=>{
  const i=$('locateNum').valueAsNumber
  if(!Number.isInteger(i)||!E()[i])return toast('请填写当前工程内的原构件编号')
  choose([i],true)
 })
 $('locateNum').onfocus=()=>{stopPlay();txt('batchPlay','播放')}
 $('locateNum').onkeydown=e=>{if(e.key==='Enter')$('locateEntry').click()}
 for(let k of ['batchPlay','batchPrev','batchNext','batchFirst'])$(k).disabled=!n
 $('batchPrev').disabled=!n||phase===0
 $('batchNext').disabled=!n||phase===n
 on('batchPrev',()=>{stopPlay();seek((phase??n)-1)})
 on('batchNext',()=>{stopPlay();seek((phase??0)+1)})
 on('batchFirst',()=>{stopPlay();seek(0)})
 on('batchAll',()=>seek(null))
 on('batchPlay',()=>{
  if(clock){stopPlay();planning();return}
  if(phase===null||phase>=n)phase=0
  clock=setInterval(()=>seek(phase+1),550)
  seek(phase+1)
 })
 $('batchSlider').onpointerdown=()=>{stopPlay();txt('batchPlay','播放')}
 $('batchSlider').oninput=ev=>{
  stopPlay();seek(+ev.target.value,false);txt('batchPlay','播放')
  const meter=$('batchSlider').previousElementSibling
  meter.children[0].textContent='第 '+phase+' / '+n+' 批'
  meter.children[1].textContent=p.batches.slice(0,phase).flat().length+' / '+(p.order.length-p.pending.length)+' 件'
 }
 $('batchSlider').onchange=()=>planning()
}
function runAudit(){
 if(running?.rev===revision)return running.task
 const rev=revision,entries=E(),stale=()=>rev!==revision
 function progress(k,d,n){
  if(stale())return
  for(const id of ['progress','audit','trace'])if($(id)){$(id).disabled=true;txt(id,k+' '+d+' / '+n)}
 }
 const job=async()=>{
  const result=await audit(catalog,entries,(d,n)=>progress('吸附',d,n))
  if(stale())return
  const a=entries.length<=4000?await analyze(catalog,entries,result,{...terrain.options(),fixed:locked,pillars:analysis?.plan.pillars,avoidOverlap:analysis?.plan.avoidOverlap},progress,stale):null
  if(stale())return
  report=result;analysis=a
  renderPanel()
 }
 const ticket={rev};running=ticket
 ticket.task=job().catch(err=>{
  console.error(err)
  if(!stale()){toast('检查失败 · '+err.message);if(panel==='plan')html('info',block('检查未完成',note(err.message)));else renderPanel()}
 }).finally(()=>{if(running===ticket)running=null})
 return ticket.task
}

function metadata(){
 modal('工程资料','<label>名称<input id="titleName"></label><label>作者<input id="authorName"></label><textarea id="desc" placeholder="建筑说明"></textarea>'+btn('applyMeta','保存修改','whole primary'))
 $('titleName').value=t.name||'';$('authorName').value=t.creator||'';$('desc').value=t.description||''
 on('applyMeta',()=>{edit(()=>{t.name=$('titleName').value;t.creator=$('authorName').value;t.description=$('desc').value});close()})
}
function replaceDialog(){
 const ids=editable(),p=E()[ids[0]].structure
 const opts=paths.slice().sort((a,b)=>Number(db[b].tag===db[p]?.tag)-Number(db[a].tag===db[p]?.tag))
 modal('替换选中的 '+ids.length+' 件','<label>目标构件<select id="replacement">'+opts.map(p=>opt(p,label(p)+' · '+short(p))).join('')+'</select></label><label><input id="clean" type="checkbox">清除原有染色</label>'+note('保留位置和朝向。请确认新构件形状与原吸附关系兼容。')+btn('replace','替换','whole primary'))
 on('replace',()=>{edit(()=>ids.forEach(i=>{
  const e=E()[i];e.structure=$('replacement').value
  if($('clean').checked)e.colors=[]
  E()[i]=baseEntry(e)
 }));close()})
}


function arrayDialog(copy=false){
 if(selected.size&&!editable().length)return toast('选中的底图已锁定，请先解锁或取消选择')
 const ids=editable(),source=ids.length?subsetTemplate(t,ids).entries:[],axis=source[0]?.loc||{x:0,y:0,z:+$('plane').value}
 const field=(id,k,v)=>'<label>'+k+'<input id="arr'+id+'" type="number" value="'+v+'"></label>'
 modal(source.length?'复制选区 · '+ids.length+' 件':'矩形铺设 · '+label(brush),
  (source.length?'':field('x','起点 X',axis.x)+field('y','起点 Y',axis.y)+field('z','起点 Z',axis.z))+
  field('cols','X 向列数',source.length?2:4)+field('rows','Y 向行数',source.length?1:4)+field('dx','列间距 X',300)+field('dy','行间距 Y',300)+field('dz','每列升高 Z',0)+note('单位为 UE。1 格 = 300。'+(source.length?'原选区算作第 1 行第 1 列。':'以第一件的原点为起点。')+'阵列使用精确平移，需另行检查吸附。')+btn('make','生成阵列','primary whole'))
 on('make',()=>{
  const get=k=>$('arr'+k).valueAsNumber,w=get('cols'),h=get('rows'),dx=get('dx'),dy=get('dy'),dz=get('dz')
  if(!Number.isInteger(w)||!Number.isInteger(h)||w<1||h<1||w*h*Math.max(1,ids.length)>5000||![...$('modal').querySelectorAll('input')].every(el=>Number.isFinite(el.valueAsNumber)))return alert('请填写有效数值，行列为正整数，每次最多生成 5,000 件。')
  if((w>1&&!dx&&!dz)||(h>1&&!dy))return alert('请为每一行和列设置非零间距。')
  const base=source.length?source:[brushEntry({x:get('x'),y:get('y'),z:get('z')},{pitch:isBox(brush)?90:0,yaw:brushAngle})]
  edit(()=>{
   const added=[]
   for(let y=0;y<h;y++)for(let x=0;x<w;x++){
    if(ids.length&&!x&&!y)continue
    for(const e of base){
     const v=parseTemplate('{"dataVersion":1,"entries":['+JSON.stringify(e)+']}').entries[0]
     v.loc.x+=x*dx;v.loc.y+=y*dy;v.loc.z+=x*dz
     added.push(E().push(v)-1)
    }
   }selected=new Set(added)
  })
  close();setTool('pick');setPanel('properties');fit(view.mode);toast('已新增 '+selected.size+' 件')
 })
}
function remove(){
 const drop=new Set(editable());if(!drop.size)return
 edit(()=>{
  const keep=E().flatMap((_,i)=>drop.has(i)?[]:[i]);t=subsetTemplate(t,keep);terrain.reindex(keep)
  locked=new Set(keep.flatMap((idx,i)=>locked.has(idx)?[i]:[]));selected.clear()
 });cancelTool()
}
function turn(){
 if(activeBox())return adjustBox(90,0)
 if(tool==='build'){brushAngle=(brushAngle+90)%360;cycle=0;renderPanel();refreshStatus();if(lastEv)hover(lastEv);return}
 const ids=editable();if(!ids.length)return
 const center={x:0,y:0}
 for(let i of ids){let v=E()[i].loc;center.x+=v.x/ids.length;center.y+=v.y/ids.length}
 edit(()=>{for(let i of ids){
   const e=E()[i],x=e.loc.x-center.x,y=e.loc.y-center.y
   if(ids.length>1){e.loc.x=center.x-y;e.loc.y=center.y+x}
   e.rot.yaw=(e.rot.yaw+90)%360
 }})
}
function allVisible(){choose(E().flatMap((e,i)=>filter(e)?[i]:[]))}
function cancelTool(){
 const id=tool==='build'&&skinBrush&&lastPlaced>=0?lastPlaced:-1
 lastPlaced=-1
 if(id>=0&&E()[id])return choose([id])
 setTool('pick');renderPanel()
}
function moveTool(){if(!editable().length)return;setTool('move');toast('单击目标位置移动，Esc 取消')}
function cyclePoint(d){if(tool==='pick')return;cycle+=d;if(lastEv)hover(lastEv)}
function sameSpot(e,w){return e.structure===w.structure&&Math.hypot(e.loc.x-w.loc.x,e.loc.y-w.loc.y,e.loc.z-w.loc.z)<.5&&['roll','pitch','yaw'].every(k=>Math.abs(((e.rot[k]-w.rot[k])%360+540)%360-180)<.15)}
function goHint(ev,msg){
 const b=$('stage').getBoundingClientRect()
 txt('hint',msg);const h=$('hint');h.style.left=clamp(ev.clientX-b.left+17,4,b.width-h.offsetWidth-5)+'px';h.style.top=clamp(ev.clientY-b.top+17,0,b.height-h.offsetHeight-5)+'px'
}
function hover(ev){
 lastEv=ev
 const mode=$('snap').value, moving=tool==='move', ids=moving?editable():[]
 if(moving&&!ids.length){cancelTool();return}
 const skip=new Set(ids), source=moving?E()[ids[0]]:null
 const freeBox=activeBox()||moving&&ids.length===1&&isBox(source.structure)
 if(freeBox&&!overBox)E().forEach((e,i)=>{if(isBox(e.structure))skip.add(i)})
 let {result,ground}=view.hit(ev,+$('plane').value,skip)
 if(freeBox&&!overBox)for(const j of skip)if(!ids.includes(j))skip.delete(j)
 const i=result?.i??-1,target=E()[i]
 if(prevHit!==i){cycle=0;prevHit=i}
 if(hovering!==i){hovering=i;view.highlight(phase===null?selected:new Set(analysis.plan.batches[phase-1]||[]),i);refreshStatus()}
 $('hint').dataset.warn=''
 if(tool==='pick'){if(view.pieceColors&&target)goHint(ev,'#'+i+'  '+label(target.structure)+'\n'+itemName(target.structure));else txt('hint','');return}
 let candidate=null,loc=ground,rot={pitch:0,yaw:brushAngle,roll:0},name=mode==='free'?'自由位置':'网格 '+step(),pt=null,valid=true
 const p=source?.structure||brush
 let groundAuto=false
 if(!target&&!moving&&terrain.site?.draw&&(!freeBox||boxMode!=='plane')){
  const point=terrain.placeGround(p,mode,view)
  if(point){ground=point;groundAuto=true}
  else if(point===null){view.preview([]);placement=null;goHint(ev,'地表缺失或超出当前区域，可切换网格模式继续规划');return}
 }
 if(freeBox){
  const pose=surfacePose(result,ground,moving?'surface':boxMode,brushAngle,moving?0:boxOffset)
  loc=pose?.loc;rot=moving?source.rot:pose?.rot;pt=loc
  name=(moving?'移动 · 保留朝向':offsetLabel(boxMode)+' · '+brushAngle+'°')+' · '+label(p)
 }else if(mode==='ark'&&target){
  const options=solve(catalog,target,p,result.pt,source?.rot.yaw??brushAngle).filter(c=>ids.length<=1||['pitch','roll'].every(k=>Math.abs(c.rot[k]-source.rot[k])<.001))
  if(options.length){
   if(/^Wall_Sloped/.test(db[p]?.tag)){
    for(const h of options)h.gable=gableAlignment(catalog,meshes,target,{structure:p,...h})
    // Prefer the centered seat only among equally near candidates.
    options.sort((a,b)=>{
     if(!a.gable||!b.gable)return 0
     const dist=h=>Math.hypot(h.point.x-result.pt.x,h.point.y-result.pt.y,h.point.z-result.pt.z)
     return Math.round((dist(a)-dist(b))*1e4)||Number(b.gable.centered)-Number(a.gable.centered)
    })
   }
   const k=(cycle%options.length+options.length)%options.length,c=options[k]
   candidate=c;loc=c.loc;rot=c.rot;pt=c.point;name=(k+1)+'/'+options.length+'  '+c.name
   if(c.gable)name+=c.gable.centered?' · 墙面居中':' · 横向偏移 '+Math.round(Math.abs(c.gable.delta))+' UE'
  }else{valid=false;loc=result.pt;name='没有匹配的吸附点，试试其他构件'}
 }else if(ground){
  if(mode!=='free'){
   const unit=step();loc={x:Math.round(ground.x/unit)*unit,y:Math.round(ground.y/unit)*unit,z:+$('plane').value}
  }
  if(source)rot=source.rot
 }
 if(!loc||!Number.isFinite(loc.x+loc.y+loc.z)||Math.hypot(loc.x,loc.y,loc.z)>1e7){view.preview([]);placement=null;goHint(ev,'请切换透视或俯视后放置');return}
 const dyaw=source?rot.yaw-source.rot.yaw:0,angle=dyaw*Math.PI/180,c=Math.cos(angle),s=Math.sin(angle)
 let newRows=source?ids.map(i=>{
  const e=E()[i],dx=e.loc.x-source.loc.x,dy=e.loc.y-source.loc.y
  return {...e,loc:{...e.loc,x:loc.x+dx*c-dy*s,y:loc.y+dx*s+dy*c,z:loc.z+(e.loc.z-source.loc.z)},rot:ids.length===1?{...e.rot,...rot}:{...e.rot,yaw:e.rot.yaw+dyaw}}
 }):[brushEntry(loc,rot)]
 const landNote=newRows.length===1?terrain.placeCheck(newRows[0],groundAuto):null
 if(newRows.some(a=>E().some((b,j)=>!skip.has(j)&&sameSpot(a,b)))){valid=false;name='同一位置已有相同构件'}
 let flag=valid?(candidate?.gable?.centered===false?'review':''):'conflict'
 if(valid&&newRows.length===1){
  const contact=checkPlacement(catalog,E(),newRows[0],{index:ids[0]??-1}).issues[0]
  if(contact){flag='review';name+='\n'+contact.reason+' · #'+contact.j+' · '+contact.depth+' cm'}
  const feedback=inspectPlacement(catalog,E(),newRows[0],{index:ids[0]??-1,parent:candidate?i:-1,to:candidate?.to,from:candidate?.from})
  if(feedback.state==='conflict'||feedback.state==='review'||feedback.state==='unknown'){
   name+='\n'+feedback.summary
   flag=feedback.state
   if(flag==='conflict'&&mode==='ark'&&!freeBox)valid=false
   if(flag==='conflict'&&valid)name+=' · 仅规划'
  }else if(feedback.issues.some(a=>a.code==='water'))name+='\n'+feedback.issues.find(a=>a.code==='water').message
 }
 if(landNote){name+='\n'+landNote.label;if(landNote.warn&&!flag)flag='review'}
 $('hint').dataset.warn=flag
 placement=valid?newRows:null;view.preview(newRows,valid,pt,!!flag)
 goHint(ev,name+'\n'+[loc.x,loc.y,loc.z].map(num).join('  ·  ')+(newRows.length>100?'  仅预览前 100 件':''))
}
let start=null,waiting=false,boxStart=null,ignoreClick=false
const canvas=$('world')
canvas.addEventListener('pointerdown',e=>{
 if(e.button!==0)return
 ignoreClick=false;start={x:e.clientX,y:e.clientY}
 if(e.shiftKey&&tool==='pick'){
  boxStart=start;canvas.setPointerCapture(e.pointerId);e.stopImmediatePropagation()
 }
},true)
canvas.addEventListener('pointerup',e=>{
 if(!boxStart)return
 $('boxSelect').style.display='none'
 if(Math.hypot(e.clientX-boxStart.x,e.clientY-boxStart.y)>4){
  const hits=view.inRect(boxStart,{x:e.clientX,y:e.clientY})
  choose([...selected,...hits]);ignoreClick=true
 }
 boxStart=null
},true)
canvas.addEventListener('pointercancel',()=>{boxStart=null;$('boxSelect').style.display='none'})

canvas.addEventListener('pointermove',ev=>{
 if(boxStart){
  const r=$('stage').getBoundingClientRect()
  Object.assign($('boxSelect').style,{display:'block',left:(Math.min(boxStart.x,ev.clientX)-r.left)+'px',top:(Math.min(boxStart.y,ev.clientY)-r.top)+'px',width:Math.abs(ev.clientX-boxStart.x)+'px',height:Math.abs(ev.clientY-boxStart.y)+'px'})
  return
 }
 if(ev.buttons){
  if(ev.buttons&1&&start&&Math.hypot(ev.clientX-start.x,ev.clientY-start.y)>4)ignoreClick=true
  if(hovering>=0){
   hovering=-1;view.highlight(phase===null?selected:new Set(analysis.plan.batches[phase-1]||[]));refreshStatus()
  }
  if(lastEv&&tool!=='pick'){placement=null;view.preview([])}
  lastEv=null;if($('hint').textContent)txt('hint','')
  return
 }
 lastEv=ev;if(!waiting){waiting=true;requestAnimationFrame(()=>{waiting=false;if(lastEv&&!view.motion?.active)hover(lastEv)})}
})
canvas.addEventListener('pointerleave',()=>{lastEv=null;hovering=-1;view.preview([]);txt('hint','');view.highlight(phase===null?selected:new Set(analysis.plan.batches[phase-1]||[]));refreshStatus()})
canvas.addEventListener('click',ev=>{
 if(ignoreClick||!start||Math.hypot(ev.clientX-start.x,ev.clientY-start.y)>4)return
 if(tool==='pick'){
  const hit=view.hit(ev).result
  if(!hit){choose([]);return}
  const picks=ev.shiftKey||ev.ctrlKey?new Set(selected):new Set()
  if(picks.has(hit.i))picks.delete(hit.i);else picks.add(hit.i)
  choose([...picks]);return
 }
 hover(ev);if(!placement)return
 const rows=placement,ids=editable()
 if(tool==='move'){edit(()=>ids.forEach((i,j)=>E()[i]=rows[j]));cancelTool()}
 else {edit(()=>E().push(...rows));lastPlaced=E().length-1;toast('已放置 '+label(brush)+'　·　共 '+E().length+' 件')}
})
for(const k of ['properties','list','checks','terrain','plan'])on(k,()=>setPanel(k))
on('pick',cancelTool);on('build',()=>selectPath(brush,skinBrush));on('move',moveTool);on('array',()=>arrayDialog());on('remove',remove);on('rotate',turn)
for(const v of ['iso','top','front','side'])on(v,()=>fit(v))
on('fit',()=>fit(view.mode,selected))
on('siteBadge',()=>{terrain.page='site';setPanel('terrain')})
on('grid',()=>{
 const show=!is('grid')
 active('grid',show);view.grid.visible=show&&!terrain.site?.draw
 if(view.landGrid)view.landGrid.value=show?1:0
 view.draw()
})
active('grid',true)
lightingPanel(view,{on,$,active,rebuild,renderPanel})
on('pieces',()=>{view.pieceColors=!view.pieceColors;active('pieces',view.pieceColors);rebuild();toast(view.pieceColors?'逐件分色 · 悬停查看编号和物品':'已恢复材质预览')})
function refilter(){
 if(phase!==null){resetStage();planning()}
 const prev=selected.size
 selected=new Set([...selected].filter(i=>filter(E()[i])))
 if(prev!==selected.size){if(tool==='move')setTool('pick');renderPanel();toast('已取消 '+(prev-selected.size)+' 件隐藏构件的选择')}
 rebuild()
}
on('noRoof',()=>{active('noRoof',!is('noRoof'));refilter()})
on('wire',()=>{view.wire=!view.wire;active('wire',view.wire);rebuild()})
on('focus',()=>{active('focus',document.body.classList.toggle('wide'));view.measure();fit(view.mode)})
$('sectionKind').onchange=()=>{
 const kind=$('sectionKind').value
 if(tool!=='pick')setTool('pick')
 $('slice').value=$('slice').max
 refilter()
 const rows=view.rows.filter(Boolean)
 if(!rows.length)return toast(kind==='bare'?'当前范围内没有未挂皮肤的构件':'当前范围无此类构件')
 const covered=rows.filter(r=>r.p.startsWith('@skin/')).length
 toast('当前显示 '+rows.length+' 件 · 已匹配皮肤 '+covered+' 件 · 整栋导出不受影响')
}
$('slice').oninput=refilter
on('sliceAll',()=>{if(phase!==null){resetStage();planning()}clearSection();rebuild()})
on('shot',()=>{view.motion?.stop(false);view.render();canvas.toBlob(b=>download(b,'.png','image/png'))})
function download(s,suffix,type='application/json'){
 let a=document.createElement('a'),url=URL.createObjectURL(new Blob([s],{type}))
 a.href=url;a.download=(t.name||'建筑').replace(/[\\/:*?"<>|]/g,'-')+suffix;a.click();setTimeout(()=>URL.revokeObjectURL(url),10000)
}
on('save',()=>{download(snapshot(),'.arkwork');toast('工程保留皮肤、场地、对位分组与锁定状态')})
// An imported project carries its own site. A plain hammer can use the
// currently selected address without copying the old building or its layers.
const keepImportedSkins=()=>$('dialog').open&&$('skImport')?.checked
function loadHammer(template){
 const layers=template.entries.length<1999?null:gtpLayersFromText(template,examples[3],examples[4])
 const site=terrain.site&&($('dialog').open&&$('keepPlace')?$('keepPlace').checked:panel==='terrain')?terrain.site:null
 const changed=load(template,layers?3:-1,[],true,{site,layers:layers||[]},!keepImportedSkins())
 if(site&&!changed)toast('已在所选位置检查模板，未移动原点')
}
async function prepareHammer(template,append){
 if(!desktop)return
 const active=keepImportedSkins()?template:unify(template,materialIndex).t
 const large=!append&&template.entries.length>=1999
 await Promise.all([desktop.prepare(active),large&&desktop.warm(['sample-3','sample-4'])])
}
async function loadText(s,append,ready=false){
 if(s.trim().startsWith('{')&&s.includes('"arkArchitect"')){
  const f=JSON.parse(s)
  if(f.arkArchitect===1){
   const template=parseTemplate(f.templateText??JSON.stringify(f.template))
   if(desktop&&!ready){
    await desktop.prepare(template,append?null:f.survey)
    if(typeof f.ref==='string'&&!append)await desktop.warm(['wk-index','wk-levels','detail-fleet'])
   }
   if(desktop&&typeof f.ref==='string'&&!append)ensureGallery()
   if(!append)return load(template,validRef(f.ref),Array.isArray(f.locked)?f.locked.filter(i=>Number.isInteger(i)&&template.entries[i]):[],true,f.survey)
   return addTemplate(template,f.survey)
  }
 }
 const temp=parseTemplate(s)
 if(desktop)await prepareHammer(temp,append)
 if(append)return addTemplate(temp,null,true)
 loadHammer(temp)
}
function addTemplate(other,survey,autoTier=false){
 other=autoTier&&!keepImportedSkins()?unify(other,materialIndex).t:other
 const n=E().length
 edit(()=>{
  terrain.appended(n,other)
  const parts=validLayers(survey?.layers,other.entries.length)
  if(parts.length){
   const source=terrain.layers.pop(),used=new Set(parts.flatMap(v=>v.ids))
   const rest=source.ids.filter(i=>!used.has(i-n))
   terrain.layers.push(...parts.map(g=>({...g,ids:g.ids.map(i=>i+n)})))
   if(rest.length)terrain.layers.push({...source,ids:rest})
  }
  t.entries.push(...other.entries);t.snapOverrides=[...jumps(),...(other.snapOverrides||[]).map(i=>i+n)]
 })
 close();choose(other.entries.map((_,i)=>n+i));fit(view.mode);toast('按原坐标叠加，新增构件已选中，可整体平移')
}
let merge=false
async function readFile(file,append=merge){
 if(!file)return
 try{
  if(file.size>48*1024*1024)throw Error('单个文件请控制在 48 MB 内')
  if(/\.zip$/i.test(file.name)){
    const {t:part,survey,omitted}=readStages(new Uint8Array(await file.arrayBuffer()))
    if(desktop)await desktop.prepare(part,append?null:survey)
    if(append)addTemplate(part,survey)
    else load(part,-1,[],true,survey)
    toast('已按原编号重组 '+part.entries.length+' 件'+(omitted?' · 未含锁定底图 '+omitted+' 件':'')+(append?' · 沿用当前场地':''))
  }else if(/\.template$/i.test(file.name)){
    const other=parseBinary(new Uint8Array(await file.arrayBuffer()))
    if(desktop)await prepareHammer(other,append)
    append?addTemplate(other,null,true):loadHammer(other)
  }else await loadText(await file.text(),append)
 }catch(e){alert('导入失败 · '+e.message)}
}
function importDialog(append=false){
 merge=append
 modal(append?'叠加模板':'导入建筑',
 note('模板锤 JSON 和 .template 默认统一混合材质、恢复原建筑，温室保持不变。工程和分段 ZIP 保留当前搭配与皮肤。')+
 (skins?'<label><input type="checkbox" id="skImport"> 按原样导入模板锤，保留皮肤及混合材质</label>':'')+
 (!append&&terrain.site?'<label><input type="checkbox" id="keepPlace" checked> 导入模板锤时沿用当前落点、朝向和高度</label>':'')+
 btn('importFile','选择本地文件','whole')+
 '<textarea id="paste" placeholder="在此粘贴模板锤导出的 JSON"></textarea>'+
 note(append?'将新构件按原坐标添加到当前工程，沿用当前工程资料。':'工程和分段包会载入各自的场地。切换工程可以撤销。')+btn('readPaste',append?'叠加到当前工程':'打开模板','primary whole'))
 on('importFile',()=>$('file').click());on('readPaste',async()=>{try{await loadText($('paste').value,append)}catch(e){alert(e.message)}})
}
$('file').accept='.json,.txt,.arkwork,.template,.zip'
$('file').onchange=()=>{readFile($('file').files[0]);$('file').value=''}
on('open',()=>importDialog())
document.addEventListener('dragover',e=>e.preventDefault())
document.addEventListener('drop',e=>{e.preventDefault();if(e.dataTransfer.files.length){merge=false;readFile(e.dataTransfer.files[0])}})
function exportDialog(){
 if(clock){stopPlay();planning()}
 const custom=withLooks(t)?skins.lib.summary(E()).total:0
 modal('导出模板锤数据',
 '<label>导出范围<select id="range">'+opt('added','可编辑构件 · 排除锁定底图')+opt('all','全部构件，含锁定底图')+(selected.size?opt('select','仅选中构件，含锁定项'):'')+'</select></label>'+
 (custom?'<label>外观<select id="skExport">'+opt('all','保留全部皮肤 · 含未实测变体')+opt('observed','仅保留有同款模板记录的皮肤')+opt('bare','仅导出基础建筑和箱体')+'</select></label><div id="skExportNote"></div>':'')+
  '<div id="exportVersion" class="note" hidden></div><p>'+(custom?'当前工程带有皮肤，导出沿用工程顺序。分段 ZIP 始终使用工程原有的外观。':'整栋与示例库换材结果完全一致时自动采用施工版，局部和锁定工程保留当前顺序。')+''+(analysis?'全工程施工推演待核 '+analysis.plan.pending.length+' 件，碰撞提示 '+analysis.collisions.issues.length+' 对。':'可先用右侧「检查」复核支撑和碰撞。')+'</p><div id="exportSummary"></div><textarea id="json" readonly></textarea><div id="exportMsg" class="note">在 PC 版方舟模板锤的模板选择界面使用 Import。文件不写入游戏存档。</div>'+
 row(btn('getNative','保存 .template')+btn('getJSON','下载 JSON')+btn('copyJSON','复制模板锤数据','primary'))+
 (desktop?.directStages?btn('allStages','按工程分组导出分段 ZIP · 保留外观','whole primary'):'')+
 btn('goStages','超过 2,000 件，转到分段导出','whole primary'))
 let revision=0,edition=null
 async function update(){
  const token=++revision
  edition=null
  $('exportVersion').hidden=true
  txt('getJSON','下载 JSON')
  $('copyJSON').hidden=false
  let ids=E().flatMap((e,i)=>($('range').value==='all'||($('range').value==='select'?selected.has(i):!locked.has(i)))?[i]:[])
  const src=ids.length===E().length?t:subsetTemplate(t,ids)
  const section=custom?skins.lib.export(src,$('skExport').value):src
  if(custom){
   const stat=skins.lib.summary(src.entries),saved=skins.lib.summary(section.entries)
   txt('skExportNote','本次保留 '+saved.total+' / '+stat.total+' 件皮肤，含 '+saved.known+' 件有模板记录的外观。'+(saved.total<stat.total?'其余保留原构件或箱体。':'')+(saved.total>saved.known?'部分参数来自模组登记或原文件，游戏表现待验证。':'')+'温室不变。工程文件始终保留全部外观。')
  }
  const n=section.entries.length,a=checkTemplate(section,known)
  html('exportSummary',kv('导出建筑件',n+' / 2000')+kv('对位索引',(section.snapOverrides||[]).length)+
   '<div class="warning">'+[...a.errors,...a.warnings,...(n!==E().length?['已保留原位置，按零基下标更新对位点。请复核支撑和拼接。']:[])].map(note).join('')+'</div>')
  $('json').value=a.errors.length||n>2000?'':stringifyTemplate(section)
  $('json').hidden=$('exportMsg').hidden=n>2000
  $('goStages').hidden=n<=2000
  if($('allStages')){
   $('allStages').hidden=n<=2000||!!a.errors.length||n!==E().length||locked.size>0||
    $('range').value==='select'||!!custom&&$('skExport').value!=='all'
   $('goStages').classList.toggle('primary',$('allStages').hidden)
   txt('goStages','查看分段或调整对位')
  }
  $('getNative').disabled=$('getJSON').disabled=$('copyJSON').disabled=!!a.errors.length||!n||n>2000
  if(a.errors.length&&n<=2000||!n||n!==E().length||locked.size||$('range').value==='select'||!data.fleet||custom)return
  const box=$('exportVersion')
  $('getNative').disabled=$('getJSON').disabled=$('copyJSON').disabled=true
  try{
   const out=await versioned(data.fleet,stringifyTemplate(section),'.json')
   if(revision!==token||$('exportVersion')!==box||section!==t)return
   const r=out.r
   if(r){
    box.hidden=false
    txt('exportVersion','默认施工版 · '+describePlan(r))
    if(r.fix){
     edition=out
     if(r.fix.mode==='full'){
      $('json').value=out.content
      txt('getJSON','下载调序版 JSON')
     }else{
      $('json').value=''
      $('json').hidden=$('copyJSON').hidden=$('exportMsg').hidden=$('goStages').hidden=true
      txt('getJSON','下载分段 ZIP')
     }
    }
   }
   $('getJSON').disabled=edition?false:!!a.errors.length||n>2000
   $('getNative').disabled=$('copyJSON').disabled=$('getJSON').disabled||$('copyJSON').hidden
  }catch(err){if($('exportVersion')===box&&revision===token){box.hidden=false;box.textContent=err.message}}
 }
 $('range').onchange=update
 if(custom)$('skExport').onchange=update
 update()
 on('goStages',()=>{close();setPanel('terrain');terrain.changePage('stage')})
 if($('allStages'))on('allStages',()=>desktop.directStages().catch(e=>toast(e.message)))
 on('getNative',()=>{
  try{download(encodeNative(parseTemplate($('json').value)),'.template','application/octet-stream')
   txt('exportMsg','已生成原生模板锤文件，按本次导出范围与外观选项写入。')}
  catch(e){txt('exportMsg',e.message+' 可改用 JSON。')}
 })
 on('getJSON',()=>edition?download(edition.content,edition.filename,edition.type):download($('json').value,'.json'))
 on('copyJSON',async()=>{
  const copy=$('json');copy.focus();copy.select()
  try{await navigator.clipboard.writeText(copy.value);txt('exportMsg','已复制，可在模板锤中选择 Import。')}
  catch{txt('exportMsg',document.execCommand('copy')?'已复制。':'文本已选中，请用 Ctrl+C 复制。')}
 })
}
on('export',exportDialog)
on('guide',()=>modal('方舟建筑工坊 · 操作指南',
 block('01　视图与选择',note('左键拖动环绕，右键平移，滚轮缩放。单击逐件选择，Shift 加选或拖动框选可见层内的构件中心，可能包含被遮挡件。Ctrl+A 选择可见构件，F 聚焦，C 逐件分色并显示悬停信息，Tab 收合侧栏。右下剖切滑杆按构件原点高度筛选。'))+
 block('02　搭建与修改',note('从构件库点选建筑，指向目标，Q / E 切换真实吸附候选，R 调整优先朝向。启用地形后，空地上的常规地基与柱脚会按地表试放。需要固定高度时用网格模式。M 移动所选，方向键与 PageUp / PageDown 按网格步长微调。Ctrl+D 复制，Delete 删除，Esc 取消。Ctrl+Z / Y 撤销重做。'))+
 block('03　保存与导出',note('存工程可保留锁定信息。可导入游戏 Saved/StructureTemplates 内的 .template，或粘贴模板锤 JSON。导出默认排除锁定的已有建筑。按选择分批导出时请复核对位和支撑。'))+
 block('04　支撑与施工',note('在检查页运行整栋复核，选中构件后可以显示支撑链路和碰撞线框。施工页可按批次播放或下载施工清单，锁定底图按已建处理。柱脚接地选项只改变推演条件。'))+
 block('05　上色',note('单选或多选，打开「六区染色」，点选分区和染料并应用。第 5 区可改变泰克发光和玻璃色调。切换逐件分色会暂时隐藏材质外观。'))+
 block('06　地形与分段',note('右侧「地形」可载入创世纪 1 的 DevKit 地形或自由模拟器。PVE 自动选址避开已识别的非地表区、任务区与限制区。打开 GTP 双模板试验可保留下沉地板。在「底部」查看剖面与容差，优先微调落点，再按需生成支撑。在「分段」对位、分组、导出 ZIP。可直接导入本版分段包恢复散件与分组，锁定的底图需单独保留。'))+
 block('07　示例库',note(materialSeed?'这里保留工坊精选。要换用更多示例，请返回多材质预览窗口。':'点左上角「示例库」。输入作者、标题、材质或 #452 这样的准确编号。单击查看配图和模型，双击打开当前文件。多文件先选份数，再选择「打开编辑」或「叠加到工程」。原件保留站点文件的原始字节，修改后请使用顶部导出。收藏和打开记录仅存本机。'))+
 block('08　换材质',note('属性页可对整栋换材质，也可选中部分构件后换材。温室完整保留，预览只显示基础模型。每个副本都从当前工程独立生成，打开混搭模板时自动统一可换材质，撤销一步可恢复原搭配。已保存的工程与分段包保留手动搭配。全套包含基础版和有变化的版本。'))+
 (skins?block('09　皮肤与装饰箱',note('按 K 打开皮肤库。「同系列」展开全部变体。可旋转大图、叠加箱体，也可指定小、中、大箱。放置时 R 旋转，Q / E 沿表面微调，单击连续摆放，Esc 结束。选中后可换皮肤、切换箱体、调整坐标。B 继续放同款。保存工程保留全部皮肤。示例库和模板锤导入默认使用原建筑，需要保留原作外观时请勾选「保留原皮肤」。')):'')+
 block(skins?'10　预览范围':'09　预览范围',note('按 L 切换日光或夜景，调整曝光、发光和玻璃浓度。预览采用本机 DevKit 模型、UV、法线、材质参数与贴图，光照、材质混合和翻面为近似表现。灯光、染色和活动组件不保证外观一致。检查仅供编辑参考，未在游戏内验证施工。可在示例库查看作品来源和模板署名。'))))
window.addEventListener('keydown',e=>{
 if(document.querySelector('dialog[open]'))return
 if(e.key==='Escape'&&!$('lookPanel').hidden){$('lookClose').click();canvas.focus();return}
 if(e.key==='Escape'&&tool!=='pick'){e.preventDefault();cancelTool();canvas.focus();return}
 if(/input|select|textarea/i.test(e.target.tagName))return
 const ctrl=e.ctrlKey||e.metaKey,k=e.key.toLowerCase()
 if(!ctrl&&activeBox()&&['q','e'].includes(k)){e.preventDefault();adjustBox(0,(k==='q'?-1:1)*(e.shiftKey?10:1));return}
 if(!ctrl&&k==='j'&&skins){e.preventDefault();$('atelierOpen').click();return}
 if(!ctrl&&k==='k'&&skinStudio){e.preventDefault();skinStudio.open(skinBrush);return}
 let fn=ctrl?({z:()=>e.shiftKey?$('redo').click():$('undo').click(),y:()=>$('redo').click(),s:()=>$('save').click(),a:allVisible,d:()=>{if(editable().length)arrayDialog(true)},o:()=>importDialog()})[k]:
 ({l:()=>$('look').click(),h:()=>$('guide').click(),c:()=>$('pieces').click(),f:()=>fit(view.mode,selected),q:()=>cyclePoint(-1),e:()=>cyclePoint(1),r:turn,v:cancelTool,m:moveTool,b:()=>selected.size===1?selectSame(E()[head()]):selectPath(brush,skinBrush),tab:()=>$('focus').click(),escape:()=>!$('lookPanel').hidden?$('lookClose').click():tool==='pick'?choose([]):cancelTool(),delete:remove})[k]
 if(fn){e.preventDefault();fn();return}
 let delta=({arrowleft:['x',-1],arrowright:['x',1],arrowup:['y',-1],arrowdown:['y',1],pageup:['z',1],pagedown:['z',-1]})[k]
 if(delta&&editable().length){e.preventDefault();edit(()=>editable().forEach(i=>E()[i].loc[delta[0]]+=step()*delta[1]))}
})
library()
if(materialSeed){
 const seed=parseTemplate(materialSeed.text)
 document.title=(materialSeed.label||'材质')+'副本 · '+(seed.name||'本机模板')+' | 方舟建筑工坊'
 load(seed,-1,materialSeed.locked,false,materialSeed.survey)
 toast('已打开独立副本。修改后请点「存工程」或「导出模板锤」。')
}else{
 if(showroom)document.title='装饰试摆 · 独立草稿 | 方舟建筑工坊'
 const starter=()=>{
  const sample=showroom&&garden(skins.lib)
  if(sample)load(sample,-1,[],false)
  else openSample(5)
 }
 try{
  const s=desktop?desktop.draft:localStorage.getItem(storageKey)
  if(s){if(desktop&&typeof JSON.parse(s).ref==='string')ensureGallery();restore(s);load(t,ref,[...locked],false,terrain.save())}
  else starter()
 }catch(e){if(desktop)throw e;console.warn(e);starter()}
}
desktop?.attach({toast,modal,close,esc,snapshot,read:s=>loadText(s,false,true),flags:()=>({ref,locked}),project:()=>t,view,skins,ensureGallery,
 locate:ids=>choose(ids,true),download,refreshStatus,site:()=>terrain.site,
 importFile:()=>importDialog(),openSkin:()=>skinStudio.open(),samplePicker})
$('loading').remove()
// A report can open the site panel or the non-destructive GTP chooser.
// The working project is not replaced until the user selects a case.
function openStudy(){
 const link=location.hash.slice(1)
 if(link==='skins'&&skinStudio){
  try{window.history.replaceState(window.history.state,'',location.href.split('#')[0])}catch{}
  if($('wk').open)$('wk').close()
  if($('dialog').open)close()
  skinStudio.open();return
 }
 if(link==='wikily'){
  try{window.history.replaceState(window.history.state,'',location.href.split('#')[0])}catch{}
  if($('dialog').open)close()
  samplePicker();return
 }
 if(!['terrain','gtp','west','rough','split','best','clear'].includes(link))return
 // Treat a report link as a one-shot navigation. Refresh must restore the local draft.
 try{window.history.replaceState(window.history.state,'',location.href.split('#')[0])}catch{}
 if($('dialog').open)close()
 if($('wk').open)$('wk').close()
 terrain.page='site';setPanel('terrain')
 if(link!=='terrain'){
  terrain.gtp()
  $('caseName').value=link==='gtp'?'clear':link
 }
}
window.addEventListener('hashchange',openStudy);openStudy()


on('room',()=>{
 modal('快速建房 · 新工程',
  '<label>主体材料<select id="roomTier">'+['泰克','金属','石制','木制'].map(x=>opt(x)).join('')+'</select></label>'+
  '<label>宽度（格）<input id="roomW" type="number" value="3" min="1" max="20"></label>'+
  '<label>进深（格）<input id="roomD" type="number" value="3" min="1" max="20"></label>'+
  '<label>墙高（层）<input id="roomH" type="number" value="2" min="1" max="6"></label>'+
  '<label><input id="roomG" type="checkbox" checked>玻璃外墙（单层保留正面，多层使用上层）</label>'+
  '<label><input id="roomR" type="checkbox" checked>封平顶</label>'+
  '<p id="roomDesc" class="note"></p>'+note('按地基、墙体、门框与门、屋顶的顺序生成。全屋采用本机吸附点。大跨度屋顶仍需检查立柱支撑。此操作可以撤销。')+btn('doRoom','生成可编辑房屋','primary whole'))
 function opts(){return {width:+$('roomW').value,depth:+$('roomD').value,height:+$('roomH').value,tier:$('roomTier').value,glass:$('roomG').checked,roof:$('roomR').checked}}
 function calc(){let v=opts();txt('roomDesc','预计 '+(v.width*v.depth*(v.roof?2:1)+2*(v.width+v.depth)*v.height+1)+' 件，正面自带门框和短门。')}
 $('modal').querySelectorAll('input,select').forEach(el=>el.oninput=calc);calc()
 on('doRoom',()=>{try{const result=room(catalog,opts());load(result);$('snap').value='ark';$('plane').value=0;toast('已生成 '+result.entries.length+' 件，可逐块修改')}catch(err){alert(err.message)}})
})
function tierDialog(){
 const index=materialIndex
 const single=selected.size>0
 const off=new Set(locked)
 if(single)E().forEach((_,i)=>{if(!selected.has(i))off.add(i)})
 const scope=available(t,index,off),count=single?editable().length:E().length-locked.size
 const protect=E().filter((e,i)=>!off.has(i)&&isProtected(e.structure,db[e.structure])).length
 if(!scope.length){
  modal('换材质 · '+(single?'所选':'整栋'),note('此范围没有可换材的同型构件。已有 '+protect+' 件温室受保护。设施、未知类和锁定件不参与。'));return
 }
 modal('换材质 · '+(single?'选中 ':'整栋 ')+count+' 件',
  row('<label>原材质<select id="sourceTier">'+scope.map(([n,c])=>opt(n,n+' · '+c+' 件')).join('')+(scope.length>1?opt(ALL,'全部非温室'):'')+'</select></label>'+
  '<label>目标材质<select id="newTier">'+materialTiers.map(n=>opt(n)).join('')+'</select></label>')+
  '<p id="convertCount"></p><div id="tierSummary"></div>'+
  note('温室整条记录保持原样。锁定件、设施及未通过同型匹配的构件保留原类型。应用到工程会保留匹配的皮肤、装饰箱、染色和位置。换材副本按基础外观导出。')+
  note('副本和全套 ZIP 均含整栋及锁定底图，不修改当前工程。应用到工程后可撤销。')+
  '<div id="versionTier" class="note" hidden></div>'+btn('tierCheck','复核换材后的施工兼容性','whole')+'<div id="tierReview"></div>'+
  row(btn('tierCopy','导出副本','whole')+btn('tierPack','打包全套','whole'))+btn('convert','应用到工程','primary whole'))
 $('sourceTier').value=defaultSource(scope)
 let plans,pl
 function prepare(auto=false){
  const source=$('sourceTier').value
  plans=plansFor(t,index,{source,locked:off})
  if(auto){
   const order=[...materialTiers].reverse()
   $('newTier').value=source===ALL&&scope.length>1?unifiedTier(scope,plans):
    plans['泰克'].replaced?'泰克':order.sort((a,b)=>plans[b].replaced-plans[a].replaced)[0]
  }
  pl=plans[$('newTier').value]
  const n=Object.values(plans).filter(x=>x.swaps.size>0).length
  const pick=pl
  $('versionTier').hidden=true
  txt('tierCopy','导出副本')
  if(!off.size&&!single&&source===defaultSource(scope)&&pl.swaps.size){
   matchedPlan(data.fleet,stringifyTemplate(upgrade(t,pl))).then(r=>{
    if(!r||pl!==pick||!$('versionTier'))return
    $('versionTier').hidden=false
    txt('versionTier','默认施工版 · '+describePlan(r))
    if(r.fix)txt('tierCopy',r.fix.mode==='full'?'导出调序版 JSON':'导出分段 ZIP')
   }).catch(()=>{})
  }
  html('tierReview','')
  txt('tierCheck','复核换材后的施工兼容性')
  $('tierCheck').disabled=$('convert').disabled=$('tierCopy').disabled=!pl.swaps.size
  $('tierPack').disabled=!n
  txt('tierPack','打包全套 · '+n)
  txt('convertCount','替换 '+pl.replaced+' 件 · 保护原温室 '+protect+' 件'+(pl.skipped?' · 未通过同型匹配 '+pl.skipped+' 件':'')+(pl.same?' · 已是目标材质 '+pl.same+' 件':''))
  const rows=[...pl.types.values()].sort((a,b)=>b.count-a.count).map(r=>kv(label(r.p)+' → '+(r.p===r.q?'原材质':label(r.q)),r.count+' 件'))
  const exceptions=new Map()
  for(const [i,why]of pl.reasons){
   const name=label(E()[i].structure)+' · '+why
   exceptions.set(name,(exceptions.get(name)||0)+1)
  }
  for(const [name,n]of exceptions)rows.push(kv(name,n+' 件'))
  html('tierSummary',rows.length?'<details><summary>检查清单 · '+rows.length+' 类</summary>'+rows.join('')+'</details>':'')
 }
 $('newTier').onchange=()=>prepare()
 $('sourceTier').onchange=()=>prepare(true)
 prepare(true)
 on('tierCheck',()=>{
  if($('tierReview').children.length){
   html('tierReview','');txt('tierCheck','复核换材后的施工兼容性');return
  }
  try{
   const current=pl,src=t,copy=upgrade(t,pl)
   verifyUpgrade(t,copy,pl,index)
   txt('tierCheck','收起施工复核')
   html('tierReview','<section id="editorConstruction"></section>')
   mountReview($('editorConstruction'),{cat:catalog,src,dst:copy,fixed:locked,label,
    locate:p=>{close();choose([p.first,p.last],true);toast('已在当前工程选中 #'+p.first+' 与 #'+p.last+'，尚未应用换材')},
    action:'原位查看',download,prefix:'-'+current.target,target:current.target,
    alive:()=>$('dialog').open&&pl===current&&src===t})
  }catch(err){alert(err.message)}
 })
 on('tierCopy',async()=>{
  try{
   const current=pl,src=t,text=serialize(t,current,index)
   if(off.size||single||current.source!==defaultSource(scope))return download(text,suffix(current))
   const v=await versioned(data.fleet,text,suffix(current))
   if(src!==t||pl!==current)return
   download(v.content,v.filename,v.type)
   if(v.r)toast('已生成施工版 · '+labelFor(v.r))
  }catch(err){alert(err.message)}
 })
 on('tierPack',async()=>{
  try{
   const current=pl,src=t,pack=archive(t,plans,index,t.name||'ARK')
   const v=off.size||single||current.source!==defaultSource(scope)?pack:await versionPack(data.fleet,pack)
   if(src===t&&pl===current)download(v.bytes,'-Materials.zip','application/zip')
  }catch(err){alert(err.message)}
 })
 on('convert',()=>{
  try{
   const copy=upgrade(t,pl)
   verifyUpgrade(t,copy,pl,index)
   edit(()=>{t=withLooks(t)?skins.lib.carry(t,copy):copy;selected.clear()})
   close();toast('已修改 '+pl.swaps.size+' 件，可撤销。原温室未改动。')
  }catch(err){alert(err.message)}
 })
}

function symmetryDialog(){
 const indexes=editable()
 if(!indexes.length)return
 const src=subsetTemplate(t,indexes).entries
 modal('镜像与环形复制',
  '<label>复制方式<select id="method">'+opt('x','沿 X 方向镜像')+opt('y','沿 Y 方向镜像')+opt('radial','绕 Z 轴环形排列')+'</select></label>'+
  '<label>中心 X<input id="cx" value="0" type="number"></label><label>中心 Y<input id="cy" value="0" type="number"></label>'+
  '<label>环形总份数（含原件）<input id="times" min="2" max="360" type="number" value="6"></label>'+
  note('以模板坐标为准。镜像会匹配左右斜墙和转角件，单向门、装饰及模组件的朝向请另行检查。完全重合的已存在构件会跳过。')+btn('reflect','生成副本','whole primary'))
 const mode=()=>{$('cx').disabled=$('method').value==='y';$('cy').disabled=$('method').value==='x';$('times').disabled=$('method').value!=='radial'}
 $('method').onchange=mode;mode()
 on('reflect',()=>{
  const method=$('method').value,radial=method==='radial',n=radial?+$('times').value:2,x=$('cx').valueAsNumber,y=$('cy').valueAsNumber
  if(!Number.isFinite(x+y)||!Number.isInteger(n)||n<2||n>360||src.length*(n-1)>5000)return alert('请确认中心、份数有效，一次最多新增 5,000 件。')
  let staged=[],missing=0
  for(let k=1;k<n;k++){
   const a=2*Math.PI*k/n
   for(const copy of subsetTemplate(t,indexes).entries){
    const l=copy.loc,r=copy.rot,dx=l.x-x,dy=l.y-y
    if(radial){
     l.x=x+dx*Math.cos(a)-dy*Math.sin(a);l.y=y+dx*Math.sin(a)+dy*Math.cos(a)
     r.yaw=(r.yaw+360*k/n)%360
    }else{
     l[method]=method==='x'?x-dx:y-dy
     r.yaw=((method==='x'?180:0)-r.yaw)%360;r.roll=-r.roll
     const d=db[copy.structure]
     if(d&&/_Left|_Right/.test(d.tag)){
      const pair=d.tag.replace(/_Left|_Right/,s=>s==='_Right'?'_Left':'_Right')
      const opposite=paths.filter(p=>db[p].tag===pair&&db[p].material===d.material)
      if(opposite.length===1)copy.structure=opposite[0]
      else missing++
     }
    }
    if(!E().some(v=>sameSpot(v,copy))&&!staged.some(v=>sameSpot(v,copy)))staged.push(copy)
   }
  }
  if(missing)return alert('有 '+missing+' 件找不到唯一左右对应项。请单独处理这些构件。')
  if(!staged.length)return alert('副本与原位置相同，请调整中心。')
  close();edit(()=>selected=new Set(staged.map(v=>E().push(v)-1)));fit(view.mode);toast('新增 '+staged.length+' 件，请复核吸附')
 })
}

