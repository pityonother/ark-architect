import {prepare,scanBatch,batchSize} from './plan.js'
import {supportLimit} from '../support/support.js'

// Candidate order follows the DevKit. Eligibility below is an offline
// approximation. Never infer terrain, ownership or inventory from JSON.
export function simulate(catalog,entries,analysis,options={}){
 const {links,parents,support,collisions}=analysis
 const fixed=options.fixed||new Set(), built=new Set(), active=entries.map((_,i)=>i).filter(i=>!fixed.has(i))
 const sorted=prepare(catalog,active.map(i=>entries[i]))
 const order=options.fileOrder?active:sorted.indices.map(i=>active[i])
 const rows=entries.map((e,i)=>({i,phase:-1,pos:-1,base:false,reason:'等待候选',parent:-1,root:-1,overlap:[],possible:[]}))
 for(const r of sorted.rows)Object.assign(rows[active[r.i]],r,{i:active[r.i]})
 if(options.fileOrder)order.forEach((i,pos)=>Object.assign(rows[i],{pos,batch:Math.floor(pos/batchSize)+1,tie:false}))
 // A directional recheck only applies to an actor being placed against
 // something which already exists. No speculative blocker is enabled by default.
 function rejected(i,existing,commit=false){
  const j=options.blockers?.[i]?.find(k=>existing.has(k))
  if(j===undefined)return false
  const row=rows[i]
  Object.assign(row,{blockedBy:j,reason:(commit?'同批先建件':'已建件')+' #'+j+' · 假定放置受阻',deferred:true,parent:-1,root:-1})
  if(commit)row.atCommit=true
  return true
 }
 for(const pair of collisions.issues){
  rows[pair.i][pair.state].push(pair.j);rows[pair.j][pair.state].push(pair.i)
 }
 const rules=entries.map(e=>catalog.classes[e.structure]?.rules||{})
 const roots=entries.map(()=>[]), leaders=entries.map((_,i)=>i)
 const leader=i=>{while(leaders[i]!==i){leaders[i]=leaders[leaders[i]];i=leaders[i]}return i}
 const merge=(i,j)=>{
  i=leader(i);j=leader(j)
  if(i===j)return
  if(roots[i].length<roots[j].length)[i,j]=[j,i]
  leaders[j]=i;roots[i].push(...roots[j]);roots[j]=[]
 }
 const isPillar=i=>support[i].kind==='pillar'
 const isIndependent=i=>support[i].kind==='foundation'||support[i].kind==='fence'
 // A sensitivity check, never evidence of actual contact with landscape.
 const pillarAssumptions=new Set()
 if(options.pillars&&!options.terrain)for(const i of leaders){
  if(!isPillar(i))continue
  const a=entries[i].loc
  if(options.pillars==='bottom'&&(links[i]||[]).some(j=>{
   if(!isPillar(j))return false
   const b=entries[j].loc
   return b.z<a.z-10&&Math.hypot(b.x-a.x,b.y-a.y)<=10
  }))continue
  pillarAssumptions.add(i)
 }
 const place=i=>{
  built.add(i)
  if(isIndependent(i)&&(!options.terrain||options.grounded?.[i]===true||fixed.has(i))||isPillar(i)&&(options.grounded?.[i]===true||pillarAssumptions.has(i)||rows[i].direct||fixed.has(i)&&support[i].state==='pillar'))roots[i].push(i)
  for(const j of links[i]||[])if(built.has(j))merge(i,j)
 }
 for(const i of fixed){Object.assign(rows[i],{phase:0,reason:'已建底图'});place(i)}
 const acceptable=(i,j)=>{
  if(rules[j].bIsFenceFoundation&&!rules[i].bUseFenceFoundation)return false
  const a=entries[i].loc,b=entries[j].loc
  return Math.hypot(a.x-b.x,a.y-b.y)<supportLimit(rules[i],rules[j])&&Math.abs(a.z-b.z)<=15000
 }
 function eligible(i){
  const row=rows[i],r=rules[i],s=support[i]
  function ok(reason,parent=-1,root=-1){Object.assign(row,{parent,root,reason});return true}
  function wait(reason){row.reason=reason;row.deferred=true;return false}
  if(!row.known||s.state==='unknown')return wait('缺少构件或支撑数据')
  if(options.terrain&&options.blocks?.[i])return wait('地形 · '+options.blocks[i])
  if(options.terrain&&isIndependent(i)&&options.grounded?.[i]!==true)return wait(options.grounded?.[i]===false?'地形 · 地基未命中':'地形 · 缺少外部支撑依据')
  if(rejected(i,built))return false
  if(options.avoidOverlap&&row.overlap.some(j=>built.has(j)))return wait('已建件静态重叠')
  if(row.overlap.some(j=>built.has(j)&&entries[i].structure===entries[j].structure&&
   ['x','y','z'].every(k=>Math.abs(entries[i].loc[k]-entries[j].loc[k])<.01)&&
   ['pitch','yaw','roll'].every(k=>Math.abs(entries[i].rot[k]-entries[j].rot[k])<.01)))return wait('同位同朝向重复')
  if(isIndependent(i))return ok(options.terrain?'地基 · 地表命中':'地基 · 假定地形合适',-1,i)
  const attached=(parents[i]||[]).filter(j=>built.has(j))
  if(isPillar(i)){
   const foot=attached.find(isIndependent)
   if(foot!==undefined){row.direct=true;return ok('柱直连地基',foot,foot)}
   if(options.terrain&&options.grounded?.[i]===true)return ok('柱脚 · 地表命中',-1,i)
   if(pillarAssumptions.has(i))return ok('假定柱脚接地',-1,i)
  }
  const required=r.bRequiresSnapping||isPillar(i)
  if(!attached.length){
   if(required)return wait(parents[i]?.length?'缺少已建的吸附目标':'未识别吸附目标')
   if(r.bRequiresPlacementOnStructureFloors&&!built.has(analysis.floor?.[i]))return wait('需要已建地面')
   if(r.bRequiresPlacingOnWall&&!built.has(analysis.wall?.[i]))return wait('需要已建墙体')
   return ok('独立放置 · 核对现场',analysis.floor?.[i]??analysis.wall?.[i]??-1)
  }
  if(r.bSnappingRequiresNearbyFoundation===false)return ok('免邻近地基检查',attached[0])
  const checked=new Set()
  for(const j of attached){
   const id=leader(j)
   if(checked.has(id))continue
   checked.add(id)
   for(const root of roots[id])if(acceptable(i,root))return ok('已建链路',j,root)
  }
  if(!required&&!r.bRequiresPlacementOnStructureFloors&&!r.bRequiresPlacingOnWall)return ok('可尝试独立放置')
  return wait(s.state==='overhang'?'水平支撑超距':isPillar(i)?'柱底接地待核':'未连到合规地基')
 }
 const batches=[]
 // Same-batch additions are never used as evidence at collection time.
 while(built.size<entries.length){
  const batch=[],accepted=options.blockers?new Set():null
  for(const i of scanBatch(order,eligible,built)){
   // A forecast of the second, per-entry check, after batch collection.
   const row=rows[i]
   if(accepted&&rejected(i,accepted,true))continue
   if(row.overlap.some(j=>batch.includes(j)&&(options.avoidOverlap||
    entries[i].structure===entries[j].structure&&['x','y','z'].every(k=>Math.abs(entries[i].loc[k]-entries[j].loc[k])<.01)&&
    ['pitch','yaw','roll'].every(k=>Math.abs(entries[i].rot[k]-entries[j].rot[k])<.01)))){
     row.reason='同批件静态重叠';row.deferred=true;row.parent=-1;row.root=-1
   }else {batch.push(i);accepted?.add(i)}
  }
  if(!batch.length)break
  batches.push(batch)
  for(const i of batch){rows[i].phase=batches.length;place(i)}
 }
 const pending=order.filter(i=>!built.has(i))
 // Distinguish missing source snaps from a reverse-only linkage witness.
 // A reverse witness alone cannot prove eligibility to place this entry.
 for(const i of pending){
  const r=rows[i],targets=parents[i]||[]
  if(!['缺少已建的吸附目标','未识别吸附目标'].includes(r.reason))continue
  const back=(links[i]||[]).find(j=>built.has(j)&&!targets.includes(j))
  if(back!==undefined)r.reason='仅反向连接 #'+back
  else if(targets.length)r.reason='等待前件 #'+targets[0]
 }
 return {order,rows,batches,pending,bands:sorted.bands,fixed:fixed.size,terrain:!!options.terrain,pillars:options.terrain?false:(options.pillars||false),assumptions:pillarAssumptions.size,avoidOverlap:!!options.avoidOverlap}
}
export function asCSV(plan,entries,label){
 const head=['候选顺序','原索引','构件','排序组','Z 分组(cm)','同分','假设批次','推演依据','曾跳过','先行邻件','地基','相交件','需复核相交件','柱脚接地假设','暂缓静态重叠']
 const values=plan.rows.toSorted?plan.rows.toSorted((a,b)=>a.pos-b.pos):[...plan.rows].sort((a,b)=>a.pos-b.pos)
 const rows=values.map(r=>[r.pos<0?'':r.pos+1,r.i,label(entries[r.i].structure),r.pos<0?'底图':r.base?'地基组':'普通组',r.key??'',r.tie?'是':'',r.phase<0?'待核':r.phase,r.reason,r.deferred?'是':'',r.parent<0?'':r.parent,r.root<0?'':r.root,r.overlap.join(' / '),r.possible.join(' / '),plan.terrain?'地表采样':plan.pillars==='bottom'?'每列底柱':plan.pillars?'全部':'无',plan.avoidOverlap?'是':'否'])
 const field=s=>'"'+String(s).replace(/^\s*[=+@-]/,"'$&").replaceAll('"','""')+'"'
 return '\uFEFF'+[head,...rows].map(line=>line.map(field).join(',')).join('\r\n')
}
