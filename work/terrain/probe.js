import {scanInstances} from './instances.js'
import {scanWorld} from './scenery.js'
import {groundRule,nativeWindows,evaluateNative} from './native.js'
import {collisionWire} from '../collision/collision.js'
import {clamp,localHazards,projected,areas,gps,offLimits,dangerLabels} from './field.js'

// 1 micrometre of rounding tolerance for the design margin only. Native
// float comparisons remain independent and hard conflicts are never rounded.
export const marginEpsilon=.0001
export const coversMargin=(q,z)=>!!q.n&&!q.missing&&z>=q.lo-marginEpsilon&&z<=q.hi+marginEpsilon
export const reasons={ok:'中心命中',gap:'脚下悬空',high:'地表过高',rim:'边缘没入地表',void:'空洞或未覆盖',margin:'余量偏小',deck:'净空不足',post:'柱脚待核',attached:'需吸附支撑',external:'需外部支撑',clear:'离地',unknown:'没有检测依据'}
const minmax=()=>[Infinity,Infinity,Infinity,-Infinity,-Infinity,-Infinity]
function extend(b,x,y,z){
 if(x<b[0])b[0]=x;if(y<b[1])b[1]=y;if(z<b[2])b[2]=z
 if(x>b[3])b[3]=x;if(y>b[4])b[4]=y;if(z>b[5])b[5]=z
}
// Reduce dense collision meshes to the horizontal convex outline, including
// midpoints for the exposed perimeter. Interior origin is kept separately.
function ring(points,x,y){
 let pts=new Map()
 for(let i=0;i<points.length;i+=3){
  const u=points[i],v=points[i+1],k=Math.round(u*100)+','+Math.round(v*100)
  if(Math.abs(u-x)+Math.abs(v-y)>.1)pts.set(k,[u,v])
 }
 const sorted=[...pts.values()].sort((a,b)=>a[0]-b[0]||a[1]-b[1])
 const side=a=>{
  const out=[]
  for(const p of a){
   while(out.length>=2){
    const i=out.at(-2),j=out.at(-1)
    if((j[0]-i[0])*(p[1]-i[1])-(j[1]-i[1])*(p[0]-i[0])>.1)break
    out.pop()
   }
   out.push(p)
  }
  return out.slice(0,-1)
 }
 const all=[...side(sorted),...side(sorted.reverse())],rim=[]
 for(let i=0;i<all.length;i++){
  const a=all[i],b=all[(i+1)%all.length],n=clamp(Math.ceil(Math.hypot(b[0]-a[0],b[1]-a[1])/115),1,15)
  for(let j=0;j<n;j++)rim.push([a[0]+(b[0]-a[0])*j/n,a[1]+(b[1]-a[1])*j/n])
 }
 return rim
}
export function profile(catalog,entries,protectedIndices=[],baseIndices=[]){
 const bounds=minmax(),protect=new Set(protectedIndices)
 const rows=entries.map((e,i)=>{
  const c=catalog.classes[e.structure],r=c?.rules||{},tag=c?.tag||''
  const {x,y,z}=e.loc, box=minmax()
  const v=collisionWire(catalog,e).positions
  for(let j=0;j<v.length;j+=3)extend(box,v[j],v[j+1],v[j+2])
  if(!v.length)extend(box,x,y,z)
  extend(bounds,...box.slice(0,3));extend(bounds,...box.slice(3))
  const pillar=!!(r.bIsFoundation&&r.bOnlyFoundationIfSnappedToFoundation)
  const anchor=!!(r.bIsFoundation&&!pillar&&(r.bSnapRequiresPlacementOnGround||r.bFoundationRequiresGroundTrace||tag.startsWith('Floor_')))
  const floor=/^Ceiling/.test(tag)
  const terrainPart=anchor||pillar||floor
  const down=r.PlacementFloorCheckZExtent??40,up=r.PlacementFloorCheckZExtentUp??0
  const kind=anchor?'root':pillar?'pillar':floor?'deck':r.bIsFoundation?'external':'other'
  const rim=terrainPart&&!pillar?ring(v,x,y):[]
  const rule=groundRule(r,kind)
  return {i,x,y,z,box,down,up,rule,top:box[5],base:box[2],kind,tag,rim,protected:protect.has(i),
   nominal:r.PlacementHitLocOffset?.[2]??(pillar?down-40:40),known:!!c&&!!v.length}
 })
 if(!entries.length)bounds.fill(0)
 const roots=rows.filter(r=>r.kind==='root'),pillars=rows.filter(r=>r.kind==='pillar')
 const feet=pillars.filter(p=>!pillars.some(q=>q.z<p.z-10&&Math.hypot(p.x-q.x,p.y-q.y)<=10))
 const required=new Set(baseIndices)
 const footings=roots.length?feet.filter(p=>required.has(p.i)):feet
 const anchors=[...roots,...footings]
 const walking=roots.length?roots:feet
 const walk=walking.length?Math.min(...walking.map(p=>p.top)):bounds[2]
 for(const row of footings)row.required=true
 const decks=rows.filter(r=>r.kind==='deck'&&r.base<walk+260)
 const tests=[...anchors,...decks]
 for(const row of feet)row.foot=true
 return {catalog,entries,rows,bounds,roots,pillars,feet,footings,anchors,walk,decks,tests,protect}
}
export function sampler(field,site){
 const {co,si}=projected(site)
 return (x,y)=>field.height(site.x+x*co-y*si,site.y+x*si+y*co)
}
export function surfaceProbe(row,sample,margin=10,edges=true,mode='both'){
 const h=sample(row.x,row.y)
 let low=h,high=h,missing=!Number.isFinite(h)
 if(edges)for(const [x,y] of row.rim){
  const point=sample(x,y)
  if(!Number.isFinite(point)){missing=true;continue}
  low=Math.min(low,point);high=Math.max(high,point)
 }
 const isPost=row.kind==='pillar',deck=row.kind==='deck'
 // The centre window follows the native check. The rim and clearance are
 // conservative design criteria and do not alter the native trace length.
 const [minHit,maxHit]=nativeWindows(row.rule,mode)
 const lo=deck?high-row.base+margin:Math.max(h-row.z-maxHit+margin,high-row.top+margin)
 const hi=deck?Infinity:h-row.z-minHit-margin
 return {row,h,low,high,missing,lo,hi,isPost,deck,minHit,maxHit,mode}
}
function evaluate(p,z,margin){
 const {row:r,h,missing,high,deck,isPost}=p
 const delta=h-z-r.z,gap=p.minHit-delta,depth=delta-p.maxHit
 const branches=evaluateNative(r.rule,r.z+z,h,p.mode)
 const head=z+(deck?r.base:r.top)-high
 const range=Math.min(-gap,-depth)
 const native=branches.acceptable
 const state=missing?'void':deck?(head<0?'deck':head<margin-marginEpsilon?'margin':'clear'):
  !native&&delta<(p.minHit+p.maxHit)/2?(isPost?'post':'gap'):!native?'high':head<0?'rim':
  head<margin-marginEpsilon||range<margin-marginEpsilon?'margin':'ok'
 return {...p,state,delta,head,gap,depth,native,range,...branches}
}
// Evaluate a pose without moving or re-sorting a single imported structure.
// auto=true moves the common template origin vertically; disjoint intervals
// are resolved in favour of avoiding burial, then counted as unresolved gaps.
export function inspect(profile,field,pose,{auto=false,light=false,hazards=true,sceneObjects=hazards,verticalPadding=0}={}){
 const sample=sampler(field,pose),m=pose.margin??10
 let lo=-Infinity,hi=Infinity,min=Infinity,max=-Infinity,sum=0,n=0,missing=0,hintLo=-1,hintHi=-1
 const probes=[]
 for(const r of profile.tests){
  const p=surfaceProbe(r,sample,m,!light,pose.mode)
  if(!light)probes.push(p)
  if(p.missing){missing++;continue}
  if(p.lo>lo){lo=p.lo;hintLo=r.i}
  if(p.hi<hi){hi=p.hi;hintHi=r.i}
  min=Math.min(min,p.low);max=Math.max(max,p.high)
  if(!p.deck){sum+=p.h-r.z+r.nominal;n++}
 }
 const preferred=n?sum/n:pose.z
 const goal=!n?pose.z:lo<=hi?clamp(preferred,lo+Math.min(20,(hi-lo)*.35),hi-Math.min(20,(hi-lo)*.35)):lo
 const z=auto?goal:pose.z
 const site={...pose,z}
 const spread=Number.isFinite(max-min)?max-min:Infinity,conflict=Math.max(0,lo-hi)
 let cost=spread*.42+conflict*3+missing*2e4+(n?0:1e8)
 if(light)return {site,cost,spread,lo,hi,goal,missing,n}
 const byIndex=new Map(probes.map(p=>[p.row.i,p]))
 const valid=[],failures=[],attention=[],tested=[],decks=[],okPosts=[],grounded=[],blocks=[]
 for(const r of profile.rows){
  if(r.kind==='external'){blocks[r.i]=reasons.external;continue}
  if(r.kind==='other')continue
  if(r.kind==='deck'&&!byIndex.has(r.i))continue
  const p=byIndex.get(r.i)??surfaceProbe(r,sample,m,true,pose.mode)
  const q=evaluate(p,z,m)
  tested.push(q)
  const hard=['void','gap','high','rim','deck'].includes(q.state)
  if(p.deck){
   decks.push(q)
   if(hard){failures.push(q);blocks[r.i]=reasons[q.state]}
   if(q.state==='margin')attention.push(q)
   continue
  }
  if(p.isPost){
   grounded[r.i]=!q.missing&&q.native&&!(r.required&&hard)
   if(grounded[r.i])okPosts.push(q)
   if(r.required&&!grounded[r.i]){
    failures.push(q);blocks[r.i]=reasons[q.state]
   }
   if(q.state==='margin'||(r.foot&&q.state==='post'))attention.push(q)
   continue
  }
  grounded[r.i]=q.native&&!q.missing&&!hard
  if(hard){failures.push(q);blocks[r.i]=reasons[q.state]}
  else valid.push(q)
  if(q.state==='margin')attention.push(q)
 }
 // A second pass against actual collision bottoms catches uphill intrusions.
 // A wall may legitimately enclose a sunk foundation, so exclude the plinth
 // and reserve these contacts as warnings only.
 const terrainHits=[]
 for(const r of profile.rows){
  if(r.kind!=='other'||!r.known||r.base<profile.walk-10||r.base+z>max+1800)continue
  const h=sample(r.x,r.y)
  if(h-r.base-z>1)terrainHits.push({i:r.i,depth:h-z-r.base})
 }
 const {flags,objects,marker,zoneHits=new Map()}=hazards?localHazards(field,site,profile,z,verticalPadding):{flags:{},objects:[]}
 const instances=sceneObjects?scanInstances(profile,field,site):null
 const scenery=sceneObjects?scanWorld(profile,field,site,tested):null
 const wet=[],flooded=[],shore=[]
 if(field.waterAt){
  const {xy}=projected(site)
  for(const q of tested){
   if(q.missing||q.isPost&&!q.row.foot)continue
   const row=q.row,water=field.waterAt(...xy(row.x,row.y))
   if(Number.isFinite(water)){
    q.water=water
    q.dry=row.top+z-water
    if(water>q.h+.01)wet.push(q)
   }
   if(q.isPost)continue
   // Perimeter water and centre hits are separate observations. A slab
   // extending above a shoreline can have a completely dry walking face.
   if(sceneObjects){
    let highest=-Infinity
    for(const [x,y] of row.rim){
     const level=field.waterAt(...xy(x,y))
     if(level>q.low+.01&&level>sample(x,y)+.01)highest=Math.max(level,highest)
    }
    if(Number.isFinite(highest)){
     q.shore=highest
     q.edgeDry=row.top+z-highest
     shore.push(q)
    }
   }
   if(water>q.h+.01&&q.dry<0||q.edgeDry<0)flooded.push(q)
  }
  if(wet.length)flags.wet=wet.length
  if(shore.length)flags.shore=shore.length
  if(flooded.length)flags.flood=flooded.length
 }
 const warnings=Object.keys(flags),excluded=offLimits(flags)
 // PVE is a screening preference, not a server authorization check.
 // Only measured actor origins inside a brush enter the hold list.
 for(const [id,hits] of zoneHits)if(!blocks[id])blocks[id]='PVE 复核 · '+[...hits].map(k=>dangerLabels[k]).join(' / ')
 for(const k of warnings){
  cost+=({wet:300+Math.min(wet.length,100)*2,flood:20000,subsurface:30000,water:18000,lava:24000,mission:9000,marker:8000,restriction:8000,review:600,block:19000,
   object:250+Math.min(20,flags[k])*45,ocean:2000,lunar:150,edge:3000})[k]||0
 }
 const compared=tested.filter(q=>q.row.rule.compare&&!q.missing)
 const split=compared.filter(q=>q.snapped!==q.independent),bothFailed=compared.filter(q=>!q.snapped&&!q.independent)
 const sunk=valid.filter(p=>p.row.protected).length
 cost+=failures.length*520+attention.filter(q=>!q.isPost).length*14+terrainHits.length*350+
  Math.max(0,profile.protect.size-sunk)*1500+Math.max(0,profile.feet.length-okPosts.filter(q=>q.row.foot).length)*12
 return {site,profile,scenery,instances,lo,hi,hintLo,hintHi,min,max,spread,cost,missing,conflict,goal,n,valid,failures,attention,
  tested,compared,split,bothFailed,okPosts,decks,grounded,blocks,terrainHits,wet,shore,flooded,sunk,flags,objects,marker,warnings,zoneHits,excluded,byIndex:new Map(tested.map(q=>[q.row.i,q]))}
}
export function groundOptions(result){
 return !result?{}:{terrain:true,grounded:result.grounded,blocks:result.blocks}
}
export function landingCSV(result,cal){
 const {site}=result,{xy}=projected(site)
 const fmt=v=>Number.isFinite(v)?v.toFixed(3):''
 const lines=[['索引','用途','状态','UE X(cm)','UE Y(cm)','构件世界Z','地表世界Z','中心相对高度','射线下探','射线上探','筛选模式','中心在范围内','吸附复核','独立检测','柱脚扩展射线命中','轮廓最低地表Z','轮廓最高地表Z','最小净空','地形来源','模板偏航','纬度估计','经度估计','必须接地的柱脚','水面世界Z','顶面高出水面','有效中心下界','有效中心上界','下限所需模板Z','上限允许模板Z','PVE区域原点提示','边缘涉水最高水面','顶面高出边缘水面']]
 for(const {row:r,state,h,delta,low,high,head,native,snapped,independent,finalWorld,water,dry,minHit,maxHit,lo,hi,shore,edgeDry} of result.tested){
  const [x,y]=xy(r.x,r.y),coord=site.area==='free'?[]:gps(cal,x,y)
  lines.push([r.i,r.protected?'下沉地板':({root:'地基',pillar:'柱',deck:'低层顶板'})[r.kind],reasons[state],fmt(x),fmt(y),fmt(r.z+site.z),fmt(h),fmt(delta),r.kind==='deck'?'':r.down,r.kind==='deck'?'':r.up,site.mode??'both',r.kind==='deck'?'':native?'是':'否',r.rule.compare?(snapped?'是':'否'):'',r.rule.compare?(independent?'是':'否'):'',r.kind==='pillar'?(finalWorld?'是':'否'):'',fmt(low),fmt(high),fmt(head),areas[site.area]||'自由地形',fmt(site.yaw),fmt(coord[0]),fmt(coord[1]),r.required?'是':'',fmt(water),fmt(dry),r.kind==='deck'?'':fmt(minHit),r.kind==='deck'?'':fmt(maxHit),fmt(lo),fmt(hi),[...(result.zoneHits.get(r.i)||[])].map(k=>dangerLabels[k]).join(' / '),fmt(shore),fmt(edgeDry)])
 }
 return '\ufeff'+lines.map(v=>v.join(',')).join('\r\n')
}

