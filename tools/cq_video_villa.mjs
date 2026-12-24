// These are lighting-independent dye estimates for the completed templates.
// Do not repaint an unverified multi-channel texture as a single region.
import {partsFor} from '../work/atelier/styles.js'

const wind='风车—1', villa='简约现代风-1', cabin='小木屋'

// In Deluxe VRT 38 and 56 the upward-facing surface is Metal_MI3 (slot 0).
// BoiseireMat_MI1 (slot 4) is the tread on stairs, but the soffit on slabs.
function walkway(e,tag){
 if(e.skinId!==1375642||e.skinVariant!==48115)return
 const x=Math.round(e.loc.x),y=Math.round(e.loc.y),z=Math.round(e.loc.z)
 if(tag==='stairs_quarter'&&z===165&&y===-935)return '外楼梯'
 if(!tag.startsWith('ceiling_'))return
 if(z===540||z===1140&&Math.hypot(x+300,y-600)>275)return '风塔环廊'
 // The two 300 cm side slabs straddle the wall, so the edging is shared.
 if(z===240&&y<0&&(x<=-600||x>=0||y<-860))return '小屋外廊'
}

function windmill(e,tag,slot,material){
 if(e.skinId===1375642){
  if(/Wood_MI(9|10)|TileRoof5_MI2|TriRoof1_MI3/.test(material))return 9
  if(/^(TileRoof5_MI1?|TriRoofInverted1_MI2)$/.test(material))return 2
  if(material==='Metal_MI3')return tag.startsWith('ceiling')?111:107
  if(material==='Concrete_MI1')return tag.startsWith('ceiling')?15:114
  if(/Boiseire|Boiserie/.test(material))return 108
 }
 if(e.skinId!==1176885)return
 switch(e.skinVariant){
  case 1008:return 107
  case 1015:return 115
  case 1016:
   if(tag.startsWith('railing'))return 9
   if(tag.startsWith('wall_sloped'))return 115
   return slot===0?107:114
  case 1025:
   if(slot===2)return 114
   if(slot===1)return 114
   break
  case 1005:return slot===0?107:114
  case 1010:return slot===0?114:slot===2?115:undefined
 }
}

function location(tag,sail){
 if(sail)return '风叶'
 if(tag.startsWith('floor'))return '地基铺面'
 if(tag==='ceiling_quarter')return '楼层横梁'
 if(tag.startsWith('ceiling'))return '室内楼面'
 if(tag.startsWith('roof')||tag==='ramp_quarter')return '屋瓦与檐口'
 if(tag.startsWith('pillar'))return '梁柱'
 if(tag.startsWith('railing'))return '栏杆'
 if(tag.startsWith('stairs'))return '楼梯'
 return '墙面与饰带'
}

// Local coordinates for the +Y balcony, the entrance and the two supported
// floor areas in this exact 1,292-piece source. Only a double-window width
// of the nine front half walls and a sliver by the entry carry the gold band.
function modern(e,i,t,lib,ctx,tag){
 const source=ctx?.original?.entries?.[i]
 if(!source||t.entries.length!==1292||source.skinId||source.skinVariant||
    (source.skin&&source.skin!=='None')||e.colors?.length)return null
 const x=Math.round(e.loc.x),y=Math.round(e.loc.y),z=Math.round(e.loc.z)
 const change=(key,zone,reason,orange=false)=>{
  const series=lib.proxySets.get(key)
  if(series==null)return null
  const look=lib.keys.get(series+'|'+tag+'|0')
  if(!lib.can(look,e)||look.partial||lib.glass(look)!=null)return null
  const next=lib.apply(e,look)
  if(lib.resolve(next)!==look)return null
  if(orange&&!partsFor(next,lib).some(r=>r.slot===1))return null
  return {look,dyes:orange?{1:12}:{},zone,reason}
 }
 if(tag==='wall_quarter'&&z===915&&x===-795&&(y===-393||y>1750&&y<2400))
  return change('1176885|1025','露台正面腰线','00:09–00:11 临水一层右侧双窗上方橙金横带，左侧留小段',true)
 if(tag==='wall_quarter'&&y===2307&&(x===-495||x===-345))
  return change('1062233|212','露台木饰板','00:11 一层右侧玻璃带尽头的暖木竖边')
 if((tag==='wall_quarter'&&x===-1095&&y===507)||(tag==='wall_large'&&x===-945&&y===582))
  return change('1062233|212','入口侧饰板','00:09 入口右侧用蜜棕木色，保留中央白框')
 if(tag.startsWith('floor_')&&(x<-345||y>2620||y<-2568||x>1305))
  return change('1062233|211','外缘地砖','临水外缘和进门首排铺浅砖，内区留深灰花岗岩近似地毯')
 return null
}

