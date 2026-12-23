import native from './placement.json' with {type:'json'}
import {structureBody,intersectConvex,ueMatrix,rotatePoints,pointBounds} from '../collision/collision.js'
import {solve} from '../snap/solve.js'

// UE stores FRotator in pitch, yaw, roll order. Rotate the trace offset in
// the actor frame, then orient the probe box in the composed trace frame.
const zero=[0,0,0],axes=[1,0,0,0,1,0,0,0,1]
const cross=(x,y,z,[u,v,w])=>[y*w-z*v,z*u-x*w,x*v-y*u]
const finite=x=>x?.length===3&&x.every(Number.isFinite)
function box(half,origin,basis,travel){
 const points=[],n=[...basis],d=[...basis]
 for(let i=0;i<8;i++)for(let j=0;j<3;j++){
  const p=origin[j]+(i&1?1:-1)*half[0]*basis[j]+(i&2?1:-1)*half[1]*basis[3+j]+(i&4?1:-1)*half[2]*basis[6+j]
  points.push(p)
 }
 if(travel){
  // Exact convex extrusion for a translating box: start/end vertices,
  // new side normals and a fourth edge direction. No rotation mid-sweep.
  for(let i=0;i<24;i++)points.push(points[i]+travel[i%3])
  d.push(...travel)
  for(let i=0;i<9;i+=3)n.push(...cross(basis[i],basis[i+1],basis[i+2],travel))
 }
 return {v:points,b:pointBounds(points),d,n}
}
function probes(e,r,alternate){
 const {pitch=0,yaw=0,roll=0}=e.rot||{}
 const m=ueMatrix(pitch,yaw,roll),a=r.PlacementTraceRotOffset??zero
 const half=r.PlacementEncroachmentBoxExtent??[30,30,30],offset=r.PlacementEncroachmentCheckOffset??[0,0,25]
 const scale=alternate?r.SnapAlternatePlacementTraceScale:r.PlacementTraceScale??[1,1,1]
 if(![half,offset,a,scale].every(finite)||half.some(v=>v<=1e-4||v>1e5))return null
 const basis=rotatePoints(rotatePoints(axes,ueMatrix(...a)),m)
 const origin=rotatePoints(offset,m,e.loc.x,e.loc.y,e.loc.z)
 const paths=[],basisRotation=basisToMatrix(basis)
 for(const direction of native.directions){
  if(direction.some((v,i)=>v!==0&&scale[i]===0))continue
  const travel=rotatePoints(direction.map((v,i)=>v*scale[i]),basisRotation)
  const start=direction.every(v=>v===0),end=origin.map((v,i)=>v+travel[i])
  paths.push({direction,endpoint:box(half,end,basis),sweep:start?null:box(half,origin,basis,travel)})
 }
 const bounds=pointBounds(paths.flatMap(p=>p.endpoint.v))
 return {paths,half,scale,angle:a,offset,bounds}
}
const basisToMatrix=v=>[v[0],v[3],v[6],v[1],v[4],v[7],v[2],v[5],v[8]]
function touches(body,shape){
 // Numerical epsilon in cm only. This is not a claim about the Chaos contact margin.
 return body.parts.some(part=>intersectConvex(part,shape,1e-5)!==null)
}
function candidates(body,policy,kind){
 return policy?{...body,parts:body.parts.filter((_,i)=>policy[i]===kind)}:body
}
function tagsMatch(r,other){
 const tags=[other.tag,...(other.rules?.SecondaryStructureTags||[])].map(t=>t?.toLowerCase())
 return (r.EncroachmentCheckIgnoreStructureTypeTags||[]).some(t=>t&&t!=='None'&&tags.includes(t.toLowerCase()))
}
const ordinary=(e,c)=>!/vacuum|underwater|waterbase|compartment/i.test([e.structure,c.tag,...(c.ancestry||[])].join(' '))
function snapContext(cat,a,p,parentIsOther){
 if(!p||!cat.classes[p.structure]||!cat.snaps)return {}
 const froms=cat.snaps[cat.classes[a.structure]?.snaps],tos=cat.snaps[cat.classes[p.structure]?.snaps]
 if(!froms||!tos)return {}
 const candidates=solve(cat,p,a.structure,a.loc,a.rot?.yaw||0).filter(o=>
  Math.hypot(o.loc.x-a.loc.x,o.loc.y-a.loc.y,o.loc.z-a.loc.z)<=1&&
  ['pitch','yaw','roll'].every(k=>Math.abs((((o.rot[k]-(a.rot?.[k]||0))%360)+540)%360-180)<.25))
 if(!candidates.length)return {uncertainSnap:true}
 const from=froms[candidates[0].from],to=tos[candidates[0].to]
 return {snap:candidates[0].name,alternate:!!to?.alternateTrace,skip:!!(to?.skipEncroachment||from?.skipEncroachment),
  parentIgnored:parentIsOther&&!!(from?.ignoreParent||to?.ignoreParent),ambiguous:candidates.length>1}
}
// "a" is the actor being placed. Only its mask, ignore tags and snap override
// are consulted. An actor already built may have quite different rules.
export function placementQuery(cat,a,parent=null){
 const c=cat.classes[a?.structure]
 if(!c||!native.classes[a.structure]||!structureBody(cat,a))return null
 const rules={...native.classes[a.structure],...c.rules}
 const snap=snapContext(cat,a,parent,true)
 const field=probes(a,rules,snap.alternate)
 return {rules,snap,field}
}
// Use the exact same oriented endpoints in the renderer and the SAT test.
export function probeWire(cat,a,b,parent=null){
 const q=placementQuery(cat,a,parent),other=structureBody(cat,b)
 if(!q?.field||!other)return []
 const open=[],touch=[]
 for(const {endpoint} of q.field.paths){
  const line=touches(candidates(other,native.classes[b.structure]?.componentPolicy,1),endpoint)?touch:open,v=endpoint.v
  for(let i=0;i<8;i++)for(const bit of [1,2,4]){
   if((i&bit)!==0)continue
   const j=i|bit
   line.push(v[3*i],v[3*i+1],v[3*i+2],v[3*j],v[3*j+1],v[3*j+2])
  }
 }
 return [{positions:open,color:0xe5ff94},{positions:touch,color:0xffbc40}]
}
export function probePair(cat,a,b,parent=null,query=null){
 const c=cat.classes[a?.structure],other=cat.classes[b?.structure]
 const missing={state:'unknown',reason:'missing',count:0,points:null,sweeps:null}
 if(!c||!other||!native.classes[a.structure]||!native.classes[b.structure])return missing
 const model=structureBody(cat,b)
 if(!model||!structureBody(cat,a))return missing
 const policy=native.classes[b.structure].componentPolicy,body=candidates(model,policy,1)
 const uncertain=policy?.includes(2)?candidates(model,policy,2):null
 const {rules:r,snap:socket,field}=query??placementQuery(cat,a,parent)
 const snap={...socket,parentIgnored:parent===b&&!!socket.parentIgnored}
 const flags=c.flags|0,otherFlags=other.flags|0,ignore=r.TraceIgnoreStructuresWithTypeFlags|0,only=r.bTraceCheckOnlyUseStructuresWithTypeFlags|0
 const result={...missing,flags,otherFlags,ignore,only,...snap}
 if(field){
  const {paths,half,angle,scale,offset}=field
  let points=0,sweeps=0
  for(const {endpoint,sweep} of paths){
   if(touches(body,endpoint))points++
   if(sweep&&touches(body,sweep))sweeps++
   if(uncertain&&touches(uncertain,sweep??endpoint))result.uncertainComponent=true
  }
  Object.assign(result,{count:paths.length,points,sweeps,half,angle,scale,offset})
 }
 const end=(state,reason)=>({...result,state,reason})
 if(r.bUsePlacementCollisionCheck===false||r.bDisableEncroachmentCheck)return end('filtered','disabled')
 if(snap.skip||snap.parentIgnored)return end('filtered',snap.skip?'snap':'parent')
 if(!ordinary(a,c)||r.bUseBPCustomPlacementOffset||r.bTraceThruEncroachmentPoints||r.bUseMeshOverlapInsteadOfEncroachmentPoints)
  return end('unknown','special')
 // The early PlacedOnFloorStructure branch can return before the masks if
 // the other actor has a live floor attachment. Never infer this at random.
 const dynamicFloor=!r.bDisablePlacementOnStructureFloors&&!r.bIgnoreSnappedToOtherFloorStructures&&
  other.rules?.bRequiresPlacementOnStructureFloors&&!other.rules?.bDisablePlacementOnStructureFloors
 if(dynamicFloor)result.dynamicFloor=true
 if(!dynamicFloor){
  if(only!==0?(only&otherFlags)===0:(ignore&otherFlags)!==0)return end('filtered',only?'only':'mask')
  if(tagsMatch(r,other))return end('filtered','tag')
  if(r.bIgnoreEncroachingDissimilarStructureTypes!==false&&flags>0&&flags!==8192&&flags!==otherFlags)
   return end('filtered','different')
 }
 if(!field||body.model.envelope||body.model.kind==='probe'||a.bIsFlipped||snap.ambiguous)return end('unknown','shape')
 if(result.points||result.sweeps)return end('hit','probe')
 if(!body.parts.length||result.uncertainComponent)return end('unknown','channel')
 return end('clear','outside')
}
