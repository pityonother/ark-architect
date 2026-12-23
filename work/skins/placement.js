// Coordinates are UE centimetres. The physical box is oriented along local
// +X. On a floor this is pitch 90, as in the exported hammer samples.
const UP={x:0,y:0,z:1}
export function surfacePose(hit,plane,mode,angle,offset){
 const flat=mode==='plane'||!hit
 const point=flat?plane:hit.pt
 if(!point)return null
 let normal=flat||mode==='up'?UP:hit.normal||UP
 // Ignore tiny bevels on level panels so repeated placements keep a common heading.
 if(mode==='surface'&&Math.abs(normal.z)>Math.cos(Math.PI/45))normal={x:0,y:0,z:Math.sign(normal.z)}
 const {x,y,z}=normal,xy=Math.hypot(x,y)
 const loc={x:point.x+x*offset,y:point.y+y*offset,z:point.z+z*offset}
 let rot
 if(xy<1e-4)rot={pitch:z<0?-90:90,yaw:angle,roll:0}
 else rot={pitch:Math.atan2(z,xy)*180/Math.PI,yaw:Math.atan2(y,x)*180/Math.PI,roll:-angle}
 return {loc,rot}
}
export function offsetLabel(mode){
 return {plane:'水平面',up:'保持直立',surface:'贴合表面',exact:'跟随坡度'}[mode]||'自由放置'
}
