import * as T from 'three'

// Only the two emitters with known local parameters. They are visual children
// of their skin, never new structures, hit targets, or construction records.
const v=new T.Vector3()
const frustum=new T.Frustum(),clip=new T.Matrix4(),bounds=new T.Sphere()
const time=()=>performance.now()*.001
const lightBudget=8
// The rose mesh uses a whole cutout on each of its intersecting flower cards.
// At the last mip the average mask (~.48) passes a .32 cutoff everywhere.
// Keep the cutoff (including its shadow), but dither residual coverage with
// Three's object-space hash. No transparent sorting or additional draw pass.
export function configureFlowerMask(mat){
 mat.alphaHash=true
}
function anchor(part,offset,flipped){
 const p=part[1]
 const [x,y,z]=offset
 const get=i=>p[i]*x+p[i+1]*y+p[i+2]*z+p[i+3]
 return new T.Vector3((flipped?-1:1)*get(0),get(8),get(4))
}

// All supported lanterns have the same light settings. Split by the longest
// spatial axis so grouped copies share the light budget, regardless of build
// order. Use a real lantern near each cluster centre, never an empty gap.
function lampGroups(points,budget){
 if(budget===1)return [points]
 const size=new T.Box3().setFromPoints(points).getSize(new T.Vector3())
 const axis=size.x>=size.y&&size.x>=size.z?'x':size.y>=size.z?'y':'z'
 const left=Math.floor(budget/2),mid=Math.round(points.length*left/budget)
 points.sort((a,b)=>a[axis]-b[axis])
 return [...lampGroups(points.slice(0,mid),left),...lampGroups(points.slice(mid),budget-left)]
}

function distributeLights(group,points){
 const sets=lampGroups(points,lightBudget)
 let index=0
 for(const light of group.children){
  if(!light.userData.lamp)continue
  const lamps=sets[index++],{fx}=light.userData.lamp
  const mean=lamps.reduce((c,p)=>c.add(p),new T.Vector3()).divideScalar(lamps.length)
  const chosen=lamps.reduce((a,b)=>a.distanceToSquared(mean)<=b.distanceToSquared(mean)?a:b)
  light.position.copy(chosen)
  // Distant, non-overlapping lamps must not stack their intensity here.
  const count=lamps.filter(p=>p.distanceToSquared(chosen)<fx.radius*fx.radius).length
  light.userData.lamp.base=fx.intensity*9000*count
 }
}

// A bounded GPU preview of the BlowingParticles emitter. Simulate the
// movement in centimetres. Lifetimes and shape use the related NS_LeaveTree
// defaults, with reduced density. Its ShapeLocation has UseOwnerScale enabled.
// ApplySkinVariant_-_Particle passes the effect's own Scale to the skin root
// (KeepRelative), independent of the static plant's 0.5 mesh scale. Only
// spawn positions scale: the leaves then move in world space.
function leaves(assets,fx,small,seed,rootScale=1){
 const [x,y,z]=fx.size||[1,1,1]
 const spawnRadius=new T.Vector3(x,z,y).multiplyScalar(300*rootScale)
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
  sh.uniforms.leafSpawnRadius={value:spawnRadius}
  sh.vertexShader='attribute vec4 leafSeed; uniform float leafTime; uniform vec3 leafSpawnRadius;\n'+sh.vertexShader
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
    transformed+=leafSpawnRadius*pow(leafSeed.w,.3333)*vec3(r*cos(phi),h,r*sin(phi));
    transformed+=vec3(sin(swing)*26.+age*72.,-(age*.74+age*age*.26)*370.+sin(swing*.7)*8.,cos(swing)*35.);
   `)
  sh.fragmentShader=sh.fragmentShader.replace('#include <map_fragment>',
   'diffuseColor.rgb *= .42 + 1.65 * dot(texture2D(map,vMapUv).rgb,vec3(.213,.715,.072));')
 }
 const obj=new T.Mesh(geo,mat)
 // Include the unscaled 370 cm descent, drift, sway and leaf extent.
 geo.boundingSphere=new T.Sphere(new T.Vector3(),Math.max(spawnRadius.x,spawnRadius.y,spawnRadius.z)+520)
 obj.userData.timer=clock
 obj.userData.spawnRadius=spawnRadius
 return obj
}

export class SkinEffects{
 constructor(assets,parent){
  this.assets=assets
  this.group=new T.Group()
  parent.add(this.group)
  this.ready=[]
  this.lamps=[]
  this.emitters=0
 }
 clear(){
  clearTimeout(this.frame)
  for(const o of this.group.children){
   o.geometry?.dispose();o.material?.dispose();o.dispose?.()
  }
  this.group.clear()
  this.ready=[]
  this.lamps.length=0;this.regroup=false
  this.emitters=0
 }
 add(a,basis,flipped,small=false,seed=0){
  for(const fx of a.fx||[]){
   const part=a.parts[fx.part]
   let obj
   const position=anchor(part,fx.offset||[0,0,0],flipped).applyMatrix4(basis)
   if(fx.kind==='lamp'){
    this.lamps.push(position)
    if(this.lamps.length>lightBudget){this.regroup=true;continue}
    const c=new T.Color().fromArray(fx.color).multiplyScalar(1/12)
    obj=new T.PointLight(c,fx.intensity*9000,fx.radius,2)
    obj.userData.lamp={base:obj.intensity,fx}
   }else if(fx.kind==='leaves'&&this.emitters++<24){
    obj=leaves(this.assets,fx,small,seed,a.fxScale)
    for(const t of [obj.material.map,obj.material.alphaMap])this.ready.push(t.userData.ready)
   }else continue
   obj.position.copy(position)
   this.group.add(obj)
  }
 }
 update(cam,draw,animate=true){
  if(!this.group.children.length)return
  if(this.regroup){distributeLights(this.group,this.lamps);this.regroup=false}
  let delay=Infinity
  const now=time()
  if(this.emitters){
   cam.updateWorldMatrix(true,false)
   frustum.setFromProjectionMatrix(clip.multiplyMatrices(cam.projectionMatrix,cam.matrixWorldInverse))
  }
  for(const o of this.group.children){
   const dist=o.getWorldPosition(v).distanceTo(cam.position)
   const {lamp,timer}=o.userData
   if(lamp){
    const {base,fx}=lamp
    o.intensity=base*T.MathUtils.clamp((fx.distance-dist)/fx.fade,0,1)
   }
   if(timer){
    bounds.copy(o.geometry.boundingSphere).applyMatrix4(o.matrixWorld)
    // Evaluate projected size against the nearest part of the scaled emitter,
    // not just its pivot. Distant overview shots need fewer redraws.
    const nearest=cam.isOrthographicCamera?1:Math.max(1,dist-bounds.radius)
    const fraction=15*.5*cam.projectionMatrix.elements[5]/nearest
    o.visible=frustum.intersectsSphere(bounds)&&fraction>=.00015
    if(o.visible&&animate){
     timer.value=now
     delay=Math.min(delay,fraction>=.002?50:fraction>=.001?100:200)
    }
   }
  }
  clearTimeout(this.frame)
  if(Number.isFinite(delay)&&!document.hidden&&!matchMedia('(prefers-reduced-motion: reduce)').matches)
   this.frame=setTimeout(draw,delay)
 }
}
