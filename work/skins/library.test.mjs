// Run from work/. Full local validation with no game or network connection.
import fs from 'node:fs'
import z from 'node:zlib'
import {join} from 'node:path'
import assert from 'node:assert/strict'
import {Library,boxTags} from './library.js'
import {geometry,facing} from './render.js'
import {worldMatrix} from '../src/view.js'
import {surfacePose} from './placement.js'
import {garden} from './garden.js'
import {Vector3} from 'three'
import {parseTemplate,stringifyTemplate,makeEntry,newTemplate} from '../exchange/exchange.js'
import {baseEntry,hasSkin,isProtected} from '../exchange/base.js'
const root=process.env.ASA_STUDIO_CACHE||'output/skins/index'
const profile=process.env.ARK_SKIN_PROFILE||'all'
const json=f=>JSON.parse(fs.readFileSync(f))
const db={...json('snap/catalog.json').classes,...json('output/skins/snap/catalog.json').classes}
const data=json(join(root,profile+'-catalog.json'))
const lib=new Library(data,db)
assert.equal(data.schema,2)
const gc=Object.keys(db).find(k=>/Greenhouse/.test(k)&&db[k].tag==='Wall')
const gh={...makeEntry(gc),skin:'Preserve',skinId:22,skinVariant:55}
const records=[],models=new Set(),pictures=new Set(),tuples=new Set()
const get=k=>z.gunzipSync(fs.readFileSync(join(root,'shape',k+'.gz')))
const stats={...data.stats,boxDesigns:lib.boxes.length,boxChoices:0,buildingChoices:0,readOnly:0,checked:0,matched:0,exactBoxes:0,matchedEntries:0}
const coverage={}
const fixture=garden(lib)
if(fixture){
 assert.equal(lib.summary(fixture.entries).boxes,fixture.entries.length-34)
 assert.deepEqual(parseTemplate(stringifyTemplate(fixture)),fixture)
 assert(fixture.entries.every(e=>!hasSkin(e)||lib.resolve(e)))
}
for(const a of lib.looks){
 const set=data.sets[a.s],p=lib.paths(a)[0]
 assert.ok(set.skin&&set.skin.startsWith('/'))
 assert.ok(lib.meta(a.group).name)
 const label=[set.id,set.cid,set.skin,a.tag,a.n].join('/')
 assert(!tuples.has(label),label)
 tuples.add(label)
 let total=0
 for(const [k,xf,mats]of a.parts){
  assert(data.models[k]&&xf.length===12&&xf.every(Number.isFinite),label)
  const model=data.models[k]
  let pc=0
  for(const [first,len,slot]of model.groups){
   assert.equal(first,pc,label);pc+=len
   const d=data.materials[mats[slot]]
   assert(d,'missing material '+label)
   if(d.alpha>0)total+=len
   for(const id of [d.map,d.lit,d.orm,d.norm,d.ao,d.roughMap,d.metalMap])if(id)pictures.add(id)
  }
  assert.equal(pc,model.indices,label)
 }
 assert.ok(total>0,label)
 // Exercise every packed mesh and every box transform with the production decoder.
 if(a.decor||a.parts.some(p=>!models.has(p[0]))){
  const geo=geometry(data,a,get)
  assert.ok(Number.isFinite(geo.boundingSphere.radius)&&geo.boundingSphere.radius>0,label)
  const n=geo.attributes.position.count
  assert.equal(n,geo.attributes.normal.count)
  assert.equal(n,geo.attributes.uv.count)
  assert.ok(geo.index.array.every(v=>v<n))
  assert.ok(geo.attributes.normal.array.every(Number.isFinite))
  for(const [id] of a.parts)models.add(id)
  geo.dispose()
 }
 if(!p){
  assert.equal(a.decor,false)
  stats.readOnly++
  continue
 }
 assert(!isProtected(p,db[p]))
 assert(!lib.can(a,gh))
 const e=lib.apply(makeEntry(p),a)
 assert.equal(e.structure,p)
 assert.equal(lib.resolve(e)?.id,a.id,label)
 if(!a.decor){stats.buildingChoices++;continue}
 stats.boxChoices++
 const box=lib.makeBox(a,{x:37.5,y:55,z:20})
 assert.equal(box.rot.pitch,90)
 assert.equal(db[box.structure].tag,a.tag)
 assert.equal(box.skin,set.skin)
 assert.equal(box.skinId,set.id)
 assert.equal(box.skinVariant,set.cid)
 assert.ok(!isProtected(box.structure,db[box.structure]))
 assert.ok(lib.resolve(box)===a)
 assert.equal(lib.resolve({...box,skinId:0x7fffffff}),undefined)
 assert(!lib.resolve({...box,skinData:{...box.skinData,stringParams:['unknown']}}))
 const def=lib.apply(box,a)
 assert.deepEqual(box,def)
 records.push(box)
 coverage[set.plugin]=(coverage[set.plugin]||0)+1
}
assert.equal(stats.boxChoices,data.stats.decor)
assert.equal(models.size,data.stats.models)
// Check each mesh independently so correctly facing parts cannot mask an
// inverted part of a multi-mesh skin. Mirror parity is checked as well.
for(const key of models){
 const simple={parts:[[key,[1,0,0,0,0,1,0,0,0,0,1,0],[]]]}
 for(const mirror of [true,false]){
  const g=geometry(data,simple,get,mirror)
  const q=facing(g.attributes.position.array,g.attributes.normal.array,g.index.array)
  assert(q>=-.15,key+' face orientation '+q)
  g.dispose()
 }
}
for(const k of pictures){
 const bytes=fs.readFileSync(join(root,'maps2',k+'.webp'))
 assert(bytes.subarray(8,12).toString()==='WEBP')
 assert.equal(bytes.length,bytes.readUInt32LE(4)+8)
}
for(const e of data.known){
 stats.checked++
 const a=lib.resolve(e)
 if(a){
  stats.matched++;stats.matchedEntries+=e.uses
  if(a.decor)stats.exactBoxes+=e.uses
  assert(lib.observedCount(e))
  assert.equal(lib.apply(e,a),e)
 }
}
for(let j=0;j<records.length;j+=1000){
 const t={...newTemplate('cosmetic tests'),entries:[gh,...records.slice(j,j+1000)],snapOverrides:[1]}
 for(const mode of ['all','observed','bare']){
  const temp=lib.export(t,mode),r=parseTemplate(stringifyTemplate(temp))
  assert.deepEqual(temp,r)
  assert.deepEqual(r.entries[0],gh)
  assert.deepEqual(r.snapOverrides,t.snapOverrides)
  for(let i=1;i<r.entries.length;i++){
   const e=r.entries[i]
   assert.equal(e.structure,t.entries[i].structure)
   assert.deepEqual(e.loc,t.entries[i].loc)
   assert.deepEqual(e.rot,t.entries[i].rot)
   if(mode==='bare')assert(!hasSkin(e))
   if(mode==='observed'&&hasSkin(e))assert(lib.observedCount(e)>0)
   if(mode==='all')assert.equal(lib.resolve(e)?.id,lib.resolve(t.entries[i])?.id)
  }
 }
 const bare={...t,entries:t.entries.map(baseEntry)}
 assert.deepEqual(lib.carry(t,bare),t)
}
if(records.length){
 const g=lib.boxes.find(g=>g.choices.length===3)
 if(g)for(const a of g.choices){
  const e=lib.apply(records[0],a,true)
  assert.equal(db[e.structure].tag,a.tag)
  assert.deepEqual(e.loc,records[0].loc)
  assert.deepEqual(e.rot,records[0].rot)
 }
 assert.throws(()=>lib.apply(gh,lib.boxes[0].first,true))
}
for(const normal of [{x:0,y:0,z:1},{x:0,y:0,z:-1},{x:0,y:-1,z:0},{x:.48,y:.64,z:.6}]){
 const pt={x:0,y:0,z:0}
 const pose=surfacePose({pt,normal},pt,'surface',73,7)
 const axis=new Vector3(1,0,0).transformDirection(worldMatrix(pose))
 assert.ok(axis.distanceTo(new Vector3(normal.x,normal.z,normal.y))<.000001)
 for(const k of ['x','y','z'])assert.equal(pose.loc[k],normal[k]*7)
 assert.equal(surfacePose({pt,normal},pt,'up',0,0).rot.pitch,90)
}
console.log(stats)
fs.writeFileSync(join(root,profile+'-validation.json'),JSON.stringify({stats,coverage},null,2))
