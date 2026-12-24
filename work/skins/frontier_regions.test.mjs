import {test} from 'node:test'
import assert from 'node:assert/strict'
import {existsSync,readFileSync} from 'node:fs'
import {gzipSync,gunzipSync} from 'node:zlib'
import {fileURLToPath} from 'node:url'
import {join} from 'node:path'
import {geometry} from './render.js'
import {partsFor} from '../atelier/styles.js'
import {Library} from './library.js'
import {allowedSlots} from '../paint/paint.js'
import packSkins from '../desktop/skin_regions.cjs'

const work=fileURLToPath(new URL('..',import.meta.url))
const index=join(work,'output/skins/index')
const base=join(index,'frontier-colors')
const demos=join(work,'../local-data/collections/changqing-video')
const read=f=>JSON.parse(readFileSync(f))

test('UV2 stream follows signed normals even with an odd vertex count',()=>{
 const matrix=[1,0,0,0,0,1,0,0,0,0,1,0]
 const m={vertices:3,indices:3,bounds:[0,0,0,1,1,1],groups:[[0,3,0]],dyeUV:1}
 const cat={models:{k:m},sets:[{}]},a={s:0,parts:[['k',matrix,['wood']]]}
 const bytes=new Uint8Array(57)
 new Uint16Array(bytes.buffer,30,3).set([0,1,2])
 bytes.set([0,0,127,0,0,127,0,0,127],36)
 const uv=new Uint16Array([0,0,15360,0,0,15360])
 bytes.set(new Uint8Array(uv.buffer),45)
 for(const flip of [false,true]){
  const g=geometry(cat,a,()=>bytes,flip)
  assert.deepEqual(g.attributes.uv1.array,uv)
  assert.equal(g.attributes.uv.getX(1),0)
 }
 assert.throws(()=>geometry(cat,a,()=>bytes.slice(0,45)),/模型数据不完整/)
 delete m.dyeUV
 assert.equal(geometry(cat,a,()=>bytes.slice(0,45)).attributes.uv1,undefined)
})

test('local masked UVs and region slots survive desktop packing and native preview',{
 skip:!existsSync(join(base,'index.json'))||!existsSync(join(demos,'index.json'))
},t=>{
 const d=read(join(base,'index.json')),assets=new Map()
 const cat=packSkins(add=>{
  add('skin-catalog',gzipSync(readFileSync(join(index,'all-catalog.json'))))
  for(const key of Object.keys(d.models))add('skin-m-'+key,readFileSync(join(index,'shape',key+'.gz')))
 },(k,v)=>assets.set(k,v),index)
 const lib=new Library(cat,{...read(join(work,'snap/catalog.json')).classes,...read(join(work,'output/skins/snap/catalog.json')).classes})
 const decoded=new Map()
 for(const [key,name] of Object.entries(d.models)){
  const mesh=gunzipSync(assets.get('skin-m-'+key)),original=gunzipSync(readFileSync(join(index,'shape',key+'.gz')))
  assert.deepEqual(mesh.subarray(0,original.length),original)
  assert.deepEqual(mesh.subarray(original.length),gunzipSync(readFileSync(join(base,name))))
  decoded.set(key,mesh)
 }
 let n=0
 for(const row of read(join(demos,'index.json')).items){
  const project=read(join(demos,row.native+'.json'))
  for(const e of project.entries){
   const a=lib.resolve(e)
   if(cat.sets[a?.s]?.plugin!=='DevKit/Frontier'||!e.colors.length)continue
   const parts=partsFor(e,lib)
   assert(parts.length>0)
   for(const [slot,id] of e.colors.entries())if(id){
    assert(allowedSlots(e).includes(slot))
    assert(parts.some(p=>p.slot===slot))
   }
   for(const [k,,keys] of a.parts)for(const key of keys){
    const mask=cat.materials[key]?.regions?.mask
    if(mask)assert(assets.has('skin-t-'+mask)&&decoded.has(k))
   }
   n++
  }
 }
 assert.equal(n,2865)
 t.diagnostic(n+' regional Frontier structures in the color studies')
})
