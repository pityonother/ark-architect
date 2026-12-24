// Two original themes. The paired files use different origins. All banding
// is in the taller tower / 1263-piece platform frame, never in entry order.
import {partsFor} from '../work/atelier/styles.js'

const spire='青金穹庭',altar='赤羽曜轮'
export const themes={
 3:[spire,'孔雀青穹顶与金色细肋沿双亭、三塔逐层抬高，象牙色石拱围出中央大厅。','大厅铺青色拼花，台阶与两侧露台用蜂蜜色石材，塔内回廊以金边收口。'],
 12:[spire,'与三塔共用青金塔冠、象牙窗套和深青拱壁，保留尖顶与镂空窗洞。','塔顶以浅色内地坪衬托金边窗裙，瞭望台和主塔同色同材。'],
 6:[altar,'朱红甲片沿六向羽翼展开，以黑铁压边、金色骨架和琥珀垂饰收束。','主台铺六瓣火纹，金色刻度从台心延伸至外圈，中间保留透明观察带。'],
 8:[altar,'延续朱红羽片和黑铁护边，高冠用镂空金格，翎尖与垂饰在中轴相接。','与 1263 件版共用六瓣火纹和金色刻度，中央改为深色金属门框，保留玻璃与原有变换。']
}
const cream=115,milk=114,honey=113,gold=118,brass=110,deep=49,jade=50
const scarlet=4,red=3,oxblood=2,ink=97,graphite=98,ash=101,ember=117
const regal=1012,moor=1013,gothic=5040,pagoda=3335,wood=5,lattice=6

function choose(lib,e,k,cid,n){
 const mod=cid===pagoda?1263098:cid<20?1376200:1176885
 const s=lib.proxySets.get(mod+'|'+cid)
 const a=lib.keys.get(s+'|'+k+'|'+n)
 return a&&!a.partial&&lib.can(a,e)&&lib.resolve(lib.apply(e,a))===a?a:null
}

function tower(k,z,r,e){
 if(k.startsWith('roof')){
  const dome=z===900||z===1200||z===1500||z===1650||z===1800||z===3000||z===5550||z===2850&&k==='roof'
  return dome?['青穹花冠',null,0,{0:jade,1:gold}]:['金边穹肩',null,0,{0:honey,1:deep}]
 }
 if(k==='wall_doorway'||k==='wall_doorway_short')
  return ['塔身拱廊',regal,0,{1:jade,2:honey}]
 if(k==='wall_window')return ['塔窗花格',regal,0,{0:cream,1:jade,2:honey}]
 if(k==='wall_quarter')return ['塔裙金带',regal,0,{0:deep,1:honey,5:jade}]
 if(k==='wall')return ['底座石墙',null,0,{0:deep}]
 if(k==='wall_doorway_double')return ['重拱花廊',null,0,{0:cream,1:honey,2:jade}]
 if(k==='gateframe')return ['金饰门廊',null,0,{0:cream,1:gold,2:jade,5:honey}]
 if(k==='gate')return ['镂空宫门',regal,0,{1:jade,2:honey}]
 if(k==='door_double')return ['鼓楼花扇',lattice,0,{0:deep,1:gold}]
 if(k==='door_window')return ['塔窗',null,0,{0:jade,1:honey,2:cream}]
 if(k==='ceiling_quarter')return ['檐下挑梁',null,0,{0:deep,1:honey}]
 if(k.startsWith('ceiling_')){
  if(z>=2200)return ['观景楼板',null,0,{0:cream,1:gold,2:jade}]
  if(z===1800||z===600&&r<850)
   return ['中殿拼花',moor,0,{0:honey,1:jade}]
  if(z===600||z===150)return ['石台环带',regal,0,{0:honey,1:milk}]
  return ['庭院连廊',null,0,{0:cream,1:jade,2:honey}]
 }
 if(k==='stairs')return ['主阶',null,0,{0:milk,1:jade}]
 if(k.startsWith('pillar')){
  if(e.skinVariant===6)return ['塔冠细梁',null,0,{0:jade,1:gold,5:honey}]
  if(z<650)return ['石台支柱',moor,0,{0:jade,1:brass,2:cream}]
  if(z===5925||z===3375||z===5775||z===3225)return ['塔尖',null,0,{0:gold,1:honey}]
  return ['拱廊立柱',moor,0,{0:cream,1:gold,2:jade}]
 }
 if(k.startsWith('railing'))return z<1000?
   ['曲廊护栏',lattice,0,{0:jade,1:honey}]:['高台花栏',null,0,{0:honey,1:jade}]
}

