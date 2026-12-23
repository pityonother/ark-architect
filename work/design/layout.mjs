// Compare physical equipment positions separately from the three storage labels.
// Each trip has equal weight. Clearance uses the same routine as the final check.
import {passages} from './access.mjs'
import {checkCollisions} from '../collision/collision.js'
import {inspectPlacement} from '../snap/diagnostics.js'
import {structureBody} from '../collision/collision.js'
import assert from 'node:assert/strict'
const perm=(a)=>a.length?a.flatMap((v,i)=>perm(a.filter((_,j)=>i!==j)).map(rest=>[v,...rest])):[[]]
export const trips=[
 ['存货',['右门外','冰箱','原料','右门外']],
 ['制作',['原料','铁匠台','机床','成品']],
 ['出发',['右门外','装备','低温冰箱','右门外']],
 ['制药',['冰箱','化学实验桌','成品']]
]
function router(cells,spots){
 // A four-way disk-free grid. Distances are measured along the building axes.
 const ids=new Map(),x=[],y=[]
 for(const [key,p] of cells){ids.set(key,x.length);x.push(p.x);y.push(p.y)}
 const lookup=(u,v)=>ids.get(u+'/'+v)
 const adj=x.map((u,i)=>[lookup(u+15,y[i]),lookup(u-15,y[i]),lookup(u,y[i]+15),lookup(u,y[i]-15)].filter(a=>a!==undefined))
 const sources={'右门外':lookup(600,900)},cache={}
 for(const s of spots)sources[s.name]=lookup(s.spot.x,s.spot.y)
 return (from,to)=>{
  const a=sources[from],b=sources[to];assert.ok(a!==undefined&&b!==undefined)
  if(!cache[a]){
   const prev=new Int32Array(x.length);prev.fill(-1);prev[a]=a
   const q=[a]
   for(let j=0;j<q.length;j++)for(const n of adj[q[j]])if(prev[n]===-1){prev[n]=q[j];q.push(n)}
   cache[a]=prev
  }
  const prev=cache[a];assert.notEqual(prev[b],-1)
  const corners=[]
  let cm=0,dx,dy
  for(let u=b;u!==a;u=prev[u]){
   const i=x[u]-x[prev[u]],j=y[u]-y[prev[u]]
   if(dx!==i||dy!==j)corners.push([x[u],y[u]])
   dx=i;dy=j;cm+=15
  }
  corners.push([x[a],y[a]])
  return {cm,path:corners.reverse()}
 }
}
export function layout(cat,models,entries,items,dependencies){
 const ranked=[],rejected=[],storageNames=['原料','成品','装备']
 let reference
 for(const back of perm(['机床','化学实验桌','柜组']))for(const flip of [false,true])for(const anvil of [-396,-564]){
  const es=structuredClone(entries),it=structuredClone(items),ds=[...dependencies]
  const place=(title,x,y)=>{
   const ob=it.find(p=>p.title===title),e=es[ob.i]
   const j=es.findIndex(t=>t.structure.endsWith('.Floor_Tek_C')&&Math.abs(t.loc.x-x)<150&&Math.abs(t.loc.y-y)<150)
   assert.ok(j>=0,title+' on seam '+x+' '+y)
   e.loc.x=x;e.loc.y=y;ob.x=x/300;ob.y=y/300;ob.floor=ds[ob.i]=j
  }
  let left=-1167
  for(const part of back){
   if(part==='柜组'){
    for(const s of storageNames){place(s,left+159,-873);left+=318}
   }else{
    const width=part==='机床'?624:582
    place(part,left+width/2,part==='机床'?-876:-867);left+=width
   }
  }
  if(flip){place('冰箱',906,231);place('低温冰箱',930,-45)}
  place('铁匠台',-1200,anvil)
  const base={anvil,back:back.join(' → '),cold:flip?'低温冰箱靠里':'冰箱靠里'}
  let route
  try{
   const c=checkCollisions(cat,es)
   if(c.truncated||c.issues.length||c.unknown.length)throw Error('碰撞体冲突或缺失')
   for(const {i,floor} of it){
    if(!structureBody(cat,es[i]))throw Error('缺少设备形体')
    const d=inspectPlacement(cat,es,es[i],{index:i})
    if(!['matched','free'].includes(d.state)||(d.floor!=null&&d.floor!==floor))throw Error(d.summary)
   }
   passages(cat,models,es,it,60,210,(up,cells,spots)=>{if(!up)route=router(cells,spots)})
  } catch(e){rejected.push({...base,reason:e.message,layouts:6});continue}
  for(const names of perm(storageNames)){
   const map=Object.fromEntries(names.map((name,i)=>[name,storageNames[i]]))
   const routes=trips.map(([name,stops])=>{
    const legs=stops.slice(1).map((b,k)=>route(map[stops[k]]??stops[k],map[b]??b))
    return {name,stops,cm:legs.reduce((a,b)=>a+b.cm,0),legs}
   })
   const score=routes.reduce((a,b)=>a+b.cm,0)
   const option={...base,storage:names.join(' → '),score,cm:routes.map(p=>p.cm)}
   if(back[0]==='机床'&&back[1]==='化学实验桌'&&!flip&&anvil===-396&&names.join()==storageNames.join())reference=option
   ranked.push({option,routes,es,it,ds,names})
  }
 }
 assert.ok(reference&&ranked.length,JSON.stringify(rejected))
 ranked.sort((a,b)=>a.option.score-b.option.score||Math.max(...a.option.cm)-Math.max(...b.option.cm))
 const chosen=ranked[0]
 for(const [j,title] of storageNames.entries()){
  const obj=chosen.it.find(p=>p.i===items.find(v=>v.title===title).i)
  chosen.es[obj.i].containerName=obj.title=chosen.names[j]
 }
 entries.splice(0,entries.length,...chosen.es);items.splice(0,items.length,...chosen.it);dependencies.splice(0,dependencies.length,...chosen.ds)
 return {considered:ranked.length+rejected.length*6,valid:ranked.length,reference,chosen:chosen.option,routes:chosen.routes,rejected,ranking:ranked.map(x=>x.option)}
}
