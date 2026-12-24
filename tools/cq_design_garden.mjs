import {partsFor} from '../work/atelier/styles.js'

export const themes={
 1:['金桂长街','金色横梁配朱漆短柱。两侧垂长灯，中间用短灯，给通道留出净空。','保留原有的 1.5 倍灯体和悬挂角度，仰视时能看到内外两排灯的落差。'],
 2:['金桂长街','短架承接长架，两侧长灯与中间的短灯沿通道排列。','同一尺度和横向灯距，可在梁底查看悬灯的层次。'],
 4:['重樱花庭','保留樱粉花心，用淡色花枝隔开前后两层花冠，花枝间的支撑墙改为透明玻璃。','沿树根做环形铺装，用暖金与青色交替勾出放射状步道。保留原有的落叶装饰。'],
 10:['丹阙流金','朱漆梁柱、金属包边和琉璃色屋面逐层抬高。首层石台与木楼分开，屋檐保留起翘。','主入口向内铺一道暖色中轴，两侧用浅石和木地板。上层以雕格、金栏和深木压边。'],
 11:['月下青瓷','把同一栋楼做成清冷的青瓷别院，淡玉墙心、墨色格栅和孔雀青屋面相映。','楼面换浅石砖与浅木拼接，回廊配细金栏，内侧木格窗保持通透。'],
 14:['赤陶海市','红陶瓦、奶油色墙面和海绿窗扇围成暖调海港。码头和主楼之间留出深色木栈道。','露天甲板用水纹砖、石径和几何拼花分区，屋内换暖木，门廊、阁楼和临海护栏延续同一套绿铜饰面。']
}
function finish(e,lib,zone,id,cid,vrt,dyes){
 const s=lib.proxySets.get(id+'|'+cid),tag=lib.tag(e).toLowerCase()
 const raw=lib.keys.get(s+'|'+tag+'|'+vrt)
 const look=lib.can(raw,e)&&(!raw.partial||tag==='light_tek'&&raw.fx?.some(f=>f.kind==='lamp'))?raw:null
 const trial=look?lib.apply(e,look):e
 const color={}
 for(const p of partsFor(trial,lib)){
  const value=typeof dyes==='function'?dyes(p):dyes[p.slot]
  if(value)color[p.slot]=value
 }
 return {look,dyes:color,zone}
}
function lamp(e,lib,tag){
 if(tag==='light_tek'){
  const out=Math.abs(e.loc.y)>300
  return finish(e,lib,out?'外侧长穗':'内侧短灯',1338202,115,out?2:1,{})
 }
 if(tag==='pillar_half')return finish(e,lib,'朱漆垂柱',1263098,3331,1,{2:4})
 return finish(e,lib,'金饰灯梁',1263098,3335,1,{0:113})
}
function garden(e,lib,k){
 const {x,y,z}=e.loc,r=Math.hypot(x,y)
 if(lib.box(e)){
  if(e.skinId!==1308587)return null
  if(r<1850)return null
  if(z>1250||r>3900)return finish(e,lib,'外圈花枝',1308587,2,3,{})
  return null
 }
 if(e.skinVariant===210)return null
 if(k.startsWith('ceiling')){
  if(r>1580)return finish(e,lib,'放射形步道',1376200,4,0,{0:56,1:114,2:114})
  if(r>990)return finish(e,lib,'鎏金环带',1376200,3,0,{0:112,1:114,2:113})
  return finish(e,lib,'花心铺面',1376200,5,0,{0:126,1:115,2:114})
 }
 if(k.startsWith('wall')&&z>0)return finish(e,lib,'花间玻璃',1062233,210,0,{})
 if(k.startsWith('wall'))return finish(e,lib,'深木基座',1376200,3,0,{0:108,1:107,2:108})
 return finish(e,lib,'内侧扶阶',1376200,3,0,{0:112,1:114,2:115,5:114})
}
function temple(e,lib,k,gold){
 const a=lib.resolve(e),h=e.loc.z+(gold?0:1552.5),front=e.loc.x< -1280
 const y=Math.abs(e.loc.y+(gold?85:108))
 const imperial=(zone,v,colors,cid=3335)=>finish(e,lib,zone,1263098,cid,v,colors)
 const ink=gold?2:49,light=gold?114:106,dark=gold?9:98,accent=gold?118:113
 if(k.startsWith('gate'))return imperial('鎏金门楼',a.n,{0:112,1:light,2:ink},3333)
 if(k.startsWith('stairs')||k==='ramp'&&a.n===8)
  return imperial('踏步与梯井',a.n,{0:accent,1:light,2:gold?111:105})
 if(/^(roof|ramp)/.test(k)){
  const upper=h>2550
  return imperial(upper?'主楼屋脊':'外檐飞角',a.n,
    {0:gold?(upper?112:y<795?113:49):(upper?58:56),1:gold?113:114,2:accent})
 }
 if(k.startsWith('pillar')){
  const beam=k.includes('flat')
  if(beam||h>=2330)return imperial('檐口饰梁',a.n,{0:accent,1:114,2:ink})
  return imperial('主楼立柱',a.n,{2:gold?4:49},3331)
 }
 if(k.startsWith('railing'))return imperial('回廊花栏',a.n===0?1:3,{0:accent,1:light,2:ink})
 if(k==='ceiling_quarter')return imperial('楼板收边',0,{0:accent,2:gold?4:56})
 if(k.startsWith('floor')||k.startsWith('ceiling')){
  if(h<300&&(front||y>2800||!gold))
   return finish(e,lib,'院落石阶',1376200,1,k.startsWith('floor')?0:2,{0:light,1:114,2:105})
  if(y<465&&e.loc.x<1140)return imperial('中轴铺装',2,{0:accent,2:gold?13:56})
  return imperial('楼面拼板',h>1900?1:0,{0:accent,2:gold?16:114})
 }
 if(k.startsWith('door'))return imperial('门扇',a.n,{0:accent,1:light,2:ink})
 if(k.startsWith('wall')){
  const slot=k==='wall'||k==='wall_large'
  const panel=slot&&a.n===2&&y>1800?6:a.n
  if(slot&&(a.n===1||a.n===3||y<1250))
   return imperial('内外格窗',panel,{0:gold?113:110,1:light,2:ink})
  return imperial('檐下墙身',panel,{0:dark,1:gold?114:71,2:gold?4:49},3331)
 }
}
function port(e,lib,k){
 const {x,y,z}=e.loc,side=Math.abs(y-4)
 const elven=(zone,cid,n,dyes)=>finish(e,lib,zone,1376200,cid,n,dyes)
 if(k.startsWith('roof'))return finish(e,lib,'红陶屋面',1375642,48115,2,{0:116,1:10,2:116})
 if(k.startsWith('ramp'))return finish(e,lib,'柔坡与雨檐',1176885,1031,0,{0:114,1:z>2500?116:10})
 if(k.startsWith('ceiling')){
  if(z<800){
   if(x>1240&&side<2110)return elven('起居室木板',3,3,{2:114,5:113})
   if(x< -2050||side>2700||x>2800||side<300)return elven('主栈道',3,3,{2:112,5:111})
   const rim=side<635||side>2400||x< -1680||x>840
   if(rim)return elven('庭院拼花边框',4,0,{0:49,1:112,2:114})
   if(side>1900||x< -1100||x>415)return finish(e,lib,'石板花径',1375642,48115,24,{0:32,1:114,2:115,3:16,4:112})
   return elven('内庭水纹砖',4,0,{0:56,1:114,2:49})
  }
  return elven('阁楼与天花',4,0,{0:114,1:109,2:114})
 }
 if(k.startsWith('railing'))return finish(e,lib,'临海铁艺',1375642,48115,3,{0:49,1:110,2:49,3:112,4:49,5:112})
 if(k.startsWith('pillar'))return elven('拱廊柱',1,0,{0:114,1:112,2:115})
 if(k.startsWith('door_'))return elven('铜绿门窗',3,0,{0:56,1:114,2:49,3:114,5:56})
 if(k.startsWith('wall')||k==='gateframe'){
  if(k==='wall_quarter'||z<800)return elven('墙裙和腰线',3,0,{0:z<900?49:112,1:112})
  if(k==='wall'&&(x<980||side>2110))return elven('挡风花墙',6,0,{0:114,1:56})
  return elven('奶油墙与窗套',5,0,{0:114,1:49,2:114,3:56,5:115})
 }
}
export function design(e,i,t,lib,id){
 const k=lib.tag(e).toLowerCase()
 if(id<3)return lamp(e,lib,k)
 if(id===4)return garden(e,lib,k)
 if(id===10||id===11)return temple(e,lib,k,id===10)
 if(id===14)return port(e,lib,k)
}
