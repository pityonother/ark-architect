// Final targeted pass. Inserting between a railing and an immovable greenhouse
// can swap their placement order. Freeze one end and advance the other.
// Keep the smallest whole-file correction that passes both complete simulations.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import {gunzipSync} from 'node:zlib'
import {cat,hash,unique,material,loadSource} from './fleet.mjs'
import {arrangements,requested,plans,checker,assess,modes,resolved,validateGraph} from './sequence.mjs'
import {isProtected} from '../exchange/base.js'
import {evaluateBuild} from './buildability.js'
import {compactOrder,expandOrder,orderedCopy} from './order_copy.js'
import {parseTemplate,stringifyTemplate} from '../exchange/exchange.js'
import {simulate} from '../order/simulate.js'
globalThis.scheduler={yield:async()=>{}}
os.setPriority(0,os.constants.priority.PRIORITY_BELOW_NORMAL)
const dir='output/fleet/'
fs.mkdirSync(dir+'optimized',{recursive:true})
const indices=n=>Array.from({length:n},(_,i)=>i)
const orderMap=ids=>{const inv=[];ids.forEach((x,i)=>inv[x]=i);return inv}
function trials(e,goals,pinned){
 const identity=indices(e.length),seq=new Map()
 const add=v=>{if(!v.every((k,i)=>k===i)&&[...pinned].every(i=>v[i]===i))seq.set(v.join(),v)}
 const first=new Set(goals.map(g=>g.first)),last=new Set(goals.map(g=>g.last))
 for(const other of [first,last]){
  const fixed=new Set([...pinned,...other])
  for(const ids of arrangements(e,goals,fixed))add(ids)
 }
 for(const shift of [1,2,3,5,8,12]){
  const result=identity.slice(),slots=new Set([...pinned,...first,...last])
  for(const j of last){
   if(pinned.has(j))continue
   const min=Math.min(...goals.filter(g=>g.last===j).map(g=>g.first))
   let i=min-shift
   while(i>=0&&slots.has(i))i--
   if(i<0||i>j)continue
   result[i]=j;result[j]=i;slots.add(i)
  }
  add(result)
 }
 const dist=a=>a.reduce((t,v,i)=>t+(v!==i),0)
 return [...seq.values()].sort((x,y)=>dist(x)-dist(y))
}
function preliminary(a,e,ids,mode){
 const inv=orderMap(ids),near=x=>ids.map(i=>x[i].map(j=>inv[j]).sort((a,b)=>a-b))
 const data={links:near(a.links),parents:near(a.parents),floor:ids.map(i=>inv[a.floor[i]]??-1),wall:ids.map(i=>inv[a.wall[i]]??-1),
  support:ids.map(i=>a.support[i]),collisions:{issues:a.collisions.issues.map(p=>({i:inv[p.i],j:inv[p.j],state:p.state}))}}
 const p=simulate(cat,ids.map(i=>e[i]),data,{fileOrder:mode==='saved'||mode==='groundFile',pillars:mode.startsWith('ground')?'bottom':false})
 const rows=[]
 for(const v of p.rows){const i=ids[v.i];rows[i]={i,phase:v.phase,pos:v.pos,parent:ids[v.parent]??-1,root:ids[v.root]??-1}}
 return rows
}
const val=g=>g.paths.includes('main')?100000:g.paths.includes('saved')?100:1
const score=g=>g.reduce((v,r)=>v+val(r),0)
for(const filename of fs.readdirSync(dir+'decisions').filter(k=>k.endsWith('.json')).sort()){
 const fn=dir+'optimized/'+filename
 if(fs.existsSync(fn))continue
 const read=kind=>JSON.parse(fs.readFileSync(dir+kind+'/'+filename))
 const d=fs.existsSync(dir+'improved/'+filename)?read('improved'):read('decisions')
 const g=d.goals.filter(x=>x.safe)
 if(!g.length||d.full?.cleared.length===g.length)continue
 const file=unique.find(f=>filename.startsWith(f.hash))
 if(file.n>2000)continue
 const r=JSON.parse(gunzipSync(fs.readFileSync(dir+'raw/'+file.hash+'.json.gz'))).rows.find(x=>x.target===d.target)
 if(r.truncated)continue
 const t=material(loadSource(file),r.target).copy,e=t.entries
 if(t.miscData)continue
 const all=modes(r),a=await evaluateBuild(cat,e),base=plans(e,a,all),check=checker(e)
 const old=Object.fromEntries(all.map(k=>[k,check(base[k])]))
 const fixed=new Set(indices(e.length).filter(i=>e[i].miscEntryData||isProtected(e[i].structure,cat.classes[e[i].structure])))
 let best=score(g.filter(x=>d.full?.cleared.includes(x.id))),accepted=null
 const candidates=trials(e,g,fixed)
 for(const ids of candidates){
  const trial=Object.fromEntries(all.map(k=>[k,preliminary(a,e,ids,k)]))
  if(score(resolved(e,g,trial,false))<=best||!assess(all,trial,old,check))continue
  const edits=compactOrder(ids),text=stringifyTemplate(orderedCopy(t,expandOrder(e.length,edits))),copy=parseTemplate(text)
  assert.equal(stringifyTemplate(orderedCopy(copy,orderMap(ids))),stringifyTemplate(t))
  const updated=await evaluateBuild(cat,copy.entries)
  if(!validateGraph(a,updated,ids))continue
  const rows=plans(copy.entries,updated,all,ids),cleared=resolved(e,g,rows)
  if(score(cleared)<=best)continue
  const proof=assess(all,rows,old,check)
  if(!proof)continue
  best=score(cleared)
  accepted={sha:hash(text),moved:ids.filter((v,i)=>v!==i).length,edits,proof,cleared:cleared.map(x=>x.id)}
  if(best===score(g))break
 }
 if(accepted){
  fs.writeFileSync(fn,JSON.stringify({before:d.sha,full:accepted}))
  console.log(file.hash.slice(0,9),r.id,'whole',accepted.cleared.length,'of',g.length)
 }
}
console.log('Anchor-preserving pass complete')
