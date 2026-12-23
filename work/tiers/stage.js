// Optional, separate first phase. Never change the active file or revert
// material upgrades. A small second phase is documented for manual snapping.
import {isProtected} from '../exchange/base.js'
import {subsetTemplate,parseTemplate,stringifyTemplate} from '../exchange/exchange.js'
import {solve} from '../snap/solve.js'
import {simulate} from '../order/simulate.js'
import {evaluateBuild} from './buildability.js'

export function heldPieces(cat,template,report,fixed=new Set()){
 const ids=new Set()
 if(report.limited||fixed.size||report.changes.degraded.length||report.after.file.pending.length||report.scan.outside.length||
    report.scan.unknown||report.pairs.some(p=>p.rank==='unknown'))return []
 for(const item of report.pairs){
  if(!item.placed||item.test.state!=='hit'&&item.rawTest?.state!=='hit')continue
  if(item.first!==item.file?.[0]||!['clear','filtered'].includes(item.reverse.state))return []
  const e=template.entries[item.first],c=cat.classes[e.structure]
  if(!c||isProtected(e.structure,c)||c.rules?.bIsFoundation||c.rules?.bIsFenceFoundation||e.miscEntryData)return []
  ids.add(item.first)
 }
 return ids.size<=24?[...ids].sort((a,b)=>a-b):[]
}
function snapOn(cat,entries,i,j){
 const a=entries[i],b=entries[j]
 return solve(cat,b,a.structure,a.loc,a.rot.yaw).find(o=>
  Math.hypot(o.loc.x-a.loc.x,o.loc.y-a.loc.y,o.loc.z-a.loc.z)<=1&&
  ['pitch','yaw','roll'].every(k=>Math.abs((((o.rot[k]-a.rot[k])%360)+540)%360-180)<.25))
}
export async function verifyStage(cat,template,report,fixed=new Set(),progress=()=>{},stale=()=>false){
 const delay=heldPieces(cat,template,report,fixed)
 if(!delay.length)return null
 const dropped=new Set(delay),kept=template.entries.map((_,i)=>i).filter(i=>!dropped.has(i))
 const copy=subsetTemplate(template,kept),text=stringifyTemplate(copy),main=parseTemplate(text)
 if(main.entries.length!==kept.length||stringifyTemplate(main)!==text)throw Error('分步副本回读不一致')
 const position=new Map(kept.map((k,i)=>[k,i]))
 const blockers=[]
 for(const pair of report.pairs){
  if(dropped.has(pair.first)||dropped.has(pair.last))continue
  for(const [a,b,t] of [[pair.first,pair.last,pair.test],[pair.last,pair.first,pair.reverse]]){
   if(t.state==='hit')(blockers[position.get(b)]??=[]).push(position.get(a))
  }
 }
 const baseline=await evaluateBuild(cat,main.entries,{blockers},progress,stale)
 if(stale()||!baseline)return null
 if(baseline.plan.pending.length||baseline.file.pending.length||baseline.collisions.truncated||baseline.collisions.unknown.length||
  baseline.support.some((s,i)=>s.state==='unknown'||s.state!==report.after.support[kept[i]].state)||
  baseline.snaps.some((s,i)=>s.state!==report.after.snaps[kept[i]].state))return null
 const rest=simulate(cat,template.entries,report.after,{fixed:new Set(kept)})
 if(rest.pending.length)return null
 const steps=[]
 for(const i of delay){
  const anchor=(report.after.parents[i]||[]).filter(j=>position.has(j)).map(j=>({j,match:snapOn(cat,template.entries,i,j)})).find(p=>p.match)
  if(!anchor)return null
  const {j,match}=anchor
  steps.push({i,j,mainIndex:position.get(j),name:match.name,from:match.from,to:match.to,
   after:report.pairs.filter(p=>p.first===i&&p.test.state==='hit').map(p=>p.last)})
 }
 return {text,steps,kept,delay,rest,plan:baseline.plan,file:baseline.file}
}
