// Run in work/. Count source/converted objects by unique template content.
// This is a coverage audit only. The originals and their materials stay read-only.
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
import {makeCatalog,planUpgrade} from '../tiers/convert.js'
import {parseTemplate} from '../exchange/exchange.js'
import {useTekRegion} from '../src/tek-emission.js'
const json=f=>JSON.parse(readFileSync(f))
const meshes=json('mesh/meshes.json'),db=json('snap/catalog.json'),data=json('materials/library.json')
const index=makeCatalog(db,meshes),lib=json('wikily/cache/library.json')
const roofs=new Set(),changed=new Set(),frames=new Set(),counts={}
for(const [id,m] of Object.entries(meshes)){
 const roof=/roof/i.test(id)&&/tek/i.test(id)
 const affected=m.materialPaths?.some(v=>useTekRegion(data.definitions[v]))
 if(roof)roofs.add(id)
 if(affected)(roof?changed:frames).add(id)
 if(roof||affected)counts[id.split('.').pop()]={slot:m.materials,adjusted:!!affected,original:0,converted:0}
}
assert(changed.size===2&&frames.size>0&&roofs.size>=8)
const seen=new Map(),orig=new Set(),applied=new Set()
for(const w of lib.items)for(const file of w.files){
 const hash=file.hash
 if(!seen.has(hash)){
  assert.match(hash,/^[a-f0-9]{64}$/)
  const text=gunzipSync(readFileSync('wikily/cache/gzip/'+hash+'.gz'))
  assert.equal(createHash('sha256').update(text).digest('hex'),hash)
  const t=parseTemplate(text.toString('utf8'))
  const {swaps}=planUpgrade(t,index,{target:'泰克'})
  const item={sourceRoof:0,convertedRoof:0,sourceWindow:0,convertedWindow:0}
  t.entries.forEach((e,i)=>{
   const p=e.structure,q=swaps.get(i)||p
   if(changed.has(p))item.sourceRoof++
   if(changed.has(q))item.convertedRoof++
   if(frames.has(p))item.sourceWindow++
   if(frames.has(q))item.convertedWindow++
   if(roofs.has(p)||frames.has(p))counts[p.split('.').pop()].original++
   if(roofs.has(q)||frames.has(q))counts[q.split('.').pop()].converted++
  })
  seen.set(hash,item)
 }
 const {sourceRoof,convertedRoof}=seen.get(hash)
 if(sourceRoof)orig.add(w.id)
 if(convertedRoof)applied.add(w.id)
 if(String(w.id)==='2054')assert.equal(convertedRoof,42)
}
const files=[...seen.values()]
const summary={files:files.length,roofClasses:roofs.size,affectedRoofClasses:changed.size,frameClasses:frames.size,
 originalWorks:orig.size,convertedWorks:applied.size,originalFiles:files.filter(x=>x.sourceRoof).length,convertedFiles:files.filter(x=>x.convertedRoof).length,
 ...Object.fromEntries(Object.keys(files[0]).map(k=>[k,files.reduce((n,r)=>n+r[k],0)]))}
console.log(summary)
mkdirSync('output/desktop',{recursive:true})
writeFileSync('output/desktop/tek-audit.json',JSON.stringify({summary,counts,originalWorks:[...orig],convertedWorks:[...applied]},null,1))
