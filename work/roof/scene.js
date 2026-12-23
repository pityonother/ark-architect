import {gunzipSync,strFromU8} from 'fflate'
const mode=new URLSearchParams(location.search).get('mode')||'live'
function depthTestSettings(){
 if(mode==='live')return {}
 return {logarithmicDepthBuffer:mode==='log',reverseDepthBuffer:mode==='reverse'}
}
const unpack=k=>gunzipSync(Uint8Array.from(atob(document.getElementById(k).textContent),c=>c.charCodeAt(0)))
const data=JSON.parse(strFromU8(unpack('data'))),es=data.entries
const view=new View(document.getElementById('roof'),data,unpack('mesh').buffer)
const gl=view.r.getContext()
window.info={log:view.r.capabilities.logarithmicDepthBuffer,reverse:view.r.capabilities.reverseDepthBuffer,bits:gl.getParameter(gl.DEPTH_BITS),gpu:gl.getParameter(gl.RENDERER)}
view.grid.visible=false
const n=new T.Vector3(1,1,0).normalize(),tgt=new T.Vector3(1500,1440,1200)
const pause=()=>new Promise(done=>requestAnimationFrame(done))
window.setup=async({scene='one',shadow=true,material='normal',preset='studio',highlight=false}={})=>{
 view.r.shadowMap.enabled=shadow
 view.surfaces.lighting(preset)
 view.rebuild(es,new Set(),(e,i)=>scene==='all'||i===270||scene==='pair'&&i===213)
 if(highlight)view.highlight(new Set([270]))
 if(material==='front')view.rows[270].o.material.side=T.FrontSide
 if(material==='faces'){
  const basic=new T.MeshBasicMaterial({side:T.DoubleSide})
  basic.onBeforeCompile=sh=>{sh.fragmentShader=sh.fragmentShader.replace('#include <opaque_fragment>','outgoingLight=gl_FrontFacing?vec3(0,1,0):vec3(1,0,0);'+String.fromCharCode(10)+'#include <opaque_fragment>')}
  view.rows[270].o.material.dispose()
  view.rows[270].o.material=basic
 }
 view.frameView('iso',null,[1.54,.67,.75],1.135)
 window.fit={distance:view.cam.position.distanceTo(view.controls.target),near:view.cam.near,center:view.controls.target.toArray(),depth270:-tgt.clone().applyMatrix4(view.cam.matrixWorldInverse).z}
 view.sun.shadow.needsUpdate=true
 view.r.shadowMap.needsUpdate=true
 await Promise.all([...view.surfaces.tex.values()].map(t=>t.userData.ready))
 await pause();view.render()
 return {...window.fit,ready:view.surfaces.pending,errors:view.surfaces.failures}
}
window.frameRoof=({d=7800,angle=0,elev=.66,span=495,legacyNear=.5,target=270,whole=false}={})=>{
 const cam=view.cam
 const dir=new T.Vector3(Math.cos(elev)*Math.cos(angle),Math.sin(elev),Math.cos(elev)*Math.sin(angle))
 const center=whole?new T.Vector3().fromArray(window.fit.center):worldMatrix(es[target]).getPosition?worldMatrix(es[target]).getPosition():new T.Vector3().setFromMatrixPosition(worldMatrix(es[target]))
 cam.position.copy(center).addScaledVector(dir,d)
 cam.lookAt(center);cam.zoom=span?2*d*Math.tan(Math.PI*cam.fov/360)/span:1
 if(mode!=='live')cam.near=mode==='near'?d/100:legacyNear
 cam.updateProjectionMatrix();cam.updateMatrixWorld();view.render()
 return cam.near
}
window.batch=({frames=36,step=.83,delta=0,angle=.29,d=7800,elev=.66,span=495,legacyNear=.5}={})=>{
 const w=gl.drawingBufferWidth,h=gl.drawingBufferHeight
 const W=2*Math.floor(h*.20),H=2*Math.floor(h*.245),N=W*H
 const a=new Uint8Array(4*N),old=new Uint8Array(4*N)
 let changes=0,total=0,max=0,back=0,mean=0,flips=0,perFrame=[]
 for(let j=0;j<frames;j++){
  window.frameRoof({d:d+j*step,elev,angle:angle+j*delta,span,legacyNear})
  gl.readPixels((w-W)/2,(h-H)/2,W,H,gl.RGBA,gl.UNSIGNED_BYTE,a)
  let k=0
  for(let i=0;i<4*N;i+=4){
   if(a[i]>a[i+1]+70)back++
   mean+=a[i+1]
   if(!j)continue
   const diff=Math.max(Math.abs(a[i]-old[i]),Math.abs(a[i+1]-old[i+1]),Math.abs(a[i+2]-old[i+2]))
   if(diff>20)k++
   if((a[i]>a[i+1]+70)!==(old[i]>old[i+1]+70))flips++
   total+=diff
  }
  perFrame.push(+(k/N).toFixed(5));changes+=k;max=Math.max(max,k/N);old.set(a)
 }
 const denom=(frames-1)*N
 return {fraction:changes/denom,max,avg:total/denom,back:back/(frames*N),flips:flips/denom,mean:mean/(frames*N),pixels:N,perFrame}
}

