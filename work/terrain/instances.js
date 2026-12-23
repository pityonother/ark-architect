import {gunzipSync} from 'fflate'
import {intersectConvex,structureBody,pointBounds} from '../collision/collision.js'
import {projected,clamp} from './field.js'

const pitch=5000
const hash=(x,y)=>x*65536+y
const bin=x=>Math.floor(x/pitch)
const overlaps=(b,a,j=0)=>a[j]<b[3]&&a[j+1]<b[4]&&a[j+2]<b[5]&&a[j+3]>b[0]&&a[j+4]>b[1]&&a[j+5]>b[2]

// The compressed cache is a byte shuffle of UE's 3 basis vectors and origin.
// Header grouping records the exact collision profile and source mesh.
export function readInstances(meta,bytes,models){
 const {count,order}=meta,z=gunzipSync(bytes)
 if(z.length!==count*48)throw Error('场景实例数据长度不符')
 const buf=new Uint8Array(z.length)
 for(let k=0;k<48;k++)for(let i=0;i<count;i++)buf[i*48+k]=z[k*count+i]
 const m=new Float32Array(buf.buffer)
 const bins=new Map(),big=[],bounds=new Float32Array(count*6),group=new Uint16Array(count)
 let index=0
 for(let g=0;g<order.length;g++){
  const [model,n]=order[g],b=models[model].box
  const centers=[0,1,2].map(j=>(b[j]+b[j+3])*.5),half=centers.map((v,j)=>v-b[j])
  for(let k=0;k<n;k++,index++){
   group[index]=g
   const o=index*12,r=index*6
   for(let j=0;j<3;j++){
    let c=m[o+9+j],d=.07
    for(let z=0;z<3;z++){
     const a=m[o+j+z*3]
     c+=a*centers[z];d+=Math.abs(a)*half[z]
    }
    bounds[r+j]=c-d;bounds[r+j+3]=c+d
   }
   const l=bin(bounds[r]),t=bin(bounds[r+1]),right=bin(bounds[r+3]),bottom=bin(bounds[r+4])
   if((right-l+1)*(bottom-t+1)>64){big.push(index);continue}
   for(let x=l;x<=right;x++)for(let y=t;y<=bottom;y++){
    const key=hash(x,y)
    if(!bins.has(key))bins.set(key,[])
    bins.get(key).push(index)
   }
  }
 }
 if(index!==count)throw Error('场景实例分组不符')
 function query(b){
  const ids=new Set()
  function add(i){if(overlaps(b,bounds,i*6))ids.add(i)}
  const l=bin(b[0]),t=bin(b[1]),r=bin(b[3]),d=bin(b[4])
  if((r-l+1)*(d-t+1)>5000){for(let i=0;i<count;i++)add(i)}
  else{
   for(let x=l;x<=r;x++)for(let y=t;y<=d;y++)for(const i of bins.get(hash(x,y))||[])add(i)
   big.forEach(add)
  }
  return [...ids].sort((a,b)=>a-b)
 }
 function get(i){
  const [id,,profile,mask]=order[group[i]]
  return {model:models[id],profile,mask,i,m:m.subarray(i*12,i*12+12)}
 }
 return {query,get,count}
}

