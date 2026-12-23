// Full-copy ordering search. No material substitutions, nudges, deletions,
// fictional supports or new snap points are permitted in this module.
import assert from 'node:assert/strict'
import {simulate} from '../order/simulate.js'
import {prepare} from '../order/plan.js'
import {structureBody} from '../collision/collision.js'
import {solve} from '../snap/solve.js'
import {evaluateBuild} from './buildability.js'
import {probePair,placementQuery} from './placement.js'
import {isProtected} from '../exchange/base.js'
import {subsetTemplate,stringifyTemplate,parseTemplate} from '../exchange/exchange.js'
import {compactOrder,expandOrder,orderedCopy,phaseArchive} from './order_copy.js'
import {cat,hash} from './fleet.mjs'
const note=(why,...x)=>{if(process.env.ARK_SEQUENCE_TRACE)console.error(why,...x);return null}
const range=n=>Array.from({length:n},(_,i)=>i)
const key=(a,b)=>a+'>'+b
const rel=(a,b)=>a.phase<b.phase||a.phase===b.phase&&a.pos<b.pos
const subset=(x,y)=>[...x].every(i=>y.has(i))
const same=(a,b)=>a.size===b.size&&subset(a,b)
const valid=p=>p?.state==='clear'||p?.state==='filtered'
export const allowChange=(a,b)=>same(a.pending,b.pending)&&subset(b.hits,a.hits)&&subset(b.unknown,a.unknown)
const orderMap=ids=>{const inv=[];ids.forEach((x,i)=>inv[x]=i);return inv}
// Each violation A>B means the blocker A must follow the receiving part B.
// Try delaying, advancing and local exchanges. Fixed indices stay in situ.
export function arrangements(entries,goals,pins){
 const identity=range(entries.length),trials=[],seen=new Set(),free=identity.filter(i=>!pins.has(i))
 const put=ids=>{
  if(ids.length!==entries.length||new Set(ids).size!==ids.length||[...pins].some(i=>ids[i]!==i))return
  const inv=orderMap(ids)
  if(goals.some(g=>inv[g.first]<=inv[g.last]))return
  const s=ids.join()
  if(!seen.has(s)){seen.add(s);trials.push(ids)}
 }
 const fill=ids=>{let j=0;return identity.map(i=>pins.has(i)?i:ids[j++])}
 for(const method of ['shift','early','delay','swap','tail','head']){
  const o=free.slice()
  for(let round=0;round<=Math.min(goals.length,100);round++){
   let change=false
   for(const {first:a,last:b} of goals){
    const x=o.indexOf(a),y=o.indexOf(b)
    if(x<0||y<0){
     if(x<0&&y<0)continue
     if(x<0&&free[y]>a){o.splice(y,1);o.splice(free.filter(i=>i<a).length-1,0,b);change=true}
     if(y<0&&free[x]<b){o.splice(x,1);o.splice(free.filter(i=>i<b).length,0,a);change=true}
     continue
    }
    if(x>y)continue
    change=true
    if(method==='swap'){o[x]=b;o[y]=a}
    else if(method==='head'||method==='early'||method==='shift'&&goals.some(g=>g.last===b&&g.first!==a)){
     o.splice(y,1);o.splice(method==='head'?0:x,0,b)
    }else{o.splice(x,1);o.splice(method==='tail'?o.length:y,0,a)}
   }
   if(!change)break
  }
  put(fill(o))
 }
 return trials
}
// Scan every placed actor, including pairs of untouched facilities. This
// verification is intentionally wider than the material-only first pass.
function checker(entries){
 const bodies=entries.map(e=>structureBody(cat,e)?.box),cache=entries.map(()=>new Map())
 function candidates(i,parent){
  const map=cache[i]
  if(map.has(parent))return map.get(parent)
  const a=entries[i],query=placementQuery(cat,a,entries[parent]),b=query?.field?.bounds,list=[]
  if(!b)return null
  for(let j=0;j<entries.length;j++){
   const x=bodies[j]
   if(!x||i===j||x[3]<b[0]||x[0]>b[3]||x[4]<b[1]||x[1]>b[4]||x[5]<b[2]||x[2]>b[5])continue
   const v=probePair(cat,a,entries[j],entries[parent],query)
   if(v.state==='hit'||v.state==='unknown')list.push([j,v.state])
  }
  map.set(parent,list);return list
 }
 return rows=>{
  const hits=new Set(),unknown=new Set(),pending=new Set()
  for(const r of rows){
   if(r.phase<0){pending.add(r.i);continue}
   const checks=candidates(r.i,r.parent)
   if(!checks){unknown.add('missing'+r.i);continue}
   for(const [j,state] of checks){
    const w=rows[j]
    if(w.phase<0||!rel(w,r))continue
    ;(state==='hit'?hits:unknown).add(key(j,r.i))
   }
  }
  return {hits,unknown,pending}
 }
}
function project(p,ids,rows=[],offset=0,fixed=false){
 for(const r of p.rows){
  if(fixed&&r.phase===0)continue
  const i=ids[r.i]
  rows[i]={i,pos:r.pos,phase:r.phase>0?r.phase+offset:r.phase,parent:ids[r.parent]??-1,root:ids[r.root]??-1}
 }
 return rows
}
const modes=(r)=>r.ground?['main','saved','ground','groundFile']:['main','saved']
const args=mode=>({fileOrder:mode==='saved'||mode==='groundFile',pillars:mode.startsWith('ground')?'bottom':false})
function plans(entries,a,all,ids=range(entries.length)){
 return Object.fromEntries(all.map(k=>{
  const p=k==='main'?a.plan:k==='saved'?a.file:simulate(cat,entries,a,args(k))
  return [k,project(p,ids)]
 }))
}
function requested(r){
 const unique=new Map()
 for(const k of ['main','saved','ground']){
  for(const v of r[k]?.fresh||[]){
   const id=key(v.first,v.last)
   if(!unique.has(id))unique.set(id,{first:v.first,last:v.last,id,paths:[],safe:true})
   const obj=unique.get(id)
   obj.paths.push(k)
   if(!v.sensitive)obj.safe=false
  }
 }
 return [...unique.values()]
}
const priority=g=>g.paths.includes('main')?100000:g.paths.includes('saved')?100:1
const score=g=>g.reduce((z,v)=>z+priority(v),0)
function resolved(entries,goals,rows,checkProbe=true){
 return goals.filter(g=>g.paths.every(k=>{
  const a=rows[k][g.first],b=rows[k][g.last]
  return a.phase>0&&b.phase>0&&rel(b,a)&&(!checkProbe||valid(probePair(cat,entries[a.i],entries[b.i],entries[a.parent])))
 }))
}
// Quick candidate screen only. Accepted files are evaluated from bytes anew.
function projectedAnalysis(a,ids){
 const inv=orderMap(ids),map=i=>inv[i]??-1
 const near=x=>ids.map(i=>x[i].map(map).sort((a,b)=>a-b))
 const move=x=>ids.map(i=>inv[x[i]])
 return {links:near(a.links),parents:near(a.parents),floor:move(a.floor),wall:move(a.wall),
  support:ids.map(i=>a.support[i]),collisions:{issues:a.collisions.issues.map(p=>({i:inv[p.i],j:inv[p.j],state:p.state}))}}
}
function quick(cat,entries,a,ids,all){
 const e=ids.map(i=>entries[i]),remap=projectedAnalysis(a,ids)
 return Object.fromEntries(all.map(k=>[k,project(simulate(cat,e,remap,args(k)),ids)]))
}
function validateGraph(src,dst,ids){
 if(dst.collisions.truncated||src.collisions.truncated)return false
 const one=(x,y)=>x.length===y.length&&same(new Set(x),new Set(y))
 if(!one(src.collisions.unknown,dst.collisions.unknown.map(i=>ids[i])))return false
 return ids.every((i,k)=>{
  if(src.snaps[i].state!==dst.snaps[k].state||src.support[i].state!==dst.support[k].state||
    src.support[i].kind!==dst.support[k].kind)return false
  return one(src.links[i],dst.links[k].map(j=>ids[j]))&&one(src.parents[i],dst.parents[k].map(j=>ids[j]))
 })
}
function crossAnchor(entries,i,j){
 const a=entries[i],b=entries[j]
 return solve(cat,b,a.structure,a.loc,a.rot.yaw).find(o=>
  Math.hypot(o.loc.x-a.loc.x,o.loc.y-a.loc.y,o.loc.z-a.loc.z)<=1&&
  ['pitch','yaw','roll'].every(k=>Math.abs((((o.rot[k]-a.rot[k])%360)+540)%360-180)<.25))
}
const snapInfo=(e,i)=>cat.classes[e[i].structure]?.zh??e[i].structure.split('.').pop()
function stagedEligible(cat,e){
 const c=cat.classes[e.structure],r=c?.rules
 return !!c&&!isProtected(e.structure,c)&&!r?.bIsFoundation&&!r?.bIsFenceFoundation&&!e.miscEntryData
}
async function staged(t,delay,all,base,analysis,chain=false,order=null){
 const e=t.entries,held=new Set(delay)
 if(!delay.length||held.size===e.length||delay.length>2000||e.length-delay.length>2000||
   delay.some(i=>!stagedEligible(cat,e[i])))return null
 const keep=(order??range(e.length)).filter(i=>!held.has(i))
 if(new Set(keep).size!==e.length-held.size||keep.some(i=>!e[i]))return null
 const doc=subsetTemplate(t,keep),front=await evaluateBuild(cat,doc.entries)
 if(front.collisions.truncated)return null
 const rows=plans(doc.entries,front,all,keep),anchors=[],mustAdd=new Set()
 const followup=new Set()
 for(const k of all){
  const prior=base[k],seq=rows[k],relevant=delay.filter(i=>prior[i].phase>0)
  // Never turn a failed component into a simulated support.
  const done=keep.filter(i=>seq[i].phase>0)
  for(const j of keep){
   if(seq[j].phase<0&&prior[j].phase>0)mustAdd.add(j)
   if(seq[j].phase>0&&prior[j].phase<0)return null
  }
  if(mustAdd.size)continue
  if(!relevant.length){
   for(const i of delay)seq[i]=prior[i]
   continue
  }
  if(!done.length)return null
  for(const i of relevant)followup.add(i)
  const accepted=new Set(done)
  const both=done.concat(delay)
  const sub=both.map(i=>e[i])
  // Rebuild the network using only genuinely scheduled previous components
  // with the actual remaining piece order. All unbuilt defaults are excluded.
  const remap=orderMap(both),link=v=>both.map(i=>v[i].filter(j=>remap[j]!=null).map(j=>remap[j]))
  const data={links:link(analysis.links),parents:link(analysis.parents),
   floor:both.map(i=>remap[analysis.floor[i]]),wall:both.map(i=>remap[analysis.wall[i]]),
   support:both.map(i=>analysis.support[i]),
   collisions:{issues:analysis.collisions.issues.filter(p=>remap[p.i]!=null&&remap[p.j]!=null)
    .map(p=>({i:remap[p.i],j:remap[p.j],state:p.state}))}}
  const end=simulate(cat,sub,data,{...args(k),fixed:new Set(range(done.length))})
  if(end.pending.some(i=>prior[both[i]].phase>=0))return note('end missing',k,end.pending.slice(0,4))
  const offset=done.reduce((m,i)=>Math.max(m,seq[i].phase),0)
  project(end,both,seq,offset,true)
  for(const i of relevant){
   const earlier=j=>accepted.has(j)||chain&&held.has(j)&&seq[j].phase>0&&seq[j].phase<seq[i].phase
   const possible=analysis.parents[i].filter(earlier).sort((x,y)=>Number(held.has(x))-Number(held.has(y)))
   const existing=anchors.find(a=>a.i===i)
   if(existing&&!earlier(existing.j))return note('reference not earlier',i,k,existing.j,seq[i].phase,seq[existing.j].phase,possible)
   if(existing)continue
   let o=possible.map(j=>({j,m:crossAnchor(e,i,j)})).find(x=>x.m)
   if(!o&&chain){
    const floor=analysis.floor[i],wall=analysis.wall[i]
    const j=seq[i].parent
    if(j>=0&&(j===floor||j===wall)&&earlier(j)&&!cat.classes[e[i].structure]?.rules?.bRequiresSnapping&&structureBody(cat,e[i]))
     o={j,m:{name:(j===floor?'地板':'墙面')+'依托 · 位置待现场核对',from:'',to:''},approx:true}
   }
   if(!o)return note('no anchor',i,k,seq[i],analysis.floor[i],analysis.wall[i],analysis.parents[i],possible,seq[seq[i].parent])
   anchors.push({i,j:o.j,label:snapInfo(e,i),parent:snapInfo(e,o.j),name:o.m.name,from:o.m.from,to:o.m.to,
    ...(held.has(o.j)?{later:true}:{}),...(o.approx?{approx:true}:{})})
  }
 }
 if(mustAdd.size)return {more:[...mustAdd]}
 if(followup.size!==delay.length)return null
 // No reduction in recorded snap quality or resolved support for any retained piece.
 for(const [k,i] of keep.entries()){
  if(analysis.snaps[i].state==='exact'&&front.snaps[k].state!=='exact')return note('pose',i)
  const ok=s=>['foundation','pillar','exempt','linked'].includes(s.state)
  if(ok(analysis.support[i])&&!ok(front.support[k]))return note('support',i)
 }
 return {rows,anchors}
}
function assess(all,rows,baseFlags,check){
 const proof={}
 for(const k of all){
  const was=baseFlags[k],now=check(rows[k])
  if(!allowChange(was,now))return note('regression',k,[...now.hits].filter(x=>!was.hits.has(x)).slice(0,4),[...now.unknown].filter(x=>!was.unknown.has(x)).slice(0,4),was.pending.size,now.pending.size)
  proof[k]={before:was.hits.size,after:now.hits.size,unknown:now.unknown.size,pending:now.pending.size,
   removed:[...was.hits].filter(id=>!now.hits.has(id)),
   batches:rows[k].reduce((m,r)=>Math.max(m,r.phase),0)}
 }
 return proof
}
// The raw array influences the representative Z band and equal-sum ties.
// Try moving a nearby real height earlier, never changing a coordinate.
function bandStarts(entries,goals,pins,baseIds){
 const candidates=new Set(),heights=new Set()
 for(const g of goals)for(const i of [g.first,g.last])heights.add(Math.floor(entries[i].loc.z))
 const a=prepare(cat,entries)
 for(const i of baseIds){
  if(a.rows[i].base||pins.has(i))continue
  const z=Math.floor(entries[i].loc.z)
  if([...heights].some(x=>Math.abs(x-z)<150))candidates.add(z)
 }
 const indices=baseIds.map((x,i)=>pins.has(i)?-1:x).filter(i=>i>=0)
 const out=[]
 const pivot=goals.flatMap(g=>[g.last,g.first])
 for(const h of candidates){
  const id=indices.find(i=>Math.floor(entries[i].loc.z)===h&&!a.rows[i].base)
  if(id!=null)pivot.push(id)
 }
 for(const i of new Set(pivot)){
  if(pins.has(i))continue
  const front=indices.indexOf(i)
  if(front<1)continue
  const order=indices.slice()
  order.splice(front,1);order.unshift(i)
  let n=0
  out.push(baseIds.map((x,k)=>pins.has(k)?x:order[n++]))
  if(out.length>=24)break
 }
 return out
}
export {staged,checker,plans,modes,assess,requested,resolved,validateGraph}
export async function search(t,r,opts={}){
 const e=t.entries,n=e.length,goals=requested(r),all=modes(r),pins=new Set()
 const result={target:r.target,sha:r.sha,goals,tries:0,verified:0,outcome:'review'}
 if(!goals.length){result.reason='no_pairs';return result}
 const safe=goals.filter(g=>g.safe)
 if(!safe.length){result.reason='reverse';return result}
 if(r.truncated||t.miscData||n>2000){result.reason=r.truncated?'truncated':n>2000?'size':'opaque';return result}
 for(const [i,v] of e.entries())if(isProtected(v.structure,cat.classes[v.structure])||v.miscEntryData)pins.add(i)
 const a=await evaluateBuild(cat,e),base=plans(e,a,all),check=checker(e)
 const baseFlags=Object.fromEntries(all.map(k=>[k,check(base[k])]))
 for(const g of goals)for(const k of g.paths)assert.ok(baseFlags[k].hits.has(g.id),'Expected hit '+k+' '+g.id)
 assert.equal(baseFlags.main.pending.size,r.main.pending)
 assert.equal(baseFlags.saved.pending.size,r.saved.pending)
 const candidates=[],seen=new Set(),start=range(n)
 function offer(ids){
  const s=ids.join()
  if(!seen.has(s)){seen.add(s);candidates.push(ids)}
 }
 const variants=[safe]
 if(safe.length>1){
  for(const b of [...new Set(safe.map(g=>g.last))].slice(0,12))variants.push(safe.filter(g=>g.last===b))
  if(safe.length<=10)for(const g of safe)variants.push([g])
 }
 const menu=variants.map(set=>({set,trials:arrangements(e,set,pins)}))
 for(const [k,{trials}] of menu.entries())(k?trials.slice(0,3):trials).forEach(offer)
 const top=menu[0].trials
 const needsBands=safe.some(g=>g.paths.some(k=>k!=='saved'))
 if(needsBands)for(const ids of top.slice(0,1))bandStarts(e,safe,pins,ids).forEach(offer)
 // Avoid broad changes when a small exchange is sufficient.
 const distance=ids=>ids.reduce((z,v,i)=>z+Number(v!==i),0)
 candidates.sort((x,y)=>distance(x)-distance(y))
 let best=0
 const fullScore=score(safe)
 for(const ids of candidates){
  if(ids.every((x,i)=>x===i))continue
  result.tries++
  const trial=quick(cat,e,a,ids,all)
  if(score(resolved(e,safe,trial,false))<=best)continue
  if(!assess(all,trial,baseFlags,check))continue
  result.verified++
  const edits=compactOrder(ids),text=stringifyTemplate(orderedCopy(t,expandOrder(n,edits))),actual=parseTemplate(text)
  const back=orderedCopy(actual,orderMap(ids))
  assert.equal(stringifyTemplate(back),stringifyTemplate(t))
  const evaluated=await evaluateBuild(cat,actual.entries)
  if(!validateGraph(a,evaluated,ids))continue
  const rows=plans(actual.entries,evaluated,all,ids)
  const success=resolved(e,safe,rows)
  if(score(success)<=best)continue
  const proof=assess(all,rows,baseFlags,check)
  if(!proof)continue
  best=score(success)
  result.full={edits,proof,sha:hash(text),cleared:success.map(g=>g.id),moved:distance(ids)}
  if(best===fullScore)break
 }
 if(best<fullScore){
  const tried=new Set()
  for(const items of variants){
   let held=[...new Set(items.map(g=>g.first))].sort((a,b)=>a-b)
   if(tried.has(held.join())||held.some(i=>pins.has(i)))continue
   tried.add(held.join())
   if(score(safe.filter(g=>held.includes(g.first)))<=best&&best>0)continue
   result.tries++
   let stage
   for(let pass=0;pass<4;pass++){
    stage=await staged(t,held,all,base,a)
    if(!stage?.more)break
    held=[...new Set(held.concat(stage.more))].sort((a,b)=>a-b)
    if(held.some(i=>pins.has(i)))break
   }
   if(process.env.ARK_SEQUENCE_TRACE)console.error('staged',held,!!stage?.rows)
   if(!stage?.rows)continue
   const success=resolved(e,safe,stage.rows)
   if(score(success)<=best)continue
   const proof=assess(all,stage.rows,baseFlags,check)
   if(!proof)continue
   result.verified++
   const detail={delay:held,anchors:stage.anchors,proof,cleared:success.map(g=>g.id),pending:a.plan.pending}
   phaseArchive(t,held,stage.anchors,a.plan.pending)
   result.phase=detail
   best=score(success)
   if(best===fullScore)break
  }
 }
 const solution=result.phase||result.full
 if(!solution){result.reason='verification';return result}
 result.outcome=result.phase?'phase':'full'
 result.left=goals.filter(g=>!solution.cleared.includes(g.id)).map(g=>g.id)
 result.conditional=solution.cleared.every(id=>goals.find(g=>g.id===id).paths.every(k=>k==='ground'))
 return result
}
