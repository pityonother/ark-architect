// Rigid relative pose for comparing placements across unrelated template origins.
// Keep handedness and variants separate. No quantization of the source entries.
import {ueMatrix} from '../collision/collision.js'
const rotate=e=>ueMatrix(e.rot?.pitch||0,e.rot?.yaw||0,e.rot?.roll||0)
export function pose(a,b){
 const m=rotate(a),n=rotate(b),x=b.loc.x-a.loc.x,y=b.loc.y-a.loc.y,z=b.loc.z-a.loc.z
 const data=[]
 for(let i=0;i<3;i++)data.push(x*m[i]+y*m[3+i]+z*m[6+i])
 for(let i=0;i<3;i++)for(let j=0;j<3;j++)
  data.push(m[i]*n[j]+m[i+3]*n[j+3]+m[i+6]*n[j+6])
 return data
}
export function samePose(x,y){
 if(Math.hypot(x[0]-y[0],x[1]-y[1],x[2]-y[2])>.1)return false
 let dot=0
 for(let i=3;i<12;i++)dot+=x[i]*y[i]
 return dot>=1+2*Math.cos(.05*Math.PI/180)
}
export const sameSide=(a,b)=>!!a.bIsFlipped===!!b.bIsFlipped&&(a.variant||'None')===(b.variant||'None')
export function referenceFor(index,a,b){
 for(const [x,y] of [[a,b],[b,a]]){
  const found=index.rows?.find(v=>v.a.structure===x.structure&&v.b.structure===y.structure&&sameSide(x,v.a)&&sameSide(y,v.b)&&samePose(v.pose,pose(x,y)))
  if(found)return found.evidence
 }
 return null
}
