// Template upgrades operate on typed structure paths. Never replace "Stone" in raw strings.
import {makeEntry} from '../exchange/exchange.js'
const cleanKeys=['skin','skinId','skinVariant','skinData']
const matchedKeys=['tag','base','snaps','flags','extra','rotate','rotateTags']
const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b)
const ordinary=(p,d)=>p.startsWith('/Game/')&&d?.item&&!!d.base&&d.tag&&d.tag!=='None'&&
  !/Greenhouse|SecretDoorways|Scaffolding|Door_Secret/i.test(p)&&
  /^(Floor|Ceiling|Fence|Wall|Railing|Pillar|Roof|Ramp|Stairs|Ladder|GateFrame|Door|Gate)(_|$)/.test(d.tag)
export const isProtected=(p,d)=>d?.material==='温室'||/Greenhouse/iu.test(p)
export const hasSkin=e=>(!!e.skin&&e.skin!=='None')||!!e.skinId||!!e.skinVariant||Object.values(e.skinData||{}).some(a=>Array.isArray(a)&&a.length)
function rulesMatch(a,b){
 // Material-specific deny lists apply to replacement of an existing object in the world.
 // This operation constructs a fresh local template, preserving its snap topology.
 const keys=new Set([...Object.keys(a||{}),...Object.keys(b||{})])
 return [...keys].every(k=>k==='PreventReplacementOfStructureClassTypes'||eq(a?.[k],b?.[k]))
}
export function stoneMap(catalog,meshes){
 const db=catalog.classes,tek=Object.keys(db).filter(q=>db[q].material==='泰克'&&ordinary(q,db[q]))
 const mapping=new Map()
 for(const [p,d] of Object.entries(db)){
  if(d.material!=='石制'||isProtected(p,d)||!ordinary(p,d)||!meshes[p]||!catalog.snaps[d.snaps]?.length)continue
  // Roof_Quarter includes a distinct inverted Tek mesh in the DevKit with the same tag.
  const inverted=k=>/_Inverted(?:_|\.|$)/i.test(k+' '+db[k].mesh)
  const hits=tek.filter(q=>matchedKeys.every(k=>eq(d[k],db[q][k]))&&rulesMatch(d.rules,db[q].rules)&&
    (d.tag!=='Roof_Quarter'||inverted(p)===inverted(q)))
  if(hits.length===1&&meshes[hits[0]])mapping.set(p,hits[0])
 }
 return mapping
}
export function planUpgrade(template,catalog,mapping,{locked=new Set(),enabled=null}={}){
 const db=catalog.classes,types=new Map(),protectedTypes=new Map(),unmatched=new Map()
 const swaps=new Map(),green=new Set()
 let stone=0,skins=0,held=0,skipped=0
 template.entries.forEach((e,i)=>{
  const p=e.structure,d=db[p]
  if(isProtected(p,d)){green.add(i);protectedTypes.set(p,(protectedTypes.get(p)||0)+1);return}
  if(d?.material!=='石制')return
  stone++
  if(locked.has(i)){held++;return}
  const q=mapping.get(p)
  if(!q){
   skipped++
   unmatched.set(p,(unmatched.get(p)||0)+1)
   return
  }
  let pair=types.get(p)
  if(!pair){pair={p,q,count:0,skinCount:0,enabled:!enabled||enabled.has(p)};types.set(p,pair)}
  pair.count++
  if(hasSkin(e))pair.skinCount++
  if(!pair.enabled)return
  swaps.set(i,q)
  if(hasSkin(e))skins++
 })
 return {stone,skins,swaps,green,held,types,protectedTypes,unmatched,skipped}
}
export function upgrade(template,plan,keepSkins=false){
 const entries=template.entries.map((e,i)=>{
  const target=plan.swaps.get(i)
  if(!target||plan.green.has(i))return e
  const next={...e,structure:target}
  if(!keepSkins&&hasSkin(e)){
   const defs=makeEntry(target)
   for(const k of cleanKeys)next[k]=defs[k]
  }
  return next
 })
 return {...template,entries}
}
export function verifyUpgrade(source,copy,plan,db,keep){
 const fail=s=>{throw new Error('副本核对失败 · '+s)}
 if(!eq({...source,entries:null},{...copy,entries:null})||source.entries.length!==copy.entries.length)fail('模板资料或总数变化')
 for(const [i,e] of source.entries.entries()){
  const next=copy.entries[i],q=plan.swaps.get(i)
  if(!q||plan.green.has(i)||isProtected(e.structure,db[e.structure])){
   if(!eq(e,next))fail('未选中的构件 #'+i+' 发生变化')
   continue
  }
  if(db[e.structure]?.material!=='石制'||db[q]?.material!=='泰克'||next.structure!==q)fail('构件类别 #'+i)
  const defaults=makeEntry(q)
  for(const k of new Set([...Object.keys(e),...Object.keys(next)])){
   if(k==='structure')continue
   const expected=!keep&&hasSkin(e)&&cleanKeys.includes(k)?defaults[k]:e[k]
   if(!eq(expected,next[k]))fail('构件 #'+i+' 字段 '+k)
  }
 }
 return true
}

