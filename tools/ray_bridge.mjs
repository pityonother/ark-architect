import { buildTail } from './ray_tail.mjs'
import { buildWing } from './ray_wing.mjs'
import { readFileSync,writeFileSync,mkdirSync } from 'node:fs'
import { newTemplate } from '../work/exchange/exchange.js'

const root=new URL('../work/output/ray-dock/',import.meta.url)
mkdirSync(root,{recursive:true})
const original=JSON.parse(readFileSync(new URL('../manta/manta.json',root))).entries
function hall({skeleton=false,flower=true}={}) {
  const template=newTemplate('逐潮 · 潮汐厅')
  template.creator='ARK Architect'
  template.description='云海白鳐，中央环廊与三条接驳基座。'
  const zones=[],offset=[0,0,0]
  const add=(ref,x,y,z,yaw,zone,dye,pitch=0,scale=1)=>{
    const e=structuredClone(original[ref])
    e.loc={x:x*300,y:y*300,z}
    e.rot={pitch,yaw,roll:0}
    e.colors=Array.isArray(dye)?Array.from({length:6},(_,i)=>dye[i]||0):Array(6).fill(dye)
    e.skinData.stringParams=e.skinData.stringParams.filter(s=>!s.startsWith('BSE^'))
    if (scale!==1) e.skinData.stringParams.push('BSE^0|0|0|'+scale)
    template.entries.push(e)
    zones.push('潮汐厅 · '+zone)
  }
  const cells=[]
  for(let y=-7;y<=6;y++) for(let x=-4;x<=4;x++){
    const r=Math.hypot(x,y)
    if(r<=4.93 || Math.abs(x)<=1 && (y<=-4 || y>=4) || y>=4 && y<=5 && Math.abs(x)<=3)
      cells.push([x,y])
  }
  cells.sort(([a,b],[x,y])=>a*a+b*b-x*x-y*y)
  for (const [x,y] of cells) if ((x===0 || y===0) || !skeleton && (Math.abs(x)===3&&Math.abs(y)<=3 || Math.abs(y)===3&&Math.abs(x)<=3 || y===5&&Math.abs(x)<=2 || (Math.abs(x)===2&&y===4)))
    add(0,x,y,0,0,'龙骨',[0,0,57,58,57])
  if(!skeleton){
    const posts=[[-3,-3],[-3,0],[-3,3],[0,-3],[0,3],[3,-3],[3,0],[3,3],[0,-6],[2,5],[-2,5],[0,0]]
    for (let h=0;h<3;h++) for(const [x,y] of posts)
      add(449,x,y,200+h*300,0,'下舱立柱',[58,113,123])
    for (const [x,y] of cells) {
      const r=Math.hypot(x,y)
      const dye=(Math.abs(y)>4 ? 115 : r<1.15 ? 123 :r<1.8?113:r<2.6?57:r<=3.26?54:r<4?106:123)
      add(113,x,y,950,0,'潮纹地坪',dye)
    }
    for (const [x,y] of posts.slice(0,8)) for(let h=0;h<2;h++)
      add(449,x,y,1100+300*h,0,'天井廊柱',[115,113,123])
    for(const [x,y] of cells){
      const r=Math.hypot(x,y)
      if(r<2.4 || r>4.93) continue
      add(517,x,y,1550,0,'环形海冠',r<3?113:r>4.5?54:106)
    }
    if(flower) for(const s of [-1,1]){
      for (const j of [-1,1]) add(1729,s*3,j*3,1550,0,'樱庭',0,90,.85)
      for (const y of [-5,5]) add(1440,s,y,950,0,'花台',[0,7,6],90,.92)
    }
  }
  return {template,zones,offset}
}
const opts=JSON.parse(process.argv[2]||'{}')
const result={hub:hall(opts),tail:buildTail(opts.tail),left:buildWing({side:-1}),right:buildWing({side:1})}
writeFileSync(new URL('pieces.json',root),JSON.stringify(result))
console.log(Object.fromEntries(Object.entries(result).map(([k,v])=>[k,v.template.entries.length])))
