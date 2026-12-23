import {gunzipSync} from 'fflate'

export const areas={Arctic:'雪山',Bog:'沼泽',Volcanic:'火山',Lunar:'月球',Ocean:'海洋'}
export const presets={flat:'平地',slope:'缓坡',ravine:'沟谷',terrace:'阶地',ridge:'丘陵',edge:'断崖'}
export const initialSite=()=>({area:'free',mode:'both',x:0,y:0,z:0,yaw:0,margin:10,shape:'flat',sx:0,sy:0,amplitude:100,scale:2000,water:null,strokes:[],draw:true,markers:true})
export const degrees=Math.PI/180
export const clamp=(v,a,b)=>Math.max(a,Math.min(b,v))
export function restoreSite(data){
 const init=initialSite()
 if(!data||typeof data!=='object'||!(Object.hasOwn(areas,data.area)||data.area==='free'))return null
 for(const k of ['x','y','z','yaw','margin','sx','sy','amplitude','scale'])if(Number.isFinite(data[k])&&Math.abs(data[k])<=5000000)init[k]=data[k]
 init.mode=['snap','free','both'].includes(data.mode)?data.mode:'both'
 init.shape=Object.hasOwn(presets,data.shape)?data.shape:'flat'
 init.margin=clamp(init.margin,0,90);init.scale=clamp(init.scale,100,50000)
 init.area=data.area;init.draw=data.draw!==false;init.markers=data.markers!==false
 if(Number.isFinite(data.water))init.water=data.water
 if(Array.isArray(data.strokes)&&init.area==='free')init.strokes=data.strokes.slice(0,300).filter(v=>Array.isArray(v)&&v.length===4&&v.every(n=>Number.isFinite(n)&&Math.abs(n)<=5e6)&&v[2]>0)
 return init
}
export function unpack(meta,bytes){
 const n=meta.width*meta.height
 const data=gunzipSync(bytes)
 if(data.length!==2*n)throw Error('地图高度数据不完整')
 const heights=new Uint16Array(n), above=new Uint16Array(meta.width)
 for(let y=0,i=0;y<meta.height;y++){
  let prev=0
  for(let x=0;x<meta.width;x++,i++){
   const z=data[i]|data[i+n]<<8
   const d=above[x]+=((z>>>1)^-(z&1))
   heights[i]=prev+=d
  }
 }
 return heights
}
// Inverse transform of local actor coordinates. The ARK text file is always
// kept in local centimetres. Only the sampled site changes when a pose changes.
export function projected(site){
 const a=site.yaw*degrees, co=Math.cos(a),si=Math.sin(a)
 return {xy:(x,y)=>[site.x+co*x-si*y,site.y+si*x+co*y],
  local:(x,y)=>[(x-site.x)*co+(y-site.y)*si,(y-site.y)*co-(x-site.x)*si],si,co}
}
export function gps(cal,x,y){
 return [(y-cal.LatitudeOrigin)/cal.LatitudeScale/10,(x-cal.LongitudeOrigin)/cal.LongitudeScale/10]
}
export function worldCoords(cal,lat,lon){
 return [lon*cal.LongitudeScale*10+cal.LongitudeOrigin,lat*cal.LatitudeScale*10+cal.LatitudeOrigin]
}
// Static water geometry and the map reference come from separate DevKit exports.
// Keep coordinates independent of the Landscape and of the handheld GPS.
export function onMap(frame,x,y){
 return [(x-frame.min[0])/(frame.max[0]-frame.min[0]),(y-frame.min[1])/(frame.max[1]-frame.min[1])]
}
export function mapPoint(frame,u,v){
 return [frame.min[0]+u*(frame.max[0]-frame.min[0]),frame.min[1]+v*(frame.max[1]-frame.min[1])]
}
export function hydrography(planes=[]){
 // Use only the explicitly observed horizontal surfaces. The water mesh need
 // not coincide with the physics volume. Do not infer a map-wide sea level.
 const list=planes.map(p=>{
  const bins=new Map()
  for(const loop of p.rings)for(let i=1;i<loop.length;i++){
   const [x,y]=loop[i-1],[u,v]=loop[i]
   if(y===v)continue
   const edge=[x,y,v,(u-x)/(v-y)]
   for(let k=Math.floor(Math.min(y,v)/1000);k<=Math.floor(Math.max(y,v)/1000);k++){
    if(!bins.has(k))bins.set(k,[])
    bins.get(k).push(edge)
   }
  }
  return {...p,bins}
 }).sort((a,b)=>b.z-a.z)
 return (x,y)=>{
  for(const {z,bounds:b,bins} of list){
   if(x<b[0]||x>b[2]||y<b[1]||y>b[3])continue
   const lines=bins.get(Math.floor(y/1000))
   if(!lines)continue
   let inside=false
   for(const [x0,y0,y1,k] of lines)if((y0>y)!==(y1>y)&&x<x0+(y-y0)*k)inside=!inside
   if(inside)return z
  }
  return NaN
 }
}
export function chaosSample(raw,base,unit){
 return unit>0?Math.trunc((raw-base)/unit)*unit+base:base
}
export function landscape(meta,heights,scene={volumes:[],objects:[]}){
 const {width:w,height:h,origin:[x0,y0,z0]}=meta
 if(heights.length!==w*h)throw Error('地图尺寸不符')
 const value=(x,y)=>{const k=heights[y*w+x];return k?z0+(k-32768)*180/128:NaN}
 // Split the cell along the (0,0) to (1,1) diagonal, same topology as the
 // preview. Conservatively omit cells adjoining any hidden vertex.
 const ranges=meta.chaos?.ranges.map(([base,size])=>[base,size/65535])
 function height(x,y,raw=false){
  let u=(x-x0)*.01,v=(y-y0)*.01
  if(u<0||u>w-1||v<0||v>h-1)return NaN
  const i=Math.min(w-2,Math.floor(u)),j=Math.min(h-2,Math.floor(v)),n=j*w+i
  u-=i;v-=j
  let p=heights[n],q=heights[n+1],s=heights[n+w],t=heights[n+w+1]
  if(!p||!q||!s||!t)return NaN
  if(ranges&&!raw){
   const [base,unit]=ranges[Math.floor(j/127)*meta.chaos.width+Math.floor(i/127)]
   p=chaosSample(p,base,unit);q=chaosSample(q,base,unit)
   s=chaosSample(s,base,unit);t=chaosSample(t,base,unit)
  }
  return z0+((u>=v?p+(q-p)*u+(t-q)*v:p+(s-p)*v+(t-s)*u)-32768)*1.40625
 }
 const seeds=meta.seeds.map(([x,y])=>[x0+x*100,y0+y*100])
 const key=meta.area
 const mini=scene.context?.maps?.[key==='Ocean'?'Ocean':'Main']
 const planes=scene.context?.water?.[key]
 return {meta,height,sourceHeight:(x,y)=>height(x,y,true),heights,value,seeds,scene,pitch:100,x0,y0,w,h,mini,marker:scene.context?.markers?.[key],waterAt:planes?hydrography(planes):null}
}
export function simulated(site){
 const {shape,sx,sy,amplitude:a,scale:s,strokes}=site
 const height=(x,y)=>{
  let z=x*sx*.01+y*sy*.01
  if(shape==='ravine')z-=a*Math.exp(-((x/s-.42)**2)*5)
  if(shape==='terrace')z+=a*Math.floor(x/s+.65)
  if(shape==='ridge')z+=a*(Math.sin(x*3.1/s)*.46+Math.cos(y*2.7/s)*.35+Math.sin((x+2*y)*4/s)*.19)
  if(shape==='edge')z-=a*(.5+.5*Math.tanh((x-s*.6)/100))
  for(const [xx,yy,r,dz] of strokes){
   const d=((xx-x)**2+(yy-y)**2)/(r*r)
   if(d<1)z+=dz*(1-d)**2
  }
  return z
 }
 return {height,water:site.water,seeds:[],pitch:50,waterAt:Number.isFinite(site.water)?()=>site.water:null}
}
export const dangerLabels={subsurface:'非地表区域',wet:'底部中心下方有水',shore:'轮廓边缘涉水',flood:'行走面低于水面',water:'水体范围',lava:'熔岩',mission:'任务区',marker:'任务标记投影',restriction:'建造限制区',review:'区域边界待核',block:'阻挡体',object:'大型景物外框',ocean:'海洋高度层',lunar:'月球地表',edge:'地图外缘'}
function intersects(a,b){return b[0]<=a[3]&&b[1]<=a[4]&&b[2]<=a[5]&&b[3]>=a[0]&&b[4]>=a[1]&&b[5]>=a[2]}
// A separating plane is sufficient to exclude a convex volume. The converse
// is only a possible overlap, hence a warning rather than a server verdict.
function convexTest(lo,hi,planes){
 for(const [x,y,z,d] of planes)if((x<0?hi[0]:lo[0])*x+(y<0?hi[1]:lo[1])*y+(z<0?hi[2]:lo[2])*z+d>.02)return false
 return true
}
export function localHazards(field,site,profile,z,padding=0){
 const flags={},objects=[],zoneHits=new Map(),marker=markerCheck(field.marker,site,profile.bounds)
 const {xy}=projected(site),[lx,ly,b,rx,ry,t]=profile.bounds
 const box=[Infinity,Infinity,z+profile.walk-25-padding,-Infinity,-Infinity,z+t+padding]
 for(const [u,v] of [[lx,ly],[lx,ry],[rx,ly],[rx,ry]]){
  const [x,y]=xy(u,v)
  box[0]=Math.min(x,box[0]);box[3]=Math.max(x,box[3]);box[1]=Math.min(y,box[1]);box[4]=Math.max(y,box[4])
 }
 const add=k=>flags[k]=(flags[k]||0)+1
 if(marker?.overlap)add('marker')
 if(field.scene){
  const outer=box.slice();outer[2]=z+b-padding
  for(const [k,bb,planes] of field.scene.volumes){
   const zone=['mission','restriction','subsurface','review','block','lava'].includes(k)
   const bounds=zone?outer:box
   if(!intersects(bounds,bb)||!convexTest(bounds,bounds.slice(3),planes))continue
   add(k);objects.push([k,bb])
   if(!zone||!planes.length)continue
   for(const row of profile.rows){
    const h=z+row.z
    if(h<bb[2]||h>bb[5])continue
    const [x,y]=xy(row.x,row.y)
    if(x<bb[0]||x>bb[3]||y<bb[1]||y>bb[4])continue
    const point=[x,y,h]
    if(!convexTest(point,point,planes))continue
    if(!zoneHits.has(row.i))zoneHits.set(row.i,new Set())
    zoneHits.get(row.i).add(k)
   }
  }
  for(const bb of field.scene.objects)if(intersects(box,bb)){add('object');objects.push(['object',bb])}
  if(site.area==='Ocean')add('ocean')
  if(site.area==='Lunar')add('lunar')
  if(Math.min(box[0]-field.x0,box[1]-field.y0,field.x0+(field.w-1)*100-box[3],field.y0+(field.h-1)*100-box[4])<5000)add('edge')
 }else if(Number.isFinite(field.water)&&box[2]<field.water)add('water')
 return {flags,objects,zoneHits,marker}
}
// Conservative PVE-only search gate. Static overlap of the bounding envelope
// is enough to skip recommendations. Manual exploration is always available.
export const offLimits=flags=>['subsurface','mission','marker','restriction','block','review','lava'].filter(k=>flags[k])



