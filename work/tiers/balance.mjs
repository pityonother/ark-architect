// Preserve batch boundaries by shifting available pieces at the same height,
// including the case where only the original array order still conflicts.
import fs from 'node:fs'
import os from 'node:os'
import {unique,cat,loadSource,material} from './fleet.mjs'
import {marks,dir,rawRead,solution} from './select_fleet.mjs'
import {staged,checker,plans,modes,assess,requested,resolved,arrangements} from './sequence.mjs'
import {compactOrder,phaseArchive,expandOrder} from './order_copy.js'
import {isProtected} from '../exchange/base.js'
import {evaluateBuild} from './buildability.js'
import {trial} from './projection.mjs'
globalThis.scheduler={yield:async()=>{}}
os.setPriority(0,os.constants.priority.PRIORITY_BELOW_NORMAL)
fs.mkdirSync(dir+'balanced',{recursive:true})
const score=v=>v.reduce((z,g)=>z+(g.paths.includes('main')?100000:g.paths.includes('saved')?100:1),0)
const uniq=a=>[...new Set(a)].sort((x,y)=>x-y)
const indices=n=>Array.from({length:n},(_,i)=>i)
const cache=new Map()
for(const f of unique){
 const raw=rawRead(f)
 if(process.argv[2]&&!f.hash.startsWith(process.argv[2]))continue
 for(const r of raw.rows.filter(marks)){
  const dst=dir+'balanced/'+f.hash+'-'+r.id+'.json',was=solution(f,r)
  const goals=requested(r).filter(x=>x.safe),extra=goals.filter(g=>!was.cleared?.includes(g.id))
  if(!extra.length||r.truncated||raw.opaque||f.n>2000)continue
  const t=material(loadSource(f),r.target).copy,e=t.entries,all=modes(r),a=await evaluateBuild(cat,e)
  const base=plans(e,a,all),check=checker(e),orig=Object.fromEntries(all.map(k=>[k,check(base[k])]))
  let best=score(goals.filter(g=>was.cleared?.includes(g.id))),n=0,full=0
  const total=score(goals),pinned=new Set(e.flatMap((v,i)=>isProtected(v.structure,cat.classes[v.structure])||v.miscEntryData?[i]:[]))
  const combos=new Map(),allIds=indices(e.length),carry=was.delay||[],first=uniq(goals.map(g=>g.first))
  function add(mask,order=null,immediate=false){
   const ids=uniq(mask),key=ids.join()+'|'+(order?JSON.stringify(compactOrder(order)):'')
   if(!ids.length||ids.some(i=>pinned.has(i))||combos.has(key)||order&&[...pinned].some(i=>order[i]!==i))return
   let possible=score(goals.filter(g=>ids.includes(g.first)||order&&!ids.includes(g.last)))
   if(possible<=best)return
   combos.set(key,{ids,order,immediate,possible})
  }
  const cached=cache.get(f.hash)
  if(cached)add(cached.delay,cached.frontEdits?expandOrder(f.n,cached.frontEdits):null,true)
  if(carry.length){
   for(const ar of arrangements(e,extra,new Set([...pinned,...carry])))add(carry,ar,true)
   for(const g of extra){
    if(!g.paths.includes('saved')||g.first>=g.last)continue
    for(let z=1;z<=16;z++)for(const [i,j] of [[g.first,g.last+z],[g.last,g.first-z]]){
     if(j<0||j>=e.length||carry.includes(j))continue
     const o=allIds.slice();o[i]=j;o[j]=i;add(carry,o)
    }
   }
  }
  const anchors=uniq(extra.map(g=>g.first))
  const extras=allIds.filter(i=>!pinned.has(i)&&!first.includes(i)&&!carry.includes(i)&&
   anchors.some(j=>e[i].structure===e[j].structure||Math.abs(e[i].loc.z-e[j].loc.z)<1&&/Railing|Wall|Ceiling/.test(e[i].structure))&&
   a.parents[i].some(j=>!first.includes(j)))
  const near=i=>Math.min(...anchors.map(j=>Math.abs(j-i)))
  extras.sort((a,b)=>near(a)-near(b)||a-b)
  // Batch size is five. A receiver may move before its old neighbour
  // after one removal. Preserve the prior count modulo five with independent
  // lower-band parts. These candidates still require complete re-evaluation.
  if(carry.length&&extra.some(g=>g.paths.includes('main'))){
   const limit=Math.max(...extra.map(g=>base.main[g.first].phase))
   const previous=allIds.filter(i=>!pinned.has(i)&&!first.includes(i)&&!carry.includes(i)&&
    base.main[i].phase>0&&base.main[i].phase<limit&&a.parents[i].some(j=>!first.includes(j))&&
    !cat.classes[e[i].structure]?.rules?.bIsFoundation&&!cat.classes[e[i].structure]?.rules?.bIsFenceFoundation)
   const ranks=previous.sort((x,y)=>Math.abs(limit-base.main[x].phase)-Math.abs(limit-base.main[y].phase))
   const nearby=ranks.filter(i=>/Railing|SlopedWall|Wall_|Roof|Ceiling/.test(e[i].structure))
   const rail=ranks.filter(i=>/Railing/.test(e[i].structure))
   const entry=uniq(first.concat(carry))
   for(const len of [4,3,2,1,5])for(const items of [rail,nearby,ranks])for(let j=0;j<40&&j+len<=items.length;j++)add(entry.concat(items.slice(j,j+len)))
   for(let i=0;i<ranks.length;i++)add(entry.concat(ranks[i]))
  }
  for(const starting of [uniq(first.concat(carry)),first]){
   add(starting)
   const lists=[extras,extras.filter(i=>anchors.some(j=>Math.abs(e[j].loc.z-e[i].loc.z)<1)),extras.slice().sort((x,y)=>x-y)]
   for(let len of [5-starting.length%5,1,2,3,4,5,6,7,8,9,10]){
    for(const list of lists)for(let i=0;i<Math.min(14,list.length);i++)add(starting.concat(list.slice(i,i+len)))
   }
  }
  if(anchors.length>2){
   for(let count=anchors.length-1;count>0;count--){
    for(let i=0;i<anchors.length;i++){
     const cut=anchors.concat(anchors).slice(i,i+count)
     for(const start of [carry,first.filter(i=>!anchors.includes(i))]){
      add(start.concat(cut))
      for(let t=1;t<5;t++)add(start.concat(cut,extras.slice(0,t)))
     }
    }
   }
  }
  if(f.n<500)for(let i=0;i<extras.length;i++)for(let j=0;j<i;j++)add(first.concat(extras[i],extras[j]))
  let initial=all.slice()
  if(r.ground)initial.unshift(...initial.splice(initial.indexOf('groundFile'),1))
  if(!carry.length&&extra.some(g=>g.paths.includes('main')))initial.unshift(...initial.splice(initial.indexOf('main'),1))
  const ceiling=Number(process.env.MAX_BALANCE|| (f.n>1000?1150:500))
  for(const {ids,order,possible,immediate} of [...combos.values()].sort((a,b)=>b.possible-a.possible||Number(b.immediate)-Number(a.immediate)||a.ids.length-b.ids.length)){
   if(best===total||n>=ceiling)break
   if(possible<=best)continue
   n++
   const keep=(order||allIds).filter(i=>!ids.includes(i))
   if(!immediate&&initial.some(k=>!trial(e,a,keep,k,base[k],orig[k],check)))continue
   const z=await staged(t,ids,all,base,a,true,order)
   full++
   if(!z?.rows)continue
   const cleared=resolved(e,goals,z.rows)
   if(score(cleared)<=best)continue
   const proof=assess(all,z.rows,orig,check)
   if(!proof)continue
   const frontEdits=order?compactOrder(order):null
   phaseArchive(t,ids,z.anchors,a.plan.pending,frontEdits)
   const phase={proof,delay:ids,anchors:z.anchors,pending:a.plan.pending,cleared:cleared.map(g=>g.id),frontEdits}
   fs.writeFileSync(dst+'.tmp',JSON.stringify({before:r.sha,phase}));fs.renameSync(dst+'.tmp',dst)
   best=score(cleared);cache.set(f.hash,phase)
   console.log('improved',f.hash.slice(0,10),r.id,n,cleared.length,'of',goals.length,'delay',ids.length)
  }
  console.log('processed',f.hash.slice(0,10),r.id,n,full,best,total)
 }
}
