import * as T from 'three'
import {instanceWire} from './instances.js'
import {sceneGeometries} from './scenery.js'
import {clamp,projected} from './field.js'
 

const colors={
 Bog:[0x23494c,0x637d61,0xb5a675],Arctic:[0x395574,0x83a8bc,0xe1edeb],
 Volcanic:[0x322f3a,0x6e5a55,0xb49778],Ocean:[0x0b3047,0x187684,0x8fc9b9],
 Lunar:[0x35374a,0x695e76,0xb79892],free:[0x21465b,0x467c78,0xa1be99]}
const status=q=>['gap','void','high','rim','deck'].includes(q.state)||q.isPost&&q.row.required&&!q.native?0xff6651:q.state==='margin'?0xffc459:q.row.protected?0xb597ff:q.isPost?0xffc459:0x62ebc9
const palette=key=>colors[key].map(k=>new T.Color(k))
function mix(p,t){return t<.5?p[0].clone().lerp(p[1],Math.max(0,t*2)):p[1].clone().lerp(p[2],Math.min(1,t*2-1))}
function wipe(g){
 if(!g)return
 for(const o of g.children){o.geometry?.dispose();o.material?.dispose()}
 g.clear()
}
function extent(profile){
 const [x,y,z,r,b]=profile.bounds
 return {cx:(x+r)/2,cy:(y+b)/2,span:clamp(Math.max(2800,r-x,b-y)*1.48,3400,30000)}
}
export function terrainScene(view,result,field,detail=false,objects=false,focus=null){
 if(!view.land){view.land=new T.Group();view.scene.add(view.land)}
 wipe(view.land);view.groundMesh=null
 const {land}=view
 view.floor.visible=!result?.site.draw
 view.grid.visible=!result?.site.draw&&document.getElementById('grid').classList.contains('on')
 if(!result?.site.draw&&!objects){view.draw(true);return}
 if(objects){view.floor.visible=false;view.grid.visible=false}
 const {site,profile}=result,{cx,cy,span}=extent(profile)
 const {xy,local}=projected(site),[ux,uy]=xy(cx,cy)
 const pitch=field.pitch*Math.max(1,Math.ceil(span/(field.pitch*235)))
 const n=Math.ceil(span/pitch)+1
 const x0=field.x0??0,y0=field.y0??0
 const left=x0+Math.floor((ux-span*.5-x0)/pitch)*pitch,top=y0+Math.floor((uy-span*.5-y0)/pitch)*pitch
 const wetPositions=[],wetFaces=[],pos=[],indices=[],valid=[],cols=[],p=palette(site.area),zRange=Math.max(270,Math.min(1200,result.spread||0))
 const mid=Number.isFinite(result.spread)?(result.min+result.max)*.5:site.z
 for(let j=0;j<=n;j++)for(let i=0;i<=n;i++){
  const x=left+i*pitch,y=top+j*pitch,[u,v]=local(x,y)
  const h=field.height(x,y),ok=Number.isFinite(h),k=j*(n+1)+i
  pos.push(u,ok?h-site.z:0,v)
  const col=mix(p,ok?.50+.57*(h-mid)/zRange:.15)
  const tone=.94+.06*Math.sin(x*.0135)*Math.sin(y*.024)+.035*Math.cos(x*.037+y*.016)
  cols.push(col.r*tone,col.g*tone,col.b*tone)
  valid.push(ok)
  const wet=field.meta&&field.waterAt?field.waterAt(x,y):NaN
  if(field.meta&&field.waterAt)wetPositions.push(u,wet-site.z,v)
  if(i&&j&&ok&&valid[k-1]&&valid[k-n-2]&&valid[k-n-1]){
   indices.push(k-n-2,k-1,k,k-n-2,k,k-n-1)
   if(Number.isFinite(wet)&&[k-n-2,k-1,k-n-1].every(id=>wetPositions[id*3+1]===wet-site.z))
    wetFaces.push(k-n-2,k-1,k,k-n-2,k,k-n-1)
  }
 }
 const geo=new T.BufferGeometry()
 geo.setAttribute('position',new T.Float32BufferAttribute(pos,3))
 geo.setAttribute('color',new T.Float32BufferAttribute(cols,3));geo.setIndex(indices);geo.computeVertexNormals()
 const mat=new T.MeshStandardMaterial({vertexColors:true,roughness:.96,metalness:0,side:T.DoubleSide})
 // Faint contours at fixed UE height intervals. Drawn in local coordinates,
 // so the visible surface and the picking layer share the same geometry.
 const grid={value:document.getElementById('grid').classList.contains('on')?1:0}
 view.landGrid=grid
 mat.onBeforeCompile=s=>{
  s.uniforms.landGrid=grid
  s.vertexShader='varying vec3 vLandscape;\n'+s.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\nvLandscape = position;')
  s.fragmentShader='uniform float landGrid; varying vec3 vLandscape;\n'+s.fragmentShader.replace('#include <color_fragment>','#include <color_fragment>\n'+
   'float vContour = vLandscape.y / 50.; float widthM = max(fwidth(vContour),0.0004); float lineM = 1.0-smoothstep(0.,widthM*.85,abs(fract(vContour+.5)-.5)); diffuseColor.rgb *= 1.-0.22*lineM*smoothstep(0.002,.014,widthM); vec2 gx = vLandscape.xz/300.; vec2 gl = abs(fract(gx+0.5)-0.5)/max(fwidth(gx),vec2(.0002)); float glA=1.0-smoothstep(0.0,1.0,min(gl.x,gl.y)); diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.39,.63,.75),.28*landGrid*glA);')
 }
 const model=new T.Mesh(geo,mat)
 model.receiveShadow=true;land.add(model);view.groundMesh=model
 if(wetFaces.length){
  // Only join adjacent vertices belonging to the same measured water plane.
  const geo=new T.BufferGeometry()
  geo.setAttribute('position',new T.Float32BufferAttribute(wetPositions.map(v=>Number.isFinite(v)?v:0),3))
  geo.setIndex(wetFaces);geo.computeVertexNormals()
  const w=new T.Mesh(geo,new T.MeshStandardMaterial({color:0x247daf,roughness:.26,transparent:true,opacity:.70,depthWrite:false,side:T.DoubleSide}))
  land.add(w)
 }
 if(Number.isFinite(field.water)){
  const w=new T.Mesh(new T.PlaneGeometry(span,span),new T.MeshStandardMaterial({color:0x278ac2,roughness:.24,transparent:true,opacity:.42,depthWrite:false,side:T.DoubleSide}))
  w.rotation.x=-Math.PI/2;w.position.set(cx,field.water-site.z,cy);land.add(w)
 }
 if(objects&&result.instances){
  const h=span*.5,box=[ux-h,uy-h,site.z+profile.bounds[2]-200,ux+h,uy+h,site.z+profile.bounds[5]+150]
  const matching=new Set(result.scenery.hits.map(g=>g.i))
  for(const item of sceneGeometries(field,site,box)){
   if(focus&&focus!=='s'+item.i||item.model.kind==='LegacyMarker')continue
   const active=matching.has(item.i)
   if(!active)continue
   const visual=result.scenery.hits.find(h=>h.i===item.i)?.visual
   if(visual&&!focus)continue
   const verts=item.vertices,coords=new Float32Array(verts.length)
   let minX=Infinity,maxX=-Infinity,minY=Infinity,maxY=-Infinity
   for(let i=0;i<verts.length;i+=3){
    coords[i]=verts[i];coords[i+1]=verts[i+2];coords[i+2]=verts[i+1]
    minX=Math.min(minX,verts[i]);maxX=Math.max(maxX,verts[i]);minY=Math.min(minY,verts[i+1]);maxY=Math.max(maxY,verts[i+1])
   }
   // Exclude region-wide water sheets and distant walls from camera fitting.
   if(maxX-minX>span*5||maxY-minY>span*5)continue
   const g=new T.BufferGeometry()
   g.setAttribute('position',new T.BufferAttribute(coords,3))
   g.setIndex(new T.BufferAttribute(item.faces,1));g.computeVertexNormals()
   const mesh=new T.Mesh(g,new T.MeshStandardMaterial({color:visual?0x888d95:0xb4613f,flatShading:true,side:T.DoubleSide,roughness:.85,
     transparent:true,opacity:focus?.79:.41,depthWrite:false}))
   land.add(mesh)
  }
  const groups=[[],[],[]]
  for(const ob of result.instances.hits){
   if(focus&&focus!=='f'+ob.i)continue
   const points=instanceWire(ob),dst=groups[ob.ground?2:ob.indices.length?0:1]
   for(let j=0;j<points.length;j+=3)dst.push(points[j],points[j+2],points[j+1])
  }
  for(const [i,pts] of groups.entries()){
   if(!pts.length)continue
   const geo=new T.BufferGeometry()
   geo.setAttribute('position',new T.Float32BufferAttribute(pts,3))
   const obj=new T.LineSegments(geo,new T.LineBasicMaterial({color:[0xffbc66,0xd6aeff,0xff6851][i],transparent:true,opacity:focus?.95:i===1?.65:.77,depthTest:false,depthWrite:false}))
   obj.renderOrder=16;land.add(obj)
  }
 }
 const border=[],fail=[],warn=[],pass=[],sunk=[]
 function line(a,b){if(valid[a]&&valid[b])border.push(...pos.slice(a*3,a*3+3),...pos.slice(b*3,b*3+3))}
 for(let k=0;k<n;k++)for(const base of [0,n*(n+1)]){
  line(base+k,base+k+1)
  const off=base?n:0
  line(k*(n+1)+off,(k+1)*(n+1)+off)
 }
 if(site.markers&&!objects)for(const q of result.tested){
  const r=q.row
  if(q.isPost&&!r.foot||q.deck&&!['deck','void'].includes(q.state))continue
  const bad=['void','gap','high','rim','deck'].includes(q.state)||q.isPost&&r.required&&!q.native
  if(!detail&&!bad)continue
  if(q.isPost&&!q.native&&!r.required)continue
  const store=bad?fail:q.state==='margin'?warn:r.protected?sunk:pass
  const h=Number.isFinite(q.h)?q.h-site.z:r.z-r.down-150
  const bottom=Math.min(h,r.top),height=r.top+4
  store.push(r.x,bottom,r.y,r.x,height,r.y)
  const radius=bad?54:18
  for(let k=0;k<12;k++){
   const v=k*Math.PI/6,u=(k+1)*Math.PI/6
   store.push(r.x+Math.cos(v)*radius,height,r.y+Math.sin(v)*radius,r.x+Math.cos(u)*radius,height,r.y+Math.sin(u)*radius)
  }
 }
 for(const [pts,col,alpha] of [[border,0x8eb7bb,.7],[pass,0x4eedd1,.55],[warn,0xffc34a,.9],[sunk,0xc29aff,1],[fail,0xff4f3f,1]]){
  if(!pts.length)continue
  const g=new T.BufferGeometry()
  g.setAttribute('position',new T.Float32BufferAttribute(pts,3))
  const obj=new T.LineSegments(g,new T.LineBasicMaterial({color:col,transparent:true,opacity:alpha,depthTest:false,depthWrite:false}))
  obj.renderOrder=pts===fail?15:8;land.add(obj)
 }
 view.draw(true)
}
// Native canvas for map selection, freeform sculpting and the diagnostic
// floor plan. No network tiles are used.
export function mapCanvas(canvas,field,result,{wide=false,detail=false,zoom=1,focus=null,mini=null,risks=false}={}){
 const {site,profile}=result,ctx=canvas.getContext('2d')
 const {cx,cy,span}=extent(profile),{xy,local}=projected(site)
 const [xc,yc]=xy(cx,cy),W=canvas.width,H=canvas.height
 const s=wide&&field.meta?Math.max((field.w-1)*100/W,(field.h-1)*100/H)*1.03/zoom:span/Math.min(H,W)
 const centerX=wide&&field.meta?(focus?.[0]??field.x0+(field.w-1)*50):xc
 const centerY=wide&&field.meta?(focus?.[1]??field.y0+(field.h-1)*50):yc
 const scr=(x,y)=>[(x-centerX)/s+W/2,(y-centerY)/s+H/2]
 const world=(x,y)=>[(x-W/2)*s+centerX,(y-H/2)*s+centerY]
 if(wide&&mini?.naturalWidth&&field.mini){
  const [x,y]=scr(...field.mini.min)
  const [x1,y1]=scr(...field.mini.max)
  ctx.fillStyle='#0b1b27';ctx.fillRect(0,0,W,H)
  ctx.drawImage(mini,x,y,x1-x,y1-y)
  // Shade pixels outside the current Landscape. MinimapData covers all four
  // land biomes or all the Ocean, whereas sampling covers the chosen area.
  const [l,t]=scr(field.x0,field.y0)
  const [r,b]=scr(field.x0+100*(field.w-1),field.y0+100*(field.h-1))
  ctx.beginPath();ctx.rect(0,0,W,H);ctx.rect(l,t,r-l,b-t)
  ctx.fillStyle='#091625b3';ctx.fill('evenodd')
  ctx.strokeStyle='#b6dfdea8';ctx.lineWidth=2;ctx.strokeRect(l,t,r-l,b-t)
 }else{
 const points=new Float32Array(W*H),data=ctx.createImageData(W,H)
 let min=Infinity,max=-Infinity
 for(let j=0;j<H;j++)for(let i=0;i<W;i++){
  const h=field.height(centerX+(i-W/2)*s,centerY+(j-H/2)*s)
  points[j*W+i]=h
  if(Number.isFinite(h)){min=Math.min(h,min);max=Math.max(h,max)}
 }
 const p=palette(site.area)
 const colorLUT=Array.from({length:256},(_,i)=>mix(p,i/255).convertLinearToSRGB().toArray().map(v=>v*255))
 const d=data.data,range=Math.max(max-min,1)
 for(let j=0,k=0;j<H;j++)for(let i=0;i<W;i++,k++){
  const h=points[k]
  let color=[11,27,39],shine=1
  if(Number.isFinite(h)){
   const h1=points[k-1],h2=points[k-W]
   const slope=(h*2-h1-h2)/s
   shine=(Number.isFinite(slope)?clamp(.92+slope*.63,.44,1.35):1)*(detail?.57:1)
   const t=range===1?130:clamp(255*(h-min)/range,0,255)|0
   const water=field.waterAt?.(centerX+(i-W/2)*s,centerY+(j-H/2)*s)
   color=h<=water?[44,126,162]:colorLUT[t]
   if(!wide&&range>20&&Math.floor(h/50)!==Math.floor(h1/50))shine*=.72
  }
  for(let m=0;m<3;m++)d[k*4+m]=color[m]*shine
  d[k*4+3]=255
 }
 ctx.putImageData(data,0,0)
 }
 if(wide&&field.meta){
  if(risks)for(const [k,b,,,ring] of field.scene.volumes){
   if(b[2]>field.meta.origin[2]+46500||b[5]<field.meta.origin[2]-46500||k==='water')continue
   const [x,y]=scr(b[0],b[1]),[u,v]=scr(b[3],b[4])
   if(u<0||v<0||x>W||y>H)continue
   ctx.fillStyle=({subsurface:'#ad7ae780',mission:'#d1ab4947',restriction:'#ff745e72',lava:'#ff603657',block:'#f677bf50'})[k]||'#d5be9350'
   if(!ring)ctx.fillRect(x,y,u-x,v-y)
   else{
    ctx.beginPath()
    for(const a of ring)ctx.lineTo(...scr(...a))
    ctx.closePath();ctx.fill()
   }
  }
  if(risks&&field.marker){
   ctx.beginPath()
   for(const ring of field.marker.rings){
    ctx.moveTo(...scr(...ring[0]))
    for(const p of ring.slice(1))ctx.lineTo(...scr(...p))
    ctx.closePath()
   }
   ctx.strokeStyle='#ffdb69';ctx.lineWidth=1.7;ctx.stroke()
   if(result.marker?.point&&!result.marker.overlap){
    ctx.save()
    ctx.setLineDash([6,5]);ctx.beginPath()
    ctx.moveTo(...scr(site.x,site.y));ctx.lineTo(...scr(...result.marker.point))
    ctx.stroke();ctx.restore()
   }
  }
  ctx.strokeStyle='#ffffff22';ctx.lineWidth=1
  const delta=zoom>=16?5000:zoom>=4?10000:50000
  for(let u=Math.ceil((centerX-W*s/2)/delta)*delta;u<=centerX+W*s/2;u+=delta){
   const [x]=scr(u,0);ctx.beginPath();ctx.moveTo(x,0);ctx.lineTo(x,H);ctx.stroke()
  }
  for(let v=Math.ceil((centerY-H*s/2)/delta)*delta;v<=centerY+H*s/2;v+=delta){
   const [,y]=scr(0,v);ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(W,y);ctx.stroke()
  }
  const [x0,y0,,x1,y1]=profile.bounds
  ctx.beginPath()
  for(const pair of [[x0,y0],[x1,y0],[x1,y1],[x0,y1]])ctx.lineTo(...scr(...xy(...pair)))
  ctx.closePath();ctx.lineWidth=2;ctx.fillStyle='#6cf3ca49';ctx.strokeStyle='#86ffde';ctx.fill();ctx.stroke()
  const [mx,my]=scr(site.x,site.y)
  ctx.beginPath();ctx.arc(mx,my,12,0,2*Math.PI);ctx.strokeStyle='#0b2630';ctx.lineWidth=7;ctx.stroke();ctx.strokeStyle='#88fff0';ctx.lineWidth=4;ctx.stroke()
  ctx.beginPath();ctx.moveTo(mx-18,my);ctx.lineTo(mx+18,my);ctx.moveTo(mx,my-18);ctx.lineTo(mx,my+18);ctx.stroke()
 }else{
  for(const q of result.tested){
   const r=q.row
   if(q.deck||q.isPost&&!r.foot)continue
   if(q.isPost&&(!q.native&&!r.required||!detail))continue
   const [u,v]=scr(...xy(r.x,r.y)),color='#'+status(q).toString(16).padStart(6,'0')
   if(r.rim.length&&detail){
    ctx.beginPath()
    for(const [x,y] of r.rim)ctx.lineTo(...scr(...xy(x,y)))
    ctx.closePath();ctx.fillStyle=color+'5f';ctx.fill();ctx.strokeStyle='#081f2a';ctx.lineWidth=2;ctx.stroke()
   }
   ctx.fillStyle=color
   ctx.beginPath();ctx.arc(u,v,detail?4:3,0,Math.PI*2);ctx.fill()
  }
  const [x,y,,r,b]=profile.bounds
  ctx.beginPath()
  for(const v of [[x,y],[r,y],[r,b],[x,b]])ctx.lineTo(...scr(...xy(...v)))
  ctx.closePath();ctx.strokeStyle='#defaf1aa';ctx.lineWidth=2;ctx.setLineDash([7,6]);ctx.stroke();ctx.setLineDash([])
 }
 const factor=W/540
 ctx.fillStyle='#0b1b29be';ctx.fillRect(12*factor,11*factor,60*factor,35*factor)
 ctx.fillStyle='#def8fa';ctx.font='bold '+Math.round(20*factor)+'px Segoe UI';ctx.fillText('N ↑',22*factor,36*factor)
 const unit=[1000,500,200,100,50,20,10,5,2,1].find(k=>k*100/s<W*.22)||1
 const pixels=unit*100/s
 ctx.fillRect(W-20*factor-pixels,H-19*factor,pixels,3*factor);ctx.fillText(unit+' m',W-20*factor-pixels,H-27*factor)
 return ev=>{
  const rect=canvas.getBoundingClientRect(),x=(ev.clientX-rect.left)/rect.width*W,y=(ev.clientY-rect.top)/rect.height*H
  const [wx,wy]=world(x,y)
  return {x:wx,y:wy,z:field.height(wx,wy),water:field.waterAt?.(wx,wy),local:local(wx,wy),center:[centerX,centerY]}
 }
}

