import {test} from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import zlib from 'node:zlib'
import {simulate} from '../order/simulate.js'
import {baseTemplate} from '../exchange/base.js'
import {makeCatalog,planUpgrade,upgrade} from './convert.js'
import {pose,samePose} from './relative.js'
const read=f=>JSON.parse(fs.readFileSync(new URL('../'+f,import.meta.url)))
const cat=read('snap/catalog.json')
cat.collision=read('collision/shapes.json')
const idx=makeCatalog(cat,read('mesh/meshes.json'))
const sample=read('wikily/cache/library.json').items.find(x=>x.id==='212').files[0]
const doc=baseTemplate(JSON.parse(zlib.gunzipSync(fs.readFileSync(new URL('../wikily/cache/gzip/'+sample.hash+'.gz',import.meta.url)))))
const variant=target=>upgrade(doc,planUpgrade(doc,idx,{target}))
const api=()=>import('./buildability.js')
test('saved layouts compare rigid relative poses, preserving orientation and positional tolerances',()=>{
 const a={loc:{x:40,y:10,z:250},rot:{yaw:35}},b={loc:{x:40,y:160,z:260},rot:{pitch:4,yaw:-8,roll:3}}
 const turn=e=>({loc:{x:330-e.loc.y,y:175+e.loc.x,z:e.loc.z+50},rot:{...e.rot,yaw:e.rot.yaw+90}})
 assert(samePose(pose(a,b),pose(turn(a),turn(b))))
 assert(!samePose(pose(a,b),pose(a,{...b,rot:{...b.rot,yaw:b.rot.yaw+.06}})))
 assert(!samePose(pose(a,b),pose(a,{...b,loc:{...b.loc,z:b.loc.z+.11}})))
})
test('a pillar-only build reports unavailable ground evidence separately from a bottom-pillar sensitivity run',async()=>{
 const {compareBuild}=await api()
 const f=read('wikily/cache/library.json').items.find(x=>x.id==='198').files[0]
 const src=baseTemplate(JSON.parse(zlib.gunzipSync(fs.readFileSync(new URL('../wikily/cache/gzip/'+f.hash+'.gz',import.meta.url)))))
 const upgraded=upgrade(src,planUpgrade(src,idx,{target:'金属'}))
 const r=await compareBuild(cat,src.entries,upgraded.entries)
 assert(r.limited);assert.equal(r.before.plan.pending.length,849);assert.equal(r.after.plan.pending.length,849)
 assert.equal(r.changes.pending.length,0);assert.equal(r.ground?.before.assumptions,81)
 assert.equal(r.ground?.after.assumptions,81)
 assert.deepEqual(r.ground.after.pending,[373,422,456])
 assert.equal(r.pairs.every(p=>!p.placed&&p.rank==='unknown'),true)
})
test('unmodified batches use prior defaults, optional saved order and direction-specific blockers affect collection and recheck',()=>{
 const c={classes:{a:{rules:{bIsFoundation:true}}}},a=[3,1,2,4,5,6].map(x=>({structure:'a',loc:{x,y:0,z:0}}))
 const data={links:a.map(()=>[]),parents:a.map(()=>[]),support:a.map(()=>({state:'foundation',kind:'foundation'})),collisions:{issues:[]}}
 const p=simulate(c,a,data)
 assert.deepEqual(p.batches,[[1,2,0,3,4],[5]])
 const alt=simulate(c,a,data,{fileOrder:true,blockers:[[1],[0],[],[],[],[0]]})
 assert.deepEqual(alt.batches,[[0,2,3,4]])
 assert.deepEqual(alt.pending,[1,5]);assert.equal(alt.rows[1].blockedBy,0)
 assert.equal(alt.rows[1].atCommit,true);assert.equal(alt.rows[5].blockedBy,0)
 assert.equal(alt.rows[0].pos,0)
 assert.deepEqual(simulate(c,a,data,{fileOrder:true,blockers:[[1]]}).pending,[])
 assert.deepEqual(simulate(c,a,data,{fixed:new Set([0]),blockers:[[],[0]]}).pending,[1])
})
test('the two target templates have 18 and 2 distinct new static pairs, despite matching geometry and snaps for every edited entry',async()=>{
 const {staticDelta}=await api()
 for(const [target,count] of [['金属',18],['泰克',2]]){
  const a=variant(target),d=staticDelta(cat,doc.entries,a.entries)
  assert.equal(a.entries.length,615);assert.equal(d.before.issues.length,19)
  assert.equal(d.added.length,count);assert.equal(d.removed.length,target==='金属'?2:0)
  assert.equal(d.limited,false)
  assert.equal(a.entries.filter((e,i)=>doc.entries[i].structure!==e.structure).length,607)
 }
})
test('normal probes use actual directions, include the sweep and classify by source, never by either side ignoring the other',async()=>{
 const {probePair}=await api(),m=variant('金属').entries,t=variant('泰克').entries
 const contact=probePair(cat,m[436],m[434])
 assert.equal(contact.count,1)
 assert.equal(contact.reason,'mask')
 assert.equal(contact.ignore,928);assert.equal(contact.otherFlags,128)
 assert.equal(probePair(cat,m[434],m[436]).ignore,318)
 const roof=probePair(cat,t[449],t[344])
 assert.equal(roof.count,3);assert.equal(roof.reason,'different')
 assert.equal(probePair(cat,t[344],t[449]).count,9)
 assert.equal(probePair(cat,t[450],t[344]).count,1)
 const same=probePair(cat,m[436],m[437]);assert.equal(same.state,'clear')
 const copy=structuredClone(m[436])
 assert.equal(probePair(cat,m[436],copy).state,'hit')
 assert.equal(probePair(cat,m[436],{...copy,structure:'/mod/missing'}).state,'unknown')
})
test('metal and Tek report actual support and entry-order evidence with stable source indices and no edits to the input',async()=>{
 const {compareBuild}=await api(),snapshot=JSON.stringify(doc)
 for(const target of ['金属','泰克']){
  const a=variant(target),text=JSON.stringify(a)
  const r=await compareBuild(cat,doc.entries,a.entries)
  assert.equal(r.pairs.length,target==='金属'?18:2)
  assert.equal(r.changes.support.length,0);assert.equal(r.changes.snaps.length,0)
  assert.equal(r.changes.phase.length,0)
  assert.equal(r.before.plan.batches.length,123);assert.equal(r.after.plan.batches.length,123)
  assert.equal(r.after.plan.pending.length,0)
  assert.equal(r.after.snaps.filter(x=>x.state==='exact').length,614)
  assert.equal(r.after.snaps[608].state,'none')
  assert.equal(r.after.support[608].state,'exempt')
  assert.equal(r.after.support.filter(x=>x.state==='foundation').length,70)
  assert.equal(r.after.support.filter(x=>x.state==='pillar').length,36)
  assert.equal(r.after.support.filter(x=>x.state==='linked').length,501)
  assert.equal(r.after.support.filter(x=>x.state==='exempt').length,8)
  assert.equal(r.pairs.filter(x=>x.test.state==='unknown').length,0)
  assert.equal(r.scan.hits.length,20);assert.equal(r.scan.oldHits,20)
  assert.equal(r.scan.outside.length,0);assert.equal(r.limited,false)
  assert.deepEqual(r.scenarios.newOnly.pending,[])
  assert.equal(r.scenarios.conservative.pending.length,target==='金属'?14:2)
  assert.deepEqual(r.scenarios.probes.pending,target==='金属'?[337]:[])
  assert.deepEqual(r.scenarios.file.pending,target==='金属'?[337]:[])
  assert.equal(r.pairs.filter(h=>h.known?.exact.bare>0).length,target==='金属'?16:0)
  assert.equal(r.pairs.filter(h=>h.rank==='filtered').length,target==='金属'?7:2)
  if(target==='金属'){
   const p=r.pairs.find(h=>h.last===337)
   assert.deepEqual([p.first,p.last,p.test.points,p.test.count,p.reverse.state,p.original.state,p.rank],[336,337,2,9,'clear','hit','inherited'])
   assert.deepEqual([r.after.plan.rows[336].phase,r.after.plan.rows[337].phase],[105,106])
   assert.equal(r.scenarios.file.rows[337].atCommit,true)
   assert.equal(r.pairs.find(h=>h.first===371).rank,'order')
  }
  if(target==='泰克'){
   assert.deepEqual(r.pairs.map(x=>[x.first,x.last]).sort(),[[344,449],[344,450]])
   assert.equal(r.pairs.every(x=>x.test.reason==='different'),true)
  }
  assert.equal(JSON.stringify(a),text)
 }
 assert.equal(JSON.stringify(doc),snapshot)
})
