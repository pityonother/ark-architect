import {instanceCSV} from './instances.js'

export function objectName(q){
 return /branch/i.test(q)?'树枝':/rock.*(sml|small)|pebble/i.test(q)?'小石块':/MudPile/i.test(q)?'泥堆':
 /Rock|Stone|Cliff|Slab|Iceberg|Coral|Obsidian/i.test(q)?'岩石':/root/i.test(q)?'树根':/stump/i.test(q)?'树桩':
 /tree|trunk/i.test(q)?'树木':/plant|fern|vine|flower|bush|grass/i.test(q)?'植被':/Algae/i.test(q)?'水藻':'场景物'
}
export function obBrief(q){
 if(!q.instances)return {label:'模拟地形不含场景杂物',count:0,types:[],review:0}
 const found=new Map()
 for(const hit of q.instances.hits)if(!hit.ground&&hit.indices.length){
  const key=objectName(hit.model.name)
  found.set(key,(found.get(key)||0)+1)
 }
 const count=q.instances.exact
 const types=[...found].sort((a,b)=>b[1]-a[1]).map(([type,n])=>type+' × '+n)
 const review=q.instances.approx+q.instances.ground+q.scenery.solid
 const label=(count?'疑似杂物 '+count+' 处':'未发现明确的杂物相交')+(review?' · 另有 '+review+' 处待核':'')
 return {label,count,types,review}
}
export function direction(site,pos){
 const dx=pos[0]-site.x,dy=pos[1]-site.y,d=Math.hypot(dx,dy)
 const a=Math.round(Math.atan2(dy,dx)*4/Math.PI)
 return d<50?'原点附近':['东','东南','南','西南','西','西北','北','东北'][(a+8)%8]+' '+(d/100).toFixed(1)+' m'
}
export function summaryObjects(q){
 if(!q.instances)return ''
 const f=q.instances,s=q.scenery
 return '固定 '+s.solid+'　实例 '+f.exact+'　外框 '+f.approx+(s.hits.length>s.solid?'　网格 '+(s.hits.length-s.solid):'')+(f.ground?'　承地 '+f.ground:'')+(f.truncated||s.truncated?' · 未查完':'')
}
export function siteCSV(q){
 const rows=instanceCSV(q.instances).split('\r\n')
 rows[0]=rows[0].replace('场景实例索引','类型,场景实例索引').replace('碰撞形相交构件','碰撞形相交或固定景物高于地表的构件')
 for(let i=1;i<rows.length;i++)rows[i]='资源,'+rows[i]
 for(const h of q.scenery.hits)rows.push(['固定',h.i,h.name,h.profile==='-'?'单独配置':h.profile,
  h.source,...Array.from(h.m.subarray(9,12),v=>v.toFixed(3)),[...h.contact.keys()].join(' '),''].join(','))
 if(q.scenery.truncated)rows.push('固定,超出检测上限,,,,,,,,')
 return rows.join('\r\n')
}
export function records(q){
 const scene=q.scenery.hits.map(h=>({
  key:'s'+h.i,name:h.name,label:objectName(h.name)+(h.visual?' · 仅显示':' · 固定'),
  ids:[...h.contact.keys()],pos:h.m.subarray(9,12),profile:h.profile,mask:h.mask,
  desc:h.contact.size?'高于原地表的中心 '+h.contact.size+' 处':'与整栋外框相交',kind:h.visual?'visual':'solid'
 }))
 const instances=q.instances.hits.map(h=>{
  const ids=[...h.indices,...h.approximate]
  return {key:'f'+h.i,name:h.model.name,label:objectName(h.model.name)+(h.ground?' · 可能承地':h.indices.length?'':' · 仅外框'),
   ids,pos:h.m.subarray(9,12),profile:h.profile,mask:h.mask,desc:(h.indices.length?'相交 ':'待核 ')+ids.length+' 件',kind:h.ground?'solid':h.indices.length?'real':'box'}
 })
 const score={real:0,solid:1,box:2,visual:3}
 return [...instances,...scene].sort((a,b)=>score[a.kind]-score[b.kind]||b.ids.length-a.ids.length)
}
export function obstaclePanel(d,bind=false){
 const u=d.ui(),{on,$,btn,row,note,block,kv,esc}=u,q=d.result
 if(!q?.instances)return ''
 const f=q.instances,s=q.scenery,items=records(q),active=items.find(i=>i.key===d.obstacle)
 if(!bind){
  const summary=obBrief(q)
  const title=summary.label
  const selected=active?'<div class="obInfo"><strong>'+esc(active.label)+'　'+direction(q.site,active.pos)+'</strong>'+
   (active.ids.length?'<p class="obIds">关联编号　'+active.ids.slice(0,32).map(n=>'#'+n).join(' ')+(active.ids.length>32?'…':'')+'</p>':'')+
   note(active.kind==='real'?'如果现场还在，先确认是否能清理。':active.kind==='visual'?'此项只有显示网格，不列为需清理的杂物。':active.kind==='box'?'只有外框相交，先看现场是否挡住建筑。':'请先核实地貌。无法移除时给它留空，或抬高楼板。')+
   '<details><summary>查看模型与坐标</summary><samp>'+esc(active.name)+'</samp>'+kv('UE 坐标',Array.from(active.pos,v=>v.toFixed(0)).join(' / '))+
   kv('配置',active.profile==='-'?'单独设置':active.profile)+
   kv('地面 / 场景通道',(active.mask&1?'阻挡':'未见阻挡')+' / '+(active.mask&2?'阻挡':'未见阻挡'))+
   '</details>'+(active.ids.length?row(btn('obFit','聚焦关联件')+btn('obSelect','选中关联件')):'')+'</div>':''
  return block(title,
   (summary.count?'<div class="obLead">'+summary.types.join('　')+'</div>':'')+
   note('从模板原点看，北在上方。先核对橙色相交项，已采集或已消失的可略过。')+
   (q.profile.protect.size?kv('下沉组关联件',[...q.profile.protect].filter(i=>f.affected.has(i)||s.affected.has(i)).length+' 件'):'')+
   kv('关联建筑件',new Set([...f.affected,...s.affected.keys()]).size+' 件')+
   (f.truncated||s.truncated?'<p class="amber">场景较大，清单仅包含已经检查的部分。</p>':'')+
   row(btn('obHome','全部景物')+btn('obToggle',d.isolate?'显示全楼':'隐藏建筑'))+
   row(btn('obFind','返回检查结果')+btn('obCSV','清障表 CSV'))+selected)+
   (items.length?block('点选一项查看位置','<div id="obList">'+items.map((t,i)=>
    (!i||items[i-1].kind!==t.kind?'<div class="obGroup">'+({real:'优先检查 · 碰撞形相交',solid:'固定或可能承地 · 勿直接当成杂物',box:'仅外框重叠 · 现场核对',visual:'仅显示网格 · 不计为清障'})[t.kind]+'</div>':'')+
    '<button class="obItem '+t.kind+(t.key===d.obstacle?' on':'')+'" data-ob="'+t.key+'"><span>'+esc(t.label)+'<em>'+t.desc+'</em></span><samp>'+direction(q.site,t.pos)+(t.ids.length?'　'+t.ids.slice(0,3).map(n=>'#'+n).join(' ')+(t.ids.length>3?' …':''):'')+'</samp></button>').join('')+'</div>'):'')+
   block('静态数据范围',kv('进入外框初筛',s.ids+' 个固定 · '+f.ids+' 个实例')+
    note('已读取启用碰撞查询的场景组件。固定景物按建筑外框复核，建筑与资源按单件碰撞形或近似外框复核。资源可能已采集或刷新。不能依据此表断言现场可建或所有障碍都能移除。'))
 }
 const update=(key,hide)=>{
  d.obstacle=key;d.isolate=hide?new Set():null
  const scroll=$('info').scrollTop,list=$('obList')?.scrollTop
  d.draw();u.rebuild();d.render()
  if($('obList'))$('obList').scrollTop=list||0
  $('info').scrollTop=scroll
 }
 on('obCSV',()=>u.download(siteCSV(q),'-场地清障.csv','text/csv'))
 on('obHome',()=>{update(null,false);u.fit('iso')})
 on('obFind',()=>{d.changePage('site');u.fit('iso')})
 on('obToggle',()=>update(d.obstacle,!d.isolate))
 if(active?.ids.length){
  on('obFit',()=>{d.obstacle=active.key;d.isolate=new Set(active.ids);d.draw();u.rebuild();d.render();u.fit('iso',new Set(active.ids))})
  on('obSelect',()=>{d.isolate=null;d.obstacle=null;d.page='site';d.draw();u.rebuild();u.choose(active.ids,true)})
 }
 for(const el of $('info').querySelectorAll('[data-ob]'))el.onclick=()=>update(el.dataset.ob===d.obstacle?null:el.dataset.ob,!!d.isolate)
}

