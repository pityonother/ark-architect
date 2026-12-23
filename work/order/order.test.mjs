import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import {prepare,sortedIndices,scanBatch} from './plan.js'
import {simulate,asCSV} from './simulate.js'
import {analyze} from './analyze.js'
import {audit} from '../snap/audit.js'
const catalog={classes:{plain:{rules:{bRequiresSnapping:true}},base:{rules:{bIsFoundation:true}},fence:{rules:{bIsFenceFoundation:true}},pillar:{rules:{bIsFoundation:true,bOnlyFoundationIfSnappedToFoundation:true}}}}
const e=(x,z=0,structure='plain',y=0)=>({loc:{x,y,z},rot:{pitch:0,yaw:0,roll:0},structure})
test('Base pass, fence pass, first-seen group and strict Z bucket, including negative heights',()=>{
 const entries=[e(4,0),e(3,-.001),e(4,74.999),e(2,75),e(1,150),e(8,80,'base'),e(9,80,'fence')]
 const copy=structuredClone(entries)
 const {rows,indices}=prepare(catalog,entries)
 assert.equal(rows[3].key,75)
 assert.equal(rows[2].key,0);assert.equal(rows[1].key,0)
 assert.deepEqual(indices.slice(0,2),[5,6])
 assert(rows[0].reverse&&rows[0].tie)
 assert.equal(rows[0].band,1)
 assert(!rows[3].reverse);assert(rows[4].reverse)
 assert.deepEqual(entries,copy)
 const b=prepare(catalog,[e(0,110),e(0,0),e(0,60),e(0,-74.001)])
 assert.equal(b.rows[2].key,110);assert.equal(b.rows[3].key,-75)
})
test('XY diagonal uses X+Y. Empty first pass carries no direction change',()=>{
 assert.deepEqual(sortedIndices(catalog,[e(-1,0,'plain',20),e(6),e(2,100),e(9,100)]),[1,0,3,2])
 for(const n of [0,1,2,8,9,10,31,100,401,2000]){
  const entries=Array.from({length:n},(_,i)=>e((i*137)%17))
  const order=sortedIndices(catalog,entries)
  assert.equal(new Set(order).size,n)
  assert.deepEqual(order.map(i=>entries[i].loc.x),entries.map(x=>x.loc.x).sort((a,b)=>a-b))
 }
})
test('Batch skips built and disabled, does not consume rejected candidates, starts again at zero',()=>{
 const indices=[8,4,6,3,2,9,1,5,0,7]
 assert.deepEqual(scanBatch(indices,i=>i!==8,new Set([6]),new Set([4])),[3,2,9,1,5])
 assert.deepEqual(scanBatch(indices,()=>true,new Set([6,3,2,9,1,5]),new Set([4])),[8,0,7])
})
const info=(kinds,links,pairs=[])=>({support:kinds.map(kind=>({kind,state:kind==='foundation'?'foundation':'linked'})),links,parents:links,collisions:{issues:pairs}})
test('Only earlier batches supply support. Locked base shifts order without renumbering the source',()=>{
 const entries=[e(300,0),e(0,0,'base'),e(600,0),e(900,0),e(1200,0)]
 const a=info(['part','foundation','part','part','part'],[[1,2],[0],[0,3],[2,4],[3]])
 const p=simulate(catalog,entries,a)
 assert.deepEqual(p.batches,[[1],[0],[2],[3]]);assert.deepEqual(p.pending,[4])
 assert.equal(p.rows[2].root,1)
 const q=simulate(catalog,entries,a,{fixed:new Set([1])})
 assert.deepEqual(q.batches,[[0],[2],[3]])
 assert(!q.order.includes(1));assert.equal(q.rows[1].phase,0)
})
test('No infinite loop for floating cycles. Base assumptions are distinct from the above column',()=>{
 const entries=[e(0,0,'pillar'),e(0,300,'pillar'),e(0,600)]
 const a=info(['pillar','pillar','part'],[[1],[0,2],[1]])
 assert.equal(simulate(catalog,entries,a).pending.length,3)
 const b=simulate(catalog,entries,a,{pillars:'bottom'})
 assert.equal(b.assumptions,1);assert.deepEqual(b.batches,[[0],[1],[2]])
 assert.equal(b.rows[2].root,0)
 assert.equal(simulate(catalog,entries,a,{pillars:true}).assumptions,2)
})
test('Overlaps are conditional, with a second check inside the batch. Identical positions are deferred',()=>{
 const a=info(['foundation','foundation'],[[],[]],[{i:0,j:1,state:'overlap'}])
 const entries=[e(0,0,'base'),e(30,0,'base')]
 assert.equal(simulate(catalog,entries,a).pending.length,0)
 const p=simulate(catalog,entries,a,{avoidOverlap:true})
 assert.deepEqual(p.pending,[1]);assert(asCSV(p,entries,()=>'=SUM(A1)').includes("'=SUM"))
 entries[1].loc.x=0
 assert.equal(simulate(catalog,entries,a).pending.length,1)
})
test('Original examples fit conditional planning with no collisions and order unchanged',async()=>{
 const load=k=>JSON.parse(fs.readFileSync(new URL('../'+k+'.json',import.meta.url)))
 const c=load('snap/catalog');c.collision=load('collision/shapes')
 for(const [name,n,b] of [['starter',43,9],['showcase',351,71]]){
  const t=load('snap/'+name),raw=JSON.stringify(t)
  const a=await analyze(c,t.entries,await audit(c,t.entries))
  assert.equal(a.plan.batches.length,b);assert.equal(a.plan.batches.flat().length,n)
  assert.deepEqual(a.plan.pending,[]);assert.deepEqual(a.collisions.issues,[])
  assert.equal(JSON.stringify(t),raw)
 }
})