function stage(k,z,r,e){
 if(k.startsWith('wall_sloped')){
  if(z>3300)return ['冠尖金翼',pagoda,2,{0:gold,2:scarlet}]
  if(r<730)return ['羽根甲片',gothic,0,{0:oxblood,1:gold}]
  if(r>2420||z<0&&r>1510)return ['金线翎尖',pagoda,3,{0:ember,2:red}]
  return ['朱红羽片',pagoda,0,{0:brass,1:z>2200||z<0?scarlet:red}]
 }
 if(k==='wall_quarter')return ['核心甲片',gothic,1,{0:ember,1:oxblood}]
 if(k==='wall_doorway')return ['曜石内柱',gothic,2,{0:ember,1:ink}]
 if(k==='wall_doorway_double')return ['中轴门环',gothic,2,{0:gold,1:graphite}]
 if(k.startsWith('railing')){
  if(k==='railing')return ['台面金栏',pagoda,3,{0:honey,2:ink}]
  return ['羽翼镶边',gothic,0,{1:ink}]
 }
 if(k.startsWith('ceiling_')){
  if(e.skinVariant===210)return null
  // The plate is a twelve-sided ring of squares and triangles. Group by
  // common anchor radius to create six equal spokes across both templates.
  if(z===900){
   const band=Math.round(r/10)*10
   if(band===410||band===1530)return ['六方鎏金刻度',gothic,0,{1:gold}]
   if(band===710||band===930||band===1060||band===1070)return ['六瓣火纹',gothic,0,{1:scarlet}]
   if(band===500||band===630||band===760||band===780)return ['赤环暗纹',gothic,0,{1:oxblood}]
  }
  if(z===0&&r>400&&r<610)
   return ['台心赤环',gothic,0,{1:scarlet}]
  if(z===900&&r>1450||z===0&&r>720||z===-600&&r>710)
   return ['外圈黑铁',gothic,0,{1:ink}]
  return ['曜石台心',gothic,0,{1:r<260?ember:ash}]
 }
 if(k.startsWith('pillar')){
  // The 1356-piece crown stores BSE on this one axis column. Reserve
  // the corresponding unmodified column in both files.
  if(z===1950&&r<1)return null
  if(k==='pillar_flat')return ['日轮环梁',null,0,{0:gold}]
  if(z< -1200)return ['琥珀尾坠',null,0,{0:r<100?scarlet:ember}]
  return ['火羽中脊',null,0,{0:r<380?ember:gold}]
 }
 if(k.startsWith('roof_')&&e.skinVariant===3335)
  return ['吊坠肩甲',null,0,{0:gold,1:red,2:ink}]
}

export function design(e,i,t,lib,id){
 if(!themes[id]||lib.protected(e)||lib.box(e)||e.skinData.stringParams.some(x=>x.startsWith('BSE^')))return null
 const k=lib.tag(e).toLowerCase(),{x,y,z}=e.loc
 const spires=id===3||id===12
 const height=Math.round(z+(id===12?4537.5:id===8?487.5:0))
 const radius=id===3?Math.hypot(x-1191.48,y-23.48):Math.hypot(x,y)
 const scheme=(spires?tower:stage)(k,height,radius,e)
 if(!scheme)return null
 const [zone,cid,n,colors]=scheme
 const a=cid?choose(lib,e,k,cid,n):null
 const look=a&&lib.resolve(e)!==a?a:null
 const dyes={}
 for(const {slot} of partsFor(look?lib.apply(e,look):e,lib))if(colors[slot])dyes[slot]=colors[slot]
 return look||Object.keys(dyes).length?{zone,look,dyes}:null
}