const dot=(p,q)=>p[0]*q[0]+p[1]*q[1]+p[2]*q[2]
const minus=(p,q)=>[p[0]-q[0],p[1]-q[1],p[2]-q[2]]
const plus=(p,q,k)=>[p[0]+k*q[0],p[1]+k*q[1],p[2]+k*q[2]]
const cross=(p,q)=>[p[1]*q[2]-p[2]*q[1],p[2]*q[0]-p[0]*q[2],p[0]*q[1]-p[1]*q[0]]
const sq=p=>dot(p,p)
const unit=p=>{const l=Math.sqrt(sq(p));return p.map(a=>a/l)}
const triple=(v,i)=>[v[3*i],v[3*i+1],v[3*i+2]]
// Minimum distance including end caps, point segments and nearly parallel axes.
function segmentDistance(a,d,c,e){
 const w=minus(a,c),A=sq(d),B=dot(d,e),C=sq(e),D=dot(d,w),E=dot(e,w),det=A*C-B*B
 let s=det>1e-12*A*C?clamp((B*E-C*D)/det,0,1):0
 const t=C?clamp((B*s+E)/C,0,1):0
 s=A?clamp((B*t-D)/A,0,1):0
 return sq(plus(plus(w,d,s),e,-t))
}
// Test a segment swept by a sphere against a convex polyhedron. Either the
// axis enters the hull, a closest point lies in a face, or it lies on an edge.
// Transform the structure into the mesh frame first to retain anisotropic scale.
export function capsuleHit(start,end,radius,shape){
 const d=minus(end,start),planes=[],{v,n,e}=shape
 const r2=radius*radius
 let a=0,b=1
 for(let i=0;i<n.length;i+=3){
  const u=unit([n[i],n[i+1],n[i+2]])
  let low=Infinity,high=-Infinity
  for(let j=0;j<v.length;j+=3){
   const p=v[j]*u[0]+v[j+1]*u[1]+v[j+2]*u[2]
   low=Math.min(p,low);high=Math.max(p,high)
  }
  const x=dot(start,u),delta=dot(d,u),y=x+delta
  if(Math.max(x,y)<=low-radius||Math.min(x,y)>=high+radius)return false
  if(Math.abs(delta)<1e-10){if(x<low||x>high)a=Infinity}
  else{
   const s=(low-x)/delta,t=(high-x)/delta
   a=Math.max(a,Math.min(s,t));b=Math.min(b,Math.max(s,t))
  }
  planes.push({u,low,high})
 }
 if(a<=b)return true
 for(const p of [start,end])for(const {u,low,high} of planes){
  const x=dot(p,u)
  const depth=x<low?low-x:high-x
  if(Math.abs(depth)>=radius)continue
  const q=plus(p,u,depth)
  if(planes.every(({u,low,high})=>{const d=dot(q,u);return d>=low-1e-5&&d<=high+1e-5}))return true
 }
 for(let i=0;i<e.length;i+=2){
  const c=triple(v,e[i])
  if(segmentDistance(start,d,c,minus(triple(v,e[i+1]),c))<r2)return true
 }
 return false
}
function mapTriples(v,fn){
 const out=new Float64Array(v.length)
 for(let j=0;j<v.length;j+=3){
  const p=fn([v[j],v[j+1],v[j+2]])
  out[j]=p[0];out[j+1]=p[1];out[j+2]=p[2]
 }
 return out
}
// From the mesh's UE basis vectors to the template-local coordinates used
// by structureBody. Normals transform by the inverse transpose.
export function instanceShape(item,site){
 const {model,m}=item,tr=projected(site)
 const basis=[0,1,2].map(j=>{
  const [x,y,z]=triple(m,j)
  return [x*tr.co+y*tr.si,y*tr.co-x*tr.si,z]
 })
 const [a,b,c]=basis,det=dot(a,cross(b,c))
 if(!Number.isFinite(det)||Math.abs(det)<1e-12)return null
 const inv=[cross(b,c),cross(c,a),cross(a,b)].map(v=>v.map(x=>x/det))
 const pos=[...tr.local(m[9],m[10]),m[11]-site.z]
 const mul=(u,base)=>[0,1,2].map(j=>u[0]*base[0][j]+u[1]*base[1][j]+u[2]*base[2][j])
 const project=u=>plus(pos,mul(u,basis),1)
 const invert=v=>inv.map(row=>dot(row,minus(v,pos)))
 const parts=model.parts.map(h=>{
  const v=mapTriples(h.v,project)
  const part={v,e:h.e,b:pointBounds(v),n:mapTriples(h.n,u=>unit(mul(u,inv))),d:mapTriples(h.d,u=>unit(mul(u,basis)))}
  if(h.capsule){
   const p=h.capsule
   part.capsule=p
   part.hit=s=>capsuleHit(p.slice(0,3),p.slice(3,6),p[6],{e:s.e,v:mapTriples(s.v,invert),n:mapTriples(s.n,u=>basis.map(t=>dot(t,u)))})
  }
  return part
 })
 return {...item,parts,pos,project}
}

export function instanceWire(ob){
 const line=[]
 for(const h of ob.parts){
  const {v,e,capsule:p}=h
  if(!p){for(const index of e)line.push(...triple(v,index));continue}
  const a=p.slice(0,3),b=p.slice(3,6),r=p[6]
  const axis=sq(minus(b,a))<1e-7?[0,0,1]:unit(minus(b,a))
  const x=unit(cross(axis,Math.abs(axis[2])>.92?[0,1,0]:[0,0,1])),y=cross(axis,x)
  const add=(u,v)=>line.push(...ob.project(u),...ob.project(v))
  const n=16
  for(let j=0;j<n;j++){
   const ring=(v,i)=>plus(plus(v,x,r*Math.cos(i*2*Math.PI/n)),y,r*Math.sin(i*2*Math.PI/n))
   for(const t of [a,b])add(ring(t,j),ring(t,j+1))
   if(j%4===0)add(ring(a,j),ring(b,j))
   for(const dir of [x,y]){
    const cap=(v,k,sign)=>plus(plus(v,dir,r*Math.cos(k*Math.PI/n)),axis,sign*r*Math.sin(k*Math.PI/n))
    add(cap(a,j,-1),cap(a,j+1,-1));add(cap(b,j,1),cap(b,j+1,1))
   }
  }
 }
 return line
}


