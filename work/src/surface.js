import * as T from 'three'
import {bindDye} from './dye.js'
import {useTekRegion,regionEmission} from './tek-emission.js'

// Offline environment. Day and night sample local DevKit sky disks. Studio,
// the lower hemisphere, the sun, exposure and projection are preview approximations.
export function environment(renderer, preset,skies) {
 const disk=skies?.[preset],raw=disk?disk.pixels?atob(disk.pixels):globalThis.arkAssets.read('sky-'+preset):null,dim=disk?.size||0
 const lut=Array.from({length:256},(_,i)=>(i/255)**2.2)
 const day=preset==='day',night=preset==='night',w=512,h=w/2,px=new Uint16Array(w*h*4)
 const col=new T.Color(),sky=new T.Color(night?0x284c88:day?0x568ecf:0x6994c2),haze=new T.Color(night?0x8f7793:day?0xfff0cc:0xeeeeff)
 const ground=new T.Color(night?0x121b32:day?0x746855:0x475966),light=new T.Vector3(-.73,night?.17:.45,-.94).normalize()
 for(let j=0;j<h;j++){
  let v=(j+.5)/h,lat=(v-.5)*Math.PI,y=Math.sin(lat),c=Math.cos(lat)
  for(let i=0;i<w;i++){
   const t=((i+.5)/w-.5)*Math.PI*2,x=c*Math.cos(t),z=c*Math.sin(t),p=(j*w+i)*4
   const dl=Math.max(0,x*light.x+y*light.y+z*light.z),top=Math.max(0,y)
   const band=.012*Math.sin(t*17)+.023*Math.cos(9*t)+.044*Math.sin(4*t)+.008*Math.sin(90*t)
   const k=Math.max(0,Math.min(1,(y-band+.035)*25))
   col.copy(haze).lerp(sky,Math.pow(top,.51)).multiplyScalar((night?.45:1.65)*k)
   const low=(1-k)*(.45+.25*Math.cos(t*6)+.16*Math.cos(11*t))
   col.r+=ground.r*low;col.g+=ground.g*low;col.b+=ground.b*low
   if(raw){
    const rr=.496*Math.acos(top)*2/Math.PI
    const idx=3*(Math.floor(dim*(.5+rr*Math.sin(t)))*dim+Math.floor(dim*(.5+rr*Math.cos(t))))
    const intensity=night?.28:1.9
    const blend=Math.min(1,top*7)
    const bottom=night?[.025,.038,.071]:[.33,.43,.48]
    const horizon=night?[.075,.106,.188]:[.96,1.18,1.29]
    const shade=(f)=>k*(blend*lut[typeof raw==='string'?raw.charCodeAt(idx+f):raw[idx+f]]*intensity+(1-blend)*horizon[f])+(1-k)*bottom[f]*(.63+.26*(1+y)+.075*Math.cos(3*t))
    col.setRGB(shade(0),shade(1),shade(2))
   }
   const stripe=(!day&&!night&&((x>.30&&x<.83&&z<0&&y>.22&&y<.67)||(x<-.3&&z>.28&&y>.08&&y<.17)))?2.5:0
   const sun=(night?.14:1)*(32*dl**720+3.5*dl**26)
   const bright=(night?.05:raw?.35:1)*(top>0?.45*Math.max(0,Math.cos(4*t+4*y)+.3*Math.sin(19*t)-.15)*Math.max(0,1-4*(y-.28)**2):0)
   ;[col.r+sun+stripe+bright,col.g+sun*.88+stripe+bright,col.b+sun*.68+stripe+bright,1].forEach((f,l)=>px[p+l]=T.DataUtils.toHalfFloat(f))
  }
 }
 const tex=new T.DataTexture(px,w,h,T.RGBAFormat,T.HalfFloatType)
 tex.mapping=T.EquirectangularReflectionMapping;tex.needsUpdate=true;tex.magFilter=tex.minFilter=T.LinearFilter
 const gen=new T.PMREMGenerator(renderer),env=gen.fromEquirectangular(tex)
 gen.dispose()
 return {map:env.texture,sky:tex,dispose(){env.dispose();tex.dispose()}}
}

