// Each scheme reuses the template's own centres, levels and inlaid figures.
// Choices refer to registered cosmetic families and VRTs, never catalog offsets.
import {partsFor} from '../work/atelier/styles.js'

export const themes={
 5:['潮汐双庭','孔雀蓝鳞瓦围住金边穹顶，象牙色雕柱贯通双庭。','用青石和象牙白铺出放射状步道，内层旋梯与门框用暖金色收边。'],
 7:['星芒祭坛','夜蓝柱阵托起浅金色横梁，沿看台边缘保留通透的栏杆。','围绕传送器分出金色内星、深蓝台面和冰蓝外环，金色六角花心标记集合点。'],
 9:['花冠树庭','松绿屋顶、藤花栏杆和雕花木墙沿树干层层展开。','石质入口接上暖木回廊，树冠层用浅色木板和绿色窗框。']
}

const deluxe=48115,glam=48116
const families=new WeakMap()
function family(lib,cid,tag,n){
 let map=families.get(lib)
 if(!map){
  map=new Map()
  for(const a of lib.looks){
   const s=lib.sets[a.s]
   if(a.readOnly||a.decor||!['DollhouseDeluxe','ElvenStructureSkins'].includes(s.plugin))continue
   map.set([s.cid,a.family,a.n].join('/'),a)
  }
  families.set(lib,map)
 }
 return map.get([cid,tag,n].join('/'))
}

// Colors below are indexed by ASA paint channel, not by mesh material order.
const ivory=[115,113,54,111,113,115]
const tide=[55,50,112,49,114,55]
const brass=[113,115,111,114,113,111]
const azure=[57,113,58,55,114,57]
const ice=[54,113,62,71,112,63]
const moss=[49,111,47,112,112,49]
const oak=[111,108,115,108,111,16]
const birch=[114,111,39,111,115,113]
const bark=[108,110,111,109,108,109]

function twin(tag,e){
 const {x,y,z}=e.loc,upper=z>1500
 const dome=Math.hypot(x+1010,y-90)
 if(tag.startsWith('roof'))return [deluxe,tag==='roof'?11:10,[50,113,55,113,114,49],'穹顶鱼鳞瓦']
 if(tag.startsWith('ceiling')){
  if(z>3000)return [glam,13,brass,'穹顶金冠']
  if(z>2000)return [1,0,ivory,'阁楼环廊']
  if(upper){
   const path=tag==='ceiling_square'
   if(dome<670)return [deluxe,0,[55,111,113,114,113,109],'穹顶内厅']
   if(e.skin.includes('Frontier')&&!path)return [glam,13,brass,'庭心花砖']
   return path?[deluxe,0,[50,109,55,114,113,49],'青玉步道']:[1,0,[115,114,113,111,112,55],'白石露台']
  }
  return [5,0,z<0?birch:oak,'低层木栈道']
 }
 if(tag==='pillar')return [deluxe,upper?11:9,upper?brass:[115,50,114,111,114,55],upper?'檐柱':'双庭雕柱']
 if(tag.startsWith('railing'))return [glam,3,[113,49,54,114,55,113],'金边围栏']
 if(tag==='wall_large')return [13,0,ivory,'高墙内衬']
 if(tag.startsWith('wall'))return [deluxe,1,upper?ivory:tide,'门廊与窗墙']
 if(tag.startsWith('door'))return [deluxe,0,[50,113,50,111,114,55],'门窗扇']
 if(tag.startsWith('gate'))return [1,0,brass,'山门']
 return [deluxe,0,[113,111,50,110,55,111],'楼梯与爬梯']
}

function star(tag,e){
 const {x,y,z}=e.loc,r=Math.hypot(x-1097,y+173)
 if(tag.startsWith('ceiling')){
  const tri=tag==='ceiling_triangle',point=tri&&e.skin.includes('Steampunk')
  if(r<250)return [glam,13,brass,'传送器基座']
  if(r>2620)return [glam,13,ice,'星盘外圈']
  if(point)return [glam,r<1520?13:11,r<1520?[118,114,113,111,113,111]:[71,113,64,71,112,63],r<1520?'内星金芒':'外星冰纹']
  return [deluxe,0,azure,'夜蓝台面']
 }
 if(tag==='pillar_flat')return [glam,3,brass,'金色横梁']
 if(tag==='pillar')return [glam,z>=1800?19:7,z>=1800?brass:[64,113,57,55,114,57],z>=1800?'冠顶':'星台立柱']
 if(tag.startsWith('railing'))return [glam,4,ice,'进场护栏']
 if(tag==='wall')return [deluxe,1,azure,'台基周壁']
 return [deluxe,0,brass,'登台阶']
}

function grove(tag,e){
 const {x,y,z}=e.loc,upper=z>=0,base=z<-3800,r=Math.hypot(x,y)
 if(tag.startsWith('roof'))return [deluxe,tag==='roof'?14:12,[49,111,47,111,114,41],'松绿屋面']
 if(tag.startsWith('ceiling')){
  if(base)return [1,0,oak,'入口石阶']
  const rim=r>2480||z>750&&r>1550
  return [rim?6:5,0,rim?bark:upper?birch:oak,rim?'回廊花边':upper?'树冠楼面':'木质中庭']
 }
 if(tag==='wall_large'){
  if(base)return [13,0,[108,111,16,99,108,109],'根部基座']
  return z<-2400?[5,0,oak,'暖木护墙']:[6,0,bark,'木雕内壁']
 }
 if(tag==='pillar'){
  if(base)return [1,1,oak,'石雕柱脚']
  return upper?[deluxe,9,[110,49,16,112,112,49],'庭院花柱']:[5,1,bark,'承重木柱']
 }
 if(tag.startsWith('railing')){
  if(tag==='railing'&&z>-1500)return [deluxe,10,[49,108,95,40,114,111],'杜鹃花栏']
  return [5,0,bark,'木扶手']
 }
 if(tag.startsWith('wall'))return [5,0,upper?(tag==='wall'?birch:moss):oak,'护墙与窗框']
 if(tag.startsWith('door')||tag.startsWith('gate'))return [5,1,moss,'绿色门窗']
 return [5,0,upper?birch:oak,'踏步与旋梯']
}

const schemes={5:twin,7:star,9:grove}
export function design(e,i,t,lib,id){
 if(!schemes[id]||lib.protected(e))return null
 const old=lib.resolve(e)
 if(!old||!lib.sets[old.s].plugin.startsWith('DevKit/'))return null
 if(Object.entries(e.skinData||{}).some(([k,x])=>k==='stringParams'?x.some(s=>!/^VRT\^\d+$/.test(s)):x.length))return null
 const tag=old.family
 const [cid,n,palette,zone]=schemes[id](tag,e)
 for(const [c,v] of [[cid,n],[cid,0],[deluxe,0],[5,0],[1,0],[glam,0]]){
  const a=family(lib,c,tag,v)
  if(!a||!lib.can(a,e))continue
  const b=lib.apply(e,a)
  if(lib.resolve(b)!==a)continue
  const dyes={}
  for(const {slot} of partsFor(b,lib))dyes[slot]=palette[slot]
  return {look:a,dyes,zone}
 }
 return null
}
