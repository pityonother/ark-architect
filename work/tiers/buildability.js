import {audit} from '../snap/audit.js'
import {analyze} from '../order/analyze.js'
import {simulate} from '../order/simulate.js'
import {checkCollisions,structureBody} from '../collision/collision.js'
import {probePair,placementQuery} from './placement.js'
import {referenceFor} from './relative.js'
import references from './witnesses.json' with {type:'json'}

export {probePair}
export const proofSize=references.checked-references.excluded
const key=d=>d.i+'-'+d.j
const yieldUI=()=>globalThis.scheduler?.yield?.()??new Promise(resolve=>setTimeout(resolve,0))
export function staticDelta(catalog,original,after,before=null,now=null){
 before??=checkCollisions(catalog,original)
 now??=checkCollisions(catalog,after)
 const oldKeys=new Set(before.issues.map(key)),newKeys=new Set(now.issues.map(key))
 const added=now.issues.filter(d=>!oldKeys.has(key(d)))
 return {before,now,added,removed:before.issues.filter(d=>!newKeys.has(key(d))),
  limited:before.truncated||now.truncated||!!(before.unknown.length+now.unknown.length)}
}
export async function evaluateBuild(catalog,entries,options={},progress=()=>{},stale=()=>false){
 const snaps=await audit(catalog,entries,(i,n)=>progress('吸附',i,n))
 if(stale())return null
 const a=await analyze(catalog,entries,snaps,options,progress,stale)
 if(!a||stale())return null
 a.snaps=snaps
 a.file=simulate(catalog,entries,a,{...options,fileOrder:true})
 return a
}
function direction(plan,i,j){
 const a=plan.rows[i],b=plan.rows[j]
 if(a.phase<0||b.phase<0)return null
 return a.phase<b.phase||a.phase===b.phase&&a.pos<b.pos?[i,j]:[j,i]
}
const equalSet=(a=[],b=[])=>a.length===b.length&&a.every(x=>b.includes(x))
function compareRows(before,after){
 const diff={support:[],snaps:[],links:[],phase:[],parent:[],root:[],order:[],filePhase:[],pending:[],restored:[],degraded:[],unknown:[]}
 const pending=new Set(before.plan.pending),now=new Set(after.plan.pending)
 for(let i=0;i<before.plan.rows.length;i++){
  const a=before.plan.rows[i],b=after.plan.rows[i],s=before.support[i],t=after.support[i]
  if(s.state!==t.state||s.kind!==t.kind||t.foundation!==s.foundation||s.limit!==t.limit)diff.support.push(i)
  if(before.snaps[i].state!==after.snaps[i].state)diff.snaps.push(i)
  if(after.snaps[i].state==='unknown'||t.state==='unknown')diff.unknown.push(i)
  if(!equalSet(before.links[i],after.links[i])||!equalSet(before.parents[i],after.parents[i]))diff.links.push(i)
  if(a.phase!==b.phase)diff.phase.push(i)
  if(a.pos!==b.pos)diff.order.push(i)
  if(a.root!==b.root)diff.root.push(i)
  if(a.parent!==b.parent)diff.parent.push(i)
  if(before.file.rows[i].phase!==after.file.rows[i].phase)diff.filePhase.push(i)
  if(!pending.has(i)&&now.has(i))diff.pending.push(i)
  if(pending.has(i)&&!now.has(i))diff.restored.push(i)
  if(s.state!==t.state&&['unknown','conditional','overhang','isolated','unlinked','unsupported'].includes(t.state)||
    before.snaps[i].state==='exact'&&after.snaps[i].state!=='exact')diff.degraded.push(i)
 }
 return diff
}
function comparePair(cat,src,dst,before,after,pair){
 const {i,j}=pair
 const sorted=direction(after.plan,i,j),file=direction(after.file,i,j)
 const [first,last]=sorted??[j,i]
 const run=(entries,plan,x,y)=>probePair(cat,entries[x],entries[y],entries[plan.rows[x].parent])
 const test=run(dst,after.plan,last,first),reverse=run(dst,after.plan,first,last)
 const original=run(src,before.plan,last,first),oldReverse=run(src,before.plan,first,last)
 const rawTest=file?run(dst,after.file,file[1],file[0]):null
 const prior=direction(before.plan,i,j)
 const priorTest=prior?run(src,before.plan,prior[1],prior[0]):null
 const inherited=test.state==='hit'&&original.state==='hit'&&priorTest?.state==='hit'&&prior?.[0]===first
 const orderSensitive=test.state!==reverse.state&&(test.state==='hit'||reverse.state==='hit')
 const known=referenceFor(references,dst[i],dst[j])
 const rank=!sorted||test.state==='unknown'?'unknown':test.state==='hit'?(inherited?'inherited':'new'):
  rawTest?.state==='hit'||orderSensitive?'order':test.state
 return {...pair,first,last,test,reverse,original,oldReverse,priorTest,file,rawTest,known,rank,inherited,orderSensitive,placed:!!sorted,
  sameBatch:!!sorted&&after.plan.rows[first].phase===after.plan.rows[last].phase}
}
function scenarios(cat,entries,data,pairs,options){
 const fixed=options.fixed||new Set()
 const table=mode=>{
  const blockers=[]
  for(const {first,last,test,reverse,rawTest,file,original,oldReverse} of pairs){
   for(const [i,j,probe] of [[last,first,test],[first,last,reverse]]){
    if(fixed.has(i))continue
    const seen=mode==='file'&&file?.[1]===i?rawTest:probe
    if(mode!=='all'&&seen?.state!=='hit')continue
    if(mode==='new'&&(i===last?original:oldReverse).state==='hit'&&
       direction(data.previousPlan,i,j)?.[0]===j)continue
    ;(blockers[i]??=[]).push(j)
   }
  }
  return blockers
 }
 const sim=(mode)=>simulate(cat,entries,data,{...options,fileOrder:mode==='file',blockers:table(mode)})
 return {probes:sim('probes'),file:sim('file'),conservative:sim('all'),newOnly:sim('new')}
}
// A changed query can touch a neighbour even if its full collision hull
// didn't raise a UI warning. Search its swept bounds independently of SAT
// display tolerances. The baseline is measured in the same direction.
export async function scanQueries(cat,src,dst,before,after,delta,progress=()=>{},stale=()=>false,trackAll=false){
 const result={tested:0,unknown:0,hits:[],outside:[],missing:0,limited:false,oldHits:0}
 const placed=after.plan.rows,order=[...placed].filter(r=>r.phase>=0).sort((a,b)=>a.phase-b.phase||a.pos-b.pos)
 const known=new Set(delta.added.map(key)),cache=[],bodies=dst.map(e=>structureBody(cat,e)?.box)
 const changed=dst.map((e,i)=>trackAll||e.structure!==src[i].structure)
 const earlier=[]
 for(let k=0;k<order.length;k++){
  const {i,parent,phase}=order[k]
  if(stale())return null
  if(k%40===39){progress('排查其他放置命中',k,order.length);await yieldUI()}
  if(phase===0){earlier.push(i);continue}
  const q=placementQuery(cat,dst[i],dst[parent]),box=q?.field?.bounds
  if(!box||!bodies[i]){result.missing++;earlier.push(i);continue}
  for(const j of earlier){
   if(!changed[i]&&!changed[j])continue
   const b=bodies[j]
   if(!b||b[3]<box[0]||b[0]>box[3]||b[4]<box[1]||b[1]>box[4]||b[5]<box[2]||b[2]>box[5])continue
   if(result.tested>=60000){result.limited=true;return result}
   result.tested++
   const probe=probePair(cat,dst[i],dst[j],dst[parent],q)
   if(probe.state==='unknown'){result.unknown++;continue}
   if(probe.state!=='hit')continue
   const old=before.plan.rows[i].parent
   const oldTest=probePair(cat,src[i],src[j],src[old],cache[i]??=placementQuery(cat,src[i],src[old]))
   const d=direction(before.plan,i,j)
   const inherited=oldTest.state==='hit'&&d?.[0]===j
   const hit={first:j,last:i,inherited,points:probe.points,sweeps:probe.sweeps,
    previousFirst:d?.[0]??null,prior:oldTest.state,priorReason:oldTest.reason,
    uncertain:!!(probe.uncertainSnap||probe.dynamicFloor||probe.uncertainComponent||oldTest.uncertainSnap||oldTest.dynamicFloor||oldTest.uncertainComponent)}
   result.hits.push(hit)
   if(inherited)result.oldHits++
   else{
    const ref={i:Math.max(i,j),j:Math.min(i,j)}
    if(!known.has(key(ref))&&result.outside.length<500)
     result.outside.push(comparePair(cat,src,dst,before,after,{...ref,extra:true}))
    else if(!known.has(key(ref)))result.limited=true
   }
  }
  earlier.push(i)
 }
 return result
}
// Keep baseline support eligibility separate from an intentionally pessimistic
// test where every new static intersection would block a later construction.
export async function compareBuild(cat,src,dst,{fixed=new Set(),delta=null,before:nullOrBase=null,
 progress=()=>{},stale=()=>false,...settings}={}){
 if(src.length!==dst.length)throw Error('构件数不同，无法按模板编号比对')
 if(src.length>5000)throw Error('单次支撑复核上限 5,000 件。请在工坊按施工区分组后复核。')
 const options={...settings,fixed}
 const update=name=>(stage,d,n)=>progress(name+' · '+stage,d,n)
 const before=nullOrBase??await evaluateBuild(cat,src,options,update('换材前'),stale)
 if(!before||stale())return null
 const after=src===dst?before:await evaluateBuild(cat,dst,options,update('换材后'),stale)
 if(!after||stale())return null
 delta??=staticDelta(cat,src,dst,before.collisions,after.collisions)
 const changes=compareRows(before,after)
 const pairs=[],limit=Math.min(delta.added.length,1500)
 for(let i=0;i<limit;i++){
  if(stale())return null
  const h=delta.added[i]
  if(fixed.has(h.i)&&fixed.has(h.j))continue
  pairs.push(comparePair(cat,src,dst,before,after,h))
  if(i%20===19){progress('检查相交对',i+1,limit);await yieldUI()}
 }
 const scan=await scanQueries(cat,src,dst,before,after,delta,progress,stale)
 if(!scan||stale())return null
 const limited=delta.limited||delta.added.length>limit||!!changes.unknown.length||before.support.some(s=>s.state==='unknown')||
  scan.limited||!!scan.missing||after.plan.pending.length>0||before.plan.pending.length>0
 let ground=null
 if(!options.pillars&&!options.terrain&&!fixed.size&&after.plan.pending.length&&
    after.support.some(s=>s.kind==='pillar'&&s.state==='conditional')&&
    !after.support.some(s=>s.kind==='foundation'||s.kind==='fence')){
  // A second, explicitly hypothetical run. Never use its results to show
  // verified pair order, mark a real contact, or propose removing pillars.
  const bottom={...options,pillars:'bottom'}
  ground={before:simulate(cat,src,before,bottom),after:simulate(cat,dst,after,bottom)}
 }
 const sims=scenarios(cat,dst,{...after,previousPlan:before.plan},pairs,options)
 return {before,after,delta,changes,pairs,scan,scenarios:sims,limited,ground}
}
