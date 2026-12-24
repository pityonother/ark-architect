import {View} from '../src/view.js'
import {Appearances} from '../skins/render.js'
import {palette} from '../paint/paint.js'
import {parseTemplate,stringifyTemplate} from '../exchange/exchange.js'
import {encodeNative} from '../exchange/writer.js'
import {styles} from './styles.js'
import {copy,drafts} from './session.js'

const desktop=globalThis.arkAssets
const $=name=>document.getElementById('at'+name)
const frame=()=>new Promise(resolve=>requestAnimationFrame(resolve))
const dyes=new Map(palette.map(c=>[c.id,c]))
const nameOf=id=>id?'#'+id+' '+(dyes.get(id)?.zh?.replace(/染色$/,'')||'未知'):'原色'
const chip=id=>'<i style="--color:'+(dyes.get(id)?.hex||'transparent')+'" class="'+(id?'':'plain')+'" title="'+nameOf(id)+'"></i>'
const count=rows=>new Set(rows.map(r=>r.i)).size
function fill(select,items,value){
 select.replaceChildren(...items.map(([key,label])=>new Option(label,key)))
 if(items.some(([k])=>k===value))select.value=value
 select.disabled=!items.length
}
function save(bytes,name,json){
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([bytes],{type:json?'application/json':'application/octet-stream'}))
 a.download=name.replace(/[\\/:*?"<>|]/g,'-')+(json?'.json':'.template')
 a.click()
 setTimeout(()=>URL.revokeObjectURL(a.href),30000)
}

const markup=`
<div class="atBar">
 <div class="atBrand"><b>外观设计工作台</b><small>ARK ARCHITECT　/　ATELIER</small></div>
 <div class="atSwitch"><button id="atProject">当前工程</button><button id="atDemo">风车木屋 · 示例</button></div>
 <div id="atFile"></div>
 <select id="atFace" aria-label="机位"><option value="front">主立面</option><option value="iso">斜俯视</option><option value="back">背立面</option><option value="side">侧立面</option></select>
 <select id="atLight" aria-label="光照"><option value="studio">展厅</option><option value="day">日光</option><option value="night">夜景</option></select>
 <button id="atClose" title="关闭工作台，未应用的调整暂存在本次会话内" aria-label="关闭">×</button>
</div>
<div class="atBody">
 <div class="atStage">
  <canvas id="atCanvas" aria-label="可旋转的实时外观预览"></canvas>
  <div id="atCards"></div>
  <div class="atOverlay" id="atTools" hidden><button id="atBack">‹　方案对比</button><button id="atFrame">重置视角</button><button id="atCompare">查看原件</button></div>
  <div id="atTip" hidden>单击选构件　·　Shift 多选　·　拖动旋转　·　滚轮缩放</div>
  <div id="atBusy" role="status"></div>
 </div>
 <div class="atDock">
  <div id="atScroll">
   <div id="atOverview">
    <button id="atBase" title="以原件为起点调色"><span>原始外观</span></button>
    <div class="atLine"><b id="atTitle"></b><small id="atNo"></small></div>
    <div id="atDesc"></div>
    <div id="atStrip"></div>
    <div class="atMetrics" id="atCounts"></div>
    <div id="atInfo"></div>
    <button id="atEdit" class="primary">进入调色与换肤　›</button>
   </div>
   <div id="atAdjust" hidden>
    <div class="atLine"><b id="atSelected"></b><button id="atUndo" title="撤销 Ctrl+Z">撤销</button><button id="atRedo" title="重做 Ctrl+Y">重做</button><button id="atReset">还原</button></div>
    <div class="atSwitch"><button data-scope="role">按部位</button><button data-scope="pick">选中构件</button><button data-scope="dye">按原色</button></div>
    <div id="atPiece" hidden>
     <div id="atPieceName"></div>
     <div class="atLine"><button id="atSame">选同款</button><button id="atLook">皮肤与变体</button><button id="atClear">取消选择</button></div>
    </div>
    <small id="atDyeHelp" hidden>按进入时的颜色分组，连续试色不影响其他组。再次点「按原色」可重新分组。</small>
    <select id="atRole" aria-label="调色目标"></select>
    <div class="atLine"><span id="atTarget"></span><div id="atCurrent"></div></div>
    <div class="atLine"><small>方案色</small><div id="atColors"></div><button id="atNone">清除染色</button></div>
    <div class="atRule"></div>
    <div class="atLine"><b>方舟染料</b><input type="search" id="atSearch" placeholder="搜色名 / 编号" aria-label="搜索染料"></div>
    <div id="atDyes"></div>
    <div id="atColorName"></div>
   </div>
  </div>
  <div class="atActions">
   <div id="atStatus" role="status"></div>
   <div class="atLine"><button id="atNative">导出 .template</button><button id="atJson">导出 JSON</button></div>
   <button class="primary" id="atCommit">应用到工程</button>
  </div>
 </div>
</div>`


export class Workbench{
 constructor(app){
  this.app=app;this.run=0
  const d=this.dialog=document.createElement('dialog')
  d.id='atelier';d.ariaLabel='外观设计工作台';d.innerHTML=markup
  document.body.append(d)
  const on=(id,f)=>$(id).onclick=f
  on('Project',()=>this.start(false))
  on('Demo',()=>this.start(true))
  on('Close',()=>d.close())
  d.onclose=()=>{
   this.run++
   if(this.v){
    this.v.clear(this.v.group)
    this.v.clear(this.v.skinSelection)
    this.v.rows=[]
    this.v.appearances.fx?.clear()
   }
  }
  on('Edit',()=>this.edit())
  on('Base',()=>this.edit('custom'))
  on('Back',()=>this.gallery())
  on('Frame',()=>this.fit())
  on('Compare',()=>this.showSource(!this.original))
  on('Native',()=>this.export(false))
  on('Json',()=>this.export(true))
  on('Commit',()=>{
   const next=copy(this.draft.t)
   d.close()
   this.app.commit(next,this.demo)
  })
  on('Undo',()=>this.travel(false))
  on('Redo',()=>this.travel(true))
  on('Reset',()=>{if(this.draft.reset())this.changed('本方案已还原，可撤销')})
  on('Clear',()=>{this.ids.clear();this.scope='role';this.focus()})
  on('Look',()=>this.app.studio.open(null,true))
  on('Same',()=>this.similar())
  on('None',()=>this.paint(0))
  for(const b of d.querySelectorAll('[data-scope]'))b.onclick=()=>{
   this.scope=b.dataset.scope
   if(this.scope==='dye')this.draft.groupDyes()
   this.focus()
  }
  $('Role').onchange=()=>{
   if(this.scope==='dye')this.from=Number($('Role').value)
   else this.role=$('Role').value
   this.targets()
  }
  $('Search').oninput=()=>this.dyeGrid()
  $('Face').onchange=$('Light').onchange=()=>{
   if(!this.session)return
   if(this.editing)this.preview(true)
   else this.gallery()
  }
  d.onkeydown=e=>{
   if(!this.editing||!e.ctrlKey||e.target.tagName==='INPUT'||!this.ready)return
   if(['z','y'].includes(e.key.toLowerCase())){
    e.preventDefault();this.travel(e.shiftKey||e.key.toLowerCase()==='y')
   }
  }
  let start=null
  $('Canvas').addEventListener('pointerdown',e=>{start=[e.clientX,e.clientY]})
  $('Canvas').addEventListener('pointerup',e=>{
   if(!this.editing||!this.ready||this.original||e.button!==0||!start||
      Math.hypot(e.clientX-start[0],e.clientY-start[1])>4)return
   const i=this.v.hit(e).result?.i
   if(i!=null&&this.session.locked.has(i))return this.note('底图构件已锁定')
   if(!e.shiftKey)this.ids.clear()
   if(i!=null){
    if(this.ids.has(i))this.ids.delete(i)
    else this.ids.add(i)
   }
   this.scope=this.ids.size?'pick':'role'
   this.role=null;this.focus()
  })
 }
 get editing(){return this.dialog.open&&this.dialog.dataset.mode==='edit'}
 get draft(){return this.session.sheets.get(this.session.id)}
 get lib(){return this.app.skins.lib}
 note(text){$('Status').textContent=text}
 busy(text){
  this.ready=!text
  this.dialog.dataset.ready=String(this.ready)
  $('Busy').textContent=text
  $('Busy').hidden=this.ready
  for(const id of ['Edit','Commit','Native','Json','Base','Compare','Frame','Face','Light'])$(id).disabled=!this.ready
  $('Adjust').inert=!this.ready||this.original
  $('Cards').inert=!this.ready
  if(this.original)for(const id of ['Commit','Native','Json'])$(id).disabled=true
 }
 mode(edit){
  this.dialog.dataset.mode=edit?'edit':'compare'
  $('Overview').hidden=$('Cards').hidden=edit
  $('Adjust').hidden=$('Tip').hidden=$('Tools').hidden=!edit
  $('Scroll').scrollTop=0
  this.original=false
  $('Compare').classList.remove('on')
  $('Compare').textContent='查看原件'
 }
 open(){
  const {t,locked,picked}=this.app.source()
  const key=stringifyTemplate(t)+JSON.stringify([...locked])
  if(this.projectKey!==key){this.projectKey=key;this.project=null}
  this.input={t,locked,picked}
  $('Project').disabled=!t.entries.length
  $('Demo').hidden=!desktop
  this.dialog.showModal()
  this.start(!!desktop&&(!t.entries.length||this.lastDemo&&key===this.lastProject))
  this.lastProject=key
 }
 async sample(){
  await desktop.warm(['wk-index'])
  const item=desktop.json('wk-index').items.find(w=>w.collection==='changqing'&&w.title==='风车—1')
  if(!item)throw Error('本机资源库缺少风车木屋原件，请使用当前工程')
  const key='wk-original-'+item.files[0].hash
  await desktop.warm([key])
  return parseTemplate(new TextDecoder().decode(desktop.decode(key)))
 }
 async start(demo){
  const token=++this.run
  this.demo=this.lastDemo=demo
  this.session=null;this.mode(false)
  $('Demo').classList.toggle('on',demo)
  $('Project').classList.toggle('on',!demo)
  $('File').textContent=''
  $('Cards').replaceChildren();$('Base').querySelector('img')?.remove()
  $('Overview').hidden=true
  this.busy('正在载入本机皮肤与建筑…')
  this.note('方案独立保存于本次会话，原件不变')
  try{
   await desktop?.warm(['skin-catalog'])
   if(token!==this.run)return
   const key=demo?'windmill':'project'
   if(!this[key]){
    const base=demo?await this.sample():copy(this.input.t)
    if(token!==this.run)return
    const locked=demo?new Set():this.input.locked
    this[key]={base,locked,sheets:drafts(base,this.lib,locked),id:styles[0].id}
   }
   const s=this.session=this[key]
   this.ids=new Set(demo?[]:this.input.picked.filter(i=>!s.locked.has(i)))
   this.wind=demo||s.base.name.includes('风车')
   $('File').textContent=(demo?'风车木屋':s.base.name)+'　·　'+s.base.entries.length+' 件'
   $('Face').value=this.wind?'front':'iso'
   if(!this.v){
    const main=this.app.view,v=this.v=new View($('Canvas'),main.data,main.bin)
    v.appearances=new Appearances(v)
    v.appearances.index=this.lib
    v.grid.visible=false
    v.r.setPixelRatio(1)
   }
   this.gallery()
  }catch(e){this.failure(e,token)}
 }
 failure(e,token){
  if(token!==this.run)return
  console.error(e)
  this.busy('预览中断，请重新选择工程')
  this.note(e.message)
 }
 fit(){
  const dir=({front:[1,.18,.12],iso:[.96,.64,this.wind?.72:1.3],side:[.12,.21,1],back:[-1,.2,-.16]})[$('Face').value]
  this.v.frameView('iso',null,dir,this.wind?1.07:1.13)
 }
 async render(t,token,fit=false){
  const v=this.v
  await desktop?.prepare(t,null,true)
  if(token!==this.run)return false
  v.surfaces.lighting($('Light').value)
  v.measure()
  v.rebuild(t.entries,new Set(),()=>true)
  v.highlight(new Set())
  if(fit)this.fit()
  const until=performance.now()+30000
  do{
   await frame()
   if(token!==this.run)return false
  }while(v.surfaces.pending>0&&performance.now()<until)
  v.render()
  return true
 }
 async gallery(){
  const s=this.session,token=++this.run
  this.mode(false)
  const key=$('Light').value+'-'+$('Face').value+'-'+$('Canvas').clientWidth+'-'+$('Canvas').clientHeight
  $('Cards').replaceChildren()
  $('Base').querySelector('img')?.remove()
  for(const style of styles){
   const item=s.sheets.get(style.id),card=document.createElement('button')
   card.dataset.style=style.id
   card.innerHTML='<div class="atImage"></div><div class="atLabel"><b>'+style.title+
    '</b>'+(item.past.length?'<small>已调整</small>':'')+'<span>'+style.swatches.map(chip).join('')+'</span></div>'
   card.onclick=()=>this.select(style.id)
   card.ondblclick=()=>this.edit(style.id)
   $('Cards').append(card)
  }
  this.select(s.id==='custom'?styles[0].id:s.id)
  this.busy('准备同机位对比…')
  try{
   const list=[s,...styles.map(x=>s.sheets.get(x.id))]
   for(const [i,item] of list.entries()){
    this.busy('生成对比图　'+(i+1)+' / 5　·　'+(item.style?.title||'原始外观'))
    const target=i?$('Cards').children[i-1].firstChild:$('Base')
    if(i===0||item.key!==key||!item.image){
     if(!await this.render(i?item.t:s.base,token,i===0))return
     item.image=$('Canvas').toDataURL('image/webp',.93)
     item.key=key
    }
    const image=new Image()
    image.alt=item.style?.title||'原始外观'
    image.src=item.image;target.prepend(image)
   }
   this.busy('')
   this.note(this.message())
  }catch(e){this.failure(e,token)}
 }
 message(){
  const v=this.v
  if(v.surfaces.failures||v.appearances.failures||v.surfaces.pending)return '部分材质未就绪，预览可能有差异'
  if(this.session.locked.size)return '整栋导出含 '+this.session.locked.size+' 件锁定底图，可在主工程另选范围'
  if(this.draft.t.entries.length>2000)return '超过 2,000 件，应用到工程后可分段导出'
  return '只修改副本，保留原件与建造顺序'
 }
 select(id){
  this.session.id=id
  const {style,stats,past}=this.draft
  for(const card of $('Cards').children)card.setAttribute('aria-pressed',String(card.dataset.style===id))
  $('Title').textContent=style.title
  $('No').textContent='0'+(styles.indexOf(style)+1)+' / 04'
  $('Desc').textContent=past.length?'已保留你的调整。下列色板为方案初始用色。':style.description
  $('Strip').innerHTML=style.swatches.map(chip).join('')
  $('Counts').innerHTML=[['皮肤 / 变体',stats.looks],['染色',stats.paint],['未变',this.session.base.entries.length-stats.changed]]
   .map(([label,n])=>'<div><b>'+n+'</b>'+label+'</div>').join('')
  $('Info').textContent=stats.changed?'皮肤与染色可作用于同一件。点击原始外观可从副本开始设计。':'未找到可自动调整的区域，可进入编辑手动选择皮肤。'
 }
 edit(id=this.session.id){
  this.session.id=id
  this.mode(true)
  this.scope=this.ids.size?'pick':'role';this.role='屋瓦';this.from=null
  $('Search').value=''
  $('Selected').textContent=this.draft.style.title
  this.preview(true)
 }
 async preview(fit=false,message=''){
  const token=++this.run
  this.busy('正在准备实时预览…')
  try{
   if(!await this.render(this.original?this.session.base:this.draft.t,token,fit))return
   this.busy('')
   if(!this.original)this.focus()
   this.note(this.original?'正在查看原件，点击返回方案后继续调整':message||this.message())
  }catch(e){this.failure(e,token)}
 }
 showSource(show){
  this.original=show
  $('Compare').classList.toggle('on',show)
  $('Compare').textContent=show?'返回方案':'查看原件'
  this.preview()
 }

 selection(){
  return [...this.ids].map(i=>this.draft.t.entries[i])
 }
 similar(){
  const lib=this.lib,first=this.selection()[0]
  if(!first)return
  const a=lib.resolve(first),s=this.session
  this.ids.clear()
  this.draft.t.entries.forEach((e,i)=>{
   if(!s.locked.has(i)&&(a?lib.resolve(e)===a:
    e.structure===first.structure&&e.skin===first.skin&&e.skinId===first.skinId&&e.skinVariant===first.skinVariant))this.ids.add(i)
  })
  this.focus()
 }
 focus(){
  const s=this.scope,pick=s==='pick',d=this.draft,lib=this.lib
  this.v.highlight(pick?this.ids:new Set())
  $('Undo').disabled=$('Reset').disabled=!d.past.length
  $('Redo').disabled=!d.future.length
  for(const b of this.dialog.querySelectorAll('[data-scope]'))b.classList.toggle('on',b.dataset.scope===s)
  $('Piece').hidden=!pick
  $('DyeHelp').hidden=s!=='dye'
  if(pick){
   const first=this.selection()[0],a=first&&lib.resolve(first)
   $('PieceName').textContent=first?this.ids.size+' 件 · '+(a?lib.meta(a.group).name+' · VRT '+a.n:
    lib.db[first.structure]?.name||lib.tag(first)||'未记录外观'):'请在左侧单击构件，按住 Shift 多选'
   $('Same').disabled=!first
   $('Look').disabled=!first||this.selection().every(e=>lib.protected(e))
  }
  const rows=pick?d.regions.filter(r=>this.ids.has(r.i)):d.regions
  const groups=new Map()
  for(const r of rows){
   const key=s==='dye'?d.groupOf(r):pick?'slot'+r.slot:r.role
   if(!groups.has(key))groups.set(key,[])
   groups.get(key).push(r)
  }
  const options=[]
  if(pick&&rows.length)options.push(['*','选中构件 · 全部可染区域'])
  for(const [k,group]of groups){
   const label=s==='dye'?nameOf(k):pick?'区域 '+(group[0].slot+1)+' · '+[...new Set(group.map(r=>r.role))].join(' / '):k
   options.push([String(k),label+'　·　'+count(group)+' 件'])
  }
  fill($('Role'),options,s==='dye'?String(this.from):this.role)
  if(s==='dye')this.from=Number($('Role').value)
  else this.role=$('Role').value
  this.targets()
 }
 targets(){
  this.rows=this.draft.targets(this.scope,this.ids,this.role,this.from)
  const ids=[...new Set(this.rows.map(r=>r.dye))]
  $('Target').textContent=this.rows.length?'将修改 '+count(this.rows)+' 件 / '+this.rows.length+' 区':'没有可染区域'
  $('Current').innerHTML=ids.slice(0,6).map(chip).join('')+(ids.length>6?' +'+(ids.length-6):'')
  $('Current').title=ids.map(nameOf).join('、')
  this.current=ids.length===1?ids[0]:null
  $('None').disabled=!this.rows.length
  const strip=$('Colors')
  strip.replaceChildren(...[...new Set(this.draft.style.swatches)].map(id=>this.swatch(id)))
  strip.parentElement.firstElementChild.hidden=!strip.children.length
  this.dyeGrid()
 }
 swatch(id){
  const b=document.createElement('button')
  const name=nameOf(id)+' · '+dyes.get(id).name
  b.type='button';b.title=name;b.ariaLabel=name;b.dataset.dye=String(id)
  b.setAttribute('aria-pressed',String(this.current===id))
  b.innerHTML=chip(id)
  b.disabled=!this.rows.length
  b.onmouseenter=b.onfocus=()=>{$('ColorName').textContent=name}
  b.onclick=()=>this.paint(id)
  return b
 }
 dyeGrid(){
  const q=$('Search').value.trim().toLowerCase().replace(/^#/,'')
  const colors=palette.filter(c=>c.id&&(!q||String(c.id)===q||(c.zh+c.name).toLowerCase().includes(q)))
  $('Dyes').replaceChildren(...colors.map(c=>this.swatch(c.id)))
  $('ColorName').textContent=!colors.length?'未找到染料':this.current!=null?'当前用色　'+nameOf(this.current):colors.length+' 种染料　·　悬停查看色名与编号'
 }
 paint(id){
  if(!this.ready||this.original||!this.rows.length)return
  const n=this.draft.paint(this.rows,id)
  if(!n)return this.note('所选区域已经使用该颜色')
  this.changed('已调整 '+n+' 件　·　'+nameOf(id))
 }
 changeLook(a){
  if(!this.ready||this.original)return
  const n=this.draft.changeLook(this.ids,a)
  if(!n)return this.note('未更改。请选同类型变体，跨系列参数与温室受保护')
  this.changed('已换肤 '+n+' 件，保留 '+(this.ids.size-n)+' 件　·　VRT '+a.n)
 }
 travel(redo){
  if(this.original||!this.ready)return
  if(this.draft.travel(redo))this.changed(redo?'已重做':'已撤销')
 }
 changed(message){
  this.preview(false,message)
 }
 export(json){
  try{
   const t=this.draft.t
   if(!json&&t.entries.length>2000)throw Error('超过 2,000 件，请应用到工程后分段导出')
   save(json?stringifyTemplate(t):encodeNative(t),t.name,json)
   this.note('已发起 '+(json?'JSON':'.template')+' 导出 · '+t.entries.length+' 件')
  }catch(e){this.note(e.message)}
 }
}
