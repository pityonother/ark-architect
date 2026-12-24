import {Stage} from './render.js'
import {boxTags,boxName,sizes} from './library.js'
const $=id=>document.getElementById('skin'+id)
const h=(id,s)=>$(id).innerHTML=s
const text=(id,s)=>$(id).textContent=s
const on=(id,fn)=>$(id).onclick=fn
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const opt=(x,s)=>'<option value="'+esc(x)+'">'+esc(s)+'</option>'
const active=(id,v)=>{$(id).classList.toggle('on',!!v);$(id).setAttribute('aria-pressed',String(!!v))}
const fmt=x=>x.toLocaleString('zh-CN')
const limit=36
const storeKey='ark-architect:skin-favorites:1'
const next=()=>new Promise(requestAnimationFrame)
// The opening shelf mixes several sources so lights, planting and sculpture
// are easy to compare without scrolling through an entire alphabet first.
const feature=[/Wolf Pup/i,/Harp Lamp Post/i,/Dodo Sculpture/i,/Wall Hexagons 2/i,/Madagascar Dragon/i,/Crystal Court/i,/AtlasStatue/i,/^Gargoyle 02 /i,/Computer/i,/Chinese_structure_skin/i,/Spruce 01/i,/Cryo Tub/i,/Statues - Cupid 1/i,/Tree 5/i,/Crystal 2/i,/Sea Turtle/i,/Globe Chandelier/i,/Gargoyle 03/i,/Long Royal Tied/i,/tiki guy 3/i,/Flower Vase 1/i,/tek light tek light/i,/Keyboard/i,/Lamp Chandelier/i]
const hotBuild=['Wall','Floor_Square','Ceiling_Square','Pillar','Railing','Door_Single','Roof','Wall_Window','Ramp']
const cats=['雕塑','绿植','灯光','庭院','家具','墙饰','设备','餐饮','标牌','摆件','墙柱','楼板']
export class Studio{
 constructor(assets,app){
  this.assets=assets;this.app=app;this.decor=true;this.page=0
  this.favs=new Set();this.pending=[];this.session=0
  try{const data=JSON.parse(localStorage.getItem(storeKey));if(Array.isArray(data))this.favs=new Set(data)}catch{}
  on('Open',()=>this.open())
  on('Exit',()=>$('Dialog').close())
  $('Dialog').addEventListener('close',()=>{this.session++;this.pending=[];this.stage?.clear();this.observer?.disconnect()})
  on('Decor',()=>this.switch(true));on('Build',()=>this.switch(false))
  on('Starred',()=>{this.starred=!this.starred;this.filter()})
  on('Previous',()=>{if(this.page>0){this.page--;this.cards(true)}})
  on('Next',()=>{if((this.page+1)*limit<this.filtered.length){this.page++;this.cards(true)}})
  $('Search').oninput=()=>this.filter()
  $('Pack').onchange=()=>{this.category='';this.filter()}
  $('Filter').onchange=()=>this.filter()
  on('Host',()=>{this.overlay=!this.overlay;this.preview()})
  on('Night',()=>{
   this.night=!this.night;this.stage.night(this.night)
   $('Scene').classList.toggle('night',this.night)
   text('Night',this.night?'日光':'夜景')
   active('Night',this.night)
  })
  on('Reset',()=>this.stage.fit())
  $('Dialog').onkeydown=e=>{
   if(e.target.matches('input,select,textarea'))return
   if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();this.step(e.key==='ArrowLeft'?-1:1)}
  }
 }
 get lib(){return this.assets.lib}
 get selection(){return this.selected||[]}
 get groups(){return this.decor?this.decorGroups:this.lib.structures}
 get current(){return this.choice}
 favor(g){return this.favs.has(this.lib.meta(g).uid)}
 toggle(g){
  const uid=this.lib.meta(g).uid
  if(this.favs.has(uid))this.favs.delete(uid);else this.favs.add(uid)
  try{localStorage.setItem(storeKey,JSON.stringify([...this.favs]))}catch{}
  if(this.starred)this.filter()
  else{this.stars();this.mark();this.details()}
 }
 stars(){text('Starred',(this.starred?'★ ':'☆ ')+'收藏'+(this.favs.size?' '+this.favs.size:''));active('Starred',this.starred)}
 setup(){
  if(this.stage)return
  const lib=this.lib
  this.stage=new Stage(this.assets,$('Viewer'))
  this.small=new Stage(this.assets)
  this.observer=new IntersectionObserver(entries=>{
   for(const q of entries)if(q.isIntersecting){this.observer.unobserve(q.target);this.pending.push(q.target)}
   this.paint()
  },{root:$('Results'),rootMargin:'120px'})
  const promoted=[]
  for(const pattern of feature){
   const g=lib.boxes.find(g=>pattern.test(lib.meta(g).source)&&!promoted.includes(g))
   if(g)promoted.push(g)
  }
  this.decorGroups=[...promoted,...lib.boxes.filter(g=>!promoted.includes(g))]
  this.families=new Map()
  for(const g of [...lib.boxes,...lib.structures]){
   const first=g.first,key=first.s+'|'+(first.decor?'box':first.family)
   if(!this.families.has(key))this.families.set(key,[])
   const list=this.families.get(key)
   g.family=list;list.push(g)
  }
  const st=lib.cat.stats
  const registered=lib.looks.filter(a=>!lib.sets[a.s].builtin)
  const n=new Set(registered.map(a=>a.s)).size
  text('Count',st.active+' 款皮肤 · '+new Set(registered.map(a=>lib.sets[a.s].plugin)).size+' 个模组'+(st.active>n?' + DevKit':''))
  $('Count').title='本机 '+st.installed+' 个模组目录，其中 '+st.plugins+' 个登记了 '+st.registered+' 款建筑皮肤。可预览 '+n+' 款模组皮肤和 '+(st.active-n)+' 款 DevKit 皮肤。'
 }
 async paint(){
  if(this.busy)return
  this.busy=true
  try{
   while(this.pending.length){
    const tile=this.pending.shift()
    if(!tile.isConnected||!$('Dialog').open)continue
    const a=this.lib.looks[+tile.dataset.thumb]
    try{
     const src=await this.small.image(a)
     if(src&&tile.isConnected){tile.src=src;tile.classList.add('loaded')}
    }catch(err){
     tile.replaceWith(document.createTextNode('模型加载失败'));console.error(err)
    }
    if(this.pending.length)await next()
   }
  }finally{this.busy=false}
 }
 async open(seed=null,selectionFirst=false){
  const dlg=$('Dialog')
  if(dlg.open)return
  this.selected=this.app.selection()
  dlg.showModal()
  try{
   if(globalThis.arkAssets&&!this.assets.index){
    await globalThis.arkAssets.warm(['skin-catalog'])
    if(!dlg.open)return
   }
   this.setup()
   const first=this.selection[0],picked=seed||this.lib.resolve(first)
   const boxed=this.lib.box(first)
   this.starred=false
   this.prefer=boxed?this.lib.tag(first):''
   const decor=picked?picked.decor:!selectionFirst||!first||boxed
   this.switch(decor,picked||undefined,selectionFirst)
   $('Search').focus({preventScroll:true})
  }catch(e){dlg.close();this.app.toast(e.message);console.error(e)}
 }
 switch(decor,focus,selectionFirst=false){
  this.decor=decor
  this.category='';this.series=null;this.overlay=false
  active('Decor',decor);active('Build',!decor)
  $('Search').value=''
  const packs=new Map(),fields=new Map()
  for(const g of this.groups){
   const a=g.first,s=this.lib.sets[a.s]
   packs.set(s.plugin,s.pack)
   if(!decor){
    const host=this.lib.db[this.lib.paths(a)[0]]
    fields.set(a.tag,a.readOnly?'自定义分件':host?.zh?.replace(/^(石制|泰克|金属|茅草|木制|黏土)/,'')||a.tag)
   }
  }
  const options=map=>[...map].sort((a,b)=>a[1].localeCompare(b[1],'zh-CN')).map(([k,name])=>opt(k,name)).join('')
  h('Pack',opt('','全部模组')+options(packs))
  const first=this.selection[0],tag=this.lib.tag(first)
  const canFilter=!decor&&first&&!this.lib.box(first)&&this.lib.byTag.has(tag.toLowerCase())&&!this.lib.protected(first)
  h('Filter',decor?opt('','自动匹配箱型')+boxTags.map((x,i)=>opt(x,sizes[i]+'装饰箱')).join(''):
   opt('','全部构件')+(canFilter?opt('*','适配所选 · '+(this.lib.db[first.structure]?.zh||tag)):'')+options(fields))
  if(canFilter&&(!focus||this.lib.can(focus,first)))$('Filter').value='*'
  if(decor&&selectionFirst&&this.prefer&&!focus)$('Filter').value=''
  this.filter(focus)
 }
 representative(g){
  const preferred=$('Filter').value||this.prefer
  return g.choices.find(a=>a.tag===preferred)||g.first
 }
 filter(focus){
  const terms=$('Search').value.toLowerCase().trim().split(/\s+/).filter(Boolean)
  const pack=$('Pack').value,tag=$('Filter').value
  const list=(this.series||this.groups).filter(g=>{
   if(this.starred&&!this.favor(g))return false
   if(pack&&this.lib.sets[g.first.s].plugin!==pack)return false
   if(tag==='*'?!this.selection.some(e=>this.lib.can(g.first,e)):tag&&!g.choices.some(a=>a.tag===tag))return false
   return !terms.length||terms.every(x=>this.lib.meta(g).search.includes(x))
  })
  if(!this.decor&&!tag&&!this.series){
   const score=a=>{const v=hotBuild.indexOf(a.first.tag);return v<0?999:v}
   list.sort((a,b)=>score(a)-score(b))
  }
  this.stars()
  const chips=this.decor?cats.filter(c=>list.some(g=>this.lib.meta(g).category===c)):hotBuild.filter(k=>list.some(g=>g.first.tag===k))
  if(!chips.includes(this.category))this.category=''
  const tagNames=['墙体','地基','天花板','柱子','栏杆','门','屋顶','窗墙','斜坡']
  h('Chips',['',...chips].map(k=>'<button data-group="'+esc(k)+'" class="'+(k===this.category?'on':'')+'">'+esc(k?(this.decor?k:tagNames[hotBuild.indexOf(k)]):'全部')+'</button>').join(''))
  $('Chips').querySelectorAll('button').forEach(b=>b.onclick=()=>{this.category=b.dataset.group;this.filter()})
  if(this.series){
   $('Chips').insertAdjacentHTML('afterbegin','<button id="skinSeriesExit" class="on">退出系列 ×</button>')
   on('SeriesExit',()=>this.switch(this.decor,this.choice))
  }
  this.filtered=this.category?list.filter(g=>(this.decor?this.lib.meta(g).category:g.first.tag)===this.category):list
  const index=focus?this.filtered.indexOf(focus.group):-1
  this.page=Math.max(0,Math.floor(index/limit))
  this.cards(true,index>=0?focus:null)
 }
 cards(select=false,focus){
  const list=this.filtered,start=this.page*limit,cards=list.slice(start,start+limit)
  this.observer.disconnect();this.pending=[]
  const f=$('Results')
  const counter=this.decor?' 个装饰造型':' 个构件外观'
  text('Total',fmt(list.length)+counter)
  text('Page',(cards.length?this.page+1:0)+' / '+Math.ceil(list.length/limit))
  $('Previous').disabled=!start;$('Next').disabled=start+cards.length>=list.length
  if(!cards.length){
   h('Results','<div class="skinEmpty"><strong>'+(this.starred?'这里还没有匹配的收藏':'没有匹配的外观')+'</strong><p>试试切换模组或清空筛选条件。</p><button id="skinClear">查看全部</button></div>')
   on('Clear',()=>{this.starred=false;this.switch(this.decor)})
   this.choice=null;this.stage.clear();this.rerenderEmpty();return
  }
  $('Scene').style.visibility=''
  h('Results',cards.map(g=>{
   const a=this.representative(g),s=this.lib.sets[a.s],meta=this.lib.meta(g)
   const name=this.decor?meta.name:meta.host+' · '+meta.name
   const sub=this.decor?(g.choices.length===3?'小 / 中 / 大':g.choices.map(d=>boxName(d.tag)[0]).join(' / ')):s.title
   const label=this.decor?s.title:s.pack
   return '<button class="skinTile" data-id="'+a.id+'" title="'+esc(name+' · '+s.pack+' · '+s.title)+'"><div class="skinPhoto'+(this.lib.glass(a)?' glass':'')+'"><img alt="" data-thumb="'+a.id+'"><small>'+esc(this.decor?meta.category:(a.n?'V'+a.n:'默认'))+'</small><span class="skinHeart"></span></div><div class="skinTileText"><b>'+esc(name)+'</b><div><span>'+esc(label)+'</span><em>'+esc(sub)+'</em></div></div></button>'
  }).join(''))
  f.scrollTop=0
  for(const tile of f.querySelectorAll('.skinTile')){
   const a=this.lib.looks[+tile.dataset.id]
   tile.onclick=()=>this.select(a)
   tile.ondblclick=()=>{if(a.decor)this.start()}
   this.observer.observe(tile.querySelector('img'))
  }
  if(select)this.select(focus||this.representative(cards[0]));else this.mark()
 }
 rerenderEmpty(){
  $('Scene').style.visibility='hidden'
  h('Details','');h('Actions','')
 }
 mark(){
  for(const tile of $('Results').querySelectorAll('.skinTile')){
   const g=this.lib.looks[+tile.dataset.id].group
   tile.classList.toggle('selected',g===this.choice?.group)
   tile.setAttribute('aria-pressed',String(g===this.choice?.group))
   tile.querySelector('.skinHeart').textContent=this.favor(g)?'★':''
  }
 }
 select(a){
  this.choice=a
  this.mark()
  this.details()
  this.preview()
 }
 async preview(){
  const a=this.choice
  if(!a)return
  const token=++this.session
  const glass=this.lib.glass(a)
  const foliage=a.parts.map(p=>this.lib.cat.models[p[0]].foliage).find(Boolean)
  $('Scene').classList.toggle('glass',!!glass)
  text('Quality',this.lib.quality(a)+(foliage?' · 花冠简化':a.fx?' · 特效近似':a.partial?' · 静态部分':glass?' · 玻璃近似':' · 近似预览'))
  $('Quality').title=(glass?'预览背景网格用于比较透明度。首个透明玻璃槽不透明度约 '+Math.round(glass*100)+'%。':'')+'本机模型和静态材质预览。动画、着色器、光照和透明效果可能与游戏不同。'
  if(foliage)$('Quality').title='预览从 '+foliage.sourceCards.toLocaleString()+' 张原始花片中取样 '+foliage.cards.toLocaleString()+' 张，并放大花片来保持花冠覆盖。导出保留原始皮肤和变体。'
  $('Host').hidden=!a.decor
  active('Host',this.overlay)
  text('Size','加载模型…')
  try{
   const dim=await this.stage.show(a,this.overlay)
   if(token!==this.session)return
   text('Size',[dim.x,dim.z,dim.y].map(t=>Math.round(t*10)/10).join(' × ')+' cm')
   $('Size').title='外观包围盒，按 X、Y、高度 Z 排列。实际施工以底下的构件为准。'
  }catch(e){text('Size','模型加载失败');$('Place')&&($('Place').disabled=true);console.error(e)}
 }
 step(delta){
  if(!this.choice)return
  const list=this.choice.group.family
  if(list.length<=1)return
  this.variant(list[(list.indexOf(this.choice.group)+delta+list.length)%list.length])
 }
 variant(g){
  const pick=g.choices.find(q=>q.tag===this.choice.tag)||this.representative(g)
  const pos=this.filtered.indexOf(g)
  if(pos>=0){
   if(Math.floor(pos/limit)!==this.page){this.page=Math.floor(pos/limit);this.cards(false)}
  }
  this.select(pick)
  $('Results').querySelector('.skinTile.selected')?.scrollIntoView({block:'nearest'})
 }
 details(){
  const a=this.choice,g=a.group,lib=this.lib,meta=lib.meta(g),s=lib.sets[a.s],list=g.family,index=list.indexOf(g)
  const host=lib.paths(a)[0]
  const atelier=this.app.inAtelier?.()
  const matches=this.selection.filter(e=>lib.can(a,e)||(!atelier&&a.decor&&lib.box(e)))
  const example=matches.length?lib.apply(matches[0],a,true):a.decor?lib.makeBox(a):null
  const seen=example&&lib.observedCount(example)
  const star=this.favor(g)
  const heading=esc(a.decor?meta.name:meta.host+' · '+meta.name)
  const same=list.map((v,i)=>{
   const k=v.first,n=lib.meta(v).name,variant=k.n?'V'+k.n:'默认'
   return opt(i,variant+' · '+n)
  }).join('')
  const variantRow=list.length>1?'<div class="skinLine"><button class="skLink" id="skinSeries" title="把同一款皮肤的全部变体铺开比较">'+(this.series?'返回':'同系列')+'</button><button id="skinBack" aria-label="上个变体">‹</button><select id="skinVariant" aria-label="变体">'+same+'</select><button id="skinForward" aria-label="下个变体">›</button><small>'+(index+1)+' / '+list.length+'</small></div>':''
  const boxRow=a.decor?'<div class="skinLine"><span>箱型</span>'+g.choices.map(d=>'<button class="skinPickBox '+(a===d?'on':'')+'" data-choice="'+d.id+'">'+boxName(d.tag)+'</button>').join('')+'<small>'+(g.choices.length===1?'指定箱型':a===this.representative(g)?'自动匹配':'已切换')+'</small></div>':
   '<div class="skinLine"><span>构件</span><strong>'+esc(meta.host)+'</strong><small>'+esc(a.tag)+'</small></div>'
  h('Details','<div class="skinCaption"><div><h2 title="'+heading+'">'+heading+'</h2><span title="'+esc(s.plugin+' · '+s.version)+'">'+esc(s.pack)+'　/　'+esc(s.title)+'</span></div><button id="skinFavorite" class="'+(star?'on':'')+'" title="'+(star?'取消收藏':'加入收藏')+'" aria-pressed="'+!!star+'">'+(star?'★':'☆')+'</button></div>'+
    variantRow+boxRow+
    '<div class="skinOrigin" title="'+esc(s.skin)+'">'+(s.builtin?'DevKit · '+esc(s.plugin.split('/').pop()):'模组 '+s.id+'　·　皮肤 '+s.cid)+'　·　'+(seen?'同款模板记录 '+fmt(seen)+' 件':s.builtin?'静态蓝图 · 未进游戏验证':'本机登记 · 未进游戏验证')+'</div>')
  on('Favorite',()=>this.toggle(g))
  if(list.length>1){
   on('Series',()=>{
    if(this.series){this.switch(this.decor,a);return}
    this.series=list;this.category='';this.starred=false
    $('Search').value=$('Pack').value=$('Filter').value=''
    this.filter(a)
    $('Results').querySelector('.skinTile.selected')?.scrollIntoView({block:'nearest'})
   })
   $('Variant').value=index;$('Variant').onchange=()=>this.variant(list[+$('Variant').value])
   on('Back',()=>this.step(-1));on('Forward',()=>this.step(1))
  }
  $('Details').querySelectorAll('[data-choice]').forEach(b=>b.onclick=()=>this.select(lib.looks[+b.dataset.choice]))
  const replace=matches.length?'<button id="skinApply" class="'+(a.decor?'':'primary')+'">应用到所选 '+matches.length+' 件</button>':''
  let hint=a.decor?'指向构件表面或空地，单击连续摆放。':matches.length?'仅修改匹配的构件，跳过温室和锁定件。':host?'先在建筑中选中匹配的构件，或直接放置一件。':'缺少对应的本机构件，当前仅供预览。'
  if(atelier)hint='仅替换同类型构件外观，保留箱体、位置和旋转。含扩展参数时仅允许同系列切换。'
  if(a.readOnly)hint='分件预览会逐项切换主体或饰条。模组使用独立的参数格式，暂不写入建筑。'
  else if(a.fx)hint='本机外观与特效参数，光照和粒子运动为近似预览。'
  else if(a.partial)hint='仅显示可读取的静态部分，动态特效或个别材质可能缺失。'
  if(a.aliases?.length>1)hint='有 '+a.aliases.length+' 个变体与当前静态预览相同，已合并。'
  if(a.decor&&matches.some(e=>!lib.can(a,e)))hint='应用时将同步更换所选装饰箱的尺寸，保留位置和旋转。'
  h('Actions','<div class="skinActionHelp">'+esc(hint)+'</div><div>'+replace+(host?
   '<button id="skinPlace" class="'+(!a.decor&&matches.length?'':'primary')+'">'+(a.decor?'用'+boxName(a.tag)+'装饰箱放置':'放置新构件')+'</button>':'<button disabled>仅供预览</button>')+'</div>')
  if($('Place')){if(atelier)$('Place').hidden=true;else on('Place',()=>this.start())}
  if($('Apply'))on('Apply',()=>{
   $('Dialog').close();this.app.apply(a)
  })
 }
 start(){
  if(!this.choice||!this.lib.matches(this.choice))return
  $('Dialog').close()
  this.app.start(this.choice)
 }
}