export class Surfaces {
 constructor(view,lib){
  this.view=view;this.lib=lib;this.tex=new Map();this.loader=new T.TextureLoader();this.pending=0;this.failures=0
  this.environments=new Map()
  view.canvas.dataset.pending='0';view.canvas.dataset.failures='0'
  this.quality=true;this.glow=1;this.glass=1;this.level=1;this.preset='studio'
 }
 track(){
  const state=this.view.canvas.dataset
  state.pending=++this.pending
  this.view.motion?.loads(this.view.motion.cache,this.pending,this.failures)
  let closed=false
  return (ok=true)=>{
   if(closed)return
   closed=true;state.pending=--this.pending
   if(!ok)state.failures=++this.failures
   this.view.motion?.loads(this.view.motion.cache,this.pending,this.failures)
  }
 }
 load(id,xy=[1,1],channel=0,srgb=false,tiling=1) {
  if(!id)return null
  const k=[id,...xy,channel,srgb,tiling].join(',')
  if(this.tex.has(k))return this.tex.get(k)
  const finish=this.track()
  let ready
  const promise=new Promise(r=>{ready=r})
  const done=ok=>{finish(ok);if(!ok)console.error('无法加载本地预览材质',id)
   ready(ok);this.view.draw()}
  const t=this.loader.load(this.lib.maps[id],()=>done(true),undefined,()=>done(false))
  t.userData.ready=promise
  t.flipY=false;t.channel=channel;t.colorSpace=srgb?T.SRGBColorSpace:T.NoColorSpace
  t.wrapS=t.wrapT=T.RepeatWrapping;t.repeat.set(tiling/xy[0],tiling/xy[1]);t.anisotropy=4
  this.tex.set(k,t)
  return t
 }
 prune(){
  if(this.tex.size<130)return
  const used=new Set()
  for(const o of this.view.group.children)for(const m of [o.material].flat())for(const t of Object.values(m))if(t?.isTexture)used.add(t)
  for(const [k,t] of this.tex){
   if(this.tex.size<90)break
   if(!used.has(t)&&t.image){this.tex.delete(k);t.dispose()}
  }
 }
 definitions(p) {
  const a=this.view.data.meshes[p]
  if(!a)return []
  const slots=[...new Set((a.groups||[]).map(x=>x[2]))]
  return (slots.length?slots:[0]).map(i=>{const path=a.materialPaths?.[i];return {path,slot:a.materials?.[i],d:this.lib.definitions[path]}})
 }
 solid(a,d,locked,dyes=[]){
  const mat=new T.MeshStandardMaterial({side:T.DoubleSide,color:locked?0x98b2c0:0xffffff,transparent:locked,opacity:locked?.55:1})
  const uv=d.uv1&&a.uv1Offset!=null?1:0
  mat.map=this.load(d.map,d.mapXY,uv,true)
  const orm=this.load(d.orm,d.ormXY,uv)
  const metal=['tek','metal','adobe'].includes(d.kind)
  if(orm){
   mat.roughness=1;mat.roughnessMap=orm;mat.metalnessMap=orm;mat.metalness=metal?1:.84
   mat.aoMap=orm;mat.aoMapIntensity=metal?.95:.52
  }else{mat.roughness=.69;mat.metalness=.09}
  if(d.ao&&a.uv1Offset!=null){
   mat.aoMap=this.load(d.ao,d.aoXY,1);mat.aoMapIntensity=.47
  }
  if(d.norm){
   const tek=d.kind==='tek',strength=tek?(d.Normal_Surface_Strength??.2):.82
   mat.normalMap=this.load(d.norm,d.normXY,0,false,tek?d.Surface_Normal_Tiling||4:1)
   mat.normalScale.set(strength,-strength)
  }
  if(d.kind==='tek'){
   mat.emissive=new T.Color(...(dyes[4]||d.Color4||[.155,.57,1]).slice(0,3))
   mat.userData.emit=(d.EmissiveAmount??.4)*6.5*(this.preset==='night'?2.4:1);mat.emissiveIntensity=mat.userData.emit*this.glow
   mat.emissiveMap=useTekRegion(d)?this.load(d.mask,d.maskXY,d.maskUV&&a.uv1Offset!=null?1:0,!!d.maskSRGB):this.load(d.emit,d.mapXY,uv)
  }
  if(d.kind==='hex'){
   const night=this.preset==='night',power=night?d.night:d.day
   mat.color.fromArray(d.BaseColor);mat.roughness=.25;mat.metalness=d.Metallic
   mat.emissive.fromArray(power);mat.userData.emit=power[3]*(night?2.2:.093);mat.emissiveIntensity=this.glow*mat.userData.emit
   mat.emissiveMap=this.load(d.emit,d.HexTilingMult.map(f=>1/f),0,false,d.DetailHexTiling*.61)
  }
  bindDye(mat,d,a,dyes,this.load.bind(this))
  if(useTekRegion(d))regionEmission(mat)
  return mat
 }
 pane(d,locked,dyes=[]){
  // Translate the kit's masked, view-dependent pane into alpha compositing.
  // This lets the designer see other pieces, with no extra screen-space refraction pass.
  const tint=new T.Color(...(dyes[4]||d.Color4||[.58,.58,.58]).slice(0,3)).multiply(new T.Color(.69,.90,1))
  const mat=new T.MeshPhysicalMaterial({side:T.DoubleSide,depthWrite:false,transparent:true,roughness:d.Roughness??.07,metalness:(d.Metallic??1)*.72,color:tint,ior:Math.max(1,d.IORMax??1.05),envMapIntensity:1.32})
  mat.forceSinglePass=true;mat.userData.glass=true;mat.opacity=locked?.16:.4
  mat.userData.paneFactor=locked?.48:1
  const pane=mat.userData.pane=new T.Vector4((d.OpacityMin??.5)*.40,(d.OpacityMax??.5)*1.21,d.CdotNContrastExp??.66,this.glass*mat.userData.paneFactor)
  mat.onBeforeCompile=sh=>{
   sh.uniforms.arkPane={value:pane}
   sh.fragmentShader='uniform vec4 arkPane;\n'+sh.fragmentShader.replace('#include <opaque_fragment>',`
    float rimTerm = pow(1.0 - clamp(abs(dot(normal,normalize(vViewPosition))),0.0,1.0), 1.0+arkPane.z);
    diffuseColor.a = clamp(mix(arkPane.x,arkPane.y,rimTerm)*arkPane.w,0.0,0.96);
    outgoingLight += rimTerm * vec3(0.065,0.115,0.155);
    #include <opaque_fragment>`)
  }
  return mat
 }
 tune() {
  this.view.r.toneMappingExposure=this.level*(this.preset==='night'?.93:1.03)
  for(const o of this.view.group.children)for(const m of [o.material].flat()){
   if(m.userData.emit)m.emissiveIntensity=m.userData.emit*this.glow
   if(m.userData.pane)m.userData.pane.w=this.glass*m.userData.paneFactor
  }
  this.view.draw()
 }
 lighting(preset) {
  const {r,scene,sun,hemi,fill,rim,canvas}=this.view
  this.preset=preset
  const night=preset==='night',day=preset==='day'
  if(this.envName!==preset){
   if(!this.environments.has(preset))this.environments.set(preset,environment(r,preset,this.lib.skies))
   this.env=this.environments.get(preset);this.envName=preset;scene.environment=this.env.map
   scene.background=preset==='studio'?null:this.env.sky
  }
  scene.environmentIntensity=day?.87:night?1.27:.85
  hemi.intensity=night?.39:day?.98:1.16;sun.intensity=night?.69:day?3.18:2.14
  sun.color.set(night?0x87abff:day?0xffecd3:0xfff4dc)
  rim.intensity=night?.54:day?.59:.79;fill.intensity=night?.24:.5
  r.toneMapping=T.ACESFilmicToneMapping;r.toneMappingExposure=this.level*(night?1.09:1.03)
  canvas.parentElement.dataset.light=preset
  this.view.grid.material.opacity=night?.13:day?.19:.18
  this.view.grid.material.color.set(day?0x5b7380:0xffffff)
  // The cast geometry and light direction stay fixed when changing the sky.
  this.view.draw()
 }
}
