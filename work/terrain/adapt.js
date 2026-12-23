import {makeEntry} from '../exchange/exchange.js'
import {solve} from '../snap/solve.js'
import {checkCollisions,checkPlacement,collisionWire} from '../collision/collision.js'
import {copy,layerIndices} from './assembly.js'
import {inspect,profile,sampler} from './probe.js'

function stock(catalog,material,tag){
 const items=Object.keys(catalog.classes).filter(k=>{
  const a=catalog.classes[k]
  return a.tag===tag&&a.item&&a.material===material&&catalog.collision?.classes?.[k]!==undefined
 })
 return items.length===1?items[0]:null
}
const norm=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y)
const dist=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y,a.z-b.z)
const parallel=(a,b)=>['pitch','yaw','roll'].every(k=>Math.abs(((a[k]-b[k])%360+540)%360-180)<.1)
function record(c,e){
 const v=collisionWire(c,e).positions
 if(!v.length)return null
 let zmin=Infinity,zmax=-Infinity
 for(let k=2;k<v.length;k+=3){zmin=Math.min(zmin,v[k]);zmax=Math.max(zmax,v[k])}
 return {zmin,zmax}
}
// A candidate chain must be snappable in the down direction and from the
// base up. A valid socket by itself is not proof of server placement.
function dual(c,target,e){
 return solve(c,e,target.structure,target.loc,target.rot.yaw).some(s=>dist(s.loc,target.loc)<1&&parallel(s.rot,target.rot))
}
function column(c,working,top,full,half,sample,site,protectedBoxes,maxSegments){
 if(!full)return []
 const proposals=[]
 const blocked=p=>protectedBoxes.some(b=>p.x>b[0]-35&&p.x<b[3]+35&&p.y>b[1]-35&&p.y<b[4]+35)
 const sockets=solve(c,top,full).filter(v=>v.loc.z<top.loc.z-1)
 sockets.sort((a,b)=>norm(a.loc,top.loc)-norm(b.loc,top.loc))
 for(const from of sockets){
  const anchor=from.loc
  if(blocked(anchor))continue
  const h=sample(anchor.x,anchor.y)-site.z
  if(!Number.isFinite(h))continue
  let target=top
  const path=[]
  for(let j=0;j<maxSegments;j++){
   const choices=[]
   for(const part of [full,half].filter(Boolean)){
    const snap=solve(c,target,part,anchor).find(s=>s.loc.z<target.loc.z-1&&norm(s.loc,anchor)<1)
    if(!snap)continue
    const e=makeEntry(part,snap.loc,snap.rot)
    if(Math.abs(e.rot.roll)>.1||Math.abs(e.rot.pitch)>.1||!dual(c,target,e))continue
    const rules=c.classes[part].rules
    const down=rules.PlacementFloorCheckZExtent,up=rules.PlacementFloorCheckZExtentUp
    const dz=h-e.loc.z
    if(!rules.bOnlyFoundationIfSnappedToFoundation||!(down>0&&up>0)||dz>up-site.margin)continue
    const contact=dz>=-down+site.margin
    if(!contact&&part===half&&dz<-down)continue
    // Choose the least buried standard length that still reaches the surface.
    choices.push({e,contact,bury:dz+down,from:snap.from,to:snap.to})
   }
   const best=choices.sort((a,b)=>Number(b.contact)-Number(a.contact)||a.bury-b.bury)[0]
   if(!best)break
   const hit=checkPlacement(c,working,best.e)
   if(hit.unknown.includes(-1)||hit.issues.length)break
   path.push(best)
   if(best.contact){proposals.push(path);break}
   target=best.e
  }
  if(proposals.length&&norm(anchor,top.loc)<1)break
 }
 return proposals.sort((a,b)=>a.length-b.length||a.at(-1).bury-b.at(-1).bury)[0]||[]
}
function makeDeck(c,e,r){
 if(Math.abs(e.rot.pitch)>.01||Math.abs(e.rot.roll)>.01)return null
 const tag=({Floor_Triangle:'Ceiling_Triangle',Floor_Square:'Ceiling_Square'})[r.tag]
 if(!tag)return null
 const s=stock(c,c.classes[e.structure].material,tag)
 if(!s)return null
 const deck={...e,structure:s,loc:{...e.loc},rot:{...e.rot}}
 const ext=record(c,deck)
 if(!ext)return null
 deck.loc.z+=r.top-ext.zmax
 return deck
}
// No frame deformation and no edits to the caller's template. A replacement
// must retain the original walking plane and have a checked load path.
export function adapt(c,t,layers,field,site,{replace=false,extra=false,locked=new Set(),maxSegments=10,maxAdded=500}={}){
 const parts=copy(t),entries=parts.entries,protectedIds=layerIndices(layers,'sunk')
 const before=inspect(profile(c,t.entries,protectedIds,layerIndices(layers,'base')),field,site)
 if(before.flags.subsurface)throw Error('请在 PVE 地表候选范围内生成底座')
 const protectedBoxes=protectedIds.map(i=>before.profile.rows[i].box)
 const sample=sampler(field,site)
 const changes=[],added=[],left=[],piles=[],groups=layers.map(g=>({...g,ids:[...g.ids]}))
 const start=entries.length
 const visit=(r,convert)=>{
  if(r.protected||locked.has(r.i)){left.push([r.i,'保留件或锁定件']);return}
  const old=entries[r.i],target=convert?makeDeck(c,old,r):old
  if(!target){left.push([r.i,'缺少同材质等顶面构件']);return}
  const mat=c.classes[old.structure].material
  const full=stock(c,mat,'Pillar'),half=stock(c,mat,'Pillar_Half')
  if(convert){
   const collision=checkPlacement(c,entries,target,{index:r.i})
   if(collision.issues.length){left.push([r.i,'改板后有相交提示']);return}
   entries[r.i]=target
  }
  const path=column(c,entries,target,full,half,sample,site,protectedBoxes,maxSegments)
  if(!path.length||added.length+path.length>maxAdded){
   entries[r.i]=old;left.push([r.i,path.length?'本轮已达新增上限':'未找到可双向吸附并接地的无冲突柱位']);return
  }
  if(convert)changes.push({i:r.i,old:old.structure,part:target.structure,delta:target.loc.z-old.loc.z})
  const ids=[]
  for(const step of [...path].reverse()){
   ids.push(entries.length)
   added.push({i:entries.length,top:r.i,from:step.from,to:step.to})
   entries.push(step.e)
  }
  piles.push({i:r.i,ids,base:path.at(-1).e.loc,buried:path.at(-1).bury})
 }
 const existing=before.profile.feet.map(p=>p.i)
 for(const i of existing){
  const q=before.byIndex.get(i)
  if(q?.state!=='post'||q.gap<10)continue
  if(before.profile.roots.some(r=>before.grounded[r.i]&&norm(r,q.row)<210&&Math.abs(q.row.base-r.top)<20))continue
  // Upper-storey decorative pillars are not a request for new footings.
  if(q.row.base>before.profile.walk+35)continue
  visit(q.row,false)
 }
 if(replace)for(const q of before.failures){
  if(q.row.kind==='root'&&q.state==='gap')visit(q.row,true)
 }
 if(extra){
  for(const q of before.decks){
   if(q.state==='void'||q.head<65||q.row.base>before.profile.walk+80)continue
   if(piles.some(v=>norm(q.row,v.base)<435))continue
   if(before.profile.roots.some(r=>before.grounded[r.i]&&norm(r,q.row)<435))continue
   if(before.profile.feet.some(r=>before.grounded[r.i]&&norm(r,q.row)<435))continue
   visit(q.row,false)
  }
 }
 if(added.length)groups.unshift({name:'地形底座 · 柱脚',role:'base',ids:added.map(v=>v.i)})
 const after=inspect(profile(c,entries,protectedIds,layerIndices(groups,'base')),field,site)
 const changed=new Set(changes.map(v=>v.i))
 const overlaps=checkCollisions(c,entries).issues.filter(v=>v.i>=start||v.j>=start||changed.has(v.i)||changed.has(v.j))
 const solid=piles.every(p=>after.grounded[p.ids[0]]===true)
 if(piles.some(v=>v.ids.some(i=>after.zoneHits.has(i))))throw Error('候选柱段进入 PVE 区域限制范围，保留原工程')
 if(!solid||overlaps.length)throw Error('候选底座未通过接地或相交复核，保留原工程')
 for(const i of protectedIds)if(JSON.stringify(entries[i])!==JSON.stringify(t.entries[i]))throw Error('下沉地板保护校验失败')
 return {t:parts,layers:groups,before,after,changes,added,piles,left,overlaps}
}

