import * as T from 'three'

// Only the two emitters with known local parameters. They are visual children
// of their skin, never new structures, hit targets, or construction records.
const v=new T.Vector3()
const time=()=>performance.now()*.001
function anchor(part,offset,flipped){
 const p=part[1]
 const [x,y,z]=offset
 const get=i=>p[i]*x+p[i+1]*y+p[i+2]*z+p[i+3]
 return new T.Vector3((flipped?-1:1)*get(0),get(8),get(4))
}

// A bounded GPU preview of the BlowingParticles emitter. Simulate the
// movement in centimetres. Lifetimes and shape use the related NS_LeaveTree
// defaults, with reduced density. Particle positions are in world space.
function leaves(assets,fx,small,seed){
 const count=small?110:Math.min(640,Math.round(150*13.5))
 const map=assets.texture(fx.map),alphaMap=assets.texture(fx.mask,null,true)
 const geo=new T.InstancedBufferGeometry()
 const leaf=assets.lib.cat.leaf
 if(leaf){
  geo.setIndex(leaf.indices)
  geo.setAttribute('position',new T.Float32BufferAttribute(leaf.xyz,3))
  geo.setAttribute('uv',new T.Float32BufferAttribute(leaf.uv,2))
  geo.computeVertexNormals()
 }else{
  const plane=new T.PlaneGeometry(12.5,25.9)
  geo.setIndex(plane.index)
  for(const k of ['position','normal','uv'])geo.setAttribute(k,plane.attributes[k])
  const uv=geo.attributes.uv
  for(let j=0;j<uv.count;j++)uv.setX(j,.36+uv.getX(j)*.32)
 }
 const seeds=new Float32Array(count*4)
 let state=(seed+17)>>>0
 for(let i=0;i<seeds.length;i++){
  state=(Math.imul(1664525,state)+1013904223)>>>0
  seeds[i]=state/4294967296
 }
 geo.setAttribute('leafSeed',new T.InstancedBufferAttribute(seeds,4))
 geo.instanceCount=count
 const mat=new T.MeshBasicMaterial({map,alphaMap,alphaTest:.3333,side:T.DoubleSide})
 mat.color.fromArray(fx.color).multiplyScalar(.9+fx.brightness)
 const clock={value:0}
 mat.onBeforeCompile=sh=>{
  sh.uniforms.leafTime=clock
  sh.vertexShader='attribute vec4 leafSeed; uniform float leafTime;\n'+sh.vertexShader
   .replace('#include <begin_vertex>',`
    float age=fract(leafSeed.x+leafTime/(12.+3.*leafSeed.w));
    float swing=leafSeed.z*6.283+age*(25.+leafSeed.w*5.);
    float curve=age<.07?age*12.143:age<.14?mix(.85,1.04,(age-.07)/.07):
      age<.28?mix(1.04,1.15,(age-.14)/.14):age<.48?mix(1.15,1.22,(age-.28)/.20):
      age<.69?mix(1.22,1.17,(age-.48)/.21):age<.90?mix(1.17,1.,(age-.69)/.21):
      age<.97?mix(1.,.40,(age-.90)/.07):max(0.,(1.-age)*13.333);
    vec2 leaf=position.xy*curve*(8.+leafSeed.w*7.)/25.9;
    float angle=leafSeed.y*6.28+1.8*sin(swing);
    float tilt=swing*.78;
    vec3 transformed=vec3(leaf.x*cos(angle)-leaf.y*sin(angle)*cos(tilt),
       leaf.x*sin(angle)+leaf.y*cos(angle)*cos(tilt),leaf.y*sin(tilt)+position.z*.5);
    float phi=6.283*leafSeed.y;
    float h=2.*leafSeed.z-1.;
    float r=sqrt(max(0.,1.-h*h));
    transformed+=300.*pow(leafSeed.w,.3333)*vec3(r*cos(phi),h,r*sin(phi));
    transformed+=vec3(sin(swing)*26.+age*72.,-(age*.74+age*age*.26)*370.+sin(swing*.7)*8.,cos(swing)*35.);
   `)
  sh.fragmentShader=sh.fragmentShader.replace('#include <map_fragment>',
   'diffuseColor.rgb *= .42 + 1.65 * dot(texture2D(map,vMapUv).rgb,vec3(.213,.715,.072));')
 }
 const obj=new T.Mesh(geo,mat)
 geo.boundingSphere=new T.Sphere(new T.Vector3(),820)
 obj.userData.timer=clock
 return obj
}

export class SkinEffects{
 constructor(assets,parent){
  this.assets=assets
  this.group=new T.Group()
  parent.add(this.group)
  this.ready=[]
 }
 clear(){
  clearTimeout(this.frame)
  for(const o of this.group.children){
   o.geometry?.dispose();o.material?.dispose();o.dispose?.()
  }
  this.group.clear()
  this.ready=[]
  this.lights=this.emitters=0
 }
 add(a,basis,flipped,small=false,seed=0){
  for(const fx of a.fx||[]){
   const part=a.parts[fx.part]
   let obj
   if(fx.kind==='lamp'&&this.lights++<8){
    const c=new T.Color().fromArray(fx.color).multiplyScalar(1/12)
    obj=new T.PointLight(c,fx.intensity*9000,fx.radius,2)
    obj.userData.lamp={base:obj.intensity,fx}
   }else if(fx.kind==='leaves'&&this.emitters++<24){
    obj=leaves(this.assets,fx,small,seed)
    for(const t of [obj.material.map,obj.material.alphaMap])this.ready.push(t.userData.ready)
   }else continue
   obj.position.copy(anchor(part,fx.offset||[0,0,0],flipped)).applyMatrix4(basis)
   this.group.add(obj)
  }
 }
 update(cam,draw,animate=true){
  if(!this.group.children.length)return
  let active=false
  const now=time()
  for(const o of this.group.children){
   const dist=o.getWorldPosition(v).distanceTo(cam.position)
   const {lamp,timer}=o.userData
   if(lamp){
    const {base,fx}=lamp
    o.intensity=base*T.MathUtils.clamp((fx.distance-dist)/fx.fade,0,1)
   }
   if(timer){
    o.visible=dist<6000||cam.isOrthographicCamera
    if(o.visible){timer.value=animate?now:0;active=true}
   }
  }
  clearTimeout(this.frame)
  if(active&&animate&&!document.hidden&&!matchMedia('(prefers-reduced-motion: reduce)').matches)
   this.frame=setTimeout(draw,50)
 }
}
