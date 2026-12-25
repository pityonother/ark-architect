// Independent White Ray cantilever study. ASA cm, inboard is +X.
import {addTo,blank,baseline} from './ray_luna_core.mjs'
import {writeFileSync,mkdirSync} from 'node:fs'
const root=new URL('../work/output/fin/',import.meta.url)
const orig=baseline().left.template.entries
const ref=key=>orig.find(e=>e.structure.endsWith(key+'_C')&&e.skinVariant!==212)
const save=(file,d)=>writeFileSync(new URL(file,root),JSON.stringify(d))
mkdirSync(root,{recursive:true})
const sea=123,ice=54,gold=113,ivory=115,white=106
function section(title,pivot,piers){
 const p=blank(title),add=addTo(p)
 p.template.creator='ARK Architect'
 const put=(tag,u,y,z,colors,zone,yaw=0)=>add({entry:ref(tag),x:pivot-u,y,z,yaw,pitch:0,dye:colors,zone})
 for(const [u,y] of piers)put('Floor_Tek',u,y,0,[0,0,57,58,57],'基座')
 for(const [u,y,h] of piers)for(let k=0;k<h;k++)put('Pillar_Tek',u,y,200+300*k,[k===h-1?gold:57,ivory,sea],'立柱')
 return {p,add,put}
}

const joined=[
 ['hero','霁月凌波',[-8420,8260,5250],[-2380,0,1180],49],
 ['front','一翼凌空',[-2490,10240,1870],[-2490,0,1200],53],
 ['top','白瓷翼面',[-2510,0,10500],[-2510,1,980],56],
 ['sweep','金边与青线',[-9260,3220,3350],[-3310,-130,1330],54],
 ['belly','翼下净空',[-6360,5280,443],[-2590,0,1010],66],
 ['pier','檐下望海',[-1390,4370,1200],[-3500,120,1060],65],
 ['crown','从月冠望向翼尖',[2070,-2480,3320],[-2400,480,1400],66],
 ['root','翼根特写',[-3250,-3480,2840],[-1090,270,1410],64],
 ['rear','低空回望',[-3160,-9650,3260],[-2110,0,1030],55],
 ['fold','白鳐的弧线',[-5260,3200,2990],[-4190,-90,1450],68]
]
save('join-views.json',joined.map(([name,caption,eye,aim,fov])=>({name,caption,eye,aim,fov})))
const {p,add,put}=section('白鳐 · 初潮 | 三墩织翼',14,[[14,1,4],[8,0,5],[19,-1,5]])
const z=[1850,1775,1625,1550,1475,1325,1250,1250,1250,1250,1250,1250,-1325,-1475,1550,-1700,-2000,-2300]
const y=u=>u<=9?[0]:u===10?[0,1]:u<=15?[1]:u===16?[1,0]:u<=18?[0]:u===19?[0,-1]:u===20?[-1]:u===21?[-1,-2]:[-2]
for(const u of [8,14,19,7,9,13,15,18,20,6,10,12,16,17,5,11,21,22]){
 const h=Math.abs(z[u-5]),flat=h%300===50
 for(const j of (u===19?[-1,0]:y(u)))put(flat?'Ceiling_Tek':h%300===200?'TekRoof_SM':'Ramp_Tek',u,j,h,flat?[0,ivory,0,0,white]:[ivory,57,gold],'翼脊',z[u-5]<0?-180:0)
}
for(let u=5;u<=22;u++){
 const h=Math.abs(z[u-5]),j=y(u)[0]
 const a=h%300===50?0:(z[u-5]<0?1:-1)*(h%300===200?45:26.5651)
 const x=14-u
 if(u<=15){
   for(const s of [-1,1]){
     const chord=(s===1?[6.4,6.15,6,5.7,5.35,5.05,4.8,4.32,4,3.6,3.05]:[6.6,6.43,6.1,5.3,4.65,4.15,3.4,2.9,2.6,2.25,1.9])[u-5]-s*j
     add({x,y:j+s*.09,z:h+14,scale:Math.max(.95,chord*300/1155),yaw:180,pitch:90+a,roll:s*90,n:34,cid:48121,dye:u%3?white:ivory,zone:'织翼 · 长帘'})
   }
 }else if(u<21){
   add({x,y:j,z:h+16,scale:[1.21,1.06,.90,.85,.78][u-16],yaw:180,pitch:90+a,n:24,cid:48121,dye:[ivory,ice,gold],zone:'织翼 · 桥毯'})
 }
 add({x,y:j+.30,z:h+14,n:35,cid:4120,pitch:90+a,yaw:180,scale:h%300===50?1.98:h%300===200?2.77:2.19,dye:gold,zone:'翼脊 · 金线'})
 if(u%2===0)add({x,y:j-.33,z:h+16,n:7,pitch:90+a,yaw:180,scale:.29,dye:sea,zone:'翼脊 · 鳞纹'})
}
save('sail.json',p)
const r=section('白鳐 · 凌波 | 单墩翼座',4,[[4,0,5]])
for(const y of [0,1,-1])r.put('Ceiling_Tek',4,y,1550,[0,ivory,0,0,ice],'翼座')
r.add({x:0,y:0,z:1564,n:96,scale:.42,dye:ice,zone:'挂点样本'})
save('root.json',r.p)
console.log('sail',p.template.entries.length,'root',r.p.template.entries.length)

// All hero cameras share a common left-wing reference. The hammer origins differ.
const shots=[
 ['hero','向海而生',[-8060,6890,4380],[-3650,0,1210],48],
 ['front','悬挑正面',[-3780,8530,1830],[-3780,0,1240],48],
 ['belly','翼腹与支座',[-6930,5300,430],[-3470,-120,985],64],
 ['top','曲面轮廓',[-3830,0,9330],[-3830,1,1120],54],
 ['tip','掠过翼尖',[-8890,-2930,3150],[-3570,30,1290],63],
 ['root','从翼根出发',[1170,4150,3210],[-2660,110,1160],68],
 ['fold','翼脊的走向',[-5210,4740,3550],[-4080,0,1320],67],
 ['rear','青色背弧',[-2960,-7820,3610],[-3610,0,1280],53]
]
for(const [name,origin] of [['arc',1200],['sail',4200]]){
 const local=([x,y,z])=>[x+origin,y,z]
 save(name+'-views.json',shots.map(([name,caption,eye,aim,fov])=>({name,caption,eye:local(eye),aim:local(aim),fov})))
}
