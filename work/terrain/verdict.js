// Advice is always relative to the user's chosen origin and heading.
// Ground, structure checks, and harvestable-looking objects have separate states.
import {adapt} from './adapt.js'
import {inspect,marginEpsilon} from './probe.js'
import {dangerLabels,areas} from './field.js'

export const cm=n=>!Number.isFinite(n)?'—':(Math.abs(n)<.05&&n!==0?'< 0.1':Math.abs(n).toFixed(1))+' cm'
export const nameOf=(p,k)=>p.catalog.classes[k]?.zh||k.split('.').pop().replace(/_C$/,'')
const piece=(q,i)=>'#'+i+' '+nameOf(q.profile,q.profile.entries[i].structure)
const needed=e=>!e.isPost||e.row.required
const maxBy=(collection,key)=>collection.reduce((best,t)=>!best||key(t)>key(best)?t:best,null)
const gapSize=v=>['gap','post'].includes(v.state)?v.gap:v.state==='high'?v.delta-v.maxHit:-v.head
export function issueText(q,t){
 const label=piece(q,t.row.i)+(t.row.protected?'（下沉区）':'')
 switch(t.state){
  case 'void':return label+' 缺少地表数据'
  case 'gap':case 'post':return label+' 悬空，距接地范围还差 '+cm(t.gap)
  case 'high':return label+' 处地面超出允许高度 '+cm(t.delta-t.maxHit)
  case 'rim':return label+' 边缘埋入 '+cm(t.head)
  case 'deck':return label+' 板底与地面重叠 '+cm(t.head)
  default:return label+' 需复核'
 }
}
function fallback(t){
 if(t.row.protected)return '保留下沉区。整栋抬高或降低后，检查外围能否改为柱撑楼板。'
 if(t.deck)return '抬高低层楼板和相连的墙，或给突起处留出缺口。'
 if(t.isPost)return t.state==='post'?'沿原柱向下续接，找不到柱位时将承重柱放在邻格。':'缩短底柱或改用邻近的柱位，保持上层顶面。'
 if(t.state==='gap')return '悬空处改用等高天花板，在可吸附的位置补柱至地面。'
 return '先把底层抬过高处，再把低侧的悬空地基改成楼板加柱。'
}
export function assess(q){
 const p=q.profile,holes=q.missing||q.failures.filter(v=>v.state==='void').length
 const narrow=q.attention.filter(t=>needed(t)&&t.state==='margin').length
 const fixed=(q.scenery?.solid||0)+(q.instances?.ground||0)
 const unknown=p.anchors.filter(v=>!v.known).length
 const extra=p.rows.filter(v=>v.kind==='external').length
 const notices=[]
 if(q.flags.water&&!q.flooded.length)notices.push('水体范围待核')
 if(q.flooded.length)notices.push(q.flooded.length+' 件顶面低于水面')
 else if(q.wet.length||q.shore.length)notices.push('底部涉水，板面未淹')
 if(q.terrainHits.length)notices.push(q.terrainHits.length+' 件可能埋入地表')
 if(fixed)notices.push(fixed+' 处固定或承地物待看')
 if(q.flags.object&&!fixed)notices.push('靠近大型景物')
 if(q.scenery?.truncated||q.instances?.truncated)notices.push('部分景物未检查完')
 if(q.flags.ocean)notices.push('海洋水层未完整还原')
 if(q.flags.lunar)notices.push('月球环境待核')
 if(q.flags.edge)notices.push('靠近地图边缘')
 if(extra)notices.push(extra+' 件依赖外部支撑')
 if(q.split.length)notices.push(q.split.length+' 件受吸附状态影响')
 if(narrow)notices.push(narrow+' 件余量偏小')
 const counts=[]
 if(p.roots.length)counts.push('地基 '+q.valid.length+' / '+p.roots.length)
 if(p.protect.size)counts.push('下沉区 '+q.sunk+' / '+p.protect.size)
 if(p.footings.length)counts.push('柱脚 '+p.footings.filter(v=>q.grounded[v.i]).length+' / '+p.footings.length)
 const result=(state,title,reason,action,lead=null)=>({state,title,reason,action,lead,notices,counts,fixed,narrow,holes})
 if(q.excluded.length){
  const kind=q.excluded.map(k=>dangerLabels[k]).join('、')
  return result('zone','PvE 区域限制待核',kind+(q.zoneHits.size?'，有 '+q.zoneHits.size+' 件原点落在区域内。':'与建筑范围重合。'),
   '此处不推荐施工。先核实限建边界，补柱和清理杂物无法解除区域限制。')
 }
 if(!p.rows.length)return result('unknown','等待放置建筑','先导入模板或放下第一块地基。','放置后会直接显示地形是否支持。')
 if(!p.anchors.length)return result('unknown','缺少地面支点','没有可检测的地基或承重柱脚。','补入地基、底柱或配套底座模板，再检查整栋。')
 if(holes||!q.n||unknown)return result('unknown','地形支持情况待核',holes?holes+' 处没有完整的地表采样。':'缺少可用的地面或底部碰撞数据。','请核对坐标和地图分区。未覆盖处不会自动补柱。')
 if(q.failures.length){
  const lead=maxBy(q.failures,gapSize)
  const reason=(q.failures.length>1?q.failures.length+' 件不满足，最严重的是 ':'')+issueText(q,lead)+'。'
  return result('fail','当前高度不支持',reason,q.conflict<=marginEpsilon?'保持位置和朝向，调整整栋高度。':fallback(lead),lead.row.i)
 }
 if(q.terrainHits.length){
  const risk=maxBy(q.terrainHits,t=>t.depth)
  return result('review','地基通过，局部待核',piece(q,risk.i)+' 底部可能埋入 '+cm(risk.depth)+'。','检查该件的实际位置，必要时抬高底层或给地面突起留空。',risk.i)
 }
 if(q.flooded.length)return result('review','地形支撑通过，局部淹水',q.flooded.length+' 件行走面低于水面。','若要保持干燥，可抬高整体并复核低侧柱脚。')
 if(fixed)return result('review','地面高度通过，景物待核',fixed+' 处固定景物或承地物进入建筑范围。','先看相关构件。无法清除的岩体处可留空或架高楼板。')
 if(q.flags.ocean||q.flags.water||extra||q.flags.object||q.scenery?.truncated||q.instances?.truncated)return result('review','地面高度通过，现场待核',notices.join(' · ')+'。','底部暂不需要改造，请核对标记的位置。')
 return result('pass','地形支持当前建筑',p.footings.length?'地基或承重柱脚已通过地表检查。':'地基与低层楼板通过高度检查。',
  '按当前地形，无需换板或补柱。')
}
const feasible=(r,z)=>z>=r.lo-marginEpsilon&&z<=r.hi+marginEpsilon
// Propose a vertical translation only when the same X, Y and yaw have real
// coverage. Recheck the entire pose. Never change the user's project here.
export function recommend(q,field,{catalog,t,locked=new Set()},layers){
 const v=assess(q)
 const plain={...v,kind:'none'}
 if(v.state!=='fail'&&v.state!=='review')return plain
 if(!q.failures.length&&!q.terrainHits.length&&!q.flooded.length)return plain
 const extra=Math.max(0,...q.terrainHits.map(t=>t.depth),...q.flooded.map(t=>Math.max(-(t.dry??0),-(t.edgeDry??0))))
 const target=Math.max(q.goal,extra>0?q.site.z+extra+q.site.margin:-Infinity)
 if(feasible(q,target)){
  const check=inspect(q.profile,field,{...q.site,z:target})
  if(!check.failures.length&&!check.terrainHits.length&&!check.flooded.length&&!check.excluded.length&&!check.missing){
   const dz=target-q.site.z
   if(Math.abs(dz)>1e-7)return {...v,kind:'height',target,check,action:'整栋'+(dz>0?'抬高 ':'降低 ')+cm(dz)+' 即可满足高度。原地保留朝向和所有构件。'}
  }
 }
 if(!q.failures.length)return plain
 // For a user-entered Z below a ridge, try the crest at this exact XY first.
 // Prefer a complete repair at the original elevation over a combined change.
 const candidates=[q]
 if(Math.abs(q.site.z-target)>.001&&Number.isFinite(target)){
  const trial=inspect(q.profile,field,{...q.site,z:target})
  if(!trial.excluded.length&&!trial.missing&&trial.failures.length<=q.failures.length)candidates.push(trial)
 }
 let skip='',partial=null
 for(const pose of candidates){
  if(!pose.failures.some(b=>['gap','post'].includes(b.state)&&!b.row.protected&&!locked.has(b.row.i)))continue
  try{
   const d=adapt(catalog,t,layers,field,pose.site,{replace:true,locked})
   if(d.after.excluded.length||d.after.missing)continue
   if(!d.added.length){skip=d.left[0]?.[1]||'';continue}
   const dz=pose.site.z-q.site.z
   const how=(Math.abs(dz)>.001?'整体'+(dz>0?'抬高 ':'降低 ')+cm(dz)+'，':'')+
    (d.changes.length?'将 '+d.changes.length+' 块悬空地基换成等高天花板，':'')+
    '在 '+d.piles.length+' 处补 '+d.added.length+' 段柱。'
   const result={...v,kind:'structure',title:'原结构不支持',target:pose.site.z,fix:d,check:d.after,action:how}
   if(!d.after.failures.length&&!d.after.terrainHits.length&&!d.after.flooded.length)return result
   if(!partial||partial.check.failures.length>d.after.failures.length)partial=result
  }catch(e){skip=e.message}
 }
 if(partial&&partial.check.failures.length<q.failures.length)return {...partial,kind:'partial',action:partial.action+'还有 '+(partial.check.failures.length+partial.check.terrainHits.length+partial.check.flooded.length)+' 项待核。'}
 const lockedId=q.failures.find(b=>locked.has(b.row.i))
 const protect=q.failures.some(b=>b.row.protected)
 if(lockedId)skip='#'+lockedId.row.i+' 已锁定，未自动改动。'
 if(protect)skip='下沉区保持原样。'
 return {...plain,title:q.conflict>marginEpsilon?'原结构不支持':v.title,action:(skip?skip+' ':'')+(protect?'保留下沉高度，改造外围支撑或缩小外围占地。':q.conflict<=marginEpsilon?'请先在剖面中核对整栋高度与周边限制。':fallback(q.failures[0]))}
}
export function constructionLines(d){
 const p=d.before.profile
 return d.piles.map(g=>{
  const change=d.changes.find(k=>k.i===g.i)
  const names=g.ids.map(id=>nameOf(p,d.t.entries[id].structure))
  const action=change?'换成'+nameOf(p,change.part)+'，顶面不变':'沿现有构件向下接柱'
  const posts=names.map((n,j)=>'#'+g.ids[j]+' '+n).join(' → ')
  return {index:g.i,title:piece(d.before,g.i),action,posts}
 })
}
export function siteAddress(q){
 const s=q.site
 return (areas[s.area]||'自由模拟')+'　X '+(+s.x.toFixed(2))+'　Y '+(+s.y.toFixed(2))+'　Z '+(+s.z.toFixed(2))+'　偏航 '+(+s.yaw.toFixed(2))+'°'
}
