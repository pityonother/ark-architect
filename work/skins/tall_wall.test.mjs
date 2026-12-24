import {test} from 'node:test'
import assert from 'node:assert/strict'
import {existsSync,readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {fileURLToPath} from 'node:url'
import {join} from 'node:path'
import {Library} from './library.js'
import {drawParts,geometry} from './render.js'

function fixture(){
 // Mesh Y points down in UE Z. Verify transformed extent, not raw Z.
 const wall={s:0,n:2,tag:'Wall',parts:[['k',[1,0,0,3,0,0,1,-7,0,-1,0,150],['a','b']]]}
 const large={...structuredClone(wall),tag:'Wall_Large'}
 const cat={sets:[{}],looks:[wall,large],models:{k:{bounds:[-15,0,-150,15,300,150]}}}
 return {cat,large,wall}
}
test('repeat in actor Z, preserving rotation, material slots and source data',()=>{
 const {cat,large,wall}=fixture(),before=structuredClone(cat)
 const parts=drawParts(cat,large)
 assert.deepEqual(parts.map(p=>p[1][11]),[-300,0,300,600])
 for(const [k,m,slots] of parts){
  assert.equal(k,'k')
  assert.deepEqual(m.slice(0,11),wall.parts[0][1].slice(0,11))
  assert.deepEqual(slots,['a','b'])
 }
 assert.equal(drawParts(cat,wall),wall.parts)
 assert.deepEqual(drawParts(cat,large),parts)
 assert.deepEqual(cat,before)
})
test('preserve baked, full-height, multi-part and unmatched assemblies',()=>{
 for(const prepare of [
  ({large})=>{large.baked=true},
  ({large})=>{large.parts=Array(4).fill(large.parts[0])},
  ({cat})=>{cat.models.k.bounds[1]=-450;cat.models.k.bounds[4]=750},
  ({large})=>{large.n++},
  ({large})=>{large.parts[0][2].reverse()},
  ({large})=>{large.parts[0][1][11]-=150},
 ]){
  const f=fixture()
  prepare(f)
  assert.equal(drawParts(f.cat,f.large),f.large.parts)
 }
})
test('Elven lower pivot uses the centred single-wall mount',()=>{
 const {cat,large}=fixture()
 cat.sets[0].plugin='ElvenStructureSkins'
 large.parts[0][1][11]-=150
 assert.deepEqual(drawParts(cat,large).map(p=>p[1][11]),[-300,0,300,600])
})

const work=fileURLToPath(new URL('../',import.meta.url))
const assets=join(work,'output/skins/index'),group=join(work,'../local-data/collections/changqing-completed')
const json=p=>JSON.parse(readFileSync(p))
const installed=existsSync(join(assets,'all-catalog.json'))&&existsSync(join(group,'index.json'))
test('decoded Changqing tall wall meshes span four tiers with aligned normals and material groups',{skip:!installed},t=>{
 const cat=json(join(assets,'all-catalog.json'))
 const lib=new Library(cat,{...json(join(work,'snap/catalog.json')).classes,...json(join(work,'output/skins/snap/catalog.json')).classes})
 const get=k=>gunzipSync(readFileSync(join(assets,'shape',k+'.gz')))
 const seen=new Set()
 let walls=0
 for(const item of json(join(group,'index.json')).items){
  for(const e of json(join(group,item.native+'.json')).entries){
   const a=lib.resolve(e)
   if(a?.tag!=='Wall_Large')continue
   walls++
   if(seen.has(a.id))continue
   seen.add(a.id)
   for(const flip of [false,true]){
    const g=geometry(cat,a,get,flip),b=g.boundingBox
    assert.ok(Math.abs(b.min.y+600)<20&&Math.abs(b.max.y-600)<20)
    const parts=drawParts(cat,a)
    if(parts.length===4&&a.parts.length===1){
     const [key,,slots]=a.parts[0],{vertices,indices,groups}=cat.models[key]
     const {position:p,normal:n}=g.attributes
     assert.equal(p.count,4*vertices)
     assert.equal(g.groups.length,4*groups.length)
     for(let h=0;h<4;h++){
      for(let i=0;i<vertices;i++){
       const j=i+h*vertices
       assert.equal(p.getX(i),p.getX(j))
       assert.equal(p.getZ(i),p.getZ(j))
       assert.ok(Math.abs(p.getY(j)-p.getY(i)-300*h)<.001)
       for(let d=0;d<3;d++)assert.equal(n.array[3*i+d],n.array[3*j+d])
      }
      for(const [i,[start,count,slot]] of groups.entries()){
       assert.deepEqual(g.groups[h*groups.length+i],{start:start+h*indices,count,materialIndex:h*slots.length+slot})
       assert.ok(cat.materials[parts[h][2][slot]])
      }
     }
    }
    g.dispose()
   }
  }
 }
 assert.ok(walls>0)
 t.diagnostic(walls+' walls, '+seen.size+' distinct appearances, both flip states')
})
