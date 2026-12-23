// The wire-format parser stays lossless. Only working copies cross this boundary.
// Construct fresh parameter arrays so a later edit never changes the archive.
import {makeEntry} from './exchange.js'
const params=Object.keys(makeEntry('').skinData)
export function hasSkin(e){
 return !!((e.skin&&e.skin!=='None')||e.skinId||e.skinVariant||
  Object.entries(e.skinData||{}).some(([k,v])=>!params.includes(k)||!Array.isArray(v)||v.length))
}
export const isProtected=(path,d)=>d?.material==='温室'||/Greenhouse/iu.test(path)
// Greenhouse records are opaque, including their optional cosmetic data.
// The renderer always uses the physical building class, even for these records.
export function baseEntry(e){
 if(isProtected(e.structure))return e
 if(e.skin==='None'&&e.skinId===0&&e.skinVariant===0&&e.skinData&&
    Object.keys(e.skinData).length===params.length&&params.every(k=>Array.isArray(e.skinData[k])&&!e.skinData[k].length))return e
 const {skin,skinId,skinVariant,skinData}=makeEntry(e.structure)
 return {...e,skin,skinId,skinVariant,skinData}
}
export function baseTemplate(t){
 return {...t,entries:t.entries.map(baseEntry)}
}
