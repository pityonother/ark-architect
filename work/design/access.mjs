// A conservative design clearance test, not a player physics model. Treat the
// four door leaves as open and hold shoes on a horizontal supported surface.
// Equipment uses the union of the visible mesh bounds and the collision span.
import {structureBody} from '../collision/collision.js'
const overlap=(p,r,b)=>p.x+r>b[0]&&p.x-r<b[3]&&p.y+r>b[1]&&p.y-r<b[4]
function meshBox(e,models){
 const b=models[e.structure].bounds,{x,y,z}=e.loc
 const a=e.rot.yaw*Math.PI/180,c=Math.round(Math.cos(a)),s=Math.round(Math.sin(a))
 const X=[],Y=[]
 for(const u of [b[0],b[3]])for(const v of [b[1],b[4]]){
  X.push(x+u*c-v*s);Y.push(y+v*c+u*s)
 }
 return [Math.min(...X),Math.min(...Y),z+b[2],Math.max(...X),Math.max(...Y),z+b[5]]
}
export function passages(cat,models,entries,items,radius=60,height=210,mapReady=null){
 const floor=[[],[]],blockers=[],r=radius+7.51
 const kind=e=>cat.classes[e.structure].tag
 for(const [i,e] of entries.entries()){
  const k=kind(e),body=structureBody(cat,e)
  if(!body)throw Error('No geometry '+i)
  if(k==='Door_Double')continue
  if(k==='Floor_Square'||k==='Ceiling_Square'&&e.loc.z===650){
   floor[k==='Floor_Square'?0:1].push([e.loc.x-150,e.loc.y-150,e.loc.x+150,e.loc.y+150]);if(k==='Floor_Square')continue
  }
  // Upper decks are also overhead obstructions on the lower storey.
  const boxes=body.parts.map(p=>p.b)
  if(items.some(it=>it.i===i))boxes.push(meshBox(e,models))
  for(const b of boxes)blockers.push({i,b,stair:k==='Stairs'})
 }
 const run=[]
 for(const upstairs of [0,1]){
  const z=60+upstairs*600
  const blocks=blockers.filter(x=>x.b[2]<z+height&&x.b[5]>z+6)
  const surface=floor[upstairs]
  const on=(x,y)=>surface.some(([u,v,m,n])=>x>=u&&x<=m&&y>=v&&y<=n)
  const valid=(x,y)=>!blocks.some(({b})=>overlap({x,y},r,b))&&[-r,0,r].every(dx=>[-r,0,r].every(dy=>on(x+dx,y+dy)))
  const start=upstairs?{x:-150,y:0}:{x:-150,y:900}
  if(!valid(start.x,start.y))throw Error('Entrance obstructed')
  const cells=new Map(),q=[start];cells.set(start.x+'/'+start.y,start)
  for(let i=0;i<q.length;i++){
   const p=q[i]
   for(const [x,y] of [[p.x+15,p.y],[p.x-15,p.y],[p.x,p.y+15],[p.x,p.y-15]]){
    const key=x+'/'+y
    if(cells.has(key)||!valid(x,y))continue
    const item={x,y,steps:(p.steps||0)+1};cells.set(key,item);q.push(item)
   }
  }
  const points=upstairs?[[-900,150],[-450,0],[600,-300],[-300,0],[0,0]]:[[-900,450],[600,450],[-900,0],[600,0],[-300,900],[0,900]]
  for(const [x,y] of points)if(!cells.has(x+'/'+y))throw Error('Required position is inaccessible '+x+','+y)
  const reached=[]
  for(const v of items.filter(v=>Number(!!v.h)===upstairs)){
   const e=entries[v.i],w=meshBox(e,models),a=e.rot.yaw*Math.PI/180
   const dx=-Math.round(Math.cos(a)),dy=-Math.round(Math.sin(a))
   const front=dx?(dx>0?w[3]:w[0]):(dy>0?w[4]:w[1])
   const spots=q.filter(p=>{
    const shift=dx?Math.abs(p.y-e.loc.y):Math.abs(p.x-e.loc.x)
    const off=dx?(p.x-front)*dx:(p.y-front)*dy
    return shift<=65&&off>=radius&&off<=radius+85
   })
   if(!spots.length)throw Error('No access to '+v.title+' #'+v.i)
   // Use a central working point, equally defined across candidate layouts.
   const cost=p=>{
    const shift=dx?Math.abs(p.y-e.loc.y):Math.abs(p.x-e.loc.x)
    const off=dx?(p.x-front)*dx:(p.y-front)*dy
    return shift**2+(off-radius-40)**2
   }
   spots.sort((a,b)=>cost(a)-cost(b))
   reached.push({i:v.i,name:v.title,spot:spots[0],options:spots.length})
  }
  run.push({upstairs,cells:cells.size,doors:2,start,required:points,reached})
  if(mapReady)mapReady(upstairs,cells,reached)
 }
 // The paired exterior stairways rise one storey each. Sample both axes
 // while accounting for every surrounding collision primitive except the treads.
 const ramps=entries.filter(e=>kind(e)==='Stairs')
 if(ramps.length!==4)throw Error('Unexpected stair layout')
 for(const x of [-300,0])for(let y=900;y>=0;y-=10){
  const z=Math.max(60,Math.min(660,810-y))
  if(y>150&&y<750&&!ramps.some(e=>e.loc.x===x&&Math.abs(e.loc.y-y)<=150&&e.rot.yaw===-90&&Math.abs(e.loc.z+e.loc.y-y+10-z)<.1))
   throw Error('Gap in exterior stair surface')
  // Compare a sill at the crest to the slope immediately above the sill,
  // not to the lower tread under the centre of our horizontal test window.
  for(const o of blockers){
   if(o.stair||!overlap({x,y},r,o.b))continue
   const bottom=Math.max(60,Math.min(660,810-Math.min(y+r,o.b[4])))
   const upper=Math.max(60,Math.min(660,810-Math.max(y-r,o.b[1])))
   if(o.b[5]>bottom+8&&o.b[2]<upper+height)throw Error('Obstruction on stairs '+x+'/'+y+' #'+o.i)
  }
 }
 return {radius,height,step:15,doorLeavesOpen:true,stairs:2,run}
}
