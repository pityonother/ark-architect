// Two geometrically valid FROM points may put the sloping panel in
// different bays. This is an alignment aid only, never a placement veto.
export function gableAlignment(catalog,meshes,wall,piece){
 const base=catalog.classes[wall?.structure],next=catalog.classes[piece?.structure]
 if(!/^Wall(?:_Window|_Doorway(?:_Short|_Double)?)?$/.test(base?.tag)||!/^Wall_Sloped/.test(next?.tag))return null
 const a=meshes[wall.structure]?.bounds,b=meshes[piece.structure]?.bounds
 if(!a||!b||Math.abs(wall.rot.pitch)+Math.abs(wall.rot.roll)+Math.abs(piece.rot.pitch)+Math.abs(piece.rot.roll)>.05)return null
 const rad=Math.PI/180,theta=wall.rot.yaw*rad,dir=Math.cos((piece.rot.yaw-wall.rot.yaw)*rad)
 if(Math.abs(dir)<.99999)return null
 const lateral=-(piece.loc.x-wall.loc.x)*Math.sin(theta)+(piece.loc.y-wall.loc.y)*Math.cos(theta)
 const delta=lateral+dir*(b[1]+b[4])/2-(a[1]+a[4])/2
 const half=(a[4]-a[1])/2
 if(half<1)return null
 return {delta,ratio:Math.abs(delta)/(2*half),centered:Math.abs(delta)<Math.max(4,half*.035)}
}
