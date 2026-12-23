import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import zlib from 'node:zlib'
import {unzipSync,strFromU8} from 'fflate'
import {parseTemplate} from '../exchange/exchange.js'
import {makeCatalog,plansFor,upgrade,serialize,archive,hasSkin,ALL,unify,defaultSource} from './convert.js'
const read=p=>fs.readFileSync(new URL('../'+p,import.meta.url))
const lib=JSON.parse(read('wikily/cache/library.json'))
const cat=JSON.parse(read('snap/catalog.json')),db=cat.classes,idx=makeCatalog(cat,JSON.parse(read('mesh/meshes.json')))
const raw=id=>zlib.gunzipSync(read('wikily/cache/gzip/'+lib.items.find(w=>w.id===id).files[0].hash+'.gz'))
const original=raw('212'),t=parseTemplate(original.toString('utf8'))
function clean(text){
 const copy=parseTemplate(text)
 const ordinary=copy.entries.filter(e=>db[e.structure]?.material!=='温室')
 assert.equal(ordinary.filter(hasSkin).length,0)
 for(const e of ordinary){
  assert.equal(e.skin,'None')
  assert.equal(e.skinId,0)
  assert.equal(e.skinVariant,0)
  assert.deepEqual(e.skinData,{floatParams:[],stringParams:[],objectParams:[],nameParams:[]})
 }
 return copy
}
test('#212 defaults cover every foundation, ceiling and quarter ceiling in a mixed building',()=>{
 assert.equal(t.entries.filter(hasSkin).length,570)
 const plans=plansFor(t,idx)
 for(const [target,total] of [['金属',607],['泰克',607]]){
  const p=plans[target]
  assert.equal(p.source,ALL)
  assert.equal(p.replaced,total)
  const a=clean(serialize(t,p,idx))
  assert.deepEqual(a,upgrade(t,p))
  for(const [tag,count] of [['Floor_Square',70],['Ceiling_Square',32],['Ceiling_Quarter',66]]){
   const group=a.entries.filter(e=>db[e.structure].tag===tag)
   assert.equal(group.length,count)
   assert.ok(group.every(e=>db[e.structure].material===target))
  }
  assert.deepEqual(a.snapOverrides,t.snapOverrides)
  for(const [i,e] of t.entries.entries()){
   const ignore=({structure,skin,skinData,skinId,skinVariant,...keep})=>keep
   assert.deepEqual(ignore(a.entries[i]),ignore(e))
  }
 }
 assert.deepEqual(t,JSON.parse(original))
})
test('a locked greenhouse record stays complete, ordinary buildings discard all cosmetic fields',()=>{
 const g=JSON.parse(raw('161')).entries[398]
 const x={...t,entries:[t.entries[20],t.entries[2],g,t.entries[3],t.entries[62],{...t.entries[607],skinData:{nameParams:['test']},extra:123}],snapOverrides:[2]}
 const p=plansFor(x,idx,{locked:new Set([0]),enabled:new Set([x.entries[1].structure])}).泰克
 const a=clean(serialize(x,p,idx))
 assert.equal(p.replaced,1)
 assert.equal(a.entries[5].extra,123)
 assert.equal(db[a.entries[1].structure].material,'泰克')
 for(const i of [0,2,3,4,5])assert.equal(a.entries[i].structure,x.entries[i].structure)
 assert.equal(x.entries[2].skinId,1155064)
 assert.deepEqual(a.entries[2],g)
 const doc=JSON.parse(raw('161'))
 for(const p of Object.values(plansFor(doc,idx))){
  const result=clean(serialize(doc,p,idx))
  const idxs=[...p.green]
  assert.equal(idxs.length,166)
  assert.deepEqual(idxs.map(i=>result.entries[i]),idxs.map(i=>doc.entries[i]))
 }
 const narrow=plansFor(t,idx,{source:'木制'}).泰克
 assert.equal(narrow.replaced,358)
 assert.equal(clean(serialize(t,narrow,idx)).entries[20].structure,t.entries[20].structure)
})
test('mixed grades resolve to a single existing tier with the greatest coverage',()=>{
 for(const [id,level,n] of [['212','石制',607],['1165','木制',995],['428','木制',629]]){
  const a=parseTemplate(raw(id).toString('utf8'))
  const {t:b,info,level:m,plan}=unify(a,idx)
  assert.equal(defaultSource(info.sources),ALL)
  assert.equal(m,level,id)
  assert.equal(plan.skipped,0,id)
  assert.equal(plan.replaced+plan.same,n,id)
  assert.equal(b.entries.filter(e=>idx.sources.has(e.structure)&&db[e.structure].material===level).length,n)
  assert.deepEqual(b.entries.map(e=>e.bIsFlipped),a.entries.map(e=>e.bIsFlipped))
  assert.deepEqual(unify(b,idx).t,b)
 }
})
test('a door with no matching frame or an unsupported flip is kept',()=>{
 const doc=structuredClone(t)
 doc.entries[62].bIsFlipped=true
 doc.entries[66].loc.z+=50000
 const p=plansFor(doc,idx).泰克
 assert.ok(!p.swaps.has(62)&&!p.swaps.has(66))
 assert.equal(p.replaced,605)
 assert.equal(p.skipped,2)
 assert.ok(p.swaps.has(389))
 assert.ok(!plansFor(doc,idx).温室)
})
test('same material is no change and all exported schemes use base buildings',()=>{
 const p=plansFor(t,idx,{source:'木制'})
 assert.equal(p.木制.swaps.size,0)
 clean(serialize(t,p.木制,idx))
 const bundle=unzipSync(archive(t,p,idx,'212').bytes)
 assert.ok(bundle['212-base.json'])
 for(const [name,content] of Object.entries(bundle))if(name.endsWith('.json'))clean(strFromU8(content))
})
