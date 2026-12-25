// Additions only. The original four serialized sequences are compared at the end.
import assert from 'node:assert/strict'
import {baseline,addTo,emit,save} from './ray_luna_core.mjs'
import {salon} from './ray_salon.mjs'

const parts=baseline(), original=baseline(), lights=[]
const white=106, ivory=115, gold=113, amber=118, tide=123, sea=50, ice=54, deep=58
const rad=Math.PI/180, pair=[-1,1]
const orient=3337
const lit=(x,y,z,kind='gold',power=1,radius=720)=>lights.push({x:x*300,y:y*300,z,kind,power,radius})
const at=(r,a)=>({x:r*Math.cos(a*rad),y:r*Math.sin(a*rad)})
const deck=964, crown=1564
const crownPost=(add,x,y,z,zone)=>add({x,y,z,tag:'Pillar',cid:1013,dye:[gold,ivory,tide],zone})
function jewel(add,x,y,z,scale,dye,zone){
 add({x,y,z,n:96,scale,dye,zone,yaw:45})
}
function lantern(add,x,y,z,scale,zone,kind='gold'){
 add({x,y,z,n:7,cid:orient,dye:[kind==='gold'?amber:ice,ivory,gold],scale,zone,yaw:45})
 lit(x,y,z+120*scale,kind,.85,545)
}
function hall(){
 const add=addTo(parts.hub)
 // A slender open lantern stands directly above the existing centre pier.
 for(const z of [1100,1400,1700]) crownPost(add,0,0,z,'潮汐之眼 · 金芯')
 add({x:0,y:0,z:1850,tag:'Ceiling_Square',cid:48115,n:36,dye:[gold,deep,white,white,tide],zone:'潮汐之眼 · 月盘'})
 add({x:0,y:0,z:1864,n:6,scale:3.02,dye:gold,zone:'潮汐之眼 · 天际光轮'})
 add({x:.32,y:0,z:1864,n:5,cid:orient,scale:2.55,dye:[amber,gold,ivory],zone:'潮汐之眼 · 金莲'})
 lit(0,0,2170,'gold',1.85,1400)
 // Sunburst above the original courtyard. Every fin has its own bearing point.
 for(let i=0;i<24;i++){
   const a=15*i+7.5, p=at(3.42,a),q=at(2.92,a),tip=at(4.32,a)
   if (Math.hypot(Math.abs(p.x)-3,Math.abs(p.y)-3)>.51)
     add({...p,z:crown,cid:4120,n:35,scale:2.16,yaw:a,dye:[gold,amber,white],zone:'月冠 · 金脉'})
   if(i%2===0){
      add({...q,z:crown,n:7,scale:.64,yaw:a+180,pitch:47,dye:ice,zone:'月冠 · 叠帆'})
      jewel(add,tip.x,tip.y,crown,.45,ice,'月冠 · 凝露')
   } else {
      jewel(add,q.x,q.y,crown,.85,tide,'月冠 · 碧棱')
      if(i%4===1)lit(q.x,q.y,1705,'aqua',.75,715)
   }
 }
 // Mosaic. Staggered arcs leave the spine of the hall clear for walking.
 for(let i=0;i<16;i++){
    const a=i*22.5+11.25
    const p=at(1.84,a)
    add({...p,z:deck,n:7,scale:.32,yaw:a+50,dye:i%2?gold:tide,zone:'潮汐厅 · 旋纹石坪'})
    if(i%4===0) add({...at(.84,a),z:deck,n:5,cid:orient,scale:.81,yaw:a,dye:[gold,amber],zone:'潮汐厅 · 芙蓉'})
 }
 add({x:.32,y:.09,z:deck,n:6,scale:1.26,dye:tide,zone:'潮汐厅 · 内晕'})
 lit(0,0,1280,'aqua',1.3,960)
 for(const s of pair){
   const side=s>0?'东':'西'
   // Roll the two front horns around the seating court.
   add({x:s*2.86,y:5.13,z:deck,n:6,scale:2.02,yaw:90,pitch:0,dye:gold,zone:'听海月庭 · '+side+'卷角'})
   add({x:s*2.38,y:4.85,z:deck,n:6,scale:1.57,yaw:90-15*s,pitch:0,dye:tide,zone:'听海月庭 · '+side+'内弧'})
   add({x:s*1.68,y:4.08,z:deck,n:65,scale:1.09,yaw:-90,dye:[ivory,gold,sea],zone:'听海月庭 · 观海席'})
   lantern(add,s*1.14,6.13,deck,.95,'听海月庭 · 望潮灯')
   for(let k=0;k<3;k++)add({x:s*(.25+.33*k),y:6.18,z:deck,n:38,scale:1.15,yaw:s*k*32,dye:[0,7,6],zone:'听海月庭 · 珊瑚花池'})
   for(const v of pair){
     const x=s*3.64,y=v*1.94
     add({x,y,z:deck,n:58,scale:1.18,yaw:40*s,dye:[0,gold,sea],zone:'潮汐厅 · 青瓷植栽'})
     lantern(add,s*2.64,v*2.68,deck,1.06,'潮汐厅 · 迎宾灯')
     add({x:s*2.14,y:v*3.24,z:crown,n:40,scale:1.31,yaw:15*s,dye:[7,6,0],zone:'樱庭 · 花簇'})
   }
   for(const y of [-4.74,-5.92,-6.91]){
     add({x:s*1.12,y,z:deck,n:96,scale:.45,yaw:45,dye:tide,zone:'入厅 · 琉璃道钉'})
   }
   for(const v of pair)lit(4*s,v*4,1950,'gold',.92,1070)
 }
}
// Two curves in plan. Each knot lies on the shared strip of the adjacent
// tiles. Hermite tangents ease the turn instead of following staircase edges.
function rim(x,front){
 const knots=front?
 [[4.5,6.22],[6.5,5.39],[9.5,4.35],[11.5,3.92],[13.5,2.37],[15.5,1.95],[18.5,.38],[20.5,-.82],[21.5,-1.67],[23.5,-1.87]]:
 [[4.5,-6.05],[6.5,-5.4],[8.5,-4.38],[11.5,-3.35],[14.5,-2.31],[16.5,-1.91],[19.5,-1.82],[21.5,-2.18],[23.5,-2.13]]
 const tangent=j=>{
   const [a,b]=knots[Math.max(0,j-1)], [c,d]=knots[Math.min(knots.length-1,j+1)]
   return (d-b)/(c-a)
 }
 const j=Math.max(1,knots.findIndex(p=>p[0]>=x))
 const [a,b]=knots[j-1],[c,d]=knots[j],h=c-a,t=(x-a)/h
 return b+(d-b)*(3-2*t)*t*t+h*t*(1-t)*((1-t)*tangent(j-1)-t*tangent(j))
}
function wing(s){
 const name=s<0?'left':'right',part=parts[name],add=addTo(part),side=s<0?'左翼':'右翼'
 salon(s,o=>{
   if(o.zone.endsWith('琉璃灯'))lit(o.x,o.y,o.z+100,s===1?'gold':'aqua',.72,468)
   return add({...o,z:962})
 })
 const bays=new Map()
 for(const [i,e] of original[name].template.entries.entries()){
   if(!original[name].zones[i].endsWith('白瓷卷翼'))continue
   const x=(e.loc.x+part.offset[0])/300*s,y=e.loc.y/300
   if(!bays.has(x))bays.set(x,{lo:y,hi:y,z:e.loc.z})
   const b=bays.get(x)
   b.lo=Math.min(b.lo,y);b.hi=Math.max(b.hi,y)
 }
 const height=(i,v=0)=>bays.get(i).z+v*300*slope(i)
 const slope=i=>[8,9,11,12].includes(i)?-.5:[16,17,19,20].includes(i)?.5:i>21?1:0
 // The local I1 mesh is 78.008 cm long and this variant stretches it 2x.
 // Two boxes per tile narrow the trim while letting it turn on each half-bay.
 for(let i=5;i<=23;i++){
   const b=bays.get(i), r=slope(i)
   for(const f of pair){
     for(const v of [-.25,.25]){
       const x=i+v,ya=rim(x-.25,f>0),yb=rim(x+.25,f>0),y=(ya+yb)/2,dy=2*(yb-ya)
       assert(y>=b.lo-.48&&y<=b.hi+.48,JSON.stringify({x,y,b}))
       const yaw=Math.atan2(dy,s)/rad
       const angle=Math.atan2(r,Math.hypot(1,dy))/rad
       const scale=(150*Math.hypot(1,dy,r)+10)/156.016
       add({x:s*x,y,z:height(i,v)+14,n:35,cid:4120,pitch:90+angle,yaw,scale,dye:f>0?gold:tide,zone:side+' · 弧光翼缘'})
     }
     if(i%3===1&&f===1)lit(s*i,rim(i,true),height(i)+160,'aqua',.84,845)
   }
   if(i<21){
     const y=rim(i,true)-.67
     add({x:i*s,y,z:b.z+17,n:7,scale:.38,yaw:s<0?180:0,pitch:90+Math.atan(r)/rad,dye:i%2?tide:ice,zone:side+' · 鳞纹嵌花'})
   }
   if(!r&&[5,7,10,13,15,18,21].includes(i)){
     jewel(add,s*i,b.lo+.1,b.z+14,i<10?.50:.33,ice,side+' · 碎星')
     lit(s*i,b.lo+.08,b.z+126,'gold',.83,745)
   }
 }
 for(const v of pair) {
    const x=5.66*s,y=v*4.35
    add({x,y,z:crown,cid:2,n:3,tag:'DecorBox_Medium',scale:.63,dye:0,zone:side+' · 白樱'})
    for(let i=0;i<3;i++)add({x:x+s*(i-1)*.55,y:y+v*.75,z:crown,n:39+i,scale:.99,yaw:i*47,dye:[0,7,6],zone:side+' · 肩台绣球'})
    lit(x,y,1790,'gold',1.14,965)
 }
}
function pier(){
 const add=addTo(parts.tail)
 for(let k=0;k<5;k++){
   const y=-9.5-4*k
   // Halo gateways surround the existing doorways without closing the aisle.
   add({x:0,y:y+.325,z:deck,n:6,pitch:0,yaw:90,scale:1.18,dye:gold,zone:'听潮尾廊 · 月洞'})
   for(const s of pair){
     const x=s*.355
     lantern(add,x,y-.34,deck,.64,'听潮尾廊 · 琉璃灯',k%2?'aqua':'gold')
   }
   for(const s of pair){
     const x=s*.35
     jewel(add,x,y+.72,deck,.25,tide,'听潮尾廊 · 珠缀')
   }
 }
 for(let j=0;j<4;j++){
   const s=j%2?1:-1
   for(let k=0;k<3;k++){
     add({x:s*1.26,y:-(8.82+4*j+k),z:deck,n:38,scale:1.18,yaw:22*k,dye:[0,7,6],zone:'听潮尾廊 · 花毯'})
   }
 }
 for(const s of pair){
    add({x:1.18*s,y:-26.21,z:deck,n:5,cid:orient,scale:.95,dye:[gold,amber],zone:'迎宾台 · 青莲'})
    lit(s,-26.21,1080,'aqua',.86,780)
 }
}
hall()
for(const s of pair)wing(s)
pier()
for(const [key,part] of Object.entries(parts)){
  const old=original[key],t=part.template
  assert.deepEqual(t.entries.slice(0,old.ids.length),old.template.entries)
  assert.deepEqual(t.snapOverrides,old.template.snapOverrides)
  assert.deepEqual(part.offset,old.offset)
  t.name=t.name.replace('逐潮','霁月')
  t.description='云海白鳐 · 霁月。栈桥版原位增饰。请按主厅、左翼、右翼、尾廊顺序施工。'
  delete part.ids
}
emit(parts,lights)
const shots=[
['hero','逐潮 · 云海白鳐',[8220,12080,8230],[600,-1300,1100],51],
['front','海上双弦',[0,14400,4290],[0,64,1150],55],
['top','长尾与双翼',[0,-2650,18000],[0,-2649,980],70],
['tail','归航',[8610,-15800,9620],[1440,-3090,860],54],
['fly','飞过翼尖',[-10160,7040,7370],[-1460,-1250,920],56],
['crown','廿四瓣月冠',[2770,3660,4430],[0,0,1490],50],
['disc','金莲与星轨',[1430,-1420,2680],[0,0,1700],57],
['court','双卷前庭',[80,4430,1650],[0,960,1310],62],
['entry','潮汐厅',[-340,-1770,1195],[65,365,1150],73],
['floor','旋纹石坪',[823,1050,1406],[0,0,903],79],
['glass','临海茶室',[1370,65,1182],[1840,360,1040],78],
['lotus','金莲茶席',[1402,-221,1108],[1785,-419,1045],78],
['bed','观星卧房',[-1380,-120,1180],[-1830,389,1042],76],
['star','星图与月椅',[-1430,165,1210],[-1810,-400,1030],78],
['wing','沿着弧光飞行',[8580,4090,4780],[3400,-212,1000],67],
['garden','白樱肩庭',[-3140,2570,2410],[-1238,1030,1710],69],
['belly','翼下的光',[6220,4570,505],[2560,-210,786],64],
['road','听潮长桥',[2750,-9550,4330],[0,-5000,750],61],
['steps','青莲迎宾台',[1790,-10900,1550],[0,-8050,620],70],
['arrival','月洞花廊',[0,-7900,1100],[0,-4470,1160],79],
['iris','灯与花',[190,-6980,1160],[186,-6530,997],72],
['loft','回望霁月',[-1520,-4500,2700],[280,400,1100],67],
['tide','金线入海',[-4700,2130,2290],[-2230,1170,1410],65],
['bower','花下听潮',[820,2970,1310],[-523,1160,1160],68],
['portal','月入中庭',[0,-1800,1200],[0,440,1260],73],
['crescent','弦月凌空',[1560,8400,4560],[0,-430,1020],51],
['bloom','金莲初绽',[153,-1360,2610],[56,65,1890],65],
['silk','莲花坐席',[1770,108,1275],[1800,-380,1033],75],
['spray','回旋之翼',[-8930,-4600,3810],[-1320,620,1350],65],
['oculus','仰望天井',[355,116,1150],[-105,12,1880],91],
]
save('angles.json',shots.map(([name,caption,eye,aim,fov])=>({name,caption,eye,aim,fov})))
