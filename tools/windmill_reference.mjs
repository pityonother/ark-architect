import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {mkdirSync,readFileSync,writeFileSync} from 'node:fs'
import {join} from 'node:path'
import {fileURLToPath} from 'node:url'
import {Library} from '../work/skins/library.js'
import {parseBinary} from '../work/exchange/native.js'
import {stringifyTemplate} from '../work/exchange/exchange.js'
import {setColor,palette} from '../work/paint/paint.js'
import {encodeGroupNative} from './group_native.mjs'
const root=fileURLToPath(new URL('../',import.meta.url))
const json=f=>JSON.parse(readFileSync(join(root,f)))
const cat=json('work/output/skins/index/all-catalog.json')
const lib=new Library(cat,{...json('work/snap/catalog.json').classes,...json('work/output/skins/snap/catalog.json').classes})
const base='local-data/collections/changqing/'
const {native}=json(base+'index.json').items.find(item=>item.title==='风车—1')
const raw=readFileSync(join(root,base,native+'.template'))
assert.equal(createHash('sha256').update(raw).digest('hex'),native)
const t=parseBinary(raw)
encodeGroupNative(t,raw)
// Palette choices estimated from BV167EJ6MEZJ, not stored by the author.
// Only change verified single-region materials, never the shared
// plaster/metal mask, the transform, the structure or its appearance record.
const scheme=new Map([
 ['Wood_MI9',9],['Wood_MI10',9],['TileRoof5_MI2',9],['TriRoof1_MI3',9],
 ['TileRoof5_MI',101],['TileRoof5_MI1',103],['Metal_MI3',107],['Concrete_MI1',115],['BoiseireMat_MI1',108],['Boiserie1_MI',108]
])
const changes=[]

for(const [index,e]of t.entries.entries()){
 const a=lib.resolve(e)
 assert(!e.colors.length)
 if(!a)continue
 const dyes=new Map()
 for(const [id,,keys]of a.parts){
  for(const slot of new Set(cat.models[id].groups.map(g=>g[2]))){
   const d=cat.materials[keys[slot]]
   const region=d.dyeSlot
   let id=e.skinId===1375642?scheme.get(d.name):undefined
   if(e.skinId===1176885&&Number.isInteger(region)){
    if(e.skinVariant===1008)id=107
    if(e.skinVariant===1016&&/Railing/.test(e.structure))id=9
    if(e.skinVariant===1015&&region===1)id=101
    if(e.skinVariant===1025&&region===2)id=114
   }
   if(id===undefined)continue
   assert(Number.isInteger(region)&&palette[id])
   if(dyes.has(region))assert.equal(dyes.get(region),id)
   dyes.set(region,id)
  }
 }
 for(const [region,id]of dyes)assert(setColor(e,region,id))
 if(dyes.size)changes.push({index,colors:e.colors})
}
assert(changes.length>0)
t.name='风车木屋-参考配色'
const out=join(root,'outputs','方舟工坊实测','长情群分享','原片参考配色')
const data=encodeGroupNative(t),text=stringifyTemplate(t)
assert.equal(stringifyTemplate(parseBinary(data)),text)
mkdirSync(out,{recursive:true})
writeFileSync(join(out,t.name+'.template'),data)
writeFileSync(join(out,t.name+'.json'),text)
writeFileSync(join(out,'配色明细.json'),JSON.stringify({source:native,video:'BV167EJ6MEZJ',note:'参考原片推测配色，并非作者原始染色数据。',scheme:Object.fromEntries(scheme),changes},null,2))
console.log(changes.length,'/',t.entries.length,t.name)