// Keep the observations independent of foundation eligibility. Nothing here
// assumes which resources a server has already removed or permits clearing.
const localCache=new WeakMap()
function nearby(profile,b){
 let index=localCache.get(profile)
 const m=v=>Math.floor(v/450)
 if(!index){
  const bins=new Map(),huge=[]
  for(const row of profile.rows){
   if(!row.known)continue
   const [x,y,,u,v]=row.box
   if((m(u)-m(x)+1)*(m(v)-m(y)+1)>256){huge.push(row);continue}
   for(let i=m(x);i<=m(u);i++)for(let j=m(y);j<=m(v);j++){
    const h=hash(i,j)
    if(!bins.has(h))bins.set(h,[])
    bins.get(h).push(row)
   }
  }
  localCache.set(profile,index={bins,huge})
 }
 const [x,y,,u,v]=b
 if((m(u)-m(x)+1)*(m(v)-m(y)+1)>256)return profile.rows
 const found=new Set(index.huge)
 for(let i=m(x);i<=m(u);i++)for(let j=m(y);j<=m(v);j++){
  const list=index.bins.get(hash(i,j))
  if(list)for(const row of list)found.add(row)
 }
 return found
}

export function worldBox(profile,site){
 const {xy}=projected(site),[x,y,z,u,v,w]=profile.bounds
 const b=pointBounds([[x,y],[x,v],[u,y],[u,v]].flatMap(a=>[...xy(...a),z+site.z]))
 b[5]=w+site.z
 return b
}
export function scanInstances(profile,field,site){
 const {instances}=field
 if(!instances||!profile.rows.length)return null
 const world=worldBox(profile,site)
 const ids=instances.query(world),hits=[],affected=new Set()
 let tested=0,truncated=false
 const cap=120000
 outer:for(const id of ids){
  const ob=instanceShape(instances.get(id),site)
  if(!ob)continue
  const indices=new Set(),approximate=new Set()
  for(const part of ob.parts){
   if(!overlaps(profile.bounds,part.b))continue
   for(const row of nearby(profile,part.b)){
    if(!row.known||indices.has(row.i)||!overlaps(row.box,part.b))continue
    const body=structureBody(profile.catalog,profile.entries[row.i])
    if(!body)continue
    for(const shape of body.parts){
     if(++tested>cap){truncated=true;break outer}
     if(!overlaps(shape.b,part.b))continue
     if(part.hit?part.hit(shape):intersectConvex(shape,part)){
      if(ob.model.approx||body.model.envelope||body.model.kind==='probe')approximate.add(row.i)
      else indices.add(row.i)
      affected.add(row.i)
      break
     }
    }
   }
  }
  for(const i of indices)approximate.delete(i)
  if(indices.size||approximate.size)hits.push({...ob,indices:[...indices].sort((a,b)=>a-b),approximate:[...approximate].sort((a,b)=>a-b),
   ground:!!(ob.mask&1)})
 }
 const ground=hits.filter(v=>v.ground).length,exact=hits.filter(v=>!v.ground&&v.indices.length).length
 return {ids:ids.length,tested,hits,exact,ground,approx:hits.length-exact-ground,affected,truncated}
}
export function instanceCSV(observed){
 const data=[['场景实例索引','模型','碰撞配置','依据','世界X','世界Y','世界Z','碰撞形相交构件','外框待核构件']]
 for(const v of observed.hits){
  const src=v.model.approx?'缓存外框':Array.from(new Set(v.model.kinds)).join(' / ')
  data.push([v.i,v.model.name,v.profile,src,...Array.from(v.m.subarray(9,12),k=>k.toFixed(3)),v.indices.join(' '),v.approximate.join(' ')])
 }
 if(observed.truncated)data.push(['本轮超过检测上限，清单不完整','','','','','','','',''])
 return '\ufeff'+data.map(r=>r.join(',')).join('\r\n')
}
