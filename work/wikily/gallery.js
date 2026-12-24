import {gunzipSync,strFromU8} from 'fflate'
import {createElement,LibraryBig,Search,Star,RotateCcw,Download,ExternalLink,Image as Picture,Box,X,ChevronLeft,ChevronRight,Layers,FolderOpen,Check,CopyPlus,History,BookOpen,ArrowRight,Maximize2,ScanSearch,ArrowUpRight} from 'lucide'
import {labelFor,describePlan} from '../tiers/fleet_export.js'
import {parseTemplate} from '../exchange/exchange.js'

const source='https://wikily.gg/zh-cn/ark-survival-ascended/building-templates/templates/'
const byId=id=>document.getElementById(id)
const icons=new Map()
function ico(icon){
 if(!icons.has(icon)){
  const svg=createElement(icon)
  svg.setAttribute('aria-hidden','true')
  icons.set(icon,svg.outerHTML)
 }
 return icons.get(icon)
}
const fmt=n=>Number(n||0).toLocaleString('en-US')
const norm=s=>String(s||'').normalize('NFKC').trim().toLowerCase()
const pageSize=24
const key='ark-architect:wikily:v1'
const token=(w,f)=>'wiki/'+w.id+'/'+f.hash
const modes={pve:'PvE',pvp:'PvP'}
const defaultView=()=>({q:'',kind:'',category:'',mode:'',status:'',scale:'',mods:'',sort:'hot',model:false,page:1,id:'',hash:'',top:0})
const toBytes=s=>Uint8Array.fromBase64?Uint8Array.fromBase64(s):Uint8Array.from(atob(s),c=>c.charCodeAt(0))
const getBytes=f=>globalThis.arkAssets?.decode('wk-original-'+f.hash)??gunzipSync(toBytes(byId('wk-original-'+f.hash).textContent))
const completed=w=>w.collection==='completed'
const recovered=w=>w.collection==='restored'
const video=w=>w.collection==='video'
const design=w=>w.collection==='design'
const styled=w=>video(w)||design(w)
const restored=w=>recovered(w)||completed(w)||styled(w)
const local=w=>w.collection==='changqing'||restored(w)
const localKinds=['changqing','restored','completed','video','design']
const videoBadge=w=>design(w)?'换肤或改变体 '+fmt(w.from.lookCount)+' 件':w.from.status+' · 配色 '+fmt(w.from.colorCount)+' 件'
const rawName=(w,f)=>local(w)?(w.aliases[0].split('/').at(-1).replace(/[<>:"\\|?*\x00-\x1f]/g,'_')):'Wikily-'+w.id+'-'+String(f.order).padStart(2,'0')+'.json'
const readStored=(storage,k)=>{
 try{return JSON.parse(storage.getItem(k)||'{}')||{}}catch{return{}}
}
const imageCache=new Map()
function preview(id){
 if(globalThis.arkAssets)return globalThis.arkAssets.url(id)
 if(!imageCache.has(id)){
  const link=byId(id)
  if(!link)return ''
  if(imageCache.size>90)imageCache.delete(imageCache.keys().next().value)
  imageCache.set(id,'data:'+(link.dataset.mime||'image/jpeg')+';base64,'+link.textContent)
 }
 return imageCache.get(id)
}
export function createGallery({esc,decode,presets,quick,hasSite,open,append,highlights,editions,makeEdition,cosmetics=false,prepare=null}){
 if(!globalThis.arkAssets&&!byId('wk-index'))return null
 const readIndex=key=>globalThis.arkAssets?.json(key)??JSON.parse(strFromU8(decode(key)))
 const {categories,labels,items,totals,date}=readIndex('wk-index')
 const localCount=items.filter(local).length
 const restoredCount=items.filter(restored).length
 const copies=new Map(items.filter(recovered).map(w=>[w.from.original,w]))
 const full=new Map(items.filter(completed).map(w=>[w.from.original,w]))
 const designs=new Map(items.filter(design).map(w=>[w.from.original,w]))
 const colors=new Map(items.filter(video).map(w=>[w.from.original,w]))
 const levels=globalThis.arkAssets||byId('wk-levels')?readIndex('wk-levels'):{}
 const dialog=byId('wk'),index=new Map(items.map(w=>[w.id,w]))
 const refMap=new Map(),searchable=new Map()
 for(const w of items){
  const tags=[w.title,w.by,w.id,categories[w.category],w.category,w.mode,labels[w.label],...w.mods.map(m=>m[0])]
  for(const f of w.files){
   refMap.set(token(w,f),{w,f})
   tags.push(f.name,f.creator,...f.materials)
   if(local(w))tags.push('长情群分享',...w.aliases,...f.pack,...f.providers,
    f.boxes?'装饰箱':'',f.official?'官方 内置皮肤':'',f.external?'外部皮肤 模组':'',
    f.bse?'BSE 外观变换':'',f.matched<f.skins?'待补皮肤':'')
   if(restored(w))tags.push('皮肤补全',w.from.base,w.from.donor||'全套补肤')
   if(design(w))tags.push('工坊原创改造','主题设计','换肤',w.from.theme,w.from.note)
   if(video(w))tags.push('长情原片配色','染色',w.from.status,w.from.note)
  }
  searchable.set(w.id,norm(tags.join(' ')))
 }
 const lookup=ref=>refMap.get(ref)
 const photo=w=>w?.photo?(highlights[w.id]||preview('wk-cover-'+w.photo)):''
 const model=f=>f?.model?preview(f.native?'group-photo-'+f.native:'wk-model-'+f.hash):''
 // Keep markup and data separate. Only images from the verified offline bundle are inserted.
 const option=(a,b)=>'<option value="'+esc(a)+'">'+esc(b)+'</option>'
 const select=(id,title,opts)=>'<select id="wk'+id+'" aria-label="'+title+'" title="'+title+'">'+Object.entries(opts).map(([k,v])=>option(k,v)).join('')+'</select>'
 const form=['category','mods','scale','status','sort']
 const val=()=>index.get(state.id)
 const file=()=>val()?.files.find(f=>f.hash===state.hash)||val()?.files[0]
 const empty='<div class="wkNone">'+ico(ScanSearch)+'<strong>没有匹配的作品</strong><span>换个关键词或放宽筛选条件</span><button data-reset>清空筛选</button></div>'
 let results=[],state=defaultView(),stars=new Set(),seen=new Map(),keep=false,storageOK=true,loaded=false
 const refreshState=()=>{
  try{
   const o=readStored(localStorage,key)
   stars=new Set((o.stars||[]).filter(v=>index.has(v)))
   seen=new Map((o.seen||[]).filter(([k,v])=>index.has(k)&&Number.isFinite(v)))
  }catch{storageOK=false}
 }
 refreshState()
 function saveState(){
  try{localStorage.setItem(key,JSON.stringify({stars:[...stars],seen:[...seen]}))}catch{storageOK=false}
 }
 function remember(){
  if(!loaded)return
  if(byId('wkGrid'))state.top=byId('wkGrid').scrollTop
  try{sessionStorage.setItem(key,JSON.stringify(state))}catch{}
 }
 function mark(w){
  seen.set(w.id,Date.now());saveState()
 }
 function shell(){
  const shortcuts=presets.map((s,i)=>'<button id="ex'+i+'" data-quick="'+i+'" title="'+esc(s.title)+' · '+fmt(s.n)+' 件">'+(s.image?'<img alt="" src="'+s.image+'">':'')+'<span>'+esc(s.title)+'</span></button>').join('')
  dialog.innerHTML='<div class="wkTop"><div class="wkHeading">'+ico(LibraryBig)+'<h2 id="wkTitle">示例库</h2><em>'+(localCount?'离线':'Wikily')+'</em></div>'+
    '<label class="wkSearch">'+ico(Search)+'<input id="wkSearch" type="search" autocomplete="off" aria-label="搜索示例" placeholder="搜索作品、作者、模组、材质或 #编号"><kbd>/</kbd></label>'+
    '<div class="wkTopInfo"><span><b>'+fmt(totals.works)+'</b> 个可编辑作品</span><small>Wikily '+esc(date)+(localCount?' · 本机 '+fmt(localCount)+' 份':' · 离线快照')+'</small></div>'+
    '<button class="iconbutton" id="wkClose" aria-label="关闭示例库" title="关闭 · Esc">'+ico(X)+'</button></div>'+
    '<div class="wkBody"><nav class="wkRail"><div id="wkFolders"></div><div class="wkRule"></div><h4>快速打开</h4><div class="wkPicks">'+shortcuts+'</div>'+
    '<div id="wkLocal"></div></nav>'+
    '<section class="wkMain"><div class="wkTools"><div class="wkLine"><div id="wkMode" class="wkSegment">'+[['','全部'],['pve','PvE'],['pvp','PvP']].map(([k,v])=>'<button data-mode="'+k+'">'+v+'</button>').join('')+'</div>'+
    select('category','建筑类别',{'':'全部类别',...categories})+select('mods','模组要求',{'':'全部模组',...labels})+
    select('scale','作品内构件总数',{'':'全部规模',s:'1 – 100 件',m:'101 – 500 件',l:'501 – 1,000 件',xl:'超过 1,000 件'})+
    '<button class="iconbutton" id="wkReset" title="重置全部筛选" aria-label="重置全部筛选" data-reset>'+ico(RotateCcw)+'</button></div>'+
    '<div class="wkLine wkSort"><span id="wkCount" aria-live="polite"></span><span class="spacer"></span>'+
    select('status','文件筛选',{'':'全部文件',ok:'可编辑',many:'多文件',single:'单文件',photo:'有作者配图',noPhoto:'无作者配图',matched:'基础模型齐全',gap:'部分模型缺失',unavailable:'无可用文件'})+
    select('sort','作品排序',{hot:'下载最多',new:'最近发布',likes:'喜欢最多',large:'构件从多到少',small:'构件从少到多',id:'编号从小到大'})+
    '<div id="wkMedia" class="wkSegment"><button data-image="photo" title="优先显示作者配图">'+ico(Picture)+'<span>配图</span></button><button data-image="model" title="优先显示工坊模型">'+ico(Box)+'<span>模型</span></button></div></div></div>'+
    '<div id="wkGrid" tabindex="0" aria-label="作品列表"></div><div class="wkBottom" id="wkPager"></div></section>'+
    '<section id="wkInspect" aria-label="当前作品详情"></section></div><div id="wkZoom" hidden></div>'
  const q=byId('wkSearch')
  q.value=state.q
  q.oninput=()=>{state.q=q.value;refilter()}
  for(const id of form){
   const el=byId('wk'+id);el.value=state[id]
   if(el.selectedIndex<0){el.selectedIndex=0;state[id]=el.value}
   el.onchange=()=>{state[id]=el.value;refilter()}
  }
 }
 function folders(){
  const group=(k,label,icon,n)=>'<button data-kind="'+k+'" class="'+(state.kind===k?'on':'')+'">'+ico(icon)+'<span>'+label+'</span><small>'+fmt(n)+'</small></button>'
  byId('wkFolders').innerHTML=group('','全部作品',LibraryBig,items.length)+
   (localCount?group('changqing','长情群分享',FolderOpen,localCount-restoredCount):'')+
   (designs.size?group('design','工坊原创改造',Picture,designs.size):'')+
   (colors.size?group('video','长情原片配色',Picture,colors.size):'')+
   (full.size?group('completed','长情全套补肤',CopyPlus,full.size):'')+
   (copies.size?group('restored',full.size?'仅对位补全':'皮肤补全',CopyPlus,copies.size):'')+
   group('star','我的收藏',Star,stars.size)+group('seen','最近打开',History,seen.size)+group('fresh','未打开',BookOpen,items.filter(w=>!seen.has(w.id)&&w.files.length).length)
  byId('wkLocal').innerHTML=(storageOK?'<span class="dot"></span> 本机记录':'仅本次有效')+'<br><span>'+fmt(totals.parts)+' 份模板<br>'+fmt(totals.multi)+' 个多文件作品</span>'
 }
 function filter(){
  const {q,category,mode,status,mods,scale,kind,sort}=state
  const terms=norm(q).split(/\s+/).filter(Boolean)
  results=items.filter(w=>{
   const n=w.files.length
   if(localKinds.includes(kind)&&w.collection!==kind)return false
   if(!terms.every(k=>/^#(?:\d+|(?:cq|rs|cp|vd|ds)-[a-f0-9]+)$/.test(k)?k.slice(1)===w.id:searchable.get(w.id).includes(k)))return false
   if((mode&&w.mode!==mode)||(category&&w.category!==category)||(mods&&w.label!==mods))return false
   if(kind==='star'&&!stars.has(w.id)||kind==='fresh'&&(!n||seen.has(w.id))||kind==='seen'&&!seen.has(w.id))return false
   if(scale&&(!n||scale!==(w.n<=100?'s':w.n<=500?'m':w.n<=1000?'l':'xl')))return false
   if(status==='ok'&&!n||status==='many'&&n<2||status==='single'&&n!==1||status==='photo'&&!w.photo||status==='noPhoto'&&w.photo||
      status==='matched'&&(!n||!w.files.every(f=>f.hit===f.n))||status==='gap'&&!w.files.some(f=>f.hit<f.n)||status==='unavailable'&&n)return false
   return true
  })
  const byIdAsc=(a,b)=>a.id.localeCompare(b.id,'en',{numeric:true})
  const cmp={hot:(a,b)=>b.downloads-a.downloads,new:(a,b)=>b.date.localeCompare(a.date)||byIdAsc(b,a),likes:(a,b)=>b.likes-a.likes,
    large:(a,b)=>b.n-a.n,small:(a,b)=>(a.n||Infinity)-(b.n||Infinity),id:byIdAsc}
  results.sort(kind==='seen'?(a,b)=>seen.get(b.id)-seen.get(a.id):cmp[sort])
  const exact=results.findIndex(w=>w.id===norm(q))
  if(exact>0)results.unshift(results.splice(exact,1)[0])
  byId('wksort').disabled=kind==='seen'
  byId('wksort').title=kind==='seen'?'按最近打开时间排列':'作品排序'
  for(const b of dialog.querySelectorAll('[data-mode]'))b.classList.toggle('on',state.mode===b.dataset.mode)
  for(const b of dialog.querySelectorAll('[data-image]'))b.classList.toggle('on',state.model===(b.dataset.image==='model'))
  folders()
 }
 const pages=()=>Math.max(1,Math.ceil(results.length/pageSize))
 const current=()=>results.slice((state.page-1)*pageSize,state.page*pageSize)
 function refilter(){
  state.page=1;state.top=0;state.id='';state.hash=''
  filter();renderPage()
 }
 function reset(target='',kind=''){
  const m=state.model
  state=defaultView();state.model=m;state.kind=kind
  if(localKinds.includes(kind)&&kind!=='restored')state.sort='large'
  if(target)state.q='#'+target
  byId('wkSearch').value=state.q
  for(const k of form)byId('wk'+k).value=state[k]
  refilter()
 }
 function favorite(w,id=''){
  return '<button '+(id?'id="'+id+'" ':'')+'data-star="'+w.id+'" class="wkFav" aria-pressed="'+stars.has(w.id)+'" aria-label="'+(stars.has(w.id)?'取消收藏':'收藏')+'" title="'+(stars.has(w.id)?'取消收藏':'收藏作品')+'">'+ico(Star)+'</button>'
 }
 function card(w){
  const p=w.files[0],useModel=!!p?.model&&(state.model||!w.photo)
  const thumb=useModel?model(p):w.photo?preview('wk-cover-'+w.photo):''
  const tag=styled(w)?esc(videoBadge(w)):completed(w)?'补肤 '+fmt(w.from.count)+' 件 · 含推定':restored(w)?'补全 '+fmt(w.from.count)+' 件':local(w)?(p.boxes?fmt(p.boxes)+' 个装饰箱':labels[w.label]):!p?'仅资料':useModel&&!state.model?'模型预览':!useModel&&state.model?'作者配图':w.label==='mod'?'需模组':''
  return '<article class="wkCard" data-work="'+w.id+'"><button data-choose="'+w.id+'" title="'+esc(w.title)+' · #'+w.id+'" aria-pressed="'+(w.id===state.id)+'">'+
   '<div class="wkPicture">'+(thumb?'<img alt="" loading="lazy" decoding="async" src="'+thumb+'">':ico(Box))+
   (tag?'<span class="wkBadge">'+tag+'</span>':'')+(w.files.length>1?'<span class="wkPartCount">'+ico(Layers)+w.files.length+' 份</span>':'')+'</div>'+
   '<strong>'+esc(w.title)+'</strong><div class="wkBy"><span>'+esc(w.by)+'</span>'+(seen.has(w.id)?ico(Check):'')+
    '<small>'+(p?fmt(w.n)+' 件':'无文件')+'</small></div></button>'+favorite(w)+'</article>'
 }
 function focusCards(w){
  // An exact result has room to inspect every file instead of just the cover.
  const head='<div class="wkFocusTitle"><span>'+(styled(w)?esc(videoBadge(w))+' · ':'')+esc(w.title)+'</span><samp>#'+w.id+'</samp></div>'
  const original=w.photo?'<button data-zoom class="wkFocusCard"><img src="'+photo(w)+'" alt="作者配图"><span>'+ico(Picture)+'作者配图 · 点击放大</span></button>':''
  const parts=w.files.map(p=>'<button class="wkFocusCard" data-part="'+p.order+'" aria-pressed="'+(file()===p)+'" title="'+esc(p.name||'模板文件')+' · 双击打开">'+
   (p.model?'<img src="'+model(p)+'" alt="第 '+p.order+' 份模型预览">':ico(Box))+'<span>'+ico(Box)+'<b>'+p.order+'</b><i>'+esc(p.name||'模型预览')+'</i><small>'+fmt(p.n)+' 件</small></span></button>').join('')
  return head+'<div id="wkContact" data-work="'+w.id+'">'+(state.model?parts+original:original+parts)+'</div>'
 }
 function renderPage(){
  state.page=Math.min(pages(),Math.max(1,state.page))
  const subset=current(),grid=byId('wkGrid')
  if(!subset.some(x=>x.id===state.id)){state.id=subset[0]?.id||'';state.hash=''}
  byId('wkCount').textContent=fmt(results.length)+' 个作品'
  grid.innerHTML=results.length===1?focusCards(subset[0]):subset.length?subset.map(card).join(''):empty
  grid.scrollTop=state.top
  const n=pages(),p=state.page
  const nums=[...new Set([1,p-1,p,p+1,n].filter(x=>x>=1&&x<=n))].sort((a,b)=>a-b)
  const idx=nums.map((v,i)=>(i&&v-nums[i-1]>1?'<span>…</span>':'')+'<button data-page="'+v+'" class="'+(p===v?'on':'')+'">'+v+'</button>').join('')
  byId('wkPager').innerHTML=results.length?'<small>'+fmt((p-1)*pageSize+1)+' – '+fmt((p-1)*pageSize+subset.length)+'</small>'+
    '<button id="wkPrev" aria-label="上一页" data-page="'+(p-1)+'" '+(p===1?'disabled':'')+'>'+ico(ChevronLeft)+'</button>'+idx+
    '<button id="wkNext" aria-label="下一页" data-page="'+(p+1)+'" '+(p===n?'disabled':'')+'>'+ico(ChevronRight)+'</button>'+
     (n>2?'<label class="wkGo">跳至<input type="number" min="1" max="'+n+'" id="wkJump" aria-label="跳转页码" value="'+p+'">页</label>':''):''
  const jump=byId('wkJump')
  if(jump)jump.onkeydown=e=>{
   if(e.key!=='Enter')return
   e.preventDefault();e.stopPropagation()
   const n=Number(jump.value)
   if(Number.isInteger(n)&&n>=1&&n<=pages()){state.page=n;state.top=0;renderPage()}
   else jump.reportValidity()
  }
  detail()
 }


 function detail(){
  const panel=byId('wkInspect'),w=val(),f=file()
  if(!w){
   panel.innerHTML='<div class="wkNone">'+ico(LibraryBig)+'<span>选中作品后在这里查看文件</span></div>'
   return
  }
  state.hash=f?.hash||''
  for(const el of dialog.querySelectorAll('.wkFocusCard[data-part]'))el.setAttribute('aria-pressed',String(f?.order)===el.dataset.part)
  const related=index.get(w.similar)
  const original=restored(w)?w.from.original:f?.native
  const copy=copies.get(original),proposal=full.get(original),color=colors.get(original),redesign=designs.get(original)
  const link=(id,label)=>'<button data-related="'+esc(id)+'">'+esc(label)+ico(ArrowRight)+'</button>'
  const transfer=(restored(w)?'<div class="wkTier">'+esc(w.from.note)+'</div>'+
   '<div class="wkMuted">'+(design(w)?'保留原结构，皮肤与颜色由工坊重新设计。':video(w)?'配色为工坊推定，':completed(w)?'推定外观由工坊匹配，保留原染色。':'本机生成的副本，')+'尚未在游戏内验证。</div>'+
   link('cq-'+original.slice(0,10),'查看原件 '+w.from.base)+' '+
   (recovered(w)?link('cq-'+w.from.source.slice(0,10),'外观来源 '+w.from.donor):''):'')+
   (proposal&&!completed(w)?link(proposal.id,'查看完整补肤方案'):'')+
   (redesign&&!design(w)?link(redesign.id,'查看原创改造 · '+redesign.from.theme):'')+
   (color&&!video(w)?link(color.id,'查看原片配色 · '+color.from.status):'')+
   (copy&&!recovered(w)?link(copy.id,proposal?'查看仅对位补全版':'查看皮肤补全版'):'')
  const pics=(w.photo?'<button class="wkDetailImage" data-zoom title="放大作者配图"><img alt="作者配图" src="'+photo(w)+'"><span>作者配图</span>'+ico(Maximize2)+'</button>':'')+
   (f?.model?'<button class="wkDetailImage" data-zoom title="放大模型预览"><img alt="模型预览" src="'+model(f)+'"><span>模型预览</span>'+ico(Maximize2)+'</button>':'')
  const many=w.files.length>1
  const files=many?'<div class="wkFiles"><label for="wkFile">模板文件 <b>'+w.files.length+'</b></label><select id="wkFile" title="选择本次打开或叠加的文件">'+
    w.files.map(p=>option(p.hash,String(p.order).padStart(2,'0')+' · '+fmt(p.n)+' 件 · '+(p.name||'无标题'))).join('')+'</select>'+
    '<div class="wkSteps">'+w.files.map(p=>'<button data-part="'+p.order+'" class="'+(p===f?'on':'')+'" title="'+esc(p.name+' · '+p.n+' 件')+'">'+p.order+'</button>').join('')+'</div></div>':''
  const status=!f?'<div class="wkMissing"><strong>'+(w.sourceCount?'原站下载链接失效':'原站没有提供模板文件')+'</strong><p>保留作品资料与来源，暂时无法打开编辑。</p>'+
    (related?'<p>同作者另有同名作品，共 '+fmt(related.n)+' 件。两份内容是否一致尚未确认。</p><button data-related="'+related.id+'">查看 #'+related.id+ico(ArrowRight)+'</button>':'')+'</div>':''
  const mix=levels[f?.hash]
  const versions=f&&editions?.files[f.hash]?.rows
  const controls=versions?'<div class="wkBuild"><div><b>施工版</b><select id="wkTarget" aria-label="施工版材质">'+
   versions.map(r=>option(r.id,r.target+(r.fix?.mode==='full'?' · 已调序':r.fix?.mode==='phase'?' · 分段':r.fix?.mode==='limit'?' · 超长分段':''))).join('')+'</select></div>'+
   '<small id="wkBuildState" role="status"></small><div><button id="wkBuildOpen">编辑此版</button><button id="wkBuildSave">下载施工版</button></div></div>':''
  const statusLine=local(w)?[styled(w)?'调整染色 '+fmt(w.from.colorCount)+' 件 · 调整外观 '+fmt(w.from.lookCount)+' 件':'',
   f.skins?'皮肤预览匹配 '+fmt(f.matched)+' / '+fmt(f.skins)+' 件':'基础建筑',
   f.bse?'BSE 变换 '+fmt(f.bseMatched)+' / '+fmt(f.bse)+' 件':'',
   f.boxes?'装饰箱 '+fmt(f.boxes)+' 件':'',f.official?'内置外观 '+f.pack.join(' / '):'',f.providers.length?'来源 Mod '+f.providers.join('、'):'',
   f.stale?'保留 '+fmt(f.stale)+' 条仅含参数的记录':''].filter(Boolean).join(' · '):mix?[mix.from?(mix.left?'优先':'自动统一为')+mix.level:mix.level||'基础版',
   '可换 '+fmt(mix.count)+' 件',mix.green?'温室 '+fmt(mix.green)+' 件':'',mix.other?'其他保留 '+fmt(mix.other)+' 件':''].filter(Boolean).join(' · '):''
  const info=f?'<div class="wkStats"><div><b>'+fmt(f.n)+'</b><span>构件</span></div><div><b>'+fmt(f.types)+'</b><span>类型</span></div><div title="匹配本机 DevKit 基础模型的构件数"><b>'+fmt(f.hit)+'<i> / '+fmt(f.n)+'</i></b><span>模型匹配</span></div></div>'+
   (f.n>2000?'<div class="wkAlert">这份原件超过 2,000 件，建议在「地形 → 分段」拆分后再导出。</div>':'')+
   (f.hit<f.n?'<div class="wkAlert">'+fmt(f.n-f.hit)+' 件使用占位模型，原始数据已保留。</div>':'')+
   (statusLine?'<div class="wkTier">'+esc(statusLine)+'</div>':'')+
   (local(w)&&Object.keys(f.missing||{}).length?'<div class="wkAlert">暂用原建筑 · '+
    Object.entries(f.missing).map(([id,n])=>'Mod '+esc(id)+'（'+fmt(n)+' 件）').join('、')+'</div>':'')+
   '<div id="wkSourceHint" class="wkMuted">使用基础建筑，保留染色。'+(mix?.from?'打开后可撤销一次恢复原搭配。':'')+(restored(w)?'保存副本可保留补全的皮肤。':'保存原件可备份作者文件。')+'</div>'+
   (many?'<p class="wkMuted">每次打开一份。叠加时保留各自坐标，请核对位置与朝向。</p>':'')+
   (!restored(w)&&f.aliases>1?'<p class="wkMuted">'+f.aliases+(local(w)?' 份原件':' 个链接')+'内容相同，已合并展示。</p>':''):''
  const mods=w.mods.length?'<details class="wkMods"><summary>'+esc(labels[w.label])+' · '+w.mods.length+' 项模组</summary>'+
    w.mods.map(([name,required])=>'<div><span>'+esc(name)+'</span><b>'+(required?'必需':'可选')+'</b></div>').join('')+'</details>':''
  const fileInfo=f?'<details class="wkMods"><summary>文件信息</summary>'+
    '<p>'+esc(f.name)+'<br>'+esc(f.creator||'未署名')+'</p><samp>'+(local(w)?w.aliases.map(esc).join('<br>'):esc(rawName(w,f)))+'<br>SHA-256<br>'+esc(f.native||f.hash)+'</samp></details>':''
  panel.innerHTML='<div class="wkDetailScroll">'+(local(w)?'<div class="wkAuthor"><span class="wkId">长情群分享</span><span>'+(design(w)?'工坊原创改造':video(w)?'原片配色 · '+esc(w.from.status):completed(w)?'工坊推定补肤':restored(w)?'皮肤补全副本':'本机模板锤原件')+'</span></div>':
   '<div class="wkAuthor"><span class="wkId">#'+w.id+'</span><span>'+modes[w.mode]+'</span><span>'+esc(categories[w.category])+'</span><a rel="noopener noreferrer" target="_blank" href="'+source+w.id+'">原作'+ico(ExternalLink)+'</a></div>')+
   '<div class="wkHead"><h3>'+esc(w.title)+'</h3>'+favorite(w,'wkFav')+'</div>'+
   (local(w)?'<div class="wkAuthor"><span>模板署名</span><strong>'+esc(w.by)+'</strong></div>':
   '<div class="wkAuthor"><strong>'+esc(w.by)+'</strong><span title="站点下载量">'+ico(Download)+fmt(w.downloads)+'</span><span>'+esc(w.date)+'</span></div>')+
   '<div class="wkPair">'+pics+'</div>'+transfer+status+files+
   (f&&many?'<div class="wkFileName">'+esc(f.name)+'</div>':'')+info+controls+mods+fileInfo+'</div>'+
   (f?'<div class="wkActions">'+(hasSite()?'<label><input type="checkbox" id="wkKeep" '+(keep?'checked':'')+'> 沿用当前落点、朝向与高度</label>':'')+
    (local(w)?'<label><input id="wkSkins" type="checkbox" checked> '+(styled(w)?'保留本版皮肤搭配和变体':'保留原始搭配和皮肤记录')+'</label>':
     cosmetics&&mix?.skins?'<label title="只影响打开编辑和叠加，换材施工版沿用基础建筑"><input id="wkSkins" type="checkbox"> 保留原皮肤与混合材质 · '+fmt(mix.skins)+' 件皮肤</label>':'')+
    '<button class="primary" id="wkOpen">'+ico(FolderOpen)+(many?'打开第 '+f.order+' 份编辑':'打开编辑')+'</button>'+
    '<div><button id="wkAdd" title="按原坐标叠加到当前工程，可撤销">'+ico(CopyPlus)+'叠加到工程</button><button id="wkRaw" title="'+(styled(w)?'保存本版配色和皮肤的 .template':restored(w)?'保存补全外观的 .template':'保存未修改的原始 '+(local(w)?'.template':'JSON'))+'">'+ico(Download)+(restored(w)?'保存副本':'保存原件')+'</button></div>'+
    '<small id="wkHint" role="status">载入示例可撤销 · 作品归原作者所有</small></div>':'')
  if(byId('wkSkins')){
   const hint=byId('wkSourceHint'),initial=hint.textContent
   byId('wkSkins').onchange=e=>{
    hint.textContent=e.target.checked?(styled(w)?'按本版配色与皮肤打开或叠加，保存副本可导出 .template。':restored(w)?'按补全后的搭配打开或叠加，原件保持不变。':'按原模板打开或叠加。未识别的皮肤保留记录，显示原建筑。'+(local(w)?'预览图来自工坊。':'换材施工版仍使用基础建筑。')):initial
   }
   if(local(w))byId('wkSkins').onchange({target:byId('wkSkins')})
  }
  if(many){
   byId('wkFile').value=f.hash
   byId('wkFile').onchange=e=>{state.hash=e.target.value;detail();byId('wkFile')?.focus()}
  }
  if(versions){
   const choose=byId('wkTarget'),message=byId('wkBuildState'),save=byId('wkBuildSave'),edit=byId('wkBuildOpen')
   choose.value=(versions.find(r=>r.target===mix?.level)||versions.find(r=>r.swaps)||versions[0]).id
   const current=()=>versions.find(r=>r.id===choose.value)
   choose.onchange=()=>{
    const r=current()
    message.textContent=labelFor(r)+' · 换材 '+fmt(r.swaps)+' 件'+(r.fresh?' · '+r.fresh+' → '+r.left+' 对':r.ground?' · 接地 '+r.ground+' → '+r.groundLeft+' 对':'')
    message.title=describePlan(r)
    save.textContent=r.fix&&r.fix.mode!=='full'?'下载分段 ZIP':r.fix?'下载调序 JSON':'下载 JSON'
   }
   choose.onchange()
   const actVersion=async editing=>{
    const selected=current()
    try{
     save.disabled=edit.disabled=choose.disabled=true
     const raw=parseTemplate(strFromU8(getBytes(f)))
     if(raw.entries.length!==f.n)throw Error('原件数量不一致')
     const data=await makeEdition(raw,selected,'Wikily-'+w.id+'-'+f.order+'-'+selected.id+'.json')
     if(!dialog.open||!save.isConnected||file()!==f)return
     if(editing){
      open(data.t,token(w,f),keep&&hasSite(),true)
      mark(w);remember();dialog.close()
     }else{
      const a=document.createElement('a')
      a.href=URL.createObjectURL(new Blob([data.content],{type:data.type}));a.download=data.filename;a.click()
      setTimeout(()=>URL.revokeObjectURL(a.href),15000)
      byId('wkHint').textContent='已生成 · '+data.filename
     }
    }catch(e){message.textContent=e.message}
    finally{save.disabled=edit.disabled=choose.disabled=false}
   }
   save.onclick=()=>actVersion(false);edit.onclick=()=>actVersion(true)
  }
  if(byId('wkKeep'))byId('wkKeep').onchange=e=>keep=e.target.checked
 }
 function choose(w){
  if(!w||w.id===state.id)return
  state.id=w.id;state.hash=''
  for(const el of byId('wkGrid').querySelectorAll('[data-choose]'))el.setAttribute('aria-pressed',el.dataset.choose===state.id)
  detail()
 }
 function zoom(){
  const w=val(),f=file(),layer=byId('wkZoom')
  if(!w)return
  layer.innerHTML='<div class="wkLight"><div><strong>'+esc(w.title)+'</strong><button id="wkZoomClose" title="关闭大图 · Esc">'+ico(X)+'</button></div><section>'+
   (w.photo?'<figure><img alt="作者配图" src="'+photo(w)+'"><figcaption>作者配图 · '+esc(w.by)+' <a href="'+esc(w.original)+'" target="_blank" rel="noopener noreferrer">原图 '+ico(ArrowUpRight)+'</a></figcaption></figure>':'')+
   (f?.model?'<figure><img alt="工坊模型" src="'+model(f)+'"><figcaption>工坊模型 · 第 '+f.order+' 份 · '+fmt(f.n)+' 件</figcaption></figure>':'')+'</section></div>'
  layer.hidden=false
  for(const el of [dialog.firstElementChild,dialog.children[1]])el.inert=true
  byId('wkZoomClose').focus()
 }
 function unzoom(){
  const z=byId('wkZoom')
  if(!z||z.hidden)return false
  for(const el of [dialog.firstElementChild,dialog.children[1]])el.inert=false
  z.hidden=true;z.replaceChildren();dialog.querySelector('[data-zoom]')?.focus()
  return true
 }
 let request=0
 async function act(what){
  const w=val(),f=file()
  if(!w||!f)return
  const current=++request
  const valid=()=>current===request&&dialog.open&&w===val()&&file()===f
  try{
   const binary=what==='wkRaw'&&local(w)
   let native
   if(globalThis.arkAssets){
    native=await globalThis.arkAssets.binary(binary?'group-native-'+f.native:'wk-original-'+f.hash)
    if(!valid())return
   }
   const bytes=binary?native??toBytes(byId('group-native-'+f.native).textContent):getBytes(f)
   if(what==='wkRaw'){
    const a=document.createElement('a')
    a.href=URL.createObjectURL(new Blob([bytes],{type:binary?'application/octet-stream':'application/json'}));a.download=rawName(w,f);a.click()
    setTimeout(()=>URL.revokeObjectURL(a.href),15000)
    byId('wkHint').textContent='已请求保存 · '+rawName(w,f)
    return
   }
   const parsed=parseTemplate(strFromU8(bytes))
   if(parsed.entries.length!==f.n)throw Error('原件计数校验失败')
   const original=!!byId('wkSkins')?.checked
   if(prepare){
    await prepare(parsed,original)
    if(!valid())return
   }
   if(what==='wkAdd')append(parsed,original)
   else open(parsed,token(w,f),keep&&hasSite(),original,original)
   mark(w);remember();dialog.close()
  }catch(e){
   byId('wkHint').textContent=e.message
   byId('wkHint').classList.add('bad')
  }
 }
 dialog.onclick=e=>{
  if(e.target.id==='wkZoom'){unzoom();return}
  const el=e.target.closest('button')
  if(!el)return
  const d=el.dataset
  if(el.id==='wkZoomClose')return unzoom()
  if(el.id==='wkClose'){remember();dialog.close();return}
  if(d.zoom!==undefined)return zoom()
  if(d.reset!==undefined)return reset()
  if(d.related)return reset(d.related)
  if(d.quick!==undefined){
   const n=Number(d.quick),w=index.get(String(presets[n].slug))
   if(w)mark(w)
   remember();dialog.close();quick(n);return
  }
  if(d.star){
   if(stars.has(d.star))stars.delete(d.star)
   else stars.add(d.star)
   saveState()
   if(state.kind==='star'){remember();filter();renderPage()}
   else{
    for(const b of dialog.querySelectorAll('[data-star="'+d.star+'"]')){
     b.setAttribute('aria-pressed',stars.has(d.star))
     b.title=stars.has(d.star)?'取消收藏':'收藏作品'
     b.setAttribute('aria-label',b.title)
    }
    folders()
   }
   return
  }
  if(d.choose)return choose(index.get(d.choose))
  if(d.part){state.hash=val().files[Number(d.part)-1].hash;detail();return}
  if(d.page){state.page=Number(d.page);state.top=0;renderPage();return}
  if(localKinds.includes(d.kind))return reset('',d.kind)
  if(d.kind!==undefined){state.kind=d.kind;refilter();return}
  if(d.mode!==undefined){state.mode=d.mode;refilter();return}
  if(d.image!==undefined){remember();state.model=d.image==='model';filter();renderPage();return}
  if(['wkAdd','wkOpen','wkRaw'].includes(el.id))act(el.id)
 }
 dialog.ondblclick=e=>{if(e.target.closest('[data-choose],.wkFocusCard[data-part]'))act('wkOpen')}
 dialog.oncancel=e=>{if(unzoom())e.preventDefault();else remember()}
 dialog.onclose=()=>{if(!dialog.open){dialog.replaceChildren();loaded=false}}
 dialog.onkeydown=e=>{
  if(!byId('wkZoom').hidden)return
  const target=e.target.tagName
  if(e.key==='/'&&target!=='INPUT'){e.preventDefault();byId('wkSearch').focus();return}
  if(e.key==='Enter'&&e.target.id==='wkSearch'&&!e.isComposing){e.preventDefault();if(results.length===1)act('wkOpen');else byId('wkGrid').focus();return}
  if(/INPUT|SELECT/.test(target))return
  if(!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key)||results.length<2)return
  e.preventDefault()
  const columns=getComputedStyle(byId('wkGrid')).gridTemplateColumns.split(' ').length
  const n=results.indexOf(val())+({ArrowLeft:-1,ArrowRight:1,ArrowUp:-columns,ArrowDown:columns})[e.key]
  if(!results[n])return
  if(Math.floor(n/pageSize)+1!==state.page){state.page=Math.floor(n/pageSize)+1;state.id=results[n].id;state.top=0;renderPage()}
  else choose(results[n])
  const b=dialog.querySelector('[data-choose="'+state.id+'"]')
  b.focus({preventScroll:true});b.scrollIntoView({block:'nearest'})
 }
 function show(){
  if(dialog.open)return
  refreshState()
  try{
   const cache=readStored(sessionStorage,key)
   for(const k in state)if(typeof cache[k]===typeof state[k])state[k]=cache[k]
  }catch{}
  keep=!!hasSite()
  shell();loaded=true;dialog.showModal();filter();renderPage()
  byId('wkSearch').focus({preventScroll:true});byId('wkSearch').select()
 }
 return {show,lookup,photo,total:totals.total}
}
