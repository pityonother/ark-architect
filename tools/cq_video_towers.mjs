// Color study for the two paired builds. Never substitute an inferred VRT for
// the author's surviving VRT/BSE records. No world transforms are rewritten.
import {partsFor} from '../work/atelier/styles.js'

const towers=new Set(['00099','哨塔'])
const stages=new Set(['BOOS台','boss台1356建筑'])
const charcoal=99,steel=102,grey=103,silver=104,wisp=105,ivory=115,amber=117,deepGold=110

// Each pair uses a different template origin. Express height in the larger
// tower scene or the 1263-piece platform, also for the independent copies.
function canonicalZ(e,name){
 const dz=name==='哨塔'?4537.5:name==='boss台1356建筑'?487.5:0
 return Math.round(e.loc.z+dz)
}

function tower(e,k,z){
 const set=e.skinVariant
 if(e.skinId===1376200){
  if(set===5&&/^ceiling_(square|triangle)$/.test(k)){
   return z<1800?
    ['连廊与底层楼面',{0:ivory,1:silver,2:wisp},'下层平台沿用精灵浅木，浅象牙木板配银灰压边']:
    ['塔内楼板',{0:wisp,1:silver,2:wisp},'高层楼面由连廊推定，收窄板面与雕花反差']
  }
  if(set===5&&k==='stairs')
   return ['中央阶梯',{0:ivory,1:silver},'踏步顺接浅木平台，边框略深']
  if(set===5&&/^railing/.test(k))
   return ['连廊栏杆',{0:wisp,1:silver},'白木栏杆作浅灰分层，原片全息光不作为染色依据']
  if(set===13&&k==='wall')
   return ['底层墙身',{0:silver},'沿用原件冷色石墙，与浅木平台分层']
  if(set===6&&/^roof/.test(k))
   return ['镂空圆顶', {1:silver},'保留原圆饰变体与白色主体，分出细肋层次']
  if(set===6&&k==='ceiling_quarter')
   return ['横梁',{0:silver,1:wisp},'按同层白色塔檐补横梁，内侧浅灰']
  if(set===6&&k==='pillar_flat_half')
   return ['短梁',{5:wisp},'半梁仅第六区可染，跟随白色横梁']
  if(set===6&&/^railing/.test(k))
   return ['塔顶栏杆',{0:wisp,1:silver},'沿塔顶白色花栏收细边']
  if(set===6&&k==='wall_doorway_double')
   return ['内外廊拱门',{0:wisp,1:silver,2:wisp},'参考三塔拱廊的白色镂空层次']
  if(set===6&&k==='pillar_half_thin')
   return ['塔檐细柱',{1:wisp},'沿白木框架延伸至塔内支撑']
 }
 if(e.skinId===1176885){
  if(set===1008&&/^pillar/.test(k))
   return ['雪花石膏柱',{1:silver},'塔身留白，石膏浮雕做淡灰分层']
  if(set===1025&&k==='wall_quarter')
   return ['塔楼窗裙',{1:wisp},'与上下石膏塔身连续']
  if(set===1005&&k==='gateframe')
   return ['门廊',{1:silver,5:wisp},'花饰门洞沿白石拱廊配浅银边，保留其他材质']
 }
}

function platform(e,k,z){
 // Only the axial pendant below the lower platform is amber. Keep the
 // registered gold rings and chrome deck. No verified concrete wing dye.
 if(e.skinId===1263098&&e.skinVariant===3335&&z<=-1200){
  const shade=k.includes('thin')||k==='pillar_flat_half'?deepGold:amber
  return ['下垂金饰',{0:shade},'参考 00:05 和 00:08 的琥珀色垂饰，细杆压深金，外圈保留原金属']
 }
 if(e.skinId!==1176885)return
 if(e.skinVariant===1016&&/^railing/.test(k)){
  if(z<0)return ['下层翼片护边',{1:steel},'仰视底部的明暗分界，保留金色垂饰，衬以钢灰护边']
  if(z<900)return ['平台内沿',{1:grey},'玻璃与铬面楼板保留原材质，内沿承接灰色反射']
  return ['上层翼片护边',{1:charcoal},'参考 00:08 的上层深炭灰护栏，翼片原白色混凝土无核实染区']
 }
 if(e.skinVariant===1010&&/^wall_sloped/.test(k))
  return ['垂饰内衬',{1:ivory},'按翼片白色反光推定，内衬用象牙色']
}

export function plan(e,i,t,lib,ctx){
 if(!towers.has(t.name)&&!stages.has(t.name))return null
 if(e.colors?.some(Boolean)||lib.protected(e)||lib.box(e))return null
 const k=lib.tag(e).toLowerCase(),z=canonicalZ(e,t.name)
 const result=(towers.has(t.name)?tower:platform)(e,k,z)
 if(!result)return null
 const [zone,request,reason]=result,dyes={}
 for(const {slot} of partsFor(e,lib))if(request[slot])dyes[slot]=request[slot]
 return Object.keys(dyes).length?{look:null,dyes,reason,zone}:null
}
