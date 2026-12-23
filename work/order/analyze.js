import {auditSupport} from '../support/support.js'
import {checkCollisions} from '../collision/collision.js'
import {inspectPlacement} from '../snap/diagnostics.js'
import {simulate} from './simulate.js'
export async function analyze(catalog,entries,report,options={},progress=()=>{},stale=()=>false){
 const links=[],parents=[],wall=[],floor=[]
 const support=await auditSupport(catalog,entries,(d,n)=>progress('支撑',d,n),{links,parents,grounded:options.grounded})
 if(stale())return null
 const collisions=checkCollisions(catalog,entries)
 for(let i=0;i<entries.length;i++){
  if(stale())return null
  const info=inspectPlacement(catalog,entries,entries[i],{index:i,auditRow:report[i],support:support[i]})
  floor[i]=info.floor;wall[i]=info.wall
  report[i].diagnostic={state:info.state,summary:info.summary}
  if(i%128===127){
   progress('放置',i+1,entries.length)
   await (globalThis.scheduler?.yield?.()??new Promise(resolve=>setTimeout(resolve,0)))
  }
 }
 if(stale())return null
 const analysis={links,parents,wall,floor,support,collisions}
 analysis.plan=simulate(catalog,entries,analysis,options)
 return analysis
}
