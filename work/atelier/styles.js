// A style is a set of host-specific cosmetic choices plus a palette by
// architectural role. Palette entries are DevKit dye IDs, never RGB values.
import {allowedSlots,paintMask,setColor} from '../paint/paint.js'
import {hasSkin} from '../exchange/base.js'

const deluxe=48115, glamour=48116
// Left to right: field, timber, tile, secondary tile, trim, deck, sail.
export const styles=[
 {id:'amber',title:'托斯卡纳',description:'暖陶瓦、深木梁与米色灰泥，阳台换成木质栏杆。',
  swatches:[114,9,116,10,16,108,115],roof:[deluxe,17,14],pillar:5,rail:[deluxe,6]},
 {id:'tide',title:'爱琴海',description:'蓝白细鳞瓦配浅色石柱，深蓝铁艺勾勒阳台。',
  swatches:[106,58,59,64,62,102,54],roof:[deluxe,11,10],pillar:13,rail:[deluxe,3]},
 {id:'rose',title:'蔷薇花园',description:'粉色小圆瓦、青绿雕柱和带花枝的阳台栏杆。',
  swatches:[127,49,96,95,115,16,115],roof:[deluxe,14,12],pillar:9,rail:[deluxe,10]},
 {id:'nocturne',title:'午夜鎏金',description:'深色墙面配金色腰线，Glamour 瓦面与金属雕柱呼应。',
  swatches:[57,98,49,50,110,99,113],roof:[glamour,8,8],pillar:12,rail:[glamour,3]}
]

const roleColor={
 '墙面':0,'梁柱':1,'屋瓦':2,'次色瓦':3,'檐口':1,'装饰线':4,'楼板':5,'地坪':5,
 '栏杆':1,'斜墙':6,'门框':1,'门扇':0,'楼梯':1,'花叶':1,'装饰':4
}
// In both inspected families, inverted and corner roofs share the triangle
// variant numbering. Full and quarter roofs have their own numbering.
const triangularRoofs=new Set(['roof_triangle','roof_tri_inverted','roof_corner_left','roof_corner_right',
 'roof_corner_left_inverted','roof_corner_right_inverted'])
const roofTags=new Set(['roof','roof_quarter',...triangularRoofs])
const glass=/glass|clearwindow|windowpane|greenhouse/i
function isGlass(look,lib){
 if(glass.test(lib.sets[look.s].skin)||lib.glass(look)!=null)return true
 return look.parts.some(([id,,keys])=>lib.cat.models[id].groups.some(
  ([,,slot])=>glass.test(lib.cat.materials[keys[slot]]?.name)))
}

function role(tag,slot,m,decor,skinId){
 if(decor)return '装饰'
 if(roofTags.has(tag)||/^(?:TileRoof|TriRoof)/i.test(m)){
  if(/^Glamour/i.test(m))return slot===3?'装饰线':'屋瓦'
  return slot===1?'檐口':slot===2?'次色瓦':slot===3?'装饰线':'屋瓦'
 }
 if(/^pillar/.test(tag)){
  if(/damask/i.test(m))return slot===0?'梁柱':'装饰线'
  if(/fluted/i.test(m))return slot===0?'墙面':'装饰线'
  return '梁柱'
 }
 if(/^railing|^fence_/.test(tag)){
  if(/azalea|leaf|flower/i.test(m))return '花叶'
  return slot===0?'装饰线':'栏杆'
 }
 if(/^floor/.test(tag))return '地坪'
 if(/^ceiling/.test(tag))return slot===0?'装饰线':'楼板'
 if(/^wall_sloped/.test(tag))return '斜墙'
 if(/doorway|frame/.test(tag))return '门框'
 if(/door|gate/.test(tag))return '门扇'
 if(/^wall/.test(tag)){
  if(skinId===1375642&&(slot===0||slot===4))return '装饰线'
  return '墙面'
 }
 if(/stairs|ramp|ladder/.test(tag))return '楼梯'
 return '装饰'
}

