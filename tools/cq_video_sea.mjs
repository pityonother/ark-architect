// A coastal concept for the unskinned cabin, not an attribution to the film.
import {partsFor} from '../work/atelier/styles.js'

const pale=5,dark=3,victorian=1031
const ivory=115,white=106,linen=114,sand=113,sea=123,foam=55,lagoon=56,navy=58

function scheme(tag,{x,y,z}){
 const side=Math.abs(y-4)
 const porch=x<980||side>2110
 if(tag.startsWith('ceiling_')){
  if(z<800){
   if(x>1240&&side<2110)
    return ['室内木地面',pale,3,{2:linen,5:linen},'屋内用浅蜂蜜木板，和露台分开']
   if(x< -2050||side>2700||x>2800)
    return ['码头护边',dark,3,{2:linen,5:linen},'临水边缘用深木收口，顺着甲板凹口延续']
   if(side<300&&x<1240)
    return ['入口栈道',pale,0,{0:ivory,1:lagoon,2:sand},'入口正对双排白木嵌边，延伸至临海一端']
   return ['日晒甲板',pale,3,{2:sand,5:sand},'露天大面铺沙色素木板，留出清爽的活动区']
  }
  if(z<1100||porch)
   return ['门廊与檐板',pale,0,{0:ivory,1:lagoon,2:linen},'门外平台及檐板接续入口浅色嵌边']
  return ['阁楼内铺板',pale,tag==='ceiling_square'?3:0,{0:linen,1:ivory,2:linen,5:linen},'阁楼内铺板与一层呼应，吊顶保留暖白']
 }
 if(tag.startsWith('roof'))
  return ['海蓝坡顶',victorian,0,{0:sea,1:ivory,2:lagoon},'坡顶用海青双色瓦面，檐口留奶油色浅边']
 // The shallow pitches on the dormer and the canopies are ramps. Their
 // upper face uses region 1, unlike the adjoining roof tiles.
 if(tag.startsWith('ramp'))
  return ['顶层与披檐',victorian,0,{0:ivory,1:z>2500?navy:sea},'浅坡板顺接海蓝檐面，最高一层改用深蓝']
 if(tag.startsWith('railing')){
  if(z<900)return ['临海护栏',pale,1,{5:ivory},'甲板边选白色厚扶栏，衬托深木边线']
  return ['阁楼和檐下细栏',pale,0,{0:white,1:lagoon},'细栏与下层厚栏分开，海青色点缀']
 }
 if(tag.startsWith('pillar'))
  return ['廊柱与梁',pale,0,{0:ivory,1:sea,5:white},'浅色支柱沿外廊和角部延续至上层']
 if(tag==='gateframe'||tag.startsWith('wall_doorway'))
  return ['正门与内廊门框',pale,0,{0:white,1:lagoon,2:ivory,3:sea,5:ivory},'门框以白木为主，海青色窄边接通内外']
 if(tag.startsWith('door_'))
  return ['门扇与窗扇',pale,tag==='door_short'?1:0,{0:sea,1:ivory,2:foam},'海蓝木门和浅色窗格呼应屋瓦']
 if(tag.startsWith('wall')){
  if(tag==='wall_quarter'||z<800)
   return ['裙墙与檐带',pale,0,{0:z<900?sea:ivory},'底部用海蓝踢脚，檐下短板提亮']
  if(porch&&tag==='wall')
   return ['迎风侧围墙',pale,1,{0:ivory,1:lagoon,2:foam},'甲板两侧的挡风板加浅色卷纹']
  return ['木屋墙板',pale,0,{0:z<1450?foam:ivory},'底层浅青墙板，上层奶油白，突出海蓝坡顶']
 }
}

export function plan(e,i,t,lib,ctx){
 if(t.name!=='海洋小木屋'||ctx.original.entries[i].skin!=='None'||e.colors.some(Boolean)||lib.protected(e)||lib.box(e))return null
 const tag=lib.tag(e).toLowerCase(),choice=scheme(tag,e.loc)
 if(!choice)return null
 const [zone,cid,vrt,request,reason]=choice
 const s=lib.proxySets.get((cid===victorian?'1176885|':'1376200|')+cid)
 if(lib.sets[s]?.plugin!==(cid===victorian?'Skins_ModernPlaster':'ElvenStructureSkins'))return null
 const look=lib.keys.get(s+'|'+tag+'|'+vrt)
 if(!look||look.partial||!lib.can(look,e))return null
 const trial=lib.apply(e,look)
 if(lib.resolve(trial)!==look)return null
 const dyes={}
 for(const {slot} of partsFor(trial,lib))if(request[slot])dyes[slot]=request[slot]
 return Object.keys(dyes).length?{look,dyes,zone,reason}:null
}
