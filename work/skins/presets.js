import {isProtected,baseEntry,hasSkin} from '../exchange/base.js'
// The editor owns previews, not the ARK interchange format. This enumerable symbol
// follows moves and object spreads, but never enters JSON or changes the host.
export const ART=Symbol('studio-appearance')
export const deco=e=>/\/StructureBP_DecorBox_(?:Small|Medium|Large)\.StructureBP_DecorBox_(?:Small|Medium|Large)_C$/.test(e.structure)
export const family=e=>[e.structure,e.variant||'None'].join('|')
export const payload=e=>({skin:e.skin,skinId:e.skinId,skinVariant:e.skinVariant,skinData:e.skinData})
export function identify(e){
 const p=e.skinData
 if(!p||Object.keys(p).length!==4||!['floatParams','stringParams','objectParams','nameParams'].every(k=>Array.isArray(p[k]))||
   p.objectParams.length||p.nameParams.length||p.stringParams.length>1||p.stringParams.some(x=>typeof x!=='string'))return null
 // One stock short-door state in the Steampunk kit carries two zero values.
 // Keep those bytes distinct from the default. Do not guess other custom data.
 if(p.floatParams.length&&!(p.floatParams.length===2&&p.floatParams.every(x=>x===0)&&
   !p.stringParams.length&&e.skinId===0&&e.skinVariant===0&&e.variant==='None'&&
   e.skin==='/Game/Packs/Steampunk/Structures/Tileset/StructureSkin_Tileset_Steampunk.StructureSkin_Tileset_Steampunk_C'&&
   e.structure==='/Game/PrimalEarth/Structures/Tileset/DoorShort/Door_Short_Wood.Door_Short_Wood_C'))return null
 return JSON.stringify([family(e),e.skin,e.skinId,e.skinVariant,p.stringParams,p.floatParams])
}
export function registry(list,db){
 const all=new Map(),byHost=new Map()
 for(const rec of list){
  const id=identify(rec)
  if(!id||isProtected(rec.structure,db[rec.structure]))continue
  all.set(id,rec)
  const k=family(rec)
  if(!byHost.has(k))byHost.set(k,[])
  byHost.get(k).push(rec)
 }
 function match(e){return hasSkin(e)&&!isProtected(e.structure,db[e.structure])?all.get(identify(e)):null}
 function options(e){return byHost.get(family(e))||[]}
 function apply(e,rec){
  if(!rec||isProtected(e.structure,db[e.structure])||family(rec)!==family(e)||!options(e).includes(rec))throw Error('该构件没有相同类型和变体的模板记录')
  const out={...e,...structuredClone(payload(rec))}
  delete out[ART]
  return out
 }
 function clear(e,previewOnly=false){
  if(isProtected(e.structure,db[e.structure]))return e
  const out={...(previewOnly?e:baseEntry(e))}
  delete out[ART]
  return out
 }
 function bare(t){
  return {...t,entries:t.entries.map(e=>clear(e))}
 }
 return {match,options,apply,clear,bare}
}
export function attach(e,spec){
 if(!deco(e))throw Error('本地造型只适用于装饰箱')
 return {...e,[ART]:{...spec}}
}
export function mixEntries(t,ids,fn,locked,db){
 const changes=[]
 for(const i of new Set(ids)){
  const e=t.entries[i]
  if(!e||locked.has(i)||isProtected(e.structure,db[e.structure]))continue
  const out=fn(e,i)
  if(out&&out!==e)changes.push([i,out])
 }
 for(const [i,out]of changes)t.entries[i]=out
 return changes.length
}
