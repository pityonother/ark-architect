// Second pass: an earlier part can disturb a tied sort band or batch boundary.
// Try delaying a few compatible neighbours on existing anchors. Never weaken
// the no-regression checks, even when prior entries have no body data.
import fs from 'node:fs'
import assert from 'node:assert/strict'
import {gunzipSync} from 'node:zlib'
import os from 'node:os'
import {cat,loadSource,material,unique,hash} from './fleet.mjs'
import {evaluateBuild} from './buildability.js'
import {simulate} from '../order/simulate.js'
import {staged,checker,plans,modes,assess,requested,resolved} from './sequence.mjs'
import {phaseArchive} from './order_copy.js'
import {isProtected} from '../exchange/base.js'
const root='output/fleet/'
const range=n=>Array.from({length:n},(_,i)=>i)
const flags=k=>({fileOrder:k==='saved'||k==='groundFile',pillars:k.startsWith('ground')?'bottom':false})
function preview(e,a,held,k,base,check,old){
 const active=range(e.length).filter(i=>!held.has(i)),inv=[]
 active.forEach((x,i)=>inv[x]=i)
 const near=x=>active.map(i=>x[i].filter(j=>inv[j]!=null).map(j=>inv[j]))
 const move=x=>active.map(i=>inv[x[i]]??-1)
 const cut={links:near(a.links),parents:near(a.parents),floor:move(a.floor),wall:move(a.wall),
  support:active.map(i=>a.support[i]),collisions:{issues:a.collisions.issues.filter(p=>inv[p.i]!=null&&inv[p.j]!=null)
   .map(p=>({i:inv[p.i],j:inv[p.j],state:p.state}))}}
 const q=simulate(cat,active.map(i=>e[i]),cut,flags(k))
 const rows=base.map(r=>({...r,phase:-1}))
 for(const r of q.rows){
  const i=active[r.i]
  if((r.phase<0)!==(base[i].phase<0))return false
  rows[i]={i,phase:r.phase,pos:r.pos,parent:active[r.parent]??-1,root:active[r.root]??-1}
 }
 const after=check(rows)
 return [...after.hits].every(v=>old.hits.has(v))&&[...after.unknown].every(v=>old.unknown.has(v))
}
const score=(g)=>g.paths.includes('main')?100000:g.paths.includes('saved')?100:1
function options(e,a,orig){
 const layers=new Set(orig.map(i=>a.plan.rows[i].key)),kinds=new Set(orig.map(i=>e[i].structure))
 const similar=range(e.length).filter(i=>!orig.includes(i)&&kinds.has(e[i].structure)&&!e[i].miscEntryData&&
  !isProtected(e[i].structure,cat.classes[e[i].structure])&&a.parents[i]?.some(j=>!orig.includes(j)))
 const eligible=similar.filter(i=>layers.has(a.plan.rows[i].key))
 const dist=i=>Math.min(...orig.map(j=>Math.abs(i-j)))
 const near=(eligible.length?eligible:similar).sort((x,y)=>dist(x)-dist(y)||x-y)
 const variants=[],seen=new Set()
 const offer=ids=>{
  if(!ids.length)return
  const series=[...new Set(ids)].sort((a,b)=>a-b)
  if(seen.has(series.join()))return
  seen.add(series.join());variants.push(series)
 }
 for(const i of near.slice(0,20))offer([i])
 for(let len=2;len<=6;len++){
  for(let i=0;i<8;i++)offer(near.slice(i,i+len))
  const sorted=[...near].sort((x,y)=>x-y)
  for(let i=0;i<5;i++)offer(sorted.slice(i,i+len))
 }
 const first=near.slice(0,15)
 for(let i=0;i<first.length;i++)for(let j=i+1;j<first.length;j++)offer([first[i],first[j]])
 for(let i=0;i<first.length;i++)for(let j=i+1;j<first.length;j++)for(let k=j+1;k<first.length;k++)offer([first[i],first[j],first[k]])
 return variants
}
async function improve(f,r,d,previous){
 const t=material(loadSource(f),r.target).copy,e=t.entries
 const a=await evaluateBuild(cat,e),all=modes(r),base=plans(e,a,all),check=checker(e)
 const g=requested(r).filter(x=>x.safe),old=Object.fromEntries(all.map(k=>[k,check(base[k])]))
 const groups=[g,g.filter(x=>x.paths.includes('main')||x.paths.includes('saved')),g.filter(x=>x.paths.includes('main'))]
 const sum=v=>v.reduce((z,x)=>z+score(x),0)
 const used=new Set()
 let best=sum(g.filter(x=>(d.phase||d.full)?.cleared.includes(x.id)))
 let n=0,truth=0
 const budget=Number(process.env.ARK_REFINE||205)
 for(const set of groups){
  if(!set.length||sum(set)<=best)continue
  const orig=[...new Set(set.map(x=>x.first))].sort((x,y)=>x-y)
  if(used.has(orig.join()))continue
  used.add(orig.join())
  let priority=all.slice()
  const front=await staged(t,orig,all,base,a)
  let extras=[]
  if(front?.rows){
   priority.sort((x,y)=>Number(!!assess([x],front.rows,old,check))-Number(!!assess([y],front.rows,old,check)))
  }else if(front?.more)extras.push(front.more)
  if(previous)extras.unshift(previous.filter(i=>!orig.includes(i)))
  // Replay neighbours found by the expanded search, always under the
  // identical input bytes and all the current validation requirements.
  const seed=seeds[r.sha]
  if(seed)extras.unshift(seed.filter(i=>!orig.includes(i)))
  extras.push(...options(e,a,orig))
  let limit=0
  for(const ext of extras){
   if(!ext.length||++limit>budget)continue
   const h=[...new Set(orig.concat(ext))].sort((x,y)=>x-y)
   const mask=new Set(h)
   if(h.some(i=>isProtected(e[i].structure,cat.classes[e[i].structure])||e[i].miscEntryData))continue
   n++
   if(!(seed&&h.join()===seed.join())&&priority.some(k=>!preview(e,a,mask,k,base[k],check,old[k])))continue
   truth++
   const s=await staged(t,h,all,base,a)
   if(!s?.rows)continue
   const solved=resolved(e,g,s.rows)
   if(sum(solved)<=best)continue
   const proof=assess(all,s.rows,old,check)
   if(!proof)continue
   phaseArchive(t,h,s.anchors,a.plan.pending)
   const cleared=solved.map(x=>x.id)
   const step={delay:h,anchors:s.anchors,pending:a.plan.pending,proof,cleared}
   d={...d,phase:step,outcome:'phase',conditional:solved.every(x=>x.paths.every(k=>k==='ground')),
    left:d.goals.filter(x=>!cleared.includes(x.id)).map(x=>x.id),refined:true}
   delete d.reason
   best=sum(solved)
   break
  }
 }
 return {...d,searches:n,followups:truth}
}
globalThis.scheduler={yield:async()=>{}}
os.setPriority(0,os.constants.priority.PRIORITY_BELOW_NORMAL)
fs.mkdirSync(root+'improved',{recursive:true})
const seeds=JSON.parse(fs.readFileSync('tiers/sequence_seeds.json')),prior=new Map(),queue=[]
for(const file of fs.readdirSync(root+'decisions').filter(f=>f.endsWith('.json'))){
 const d=JSON.parse(fs.readFileSync(root+'decisions/'+file))
 const left=d.left||d.goals.map(x=>x.id)
 if(!d.goals.some(g=>g.safe&&left.includes(g.id)))continue
 const f=unique.find(f=>file.startsWith(f.hash))
 const path=root+'improved/'+file
 if(fs.existsSync(path)&&!process.env.REDO)continue
 if(process.argv[2]&&!file.startsWith(process.argv[2]))continue
 const one=JSON.parse(gunzipSync(fs.readFileSync(root+'raw/'+f.hash+'.json.gz')))
 const r=one.rows.find(r=>r.target===d.target)
 assert.equal(r.sha,d.sha)
 if(!f||r.truncated||f.n>2000||one.opaque)continue
 queue.push({f,r,d,path})
}
console.log('Additional cases',queue.length)
for(const {f,r,d,path} of queue){
 const t=Date.now()
 const out=await improve(f,r,d,prior.get(f.hash))
 if(out.refined)prior.set(f.hash,out.phase.delay)
 fs.writeFileSync(path+'.tmp',JSON.stringify(out));fs.renameSync(path+'.tmp',path)
 console.log(f.hash.slice(0,8),r.id,out.searches,out.followups,Date.now()-t,out.refined||false,out.phase?.delay.length,(out.left||out.goals).length)
}
