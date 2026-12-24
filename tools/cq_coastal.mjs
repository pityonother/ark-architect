// Inferred skins for three local templates. Never depend on the position of a
// set in all-catalog.json: the live catalog is rebuilt when mods change.
import {hasSkin} from '../work/exchange/base.js'

const sea='海洋小木屋', villa='简约现代风-1', grove='aaaaaaaaa111222333'
const frontier=['DevKit/Frontier',0,0]
const glass=['ArkitectsParadise',1062233,210]
const white=['ArkitectsParadise',1062233,211]
const stone=['ArkitectsParadise',1062233,310]
const wood=['ArkitectsParadise',1062233,212]
const plaster=['Skins_ModernPlaster',1176885,1025]
const elven=['ElvenStructureSkins',1376200,5]
const family=(lib,e,...choices)=>{
 const tag=lib.tag(e).toLowerCase()
 for(const [plugin,id,cid,vrt=0] of choices){
  const s=id?lib.proxySets.get(id+'|'+cid):lib.sets.findIndex(v=>v.plugin===plugin&&v.id===id&&v.cid===cid)
  if(lib.sets[s]?.plugin!==plugin)continue
  const a=lib.keys.get(s+'|'+tag+'|'+vrt)
  if(a&&!a.partial&&lib.can(a,e)&&lib.resolve(lib.apply(e,a))===a)return a
 }
 return null
}
const horizontal=/^pillar_flat(?:_half)?$/
export function pick(e,i,t,lib){
 if(lib.protected(e)||lib.box(e)||lib.resolve(e))return null
 const tag=lib.tag(e).toLowerCase()
 if(!tag)return null
 // These incomplete records still have a family number and a matching
 // same-tag, same-plane population. Never guess over stored VRT/BSE data.
 if(hasSkin(e)){
  if(e.skinId||e.skin&&e.skin!=='None'||Object.values(e.skinData||{}).some(v=>v.length))return null
  if(t.name===villa&&tag==='wall_large'&&e.skinVariant===210)return family(lib,e,glass)
  if(t.name===grove&&tag==='ceiling_triangle'&&e.skinVariant===5)return family(lib,e,elven)
  return null
 }
 // No confirmed original film for this one. The author's other wood cabin
 // uses Frontier on 1,023 pieces including the quarter eaves and railings.
 // The ocean platform itself has no matching cosmetic host, keep it native.
 if(t.name===sea)return family(lib,e,frontier)
 if(t.name===villa){
  // The 00:08 finished facade of BV1JgEP6oEHq has orange beams against
  // white walls. Horizontal pillars are separate from the vertical supports.
  if(horizontal.test(tag))return family(lib,e,plaster,wood)
  if(tag==='garagedoor_tek_small'||tag.startsWith('railing'))return family(lib,e,glass,white)
  if(tag.startsWith('floor_')||tag.startsWith('stairs'))return family(lib,e,stone,white)
  if(tag==='door_double'||tag==='gate')return family(lib,e,wood,white)
  return family(lib,e,white)
 }
 if(t.name===grove){
  // The same support column is glass below the lower deck. Other supports
  // and decks continue the existing 352 pieces in the Light Wooden set.
  if(tag==='pillar'&&Math.hypot(e.loc.x,e.loc.y)<10)return family(lib,e,glass,elven)
  // The default roof and ramp have incomplete meshes in the local package.
  // The tiled end variants in the very same set resolve without missing parts.
  if(tag==='roof')return family(lib,e,[...elven,3])
  if(tag==='ramp')return family(lib,e,[...elven,1])
  return family(lib,e,elven)
 }
 return null
}

export function colors(e,i,t,lib,a){
 // Only the orange beams have an explicit color cue. The exact game dye is
 // inferred. Avoid modifying any stored dye values, even on a hidden slot.
 if(t.name===villa&&horizontal.test(lib.tag(e).toLowerCase())&&
    lib.sets[a?.s]?.plugin===plaster[0]&&lib.sets[a.s].cid===plaster[2]&&
    !e.colors?.length&&a.parts.some(p=>p[2].some(k=>lib.cat.materials[k]?.dyeSlot===1)))
  return {1:12}
 return {}
}
