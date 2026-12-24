import * as T from 'three'
import {dyeColors} from './dye.js'
import {collisionWire} from '../collision/collision.js'
import {Surfaces,environment} from './surface.js'
import {CameraMotion} from './motion.js'
import {EffectComposer} from 'three/examples/jsm/postprocessing/EffectComposer.js'
import {RenderPass} from 'three/examples/jsm/postprocessing/RenderPass.js'
import {OutputPass} from 'three/examples/jsm/postprocessing/OutputPass.js'
import {UnrealBloomPass} from 'three/examples/jsm/postprocessing/UnrealBloomPass.js'
import {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js'
const rad=Math.PI/180, W=(x,y,z)=>new T.Vector3(x,z,y), U=v=>({x:v.x,y:v.z,z:v.y})
const up=new T.Vector3(0,1,0), scale=new T.Vector3(1,1,1)
export function worldMatrix(e){
 const {x,y,z}=e.loc,{pitch,yaw,roll}=e.rot
 const q=new T.Quaternion().setFromEuler(new T.Euler(roll*rad,-yaw*rad,pitch*rad,'YZX'))
 return new T.Matrix4().compose(W(x,y,z),q,scale)
}
export function materialTier(p){
 const n=p.split('.').pop()
 return /Greenhouse/i.test(p)?'温室':/Tek/i.test(n)?'泰克':/Metal/i.test(n)?'金属':/Stone/i.test(n)?'石制':/Wood/i.test(n)?'木制':/Adobe/i.test(n)?'土坯':/Thatch/i.test(n)?'茅草':'其他'
}
const colors={'泰克':0x9db8c7,'木制':0xc88853,'石制':0xc5b9a4,'茅草':0xd7bb78,'金属':0x94a2ae,'温室':0x8bcacb,'土坯':0xcc916f,'其他':0x839ba9}
function pigment(p){
 const tag=p.split('.').pop(),c=new T.Color(colors[materialTier(p)])
 if(/Roof|Ramp/i.test(tag))c.multiplyScalar(.69)
 if(/Pillar|Beam|Gate|Door_|Railing/i.test(tag))c.multiplyScalar(.8)
 return c
}
export class View{
 constructor(canvas,data,bin){
  this.canvas=canvas;this.data=data;this.bin=bin;this.cache=new Map();this.thumbs=new Map()
  // The two faces of a metal roof can be only 1.56 cm apart. With a 0.5 cm
  // near plane, conventional 24-bit depth can no longer separate them from
  // a whole-base view. Use Three's logarithmic depth on the shared 3D renderer.
  // Orthographic projections keep gl_FragCoord.z, including the shadow camera.
  const r=this.r=new T.WebGLRenderer({canvas,antialias:true,alpha:true,preserveDrawingBuffer:true,logarithmicDepthBuffer:true,powerPreference:'high-performance'})
  r.setPixelRatio(Math.min(1.6,window.devicePixelRatio));r.shadowMap.enabled=true;r.shadowMap.type=T.PCFSoftShadowMap;r.shadowMap.autoUpdate=false
  const s=this.scene=new T.Scene()
  s.add(this.hemi=new T.HemisphereLight(0xe1f3ff,0x9c8587,1.52))
  const sun=this.sun=new T.DirectionalLight(0xffeed6,2.56);sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);sun.shadow.normalBias=1.5;sun.shadow.bias=-.00016;s.add(sun,sun.target)
  let rim=this.rim=new T.DirectionalLight(0x95d2ff,1.08);rim.position.set(-2,1,-2);s.add(rim)
  const fill=this.fill=new T.DirectionalLight(0xffefd8,.85);fill.position.set(2,.68,-.5);s.add(fill)
  this.group=new T.Group();s.add(this.group)
  const floor=this.floor=new T.Mesh(new T.PlaneGeometry(200000,200000),new T.ShadowMaterial({color:0x04111c,opacity:.38}));floor.receiveShadow=true;floor.rotation.x=-Math.PI/2;s.add(floor)
  const grid=this.grid=new T.GridHelper(30000,100,0x638fa7,0x789ab2);grid.material.transparent=true;grid.material.opacity=.21;grid.material.depthWrite=false;s.add(grid)
  this.ghost=new T.Group();s.add(this.ghost)
  this.skinSelection=new T.Group();s.add(this.skinSelection)
  this.overlay=new T.Group();s.add(this.overlay)
  this.marker=new T.Mesh(new T.SphereGeometry(10,12,10),new T.MeshBasicMaterial({color:0xffc457,depthTest:false}));this.marker.renderOrder=10;s.add(this.marker);this.marker.visible=false
  this.ray=new T.Raycaster();this.bounds=new T.Box3();this.rows=[];this.mode='iso'
  this.resize=new ResizeObserver(()=>this.measure());this.resize.observe(canvas)
  this.persp=new T.PerspectiveCamera(36,1,.5,250000);this.ortho=new T.OrthographicCamera(-1,1,1,-1,.5,250000)
  this.setCamera(this.persp)
  this.surfaces=new Surfaces(this,data.materials);this.surfaces.lighting('studio')
  const status=canvas.id==='world'&&document.getElementById('motionStatus')
  if(status){this.motion=new CameraMotion(this,status);this.motion.attach(this.controls)}
  this.measure();this.draw()
 }
 setCamera(cam){
  if(this.controls)this.controls.dispose()
  this.cam=cam;const o=this.controls=new OrbitControls(cam,this.canvas);o.enableDamping=false;o.zoomToCursor=true;o.minDistance=30;o.maxDistance=120000;o.maxPolarAngle=Math.PI*.994;o.screenSpacePanning=true
  o.addEventListener('change',()=>this.draw())
  this.motion?.attach(o)
 }
 measure(){
  const w=this.canvas.clientWidth,h=this.canvas.clientHeight
  if(!w||!h)return
  this.aspect=w/h;this.r.setSize(w,h,false);this.post?.setSize(w,h);this.persp.aspect=this.aspect;this.persp.updateProjectionMatrix()
  this.ortho.left=-this.ortho.top*this.aspect;this.ortho.right=-this.ortho.left;this.ortho.updateProjectionMatrix();this.draw()
 }
 render(){
  this.appearances?.fx?.update(this.cam,()=>this.draw(),!(this.motion?.scale<1))
  if(this.motion?.scale<1||this.surfaces.preset!=='night'||!this.surfaces.quality||this.wire||this.pieceColors||!this.r.extensions.has('EXT_color_buffer_float')){
   this.r.render(this.scene,this.cam);return
  }
  if(!this.post){
   const r=this.r,size=r.getSize(new T.Vector2()),post=this.post=new EffectComposer(r)
   const msaa=Math.min(2,r.capabilities.maxSamples)
   post.renderTarget1.samples=msaa;post.renderTarget2.samples=msaa
   post.addPass(this.basePass=new RenderPass(this.scene,this.cam))
   const bloom=new UnrealBloomPass(size,.43,.45,.89)
   for(const m of bloom.separableBlurMaterials){
    const weights=m.uniforms.gaussianCoefficients.value,sigma=weights.length*.36
    for(let i=0;i<weights.length;i++)weights[i]=Math.exp(-.5*(i/sigma)**2)
   }
   post.addPass(bloom)
   post.addPass(new OutputPass())
  }
  this.basePass.camera=this.cam;this.post.render()
 }
 draw(shadow=false){
  if(shadow)this.r.shadowMap.needsUpdate=true
  if(this.frame)return
  this.frame=requestAnimationFrame(now=>{this.frame=null;this.motion?.before(now);this.render()})
 }
 // Tour cameras are expressed in the same centimetre axes as hammer files.
 seamMark(show){
  if(show&&!this.seam){
   const pair=this.seam=new T.Group()
   this.scene.add(pair)
   const rim=new T.PlaneGeometry(294,294)
   for(const [x,color]of [[150,0xf59c32],[-150,0x06afa5]]){
    const plate=new T.Mesh(rim,new T.MeshBasicMaterial({color,transparent:true,opacity:.36,
     depthTest:false,depthWrite:false,toneMapped:false}))
    const edge=new T.LineSegments(new T.EdgesGeometry(rim),new T.LineBasicMaterial({color,
     transparent:true,depthTest:false,depthWrite:false,toneMapped:false}))
    plate.rotation.x=-Math.PI/2;plate.position.set(x,57,0)
    plate.renderOrder=100;edge.renderOrder=101;plate.add(edge);pair.add(plate)
   }
  }
  if(this.seam)this.seam.visible=!!show
  if(!show)this.hideLegend?.()
  this.draw()
 }
 visit(eye,aim,fov){
  this.mode='iso'
  if(this.cam!==this.persp)this.setCamera(this.persp)
  const c=this.cam
  c.fov=fov;c.near=.5;c.far=250000
  c.position.copy(W(...eye));this.controls.target.copy(W(...aim))
  c.updateProjectionMatrix();this.controls.update();this.draw(true)
 }
 lawn(show){
  if(!this.grass&&show){
   const cat=this.appearances?.lib?.cat
   // GroundGrass is a seamless ground tile. Grass_MI is a leaf atlas.
   const key=Object.values(cat?.materials||{}).find(m=>m?.map==='bf51e15d73f7b150f317974197')?.map
   const span=400000,geo=new T.CircleGeometry(span/2,128)
   const uv=geo.getAttribute('uv')
   for(let i=0;i<uv.count;i++)uv.setXY(i,uv.getX(i)*span/720,uv.getY(i)*span/720)
   const mat=new T.MeshStandardMaterial({color:key?0xc2ffaf:0x698956,roughness:1,
    map:key?this.appearances.texture(key):null})
   const grass=this.grass=new T.Mesh(geo,mat)
   grass.rotation.x=-Math.PI/2;grass.position.y=0;grass.receiveShadow=true;this.scene.add(grass)
  }
  if(this.grass){
   this.grass.visible=show
   this.scene.fog=show?new T.Fog(0x99acb2,10200,28200):null
   this.draw(true)
  }
 }
 frameView(mode=this.mode, selection, direction, margin=1.29){
  if(this.seam?.visible)this.seamMark(false)
  this.persp.fov=36
  this.mode=mode;const box=new T.Box3()
  this.rows.forEach((r,i)=>{if(r&&(!selection?.size||selection.has(i)))box.union(r.box)})
  if(box.isEmpty())box.set(W(-800,-800,0),W(800,800,500))
  const center=box.getCenter(new T.Vector3()),size=box.getSize(new T.Vector3())
  const dir=(direction?new T.Vector3(...direction):{iso:new T.Vector3(.95,.76,1.22),top:new T.Vector3(0,1,.00001),front:new T.Vector3(0,0,1),side:new T.Vector3(1,0,0)}[mode]).normalize()
  this.setCamera(mode==='iso'?this.persp:this.ortho)
  const cam=this.cam
  cam.position.copy(center).addScaledVector(dir,10000);cam.lookAt(center);cam.updateMatrixWorld()
  let d=300,m=100
  const right=new T.Vector3().setFromMatrixColumn(cam.matrixWorld,0),v=new T.Vector3().setFromMatrixColumn(cam.matrixWorld,1)
  const calc=b=>{for(let i=0;i<8;i++){
   const p=new T.Vector3(i&1?b.min.x:b.max.x,i&2?b.min.y:b.max.y,i&4?b.min.z:b.max.z).sub(center)
   const q=Math.max(Math.abs(p.dot(right))/this.aspect,Math.abs(p.dot(v)))
   m=Math.max(m,q);d=Math.max(d,q*margin/Math.tan(18*rad)+p.dot(dir))
  }}
  if(this.rows.some(Boolean))this.rows.forEach((row,i)=>{if(row&&(!selection?.size||selection.has(i)))calc(row.box)})
  else calc(box)
  if(cam.isOrthographicCamera){m*=1.32;cam.top=m;cam.bottom=-m;cam.left=-m*this.aspect;cam.right=m*this.aspect;d=Math.max(size.length()*2,2000);cam.zoom=1}
  cam.position.copy(center).addScaledVector(dir,d);cam.near=Math.max(.5,d/18000);cam.far=Math.max(250000,d*4);cam.updateProjectionMatrix();this.controls.target.copy(center);this.controls.update();this.draw()
 }
 model(e){return this.appearances?.model(e)??e.structure}
 inRect(a,b){
  const r=this.canvas.getBoundingClientRect(),hits=[]
  this.cam.updateMatrixWorld()
  this.rows.forEach((row,i)=>{
   const v=row.box.getCenter(new T.Vector3()).project(this.cam),x=r.left+(v.x+1)*r.width/2,y=r.top+(1-v.y)*r.height/2
   if(v.z>=-1&&v.z<=1&&(x-a.x)*(x-b.x)<=0&&(y-a.y)*(y-b.y)<=0)hits.push(i)
  })
  return hits
 }
 geo(path,flipped=false){
  if(path.startsWith('@skin/'))return this.appearances.geo(path,flipped)
  const key=path+(flipped?'|flip':'')
  if(this.cache.has(key))return this.cache.get(key)
  let a=this.data.meshes[path],g
  if(a){
   const bin=a.resource?globalThis.arkAssets.decode(a.resource).buffer:this.bin
   const v=new Float32Array(bin,a.offset,a.vertices*3).slice(),idx=new Uint32Array(bin,a.offset+v.byteLength,a.indices).slice()
   for(let i=0;i<v.length;i+=3){const y=v[i+1];v[i+1]=v[i+2];v[i+2]=y}
   if(flipped){for(let i=0;i<v.length;i+=3)v[i]*=-1}
   else for(let i=0;i<idx.length;i+=3){const v=idx[i];idx[i]=idx[i+1];idx[i+1]=v}
   g=new T.BufferGeometry();g.setAttribute('position',new T.BufferAttribute(v,3));g.setIndex(new T.BufferAttribute(idx,1))
   if(a.groups)for(const [start,count,id] of a.groups)g.addGroup(start,count,id)
   if(a.uvOffset!=null){
    for(let [name,off] of [['uv',a.uvOffset],['uv1',a.uv1Offset]])if(off!=null)
     g.setAttribute(name,new T.Float16BufferAttribute(new Uint16Array(bin,off,a.vertices*2),2))
   }
   if(a.normalOffset!=null){
    const packed=new Int8Array(bin,a.normalOffset,a.vertices*4),normal=new Int8Array(a.vertices*3)
    for(let n=0;n<a.vertices;n++){
     normal[n*3]=packed[n*4]*(flipped?-1:1);normal[n*3+1]=packed[n*4+2];normal[n*3+2]=packed[n*4+1]
    }
    g.setAttribute('normal',new T.BufferAttribute(normal,3,true))
   }else g.computeVertexNormals()
  }else{
   const t=this.data.catalog.classes[path]?.tag||''
   const h=/Quarter|Half/.test(t)?150:300
   g=new T.BoxGeometry(...(/Wall|Door|Rail/.test(t)?[16,h,h]:/Floor|Ceiling/.test(t)?[h,25,h]:/Pillar/.test(t)?[42,h,42]:[110,110,110]))
  }
  g.computeBoundingBox();g.computeBoundingSphere();this.cache.set(key,g);return g
 }
 mats(p,locked,thumbnail=false,e){
  if(p.startsWith('@skin/'))return this.appearances.mats(p,locked,thumbnail,e)
  const dyes=dyeColors(e)
  const a=this.data.meshes[p],tier=materialTier(p)
  const mat=(slot,i=0)=>{
   const d=this.data.materials.definitions[a?.materialPaths?.[i]]
   if((thumbnail||this.surfaces.quality&&!this.wire&&!this.pieceColors)&&a&&d){
    if(d.kind==='glass')return this.surfaces.pane(d,locked,dyes)
    if(a.uvOffset!=null)return this.surfaces.solid(a,d,locked,dyes)
   }
   let isGlass=(/_Glass$|transluc|windowpane/i.test(slot)&&!(/frame/i.test(slot)))||(tier==='温室'&&!slot)
   return new T.MeshStandardMaterial({color:!a?0xffbc80:locked?0x80a3c1:isGlass?0xa3ddff:0xffffff,roughness:.73,metalness:.08,flatShading:false,transparent:isGlass||locked,opacity:locked?.56:isGlass?.23:1,depthWrite:!isGlass,side:T.DoubleSide,wireframe:this.wire||!a})
  }
  if(a?.groups?.length>1||a?.groups?.[0]?.[2]>0){
   let n=Math.max(...a.groups.map(g=>g[2]))+1
   return Array.from({length:n},(_,i)=>mat(a.materials?.[i]||'',i))
  }return mat(a?.materials?.[0]||'')
 }
 clear(group){
  group.children.forEach(o=>{if(o.isInstancedMesh)o.dispose();if(o.isPoints||o.isLineSegments)o.geometry.dispose();[o.material].flat().forEach(m=>m?.dispose())});group.clear()
 }
 rebuild(entries,locked,filter){
  this.clear(this.group);this.rows=[];this.bounds.makeEmpty()
  const buckets=new Map()
  entries.forEach((e,i)=>{
   if(!filter(e,i))return
   const p=this.model(e)
   const dyeKey=e.colors?.length?(p.startsWith('@skin/')?e.colors:dyeColors(e)).join('/'):''
   const geo=this.geo(p,e.bIsFlipped),matrix=worldMatrix(e),key=p+'|'+locked.has(i)+'|'+!!e.bIsFlipped+'|'+dyeKey
   const row={matrix,p,e,i,box:geo.boundingBox.clone().applyMatrix4(matrix)}
   this.bounds.union(row.box);this.rows[i]=row
   if(!buckets.has(key))buckets.set(key,[])
   buckets.get(key).push(row)
  })
  for(const rows of buckets.values()){
   const {p,e,i}=rows[0],geo=this.geo(p,e.bIsFlipped)
   const o=new T.InstancedMesh(geo,this.mats(p,locked.has(i),false,e),rows.length)
   const mapped=p.startsWith('@skin/')||[o.material].flat().some(m=>m.map||m.emissiveMap||m.userData.glass)
   o.castShadow=!this.wire&&![o.material].flat().some(m=>m.userData.glass);o.receiveShadow=true
   rows.forEach((row,j)=>{
    o.setMatrixAt(j,row.matrix);row.o=o;row.j=j;row.col=mapped?new T.Color(0xffffff):pigment(row.e.structure)
    o.setColorAt(j,row.col)
   });this.group.add(o)
  }
  this.appearances?.effectsForScene?.()
  const center=this.bounds.getCenter(new T.Vector3()),d=Math.max(2000,this.bounds.getSize(new T.Vector3()).length()*.8)
  this.grid.position.set(Math.round(center.x/300)*300,this.bounds.isEmpty()?0:this.bounds.min.y-2,Math.round(center.z/300)*300)
  this.floor.position.copy(this.grid.position);this.floor.position.y-=1
  const sun=this.sun;sun.position.copy(center).addScaledVector(new T.Vector3(-1.39,2.35,.32),d);sun.target.position.copy(center)
  Object.assign(sun.shadow.camera,{near:1,far:d*5,left:-d,right:d,top:d,bottom:-d});sun.shadow.camera.updateProjectionMatrix()
  this.surfaces.prune()
  this.draw(true)
 }
 highlight(selected,hover=-1){
  const c=new T.Color(.02,3.2,1.9),h=new T.Color(3,1.53,.17)
  const palette=[0x88badc,0x73ced1,0x728fc0,0xc192b4,0x95d6a8,0xe0af79,0x7d9dc7,0xc8a2ec,0x8bc8aa,0xda8982,0x68a6b8].map(x=>new T.Color(x))
  this.clear(this.skinSelection)
  const corners=[[],[]]
  this.rows.forEach((r,i)=>{
   if(!r)return
   let color=selected.has(i)?c:i===hover?h:this.pieceColors?palette[(i*7+Math.floor(i/11))%palette.length]:r.col
   // Keep local materials readable. Draw brackets around a selected appearance
   // instead of multiplying its actual texture by a saturated highlight.
   if(!this.pieceColors&&r.p.startsWith('@skin/')&&(selected.has(i)||i===hover)){
    color=r.col
    const v=corners[selected.has(i)?0:1],b=r.o.geometry.boundingBox
    const size=b.getSize(new T.Vector3()),pt=new T.Vector3(),end=new T.Vector3()
    for(let mask=0;mask<8;mask++){
     pt.set(mask&1?b.max.x:b.min.x,mask&2?b.max.y:b.min.y,mask&4?b.max.z:b.min.z)
     const start=pt.clone().applyMatrix4(r.matrix)
     for(let axis=0;axis<3;axis++){
      end.copy(pt).setComponent(axis,pt.getComponent(axis)+((mask>>axis)&1?-.15:.15)*size.getComponent(axis)).applyMatrix4(r.matrix)
      v.push(start.x,start.y,start.z,end.x,end.y,end.z)
     }
    }
   }
   r.o.setColorAt(r.j,color);r.o.instanceColor.needsUpdate=true
  })
  corners.forEach((v,j)=>{
   if(!v.length)return
   const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(v,3))
   const line=new T.LineSegments(g,new T.LineBasicMaterial({color:j?0xffc779:0x75ffe6,transparent:true,opacity:.9,depthTest:false,depthWrite:false,toneMapped:false}))
   line.renderOrder=10;this.skinSelection.add(line)
  })
  this.draw()
 }
 showSnaps(index,points){
  this.clear(this.overlay)
  const row=this.rows[index]
  if(row&&points.length){
   const verts=points.map(a=>W(...a.p).applyMatrix4(row.matrix))
   let o=new T.Points(new T.BufferGeometry().setFromPoints(verts),new T.PointsMaterial({size:7,sizeAttenuation:false,color:0xffc058,depthTest:false}))
   o.renderOrder=9;this.overlay.add(o)
  }this.draw()
 }
 evidence(entries,chain=[],bodies=[],traces=[]){
  const segments=(verts,color)=>{
   if(!verts.length)return
   const g=new T.BufferGeometry().setFromPoints(verts)
   const o=new T.LineSegments(g,new T.LineBasicMaterial({color,transparent:true,opacity:.94,depthTest:false,depthWrite:false}))
   o.renderOrder=11;this.overlay.add(o)
  }
  const mid=i=>this.rows[i]?.box.getCenter(new T.Vector3())
  const lines=[]
  for(let k=1;k<chain.length;k++){
   const a=mid(chain[k-1]),b=mid(chain[k]);if(a&&b)lines.push(a,b)
  }
  segments(lines,0xffc874)
  const pts=chain.map(mid).filter(Boolean)
  if(pts.length){
   const o=new T.Points(new T.BufferGeometry().setFromPoints(pts),new T.PointsMaterial({size:9,sizeAttenuation:false,color:0xffc256,depthTest:false,transparent:true}))
   o.renderOrder=12;this.overlay.add(o)
  }
  bodies.forEach((i,k)=>{
   if(!entries[i]||!this.rows[i])return
   const {positions}=collisionWire(this.data.catalog,entries[i]),v=[]
   for(let j=0;j<positions.length;j+=3)v.push(W(positions[j],positions[j+1],positions[j+2]))
   segments(v,k?0xff7255:0x4bf6fa)
  })
  for(const {positions,color} of traces){
   const v=[]
   for(let j=0;j<positions.length;j+=3)v.push(W(positions[j],positions[j+1],positions[j+2]))
   segments(v,color)
  }
  this.draw()
 }
 preview(entries,valid=true,point=null,warn=false){
  this.clear(this.ghost);this.marker.visible=!!point
  if(point)this.marker.position.copy(W(point.x,point.y,point.z))
  for(const e of entries.slice(0,100)){
   const p=this.model(e),mat=valid&&p.startsWith('@skin/')?this.mats(p,false,false,e):new T.MeshBasicMaterial({color:valid?(warn?0xffb143:0x54fada):0xff714e,transparent:true,opacity:.52,depthWrite:false,side:T.DoubleSide})
   if(Array.isArray(mat))for(const m of mat){m.transparent=true;m.opacity*=.84;m.forceSinglePass=true}
   let o=new T.Mesh(this.geo(p,e.bIsFlipped),mat)
   o.matrixAutoUpdate=false;o.matrix.copy(worldMatrix(e));o.renderOrder=7;this.ghost.add(o)
  }this.draw()
 }
 hit(ev,z=0,skip=null){
  const b=this.canvas.getBoundingClientRect()
  this.cam.updateMatrixWorld()
  this.ray.setFromCamera({x:(ev.clientX-b.left)/b.width*2-1,y:1-(ev.clientY-b.top)/b.height*2},this.cam)
  const {ray}=this.ray,ground=ray.intersectPlane(new T.Plane(up,-z),new T.Vector3())
  let result=null,dist=Infinity
  const o=this.hitmesh??=new T.Mesh(new T.BufferGeometry(),new T.MeshBasicMaterial({side:T.DoubleSide}))
  const hit=[],point=new T.Vector3()
  this.rows.forEach((r,i)=>{
   if(!r||skip?.has(i)||!ray.intersectBox(r.box,point)||point.distanceTo(ray.origin)>dist)return
   o.geometry=r.o.geometry;o.matrixWorld.copy(r.matrix);hit.length=0;o.raycast(this.ray,hit)
   for(const h of hit)if(h.distance<dist){
    const n=h.face.normal.clone().transformDirection(r.matrix)
    if(n.dot(ray.direction)>0)n.negate()
    dist=h.distance;result={i,pt:U(h.point),normal:U(n)}
   }
  })
  return {result,ground:ground?U(ground):null}
 }
 thumb(path){
  if(this.data.thumbnails?.[path])return globalThis.arkAssets.url('thumb-'+this.data.thumbnails[path])
  if(this.thumbs.has(path))return this.thumbs.get(path)
  if(!this.tr){
   this.tr=new T.WebGLRenderer({alpha:true,antialias:true});this.tr.setSize(180,116)
   this.tr.toneMapping=T.ACESFilmicToneMapping;this.tr.toneMappingExposure=1.28
   this.ts=new T.Scene();this.ts.environment=environment(this.tr,'studio').map
   let light=new T.DirectionalLight(0xfff9ec,2.4);light.position.set(3,5,1)
   this.ts.add(light,new T.HemisphereLight(0xedfdff,0xa4afc8,1.8))
  }
  let g=this.geo(path),center=g.boundingBox.getCenter(new T.Vector3())
  let mat=this.mats(path,false,true)
  const all=[mat].flat(),wait=[]
  for(const m of all){
   if(m.userData.emit)m.emissiveIntensity=m.userData.emit
   for(const t of Object.values(m))if(t?.isTexture&&!t.image)wait.push(t.userData.ready)
  }
  if(wait.length){
   Promise.all(wait).then(ok=>{
    if(!ok.every(Boolean))return
    this.thumbs.delete(path)
    const url=this.thumb(path)
    for(const b of document.querySelectorAll('.card'))if(b.dataset.path===path)b.firstChild.src=url
    const pic=document.getElementById('selectedThumb')
    if(pic?.dataset.path===path)pic.src=url
   })
   all.forEach(m=>m.dispose())
   mat=new T.MeshStandardMaterial({color:pigment(path),side:T.DoubleSide})
  }
  const o=new T.Mesh(g,mat);o.position.copy(center).negate();this.ts.add(o)
  const cam=new T.OrthographicCamera(-1,1,1,-1,1,60000);cam.position.set(3200,2500,4200);cam.lookAt(0,0,0);cam.updateMatrixWorld()
  let b=g.boundingBox.clone().translate(o.position).applyMatrix4(cam.matrixWorldInverse).getSize(new T.Vector3())
  let h=Math.max(10,b.x/1.55,b.y)*.55;Object.assign(cam,{top:h,bottom:-h,left:-h*1.55,right:h*1.55});cam.updateProjectionMatrix()
  this.tr.render(this.ts,cam);const url=this.tr.domElement.toDataURL('image/png');this.thumbs.set(path,url);;[o.material].flat().forEach(m=>m.dispose());this.ts.remove(o);this.surfaces.prune();return url
 }
}