// The hidden MissionAreaMarker is a visual mesh (zero collision primitives).
// Compare its projected polygon, including holes, with the rotated footprint.
// A visual overlap can veto an automatic suggestion, never a per-actor build.
export function markerCheck(marker,site,bounds){
 if(!marker)return null
 const tr=projected(site),[l,t,,r,b]=bounds
 const cx=(l+r)*.5,cy=(t+b)*.5,hx=(r-l)*.5,hy=(b-t)*.5
 const corners=[[l,t],[l,b],[r,t],[r,b]]
 let inside=false,originInside=false,dist2=Infinity,origin2=Infinity,point=null
 for(const ring of marker.rings){
  let [x,y]=tr.local(...ring[0])
  for(let i=1;i<ring.length;i++){
   const [u,v]=tr.local(...ring[i])
   const dx=u-x,dy=v-y,n=dx*dx+dy*dy
   if(!n)continue
   if((y>0)!==(v>0)&&0<x-y*dx/dy)originInside=!originInside
   if((y>cy)!==(v>cy)&&cx<x+(cy-y)*dx/dy)inside=!inside
   const k=clamp(-(x*dx+y*dy)/n,0,1)
   const a=x+k*dx,c=y+k*dy,q=a*a+c*c
   if(q<origin2){origin2=q;point=tr.xy(a,c)}
   if(dist2){
    const sx=Math.max(l-x,x-r,0),sy=Math.max(t-y,y-b,0)
    dist2=Math.min(dist2,sx*sx+sy*sy)
    // Exact 2D separating axes for a segment and an axis-aligned box.
    if(Math.max(x,u)>=l&&Math.min(x,u)<=r&&Math.max(y,v)>=t&&Math.min(y,v)<=b&&
       Math.abs((cx-x)*dy-(cy-y)*dx)<=hx*Math.abs(dy)+hy*Math.abs(dx))dist2=0
    if(dist2)for(const [mx,my] of corners){
     const z=clamp(((mx-x)*dx+(my-y)*dy)/n,0,1)
     dist2=Math.min(dist2,(mx-x-z*dx)**2+(my-y-z*dy)**2)
    }
   }
   x=u;y=v
  }
 }
 const distance=inside?0:Math.sqrt(dist2)
 return {overlap:distance<.01,distance,origin:originInside?0:Math.sqrt(origin2),point}
}