export function plan(e,i,t,lib,ctx){
 if(![wind,villa,cabin].includes(t.name)||lib.protected(e)||e.skinData?.stringParams?.some(x=>x.startsWith('BSE^')))return null
 const a=lib.resolve(e)
 if(!a||a.readOnly||a.partial||lib.glass(a)!=null)return null
 // BV1545V6AEb2 00:34 is the Frontier wood version. The grey-white house
 // at 00:57 is a different instance. Keep the original baked timber inside.
 if(t.name===cabin)return null
 const tag=lib.tag(e).toLowerCase()
 if(t.name===villa)return modern(e,i,t,lib,ctx,tag)
 if(tag==='floor_square'&&e.skinVariant===1015){
  const s=lib.proxySets.get('1376200|1'),look=lib.keys.get(s+'|'+tag+'|0')
  if(lib.can(look,e)&&!look.partial)
   return {look,dyes:{0:114,1:115,2:115},zone:'地基铺面',reason:'00:25 暖白长砖错缝，以本机精灵石材近似，原件有 85 块指定了另一款深砖'}
 }
 // Deluxe Railing1 has ten pointed uprights per full span. Railing2
 // (VRT 7, in the supplied template) has a continuous flat top instead.
 if(e.skinId===1375642&&e.skinVariant===48115&&a.n===7&&
    (tag==='railing'||tag==='railing_half')&&!e.colors?.length){
  const look=lib.keys.get(a.s+'|'+tag+'|0')
  if(lib.can(look,e)&&!look.partial&&lib.glass(look)==null){
   const next=lib.apply(e,look)
   if(lib.resolve(next)===look&&partsFor(next,lib).some(r=>r.slot===2&&r.material==='Wood_MI2'))
    return {look,dyes:{2:106},zone:'白色尖桩栏杆',reason:'00:16 成品为白色尖桩，同系列由平顶 VRT 7 改用默认尖桩 VRT 0'}
  }
 }
 const sail=e.skinVariant===1016&&/^(wall_sloped|railing_sloped)/.test(tag)
 const walk=walkway(e,tag)
 const zone=walk||location(tag,sail)
 const dyes={}
 for(const {slot,material} of partsFor(e,lib)){
  if(e.colors?.[slot])continue
  const tread=walk==='外楼梯'?material==='BoiseireMat_MI1'&&slot===4:
   walk&&material==='Metal_MI3'&&slot===0
  const id=tread?117:windmill(e,tag,slot,material)
  if(id)dyes[slot]=id
 }
 if(!Object.keys(dyes).length)return null
 const reason=walk&&!Object.values(dyes).includes(117)?'环廊 VRT 52 未识别到可染踩踏面，保留原面材并延续底面木色':
  walk?'00:25 俯视环廊与外台阶呈橙金蜜色，仅在踩踏面用 117 号染料':
  /楼层|室内|楼梯/.test(zone)?'内侧楼板沿用暖木色和浅米饰面，具体分区推定':
  zone==='地基铺面'?'00:16 浅暖灰铺砖，沿用原砖纹，遮蔽处延续同款铺面':
  zone==='屋瓦与檐口'?'00:16 保留鱼鳞瓦，深酒红瓦面搭配深棕檐边':
  '00:16 成品为米黄抹灰与深棕木构，色号为近似值'
 return {look:null,dyes,reason,zone}
}
