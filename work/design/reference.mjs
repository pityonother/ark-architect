// Sample PVE usage without transposing a player building. Descriptive evidence,
// not a promise of constructibility. Only classes and relative heights are read.
import {lib,cat,loadSource} from '../tiers/fleet.mjs'
import fs from 'node:fs'
const label=e=>e.structure.split('.')[1].slice(0,-2)
const tags=e=>cat.classes[e.structure]?.tag||''
const seen=new Set(),refs={},groups={}
const kinds=['StorageBox_AnvilBench','StorageBox_Huge','StorageBox_Fabricator','StorageBox_ChemBench','IceBox','SimpleBed','ModernBed','CryoFridge','BP_DedicatedStorage','StorageBox_TekGenerator','AirConditioner','TekLight','MortarAndPestle','StorageBox_Large']
for(const k of kinds)refs[k]={files:0,count:0,orig:[],heights:{}}
for(const w of lib.items)for(const f of w.files){
 if(w.mode!=='pve'||f.n>500||f.n<100||seen.has(f.hash))continue
 seen.add(f.hash)
 const t=loadSource(f),rows=t.entries
 const walls=rows.filter(e=>tags(e)==='Wall')
 const floors=rows.filter(e=>['Floor_Square','Ceiling_Square'].includes(tags(e)))
 const present=new Set(rows.map(label).filter(k=>kinds.includes(k)))
 for(const k of present){
  const r=refs[k];r.files++;if(r.orig.length<8)r.orig.push([w.id,f.order])
 }
 for(const [name,classes] of Object.entries({craft:['StorageBox_AnvilBench','StorageBox_Fabricator'],store:['StorageBox_Huge','StorageBox_Fabricator'],sleep:['SimpleBed','StorageBox_AnvilBench'],power:['IceBox','StorageBox_TekGenerator']})){
  if(classes.every(k=>present.has(k)))groups[name]=(groups[name]??0)+1
 }
 for(const e of rows){
  const k=label(e),r=refs[k]
  if(!r)continue
  r.count++
  const a=e.rot.yaw*Math.PI/180
  const nearby=walls.flatMap(w=>{
   const dx=w.loc.x-e.loc.x,dy=w.loc.y-e.loc.y,dz=w.loc.z-e.loc.z
   const x=Math.cos(a)*dx+Math.sin(a)*dy,y=Math.cos(a)*dy-Math.sin(a)*dx
   if(dz<40||dz>235||Math.abs(Math.sin(a-w.rot.yaw*Math.PI/180))>.12||Math.abs(y)>167||Math.abs(x)>220||Math.abs(x)<45)return []
   return [x]
  }).sort((x,y)=>Math.abs(x)-Math.abs(y))
  if(nearby.length){
   const d=nearby[0]>0?'positive':'negative'
   r[d]=(r[d]||0)+1
  }
  let bestZ=Infinity,best
  for(const b of floors){
   const z=e.loc.z-b.loc.z
   if(z<-10||z>100||Math.hypot(b.loc.x-e.loc.x,b.loc.y-e.loc.y)>195)continue
   const yaw=-b.rot.yaw*Math.PI/180,x=e.loc.x-b.loc.x,y=e.loc.y-b.loc.y
   if(Math.max(Math.abs(x*Math.cos(yaw)-y*Math.sin(yaw)),Math.abs(y*Math.cos(yaw)+x*Math.sin(yaw)))>151)continue
   if(z<bestZ){bestZ=z;best=b}
  }
  if(!best)continue
  const saved=(r.heights[label(best)]??={})[Math.round(bestZ)]??={n:0,examples:[]}
  saved.n++
  if(saved.examples.length<3)saved.examples.push({work:w.id,file:f.order,piece:rows.indexOf(e),base:rows.indexOf(best),z:Math.round(bestZ*100)/100})
 }
}
const result={source:lib.date,minimum:100,maximum:500,pve:seen.size,groups,refs}
fs.writeFileSync('output/design/references.json',JSON.stringify(result,null,2))
console.log('PVE',seen.size,groups)
for(const [k,v] of Object.entries(refs)){
 let s=[k,v.files,v.count,'proximal wall +X',v.positive||0,'-X',v.negative||0]
 for(const b of ['Floor_Tek','Ceiling_Tek','Floor_Metal','Ceiling_Metal'])s.push(b+' '+Object.entries(v.heights[b]||{}).sort(([,a],[,b])=>b.n-a.n).slice(0,2).map(([z,c])=>z+':'+c.n).join(','))
 console.log(s.join(' '))
}
