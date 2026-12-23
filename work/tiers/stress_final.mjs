// Read the exact output files. Isolate the consequence of rejecting only
// residual, newly observed contacts. This never promotes a speculative hit
// into a claim that the server will refuse a placement.
import assert from 'node:assert/strict'
import {inflateRawSync} from 'node:zlib'
import fs from 'node:fs'
import {strFromU8,unzipSync} from 'fflate'
import {cat,unique,hash} from './fleet.mjs'
import {dir} from './select_fleet.mjs'
import {parseTemplate} from '../exchange/exchange.js'
import {evaluateBuild} from './buildability.js'
import {simulate} from '../order/simulate.js'
globalThis.scheduler={yield:async()=>{}}
const db=JSON.parse(fs.readFileSync('tiers/fleet-index.json'))
const results={}
const range=n=>Array.from({length:n},(_,i)=>i)
function testSim(e,ids,a,opts,triggers,locked=0){
 const inv=[]
 ids.forEach((x,k)=>inv[x]=k)
 const block=[]
 for(const x of triggers){
  const [i,j]=[inv[x.first],inv[x.last]]
  if(i==null||j==null)continue
  ;(block[j]??=[]).push(i)
  if(x.reverse==='hit')(block[i]??=[]).push(j)
 }
 return simulate(cat,e,a,{...opts,fixed:new Set(range(locked)),blockers:block})
}
function merge(into,ids,plan){
 for(const j of plan.pending){
  const r=plan.rows[j]
  into.set(ids[j],{source:ids[j],blocker:ids[r.blockedBy]??null,batch:!!r.atCommit,reason:r.reason})
 }
}
let comparisons=0
for(const f of unique){
 const file=db.files[f.hash]
 for(const r of file.rows.filter(x=>x.left||x.groundLeft)){
  const key=f.hash+'-'+r.id
  const path=dir+'stocks/'+f.hash,info=JSON.parse(fs.readFileSync(path+'.json')).files[r.id]
  let buf=fs.readFileSync(path+'.bin').subarray(info.pos,info.pos+info.len)
  if(!info.z)buf=inflateRawSync(buf)
  assert.equal(info.sha,hash(buf))
  const stages=info.z?unzipSync(buf):null
  const manifest=stages?JSON.parse(strFromU8(stages['alignment.json'])):null
  const start=parseTemplate(strFromU8(stages?stages[manifest.stages[0].filename]:buf)).entries
  const end=stages?parseTemplate(strFromU8(stages[manifest.stages[1].filename])).entries:[]
  const ids=stages?manifest.stages[0].ids:range(f.n),later=stages?manifest.stages[1].ids:[]
  if(!stages)assert.ok(!r.fix)
  const front=await evaluateBuild(cat,start)
  async function simulateCase(opts,contacts){
   const past=new Map()
   const first=testSim(start,ids,front,opts,contacts)
   merge(past,ids,first)
   if(stages){
    const built=first.rows.filter(r=>r.phase>0).map(r=>r.i)
    const joined=built.map(i=>start[i]).concat(end),mapping=built.map(i=>ids[i]).concat(later)
    const second=testSim(joined,mapping,await evaluateBuild(cat,joined),opts,contacts,built.length)
    merge(past,mapping,second)
   }
   return past
  }
  const summary=results[key]={sha:info.sha,scenarios:{}}
  for(const k of ['main','saved','ground']){
   const hits=r.contacts.filter(x=>x.paths[k]===false)
   if(!hits.length)continue
   const opts={fileOrder:k==='saved',pillars:k==='ground'?'bottom':false}
   const baseline=await simulateCase(opts,[])
   if(k==='main')assert.equal(baseline.size,r.pending)
   const pressure=await simulateCase(opts,hits)
   const added=[...pressure.values()].filter(x=>!baseline.has(x.source))
   const lost=[...baseline.keys()].filter(i=>!pressure.has(i))
   const direct=added.filter(x=>x.blocker!=null).length
   summary.scenarios[k]={hits:hits.length,base:baseline.size,total:pressure.size,added,lost,direct,downstream:added.length-direct}
   comparisons++
  }
 }
}
assert.equal(Object.keys(results).length,db.stats.affected)
fs.writeFileSync(dir+'pressure.json',JSON.stringify(results))
for(const k of ['main','saved','ground']){
 const rows=Object.values(results).map(v=>v.scenarios[k]).filter(Boolean)
 console.log(k,rows.length,'pending delta',rows.reduce((n,x)=>n+x.added.length,0),'downstream',rows.reduce((n,x)=>n+x.downstream,0),'maximum',Math.max(...rows.map(x=>x.added.length)))
}
console.log(comparisons,'post-correction scenarios')
