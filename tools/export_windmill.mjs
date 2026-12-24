// Export local offline copies and check the editor writer against the independent
// Node reference writer. The original collection and its archive stay immutable.
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {mkdirSync,readFileSync,renameSync,writeFileSync} from 'node:fs'
import {join} from 'node:path'
import {fileURLToPath} from 'node:url'
import {inflateSync} from 'node:zlib'
import {Library} from '../work/skins/library.js'
import {parseBinary} from '../work/exchange/native.js'
import {stringifyTemplate} from '../work/exchange/exchange.js'
import {encodeNative} from '../work/exchange/writer.js'
import {palette} from '../work/paint/paint.js'
import {encodeGroupNative} from './group_native.mjs'
import {styles,design,partsFor} from '../work/atelier/styles.js'

const root=fileURLToPath(new URL('../',import.meta.url))
const out=join(root,'outputs','方舟工坊实测','风车木屋外观设计')
const sha=data=>createHash('sha256').update(data).digest('hex')
const json=f=>JSON.parse(readFileSync(join(root,f)))
const base='local-data/collections/changqing/'
const row=json(base+'index.json').items.find(i=>i.title==='风车—1')
assert(row&&/^[a-f0-9]{64}$/.test(row.native))
const path=join(root,base,row.native+'.template')
const raw=readFileSync(path),src=parseBinary(raw)
assert.equal(sha(raw),row.native)
assert.equal(sha(stringifyTemplate(src)),row.hash)
assert.equal(src.entries.length,651)
const catalog=json('work/output/skins/index/all-catalog.json')
const lib=new Library(catalog,{...json('work/snap/catalog.json').classes,...json('work/output/skins/snap/catalog.json').classes})
const samples=[],files=new Map(),variants=[]
const dye=id=>{
 const p=palette[id]
 assert.ok(p&&p.id===id)
 return {id,name:p.zh,hex:p.hex}
}
// Everything except the display name, skin and dye fields is invariant.
const project=t=>({
 ...t,name:'',
 entries:t.entries.map(e=>[e.structure,e.loc,e.rot,e.bIsFlipped,e.variant,e.containerName,e.miscEntryData])
})
const structure=project(src)
const skin=(e)=>[e.skinId,e.skinVariant,e.skin,e.skinData]
const distinct=(a,b)=>JSON.stringify(a)!==JSON.stringify(b)
const original={id:'original',title:'原始风车',description:'群分享原件的逐字节副本，保留作者的皮肤和变体。',swatches:[]}
const n=src.entries.length
for(const [idx,s] of [original,...styles].entries()){
 const t=idx?design(src,lib,s.id):src
 assert.equal(sha(stringifyTemplate(src)),row.hash,'生成方案时原件发生变化')
 assert.deepEqual(project(t),structure)
 const data=encodeNative(t),ref=encodeGroupNative(t,idx?null:raw)
 assert(inflateSync(data.subarray(8)).equals(inflateSync(ref.subarray(8))))
 const bytes=idx?data:raw,txt=stringifyTemplate(t)
 assert.deepEqual(parseBinary(bytes),t)
 assert.deepEqual(parseBinary(data),t)
 const file=String(idx).padStart(2,'0')+' '+s.title
 assert(/^[\p{L}\p{N} ·—-]+$/u.test(file))
 const detail=[],sets=new Map(),colors=new Map()
 let skins=0,dyed=0,changed=0,skinChanged=0,regions=0,added=0
 for(const [i,e]of t.entries.entries()){
  const old=src.entries[i],preview=lib.preview(e)
  const change=distinct(skin(e),skin(old))
  if(change){
   assert(preview&&lib.can(preview.look,e),'无法匹配皮肤 #'+(i+1))
   skinChanged++
   if(!lib.resolve(old))added++
  }
  if(e.skin!=='None'){
   assert(preview,'缺少皮肤 #'+(i+1))
   skins++
   const key=[e.skinId,e.skinVariant,preview.variant].join('/')
   if(!sets.has(key))sets.set(key,{mod:e.skinId,plugin:preview.set.plugin,series:e.skinVariant,vrt:preview.variant,count:0})
   sets.get(key).count++
  }
  if(e.colors.some(Boolean))dyed++
  for(const id of e.colors)if(id){
   regions++
   colors.set(id,(colors.get(id)||0)+1)
  }
  if(change||distinct(old.colors,e.colors)){
   changed++
   detail.push({order:i+1,structure:e.structure,
    original:{mod:old.skinId,series:old.skinVariant,vrt:lib.preview(old)?.variant??null,
     parameters:old.skinData.stringParams,colors:old.colors},
    mod:e.skinId,series:e.skinVariant,
    vrt:preview?.variant??null,parameters:e.skinData.stringParams,
    changedSkin:change,colors:e.colors,regions:partsFor(e,lib).map(({slot,role,material})=>({
     slot,role,material,dye:e.colors[slot]??0}))})
  }
 }
 const native=sha(bytes),hash=sha(txt)
 if(idx)assert.ok(changed&&dyed,'空方案 '+s.title)
 assert(!samples.some(a=>a.native===native))
 const dyes=[...colors].map(([id,count])=>({...dye(id),count})).sort((a,b)=>b.count-a.count)
 const summary={id:s.id,file,title:t.name,name:s.title,description:s.description,swatches:s.swatches.map(dye),
  structureHash:sha(JSON.stringify(project(t))),
  n,native,hash,skins,dyed,skinChanged,added,changed,regions,dyes,variants:[...sets.values()]}
 samples.push(summary)
 variants.push({file,entries:detail})
 files.set(file+'.template',bytes)
 files.set(file+'.json',txt)
 console.log(s.title,{n,skins,skinChanged,added,changed,dyed,regions})
}
assert.equal(sha(readFileSync(path)),row.native)
files.set('构件变化.json',JSON.stringify(variants,null,2))
files.set('方案清单.json',JSON.stringify({source:row.native,samples},null,2))
mkdirSync(out,{recursive:true})
for(const [name,data]of files){
 const dest=join(out,name),tmp=dest+'.part'
 writeFileSync(tmp,data)
 assert.equal(sha(readFileSync(tmp)),sha(data))
 renameSync(tmp,dest)
}
console.log(out)