// Multiple material slots may share one region. Keep them together so a
// bulk operation cannot write conflicting colors to the same entry twice.
export function partsFor(entry,lib){
 if(lib.protected(entry))return []
 const tag=lib.tag(entry).toLowerCase(),a=lib.resolve(entry)
 const colors=entry.colors??[]
 if(!Array.isArray(colors)||![0,6].includes(colors.length)||!colors.every(Number.isInteger))return []
 if(!a){
  if(hasSkin(entry)||paintMask(entry)==null||glass.test(entry.structure))return []
  return allowedSlots(entry).map(slot=>({slot,role:role(tag,slot,'',false,0),
   material:lib.db[entry.structure]?.material||'基础建筑'}))
 }
 const regional=lib.sets[a.s]?.plugin==='DevKit/Frontier'
 if(!regional&&isGlass(a,lib))return []
 const slots=new Map(),allowed=allowedSlots(entry)
 for(const [id,,keys] of a.parts){
  for(const [,,idx] of lib.cat.models[id].groups){
   const m=lib.cat.materials[keys[idx]]
   if(!m||m.alpha===0)continue
   const visible=regional&&lib.cat.models[id].dyeUV?m.regions?.slots:[m.dyeSlot]
   for(const slot of visible||[]){
    if(!Number.isInteger(slot)||!allowed.includes(slot))continue
    if(!slots.has(slot))slots.set(slot,new Set())
    slots.get(slot).add(m.name)
   }
  }
 }
 return [...slots].sort(([x],[y])=>x-y).map(([slot,names])=>{
  const material=[...names].join(' / ')
  return {slot,role:role(tag,slot,material,a.decor,entry.skinId),material}
 })
}

function updateSkin(e,lib,style){
 // Do not replace extended payloads that belong to an existing instance.
 if(Object.entries(e.skinData||{}).some(([k,v])=>k==='stringParams'?
    v.some(s=>!/^VRT\^\d+$/.test(s)):v?.length))return e
 const old=lib.resolve(e)
 if(old){
  // Only replace tile/column/rail variants from the inspected families.
  // In particular, leave sloping rails used as blades and BSE transforms alone.
  if(e.skinId!==1375642||![deluxe,glamour].includes(e.skinVariant)||old.readOnly||
     isGlass(old,lib))return e
 }else if(hasSkin(e))return e
 const tag=lib.tag(e).toLowerCase()
 let cid,n
 if(roofTags.has(tag)||(tag==='ramp_quarter'&&old&&lib.cat.models[old.parts[0][0]].name.startsWith('Roof'))){
  cid=style.roof[0];n=style.roof[triangularRoofs.has(tag)?2:1]
 }else if(tag==='pillar'){cid=deluxe;n=style.pillar}
 else if(tag==='railing'||tag==='railing_half'){[cid,n]=style.rail}
 else return e
 const set=lib.proxySets.get('1375642|'+cid)
 if(set==null||lib.sets[set].plugin!=='DollhouseDeluxe')return e
 const next=lib.keys.get(set+'|'+tag+'|'+n)
 if(!lib.can(next,e)||next.partial||isGlass(next,lib))return e
 const changed=lib.apply(e,next)
 return lib.resolve(changed)===next?changed:e
}

// Template data are JSON trees. Raw JSON IDs are immutable and must be
// carried intact. A JSON text round trip also loses signed zero in rotations.
export function copy(t){
 if(t==null||typeof t!=='object'||JSON.isRawJSON?.(t))return t
 if(Array.isArray(t))return t.map(copy)
 return Object.fromEntries(Object.entries(t).map(([k,v])=>[k,copy(v)]))
}

export function design(template,lib,id){
 const style=styles.find(v=>v.id===id)
 if(!style)throw Error('未知外观方案')
 const result=copy(template)
 result.name=(template.name||'未命名建筑')+' · '+style.title
 result.entries=result.entries.map(entry=>{
  if(lib.protected(entry)||lib.box(entry))return entry
  const e=updateSkin(entry,lib,style)
  for(const {role,slot} of partsFor(e,lib)){
   if(role==='装饰'||role==='花叶')continue
   setColor(e,slot,style.swatches[roleColor[role]])
  }
  return e
 })
 return result
}
