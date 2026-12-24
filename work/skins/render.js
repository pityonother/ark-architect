import * as T from 'three'
import {gunzipSync,strFromU8} from 'fflate'
import {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js'
import {worldMatrix} from '../src/view.js'
import {environment} from '../src/surface.js'
import {Library} from './library.js'
import {hasSkin} from '../exchange/base.js'
import {palette} from '../paint/paint.js'
const skinDyes=typeof __ARK_SKIN_DYES__==='undefined'?{}:__ARK_SKIN_DYES__

const el=id=>document.getElementById('skin-'+id)
function decompress(raw){
 const bytes=Uint8Array.fromBase64?Uint8Array.fromBase64(raw):Uint8Array.from(atob(raw),c=>c.charCodeAt(0))
 return gunzipSync(bytes)
}
// Source MeshDescription triangles and cooked index buffers need not have
// the same winding. Check the *transformed* triangles against split normals.
// A sign computed after the determinant correction is stable across instances.
export function facing(p,n,idx,first=0,end=idx.length){
 let sum=0,weight=0
 for(let k=first;k<end;k+=3){
  const a=3*idx[k],b=3*idx[k+1],c=3*idx[k+2]
  const x=p[b]-p[a],y=p[b+1]-p[a+1],z=p[b+2]-p[a+2]
  const u=p[c]-p[a],v=p[c+1]-p[a+1],w=p[c+2]-p[a+2]
  const dot=(y*w-z*v)*(n[a]+n[b]+n[c])+(z*u-x*w)*(n[a+1]+n[b+1]+n[c+1])+(x*v-y*u)*(n[a+2]+n[b+2]+n[c+2])
  sum+=dot;weight+=Math.abs(dot)
 }
 return weight?sum/weight:0
}
// PIE gives a double door two components facing opposite local Y. Some
// cooked sets supply only one leaf. Never duplicate an already full-width
// assembly, and never add the reflected leaf to the hammer entry list.
export function drawParts(cat,a){
 const set=cat.sets[a.s]
 if(set?.plugin!=='DollhouseDeluxe')return a.parts
 const verified=cat.schema===2&&Number(set.id)===1375642&&String(set.version)==='9404233'
 if(verified&&a.tag==='DecorBox_Small'&&[48119,48121].includes(Number(set.cid))){
  // Schema 2 baked the box shell's local Z scale into the skin mount.
  // At -90 degrees of pitch that is row X, including its translation.
  // In PIE the skin root is independent of the hidden box mesh.
  const shellZ=1.0244791850140318
  return a.parts.map(([k,m,slots])=>[k,m.map((v,i)=>i<4?v/shellZ:v),slots])
 }
 if(a.tag!=='Door_Double'||a.parts.length!==1)return a.parts
 const [key,p,mat]=a.parts[0],b=cat.models[key].bounds
 const y=(b[0]+b[3])*p[4]/2+(b[1]+b[4])*p[5]/2+(b[2]+b[5])*p[6]/2+p[7]
 const radius=(Math.abs(p[4])*(b[3]-b[0])+Math.abs(p[5])*(b[4]-b[1])+Math.abs(p[6])*(b[5]-b[2]))/2
 if(radius<36||radius>66||Math.abs(Math.abs(y)-radius)>13)return a.parts
 // This variant puts both pivots on the centre line of the closed frame.
 // Mirroring the catalog offset instead leaves the handles at the edges.
 const center=verified&&Number(set.cid)===48115&&a.n===20&&cat.models[key].name==='DoorDouble6'
 const leaf=center?p.map((v,i)=>i===7?0:v):p
 return [[key,leaf,mat],[key,leaf.map((v,i)=>i>=4&&i<=7?-v:v),mat]]
}
export function geometry(cat,a,get,flip=false){
 const geo=new T.BufferGeometry()
 const parts=drawParts(cat,a)
 let n=0,m=0
 for(const [key]of parts){n+=cat.models[key].vertices;m+=cat.models[key].indices}
 const pos=new Float32Array(3*n),normal=new Float32Array(3*n),uv=new Uint16Array(2*n),indices=new (n>=65536?Uint32Array:Uint16Array)(m)
 const vec=new T.Vector3(),axis=flip?-1:1
 let v=0,j=0,slot=0,missingNormals=0
 for(const [key,p,mat]of parts){
  const {vertices:count,indices:len,bounds:b,groups}=cat.models[key],raw=get(key)
  const wide=count>=65536,size=wide?4:2
  if(raw.length!==13*count+size*len)throw Error('皮肤模型数据不完整')
  const xyz=new Uint16Array(raw.buffer,raw.byteOffset,count*3)
  uv.set(new Uint16Array(raw.buffer,raw.byteOffset+count*6,count*2),v*2)
  const offset=raw.byteOffset+10*count
  const idx=wide?new Uint32Array(raw.buffer.slice(offset,offset+4*len)):new Uint16Array(raw.buffer,offset,len)
  const normals=new Int8Array(raw.buffer,offset+size*len,3*count)
  const xf=new T.Matrix4().set(...p,0,0,0,1),it=new T.Matrix3().getNormalMatrix(xf),reverse=xf.determinant()*axis>=0
  const sx=(b[3]-b[0])/65535,sy=(b[4]-b[1])/65535,sz=(b[5]-b[2])/65535
  for(let i=0,k=3*v;i<xyz.length;i+=3,k+=3){
   const x=xyz[i]*sx+b[0],y=xyz[i+1]*sy+b[1],z=xyz[i+2]*sz+b[2]
   pos[k]=axis*(p[0]*x+p[1]*y+p[2]*z+p[3])
   pos[k+1]=p[8]*x+p[9]*y+p[10]*z+p[11]
   pos[k+2]=p[4]*x+p[5]*y+p[6]*z+p[7]
   if(!normals[i]&&!normals[i+1]&&!normals[i+2])missingNormals++
   vec.fromArray(normals,i).applyNormalMatrix(it)
   normal[k]=axis*vec.x;normal[k+1]=vec.z;normal[k+2]=vec.y
  }
  for(let i=0;i<len;i+=3){
   indices[j+i]=v+idx[i+(reverse?1:0)];indices[j+i+1]=v+idx[i+(reverse?0:1)];indices[j+i+2]=v+idx[i+2]
  }
  // Do not guess a dominant side for balanced two-sided foliage.
  if(facing(pos,normal,indices,j,j+len)<-.15)for(let k=j;k<j+len;k+=3){
   const x=indices[k];indices[k]=indices[k+1];indices[k+1]=x
  }
  for(const [start,amount,k]of groups)geo.addGroup(j+start,amount,slot+k)
  j+=len;v+=count;slot+=mat.length
 }
 geo.setAttribute('position',new T.BufferAttribute(pos,3))
 geo.setAttribute('normal',new T.BufferAttribute(normal,3))
 geo.setAttribute('uv',new T.Float16BufferAttribute(uv,2))
 geo.setIndex(new T.BufferAttribute(indices,1))
 // Some uncooked foliage requests normal recomputation on build.
 // Only replace missing directions, leaving authored split normals intact.
 if(missingNormals){
  geo.deleteAttribute('normal');geo.computeVertexNormals()
  const rebuilt=geo.getAttribute('normal').array
  for(let k=0;k<normal.length;k+=3)if(!normal[k]&&!normal[k+1]&&!normal[k+2]){
   normal[k]=rebuilt[k];normal[k+1]=rebuilt[k+1];normal[k+2]=rebuilt[k+2]
  }
  geo.setAttribute('normal',new T.BufferAttribute(normal,3))
 }
 geo.computeBoundingSphere();geo.computeBoundingBox()
 return geo
}
function limited(cache,k,init,limit){
 if(cache.has(k)){const x=cache.get(k);cache.delete(k);cache.set(k,x);return x}
 const x=init();cache.set(k,x)
 if(cache.size>limit){
  const oldest=cache.keys().next().value
  cache.get(oldest)?.dispose?.()
  cache.delete(oldest)
 }
 return x
}
export const alias=a=>'@skin/'+a.id
export class Appearances{
 constructor(view){
  this.view=view;this.enabled=true;this.geos=new Map();this.textures=new Map();this.thumbs=new Map()
  this.loader=new T.TextureLoader()
  this.failures=0
 }
 get lib(){
  if(this.index)return this.index
  if(globalThis.arkAssets)return this.index=globalThis.arkAssets.skinLibrary()
  const elCat=el('catalog')
  if(!elCat)return null
  this.index=new Library(JSON.parse(strFromU8(decompress(elCat.textContent))),this.view.data.catalog.classes)
  elCat.remove()
  return this.index
 }
 model(e){
  if(!this.enabled||!e.skin||e.skin==='None'||!hasSkin(e))return e.structure
  const a=this.lib?.resolve(e)
  return a?alias(a):e.structure
 }
 item(path){return this.lib.looks[Number(path.slice(6))]}
 renderedParts(path){return drawParts(this.lib.cat,this.item(path))}
 slots(path){
  const a=this.item(path),cat=this.lib.cat
  return a.parts.flatMap(([id,,keys])=>[...new Set(cat.models[id].groups.map(g=>keys[g[2]]))].map(key=>({
   mesh:cat.models[id].name,d:cat.materials[key]
  })))
 }
 hasMaterial(path){return this.slots(path).some(x=>x.d?.kind&&x.d.kind!=='plain')}
 geo(path,flipped){
  return limited(this.geos,path+(flipped?'|flip':''),()=>geometry(this.lib.cat,this.item(path),k=>globalThis.arkAssets?.decode('skin-m-'+k)??decompress(el('m-'+k).textContent),flipped),160)
 }
 texture(k,xy,raw=false){
  if(!k)return null
  return limited(this.textures,k+(raw?'|data':'')+(xy?'|'+xy:''),()=>{
   let resolve
   const ready=new Promise(r=>resolve=r)
   const finish=this.view.surfaces.track()
   const tex=this.loader.load(globalThis.arkAssets?.url('skin-t-'+k)??('data:image/webp;base64,'+el('t-'+k).textContent),()=>{
    finish();resolve();this.view.draw(true)
   },undefined,()=>{finish(false);this.failures++;resolve()})
   tex.wrapS=tex.wrapT=T.RepeatWrapping;tex.flipY=false;tex.anisotropy=4
   if(xy)tex.repeat.set(1/xy[0],1/xy[1])
   tex.colorSpace=raw?T.NoColorSpace:T.SRGBColorSpace;tex.userData.ready=ready
   return tex
  },180)
 }
 mats(path,locked=false,gallery=false,entry=null){
  const a=this.item(path),cat=this.lib.cat,s=cat.sets[a.s]
  const dyes=skinDyes[s.plugin]
  const wire=!gallery&&this.view.wire,detail=gallery||(!wire&&!this.view.pieceColors&&this.view.surfaces.quality)
  return drawParts(cat,a).flatMap(p=>p[2].map(k=>{
   const d=cat.materials[k]
   const mat=new T.MeshStandardMaterial({side:T.DoubleSide,metalness:detail?d.metal:0,roughness:detail?Math.max(.1,d.rough):.73,wireframe:!!wire})
   if(detail){
    mat.map=this.texture(d.map,d.xy)
    if(d.orm)mat.metalnessMap=mat.roughnessMap=this.texture(d.orm,d.xy,true)
    const pane=/glass|clearwindow/i.test(d.name)
    if(d.color)mat.color.fromArray(d.color)
    else mat.color.setHex(mat.map?0xffffff:pane?0x9cdbe7:d.metal>.5?0x92a0a6:0xb1aaa0)
    if(entry?.colors?.length&&dyes&&String(dyes.version)===String(s.version)){
     const slot=dyes.slots[d.name],id=entry.colors[slot]
     if(Number.isInteger(slot)&&id&&palette[id])mat.color.fromArray(palette[id].linear)
    }
    if(d.emissive||d.lit||/emissive|neon/i.test(d.name)){
     mat.emissive.fromArray(d.emissive||[1,1,1])
     mat.emissiveMap=this.texture(d.lit)
     mat.emissiveIntensity=gallery?1:Math.max(.01,this.view.surfaces.glow)
    }
    if(d.mask&&mat.map)mat.alphaTest=.32
    if(pane){mat.userData.glass=true;mat.roughness=.14}
    mat.opacity=d.alpha===0?0:pane&&s.opacity!=null?Math.min(1,Math.max(.05,s.opacity)):d.alpha??1
   }
   if(locked)mat.opacity*=.52
   if(mat.opacity<1){mat.transparent=true;mat.depthWrite=false;mat.forceSinglePass=true}
   if(!mat.opacity)mat.visible=false
   return mat
  }))
 }
}

// Two persistent contexts regardless of the number of cards. Materials are
// transient. Geometry and texture resources are shared and bounded above.
const origin={x:0,y:0,z:0}
const dispose=o=>{for(const m of [o.material].flat())m?.dispose()}
export class Stage{
 constructor(assets,canvas=null){
  this.assets=assets;this.interactive=!!canvas
  const renderer=this.r=new T.WebGLRenderer({...(canvas?{canvas}:{}),antialias:true,alpha:true,preserveDrawingBuffer:!canvas})
  renderer.toneMapping=T.ACESFilmicToneMapping;renderer.toneMappingExposure=1.12
  this.scene=new T.Scene()
  this.env=environment(renderer,'studio')
  this.scene.environment=this.env.map
  this.scene.environmentIntensity=.75
  this.sun=new T.DirectionalLight(0xfff5e1,2.5);this.sun.position.set(2.8,5,4)
  this.rim=new T.DirectionalLight(0xbae4ff,1.4);this.rim.position.set(-3,2,-4)
  this.fill=new T.HemisphereLight(0xf0faff,0x8da8c3,.88)
  this.group=new T.Group()
  this.scene.add(this.sun,this.rim,this.fill,this.group)
  if(canvas){
   const cam=this.cam=new T.PerspectiveCamera(32,1,.01,1e6)
   this.controls=new OrbitControls(cam,canvas)
   this.controls.enablePan=false;this.controls.enableDamping=false
   this.controls.addEventListener('change',()=>this.draw())
   renderer.setPixelRatio(Math.min(1.75,window.devicePixelRatio))
   this.ro=new ResizeObserver(()=>this.resize())
   this.ro.observe(canvas);this.resize()
  }else{
   renderer.setSize(320,242,false)
   this.cam=new T.OrthographicCamera(-1,1,1,-1,.001,1e6)
  }
 }
 clear(){
  for(const obj of this.group.children)dispose(obj)
  this.group.clear()
  this.active=null
 }
 night(b){
  this.sun.intensity=b?.20:2.5;this.rim.intensity=b?.75:1.4;this.fill.intensity=b?.18:.88
  this.scene.environmentIntensity=b?.18:.75
  this.r.toneMappingExposure=b?1.02:1.12
  this.draw()
 }
 resize(){
  const width=this.r.domElement.clientWidth,height=this.r.domElement.clientHeight
  if(!width||!height)return
  this.r.setSize(width,height,false)
  this.cam.aspect=width/height;this.cam.updateProjectionMatrix()
  if(this.active)this.fit()
 }
 prepare(a,box=false){
  this.clear()
  this.active=a
  const p=alias(a),g=this.assets.geo(p),m=this.assets.mats(p,false,true)
  const basis=worldMatrix({loc:origin,rot:{pitch:a.decor?90:0,yaw:0,roll:0}})
  const obj=new T.Mesh(g,m)
  obj.matrixAutoUpdate=false;obj.matrix.copy(basis)
  this.group.add(obj)
  const bounds=g.boundingBox.clone().applyMatrix4(basis)
  this.dim=bounds.getSize(new T.Vector3())
  if(box&&a.decor){
   const host=this.assets.lib.paths(a)[0]
   const bg=this.assets.view.geo(host)
   const mat=new T.MeshStandardMaterial({color:0xffab4a,transparent:true,opacity:.45,depthWrite:false,side:T.DoubleSide})
   const crate=new T.Mesh(bg,mat);crate.matrixAutoUpdate=false;crate.matrix.copy(basis)
   crate.renderOrder=4;this.group.add(crate)
   bounds.union(bg.boundingBox.clone().applyMatrix4(basis))
  }
  this.bounds=bounds
  this.group.position.copy(bounds.getCenter(new T.Vector3())).negate()
  this.fit()
  this.ready=Promise.all(m.flatMap(q=>[q.map,q.emissiveMap,q.roughnessMap].map(t=>t?.userData.ready)))
  return this.ready
 }
 fit(){
  if(!this.active)return
  const size=this.bounds.getSize(new T.Vector3()),diag=Math.max(.1,size.length()),cam=this.cam
  // Elevate the camera for shallow, horizontal elements.
  const dir=new T.Vector3(1.6,size.y<.3*Math.max(size.x,size.z)?1.8:.72,1.05).normalize()
  if(size.x>size.z*3.5&&size.y>size.z)dir.set(.45,.42,1.5).normalize()
  cam.position.copy(dir).multiplyScalar(diag*4);cam.lookAt(0,0,0);cam.updateMatrixWorld()
  const extent=this.bounds.clone().translate(this.group.position).applyMatrix4(cam.matrixWorldInverse).getSize(new T.Vector3())
  cam.near=diag*.003;cam.far=diag*42
  if(this.interactive){
   const max=Math.max(extent.y,extent.x/cam.aspect)
   const distance=max*.53/Math.tan(cam.fov*Math.PI/360)+extent.z*.36
   cam.position.copy(dir).multiplyScalar(distance)
   this.controls.minDistance=diag*.2;this.controls.maxDistance=diag*9
   this.controls.target.set(0,0,0);this.controls.update()
  }else{
   const ratio=320/242
   const h=Math.max(extent.y,extent.x/ratio)*.535
   Object.assign(cam,{left:-h*ratio,right:h*ratio,top:h,bottom:-h})
  }
  cam.updateProjectionMatrix()
  if(this.interactive)this.draw()
 }
 draw(){
  if(this.active&&this.r.domElement.width)this.r.render(this.scene,this.cam)
 }
 async show(a,box=false){
  const request=this.request=(this.request||0)+1
  if(globalThis.arkAssets){
   await globalThis.arkAssets.warm(a.parts.map(([k])=>'skin-m-'+k))
   if(this.request!==request)return this.dim
  }
  await this.prepare(a,box)
  if(this.active===a)this.draw()
  return this.dim
 }
 async image(a){
  const cache=this.assets.thumbs
  if(cache.has(a.id))return cache.get(a.id)
  if(globalThis.arkAssets)await globalThis.arkAssets.warm(a.parts.map(([k])=>'skin-m-'+k))
  await this.prepare(a)
  if(this.active!==a)return null
  this.draw()
  const image=this.r.domElement.toDataURL('image/webp',.86)
  this.clear()
  return limited(cache,a.id,()=>image,320)
 }
}
