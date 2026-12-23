import fs from 'node:fs'
import assert from 'node:assert/strict'
import {sources} from './fixtures.mjs'
import {audit} from '../snap/audit.js'
import {analyze} from './analyze.js'
import {simulate} from './simulate.js'
import {stringifyTemplate,parseTemplate} from '../exchange/exchange.js'
import {batchSize} from './plan.js'
const json=k=>JSON.parse(fs.readFileSync(new URL(k,import.meta.url)))
const c=json('../snap/catalog.json');c.collision=json('../collision/shapes.json')
const data={}
for(const [group,ts] of Object.entries(sources())){
 const list=[]
 for(const t of ts){
  const raw=stringifyTemplate(t),e=t.entries,n=e.length,report=await audit(c,e)
  const a=await analyze(c,e,report)
  const {rows,batches,order,pending,bands}=a.plan,built=new Set()
  let last,base=true
  for(const i of order){
   const r=rows[i]
   assert(!r.base||base);base=r.base
   if(last?.band===r.band)assert(r.reverse?last.sum>=r.sum:last.sum<=r.sum)
   if(last?.base===r.base)assert(last.key<=r.key)
   last=r
  }
  assert.equal(new Set(order).size,n)
  for(const batch of batches){
   assert(batch.length<=batchSize&&batch.length>0)
   for(const i of batch){
    const r=rows[i]
    if(r.parent!==-1)assert(built.has(r.parent))
    if(r.root!==-1&&r.root!==i)assert(built.has(r.root))
    assert(!built.has(i))
   }
   batch.forEach(i=>built.add(i))
  }
  assert.equal(built.size+pending.length,n)
  const foot=simulate(c,e,a,{pillars:'bottom'}),strict=simulate(c,e,a,{avoidOverlap:true})
  const alt=simulate(c,e,a,{pillars:true})
  assert.equal(raw,stringifyTemplate(t));assert.equal(stringifyTemplate(parseTemplate(raw)),raw)
  const count=(list,fn)=>list.filter(fn).length
  const x={entries:n,bands,atSameIndex:count(rows,r=>r.i===r.pos),tied:count(rows,r=>r.tie),foundationGroup:count(rows,r=>r.base),batches:batches.length,scheduled:built.size,delayed:count(rows,r=>r.deferred&&r.phase>0),pending:pending.length,assumingBottomGround:n-foot.pending.length,bottomCount:foot.assumptions,assumingPillarGround:n-alt.pending.length,avoidOverlap:n-strict.pending.length,overlap:count(a.collisions.issues,r=>r.state==='overlap'),possible:count(a.collisions.issues,r=>r.state==='possible'),unknownCollision:a.collisions.unknown.length,exact:count(report,r=>r.state==='exact')}
  for(const key of ['linked','foundation','pillar','overhang','conditional','exempt','unknown'])x[key]=count(a.support,s=>s.state===key)
  if(group==='demo'||group==='wikily')console.log(t.name,alt.pending.slice(0,6).map(i=>[i,c.classes[e[i].structure]?.tag,alt.rows[i].reason]),x.scheduled,n,x.delayed,x.overlap,x.possible,[...new Set(pending.map(i=>rows[i].reason))])
  list.push(x)
 }
 const total={files:ts.length}
 for(const x of list)for(const [k,v] of Object.entries(x))total[k]=(total[k]||0)+v
 console.log(group,JSON.stringify(total))
 data[group]={total,...(group==='local'?{}:{list})}
}
fs.writeFileSync(new URL('./study.json',import.meta.url),JSON.stringify(data,null,2))
