import {solve} from '../snap/solve.js';
// UE-space collision preview. All distances are centimeters in actor coordinates.
// Static convex intersections are observations, not a verdict on server placement.
const EPS=.15, D=Math.PI/180, NONE={kind:'unknown',positions:[]};
const cache=new WeakMap();
function matrix(pitch,yaw,roll,flip=false) {
  const sx=flip?-1:1, sp=Math.sin(pitch*D),cp=Math.cos(pitch*D),sy=Math.sin(yaw*D),
    cy=Math.cos(yaw*D),sr=Math.sin(roll*D),cr=Math.cos(roll*D);
  return [sx*cp*cy,sr*sp*cy-cr*sy,-cr*sp*cy-sr*sy,
    sx*cp*sy,sr*sp*sy+cr*cy,-cr*sp*sy+sr*cy,sx*sp,-sr*cp,cr*cp];
}
function transform(v,m,x=0,y=0,z=0){
  const a=new Float64Array(v.length);
  for(let i=0;i<a.length;i+=3){
    const u=v[i],w=v[i+1],q=v[i+2];
    a[i]=u*m[0]+w*m[1]+q*m[2]+x;
    a[i+1]=u*m[3]+w*m[4]+q*m[5]+y;
    a[i+2]=u*m[6]+w*m[7]+q*m[8]+z;
  }
  return a;
}
function bounds(v){
  const b=[Infinity,Infinity,Infinity,-Infinity,-Infinity,-Infinity];
  for(let k=0;k<v.length;k+=3)for(let j=0;j<3;j++){
    const x=v[k+j];if(x<b[j])b[j]=x;if(x>b[j+3])b[j+3]=x;
  }
  return b;
}
function broad(a,b,epsilon=EPS){
  for(let j=0;j<3;j++)if(a[j+3]-b[j]<=epsilon||b[j+3]-a[j]<=epsilon)return false;
  return true;
}
function body(catalog,e){
  const db=catalog?.collision, model=db?.models[db.classes[e?.structure]];
  if(!model||!e?.loc)return null;
  const {x,y,z}=e.loc,{pitch=0,yaw=0,roll=0}=e.rot??{}, flip=!!e.bIsFlipped;
  if(![x,y,z,pitch,yaw,roll].every(Number.isFinite))return null;
  const prev=cache.get(e);
  if(prev&&prev.model===model&&x===prev.x&&y===prev.y&&z===prev.z&&pitch===prev.pitch&&yaw===prev.yaw&&roll===prev.roll&&flip===prev.flip&&prev.key===e.structure)return prev;
  const m=matrix(pitch,yaw,roll,flip),box=[Infinity,Infinity,Infinity,-Infinity,-Infinity,-Infinity];
  const parts=model.parts.map(h=>{
    const v=transform(h.v,m,x,y,z),b=bounds(v);
    for(let j=0;j<3;j++){box[j]=Math.min(box[j],b[j]);box[j+3]=Math.max(box[j+3],b[j+3]);}
    return {v,b,e:h.e,d:transform(h.d,m),n:transform(h.n,m)};
  });
  const cls=catalog.classes[e.structure]||{};
  const thing={catalog,x,y,z,pitch,yaw,roll,flip,model,box,parts,key:e.structure,tag:cls.tag??'',rules:cls.rules??{},entry:e};
  cache.set(e,thing);return thing;
}
export function collisionWire(catalog,entry){
  const b=body(catalog,entry);if(!b)return {...NONE,positions:[]};
  const positions=[];
  for(const h of b.parts)for(const i of h.e)positions.push(h.v[3*i],h.v[3*i+1],h.v[3*i+2]);
  return {positions,kind:b.model.kind,envelope:!!b.model.envelope};
}
// Complete separating-axis test for convex polyhedra, including skew edges.
function sat(a,b,epsilon=EPS){
  if(!broad(a.b,b.b,epsilon))return null;
  let depth=Infinity,fraction=1,core=Infinity;
  function axis(x,y,z){
    let norm=x*x+y*y+z*z;
    if(norm<1e-10)return true;
    norm=Math.sqrt(norm);
    let al=Infinity,ah=-Infinity,bl=Infinity,bh=-Infinity;
    for(let i=0;i<a.v.length;i+=3){
      const p=a.v[i]*x+a.v[i+1]*y+a.v[i+2]*z;
      if(p<al)al=p;if(p>ah)ah=p;
    }
    for(let i=0;i<b.v.length;i+=3){
      const p=b.v[i]*x+b.v[i+1]*y+b.v[i+2]*z;
      if(p<bl)bl=p;if(p>bh)bh=p;
    }
    const gap=Math.min(ah-bl,bh-al);
    if(gap<=epsilon*norm)return false;
    core=Math.min(core,(gap-.075*((ah-al)+(bh-bl)))/norm);
    depth=Math.min(depth,gap/norm);fraction=Math.min(fraction,gap/Math.min(ah-al,bh-bl));
    return true;
  }
  for(const n of [a.n,b.n])for(let i=0;i<n.length;i+=3)if(!axis(n[i],n[i+1],n[i+2]))return null;
  for(let i=0;i<a.d.length;i+=3)for(let j=0;j<b.d.length;j+=3){
    const u=a.d,w=b.d;
    if(!axis(u[i+1]*w[j+2]-u[i+2]*w[j+1],u[i+2]*w[j]-u[i]*w[j+2],u[i]*w[j+1]-u[i+1]*w[j]))return null;
  }
  return {depth,fraction,core};
}
function pair(a,b){
  let best=null;
  for(const u of a.parts)for(const v of b.parts){
    const hit=sat(u,v);
    if(hit&&(!best||hit.core>best.core))best=hit;
  }
  return best;
}
function attached(a,b){
 if(!a.catalog.snaps)return false;
 return solve(a.catalog,b.entry,a.key,a.entry.loc,a.yaw).some(o=>Math.hypot(o.loc.x-a.x,o.loc.y-a.y,o.loc.z-a.z)<1.1&&['pitch','yaw','roll'].every(k=>Math.abs(((o.rot[k]-a[k])%360+540)%360-180)<.25));
}
const angleGap=(a,b)=>Math.abs(((a-b)%360+540)%360-180);
function tagged(a,b){
  const tags=a.rules.EncroachmentCheckIgnoreStructureTypeTags;
  return tags?.some(t=>t&&t!=='None'&&(t===b.tag||b.rules.SecondaryStructureTags?.includes(t)));
}
function classify(a,b,hit){
  const similar=a.model===b.model||a.tag===b.tag&&a.tag!=='None';
  const aligned=similar&&angleGap(a.pitch,b.pitch)<.25&&angleGap(a.roll,b.roll)<.25&&angleGap(a.yaw,b.yaw)<.25;
  const exact=aligned&&Math.hypot(a.x-b.x,a.y-b.y,a.z-b.z)<.25;
  const probe=a.model.kind==='probe'||b.model.kind==='probe';
  const approx=probe||a.model.envelope||b.model.envelope;
  if(exact)return {state:approx?'possible':'overlap',reason:probe?'相同位置的放置探针相交':'同类构件重叠在同一位置'};
  if(tagged(a,b)||tagged(b,a)||[a,b].some(x=>x.rules.bDisableEncroachmentCheck===true))return null;
  const wallOrGate=x=>/^(Wall|GateFrame|Ceiling_Doorway)/.test(x.tag);
  if([a,b].some(x=>x.rules.bUsePlacementCollisionCheck===false)&&(wallOrGate(a)||wallOrGate(b)))return null;
  // Interlocking walls, pillars, ceilings and sloped roofs have intentionally
  // intersecting simple hulls. Classify the size of a contact in both shapes,
  // not just a single world-axis depth. Near-aligned same-family panels use
  // the smaller join tolerance so a partly overlapping row remains visible.
  const partial=aligned&&hit.depth>2&&hit.fraction>.02||similar&&hit.core>10&&hit.fraction>.20;
  if(!partial&&(hit.core<.5||hit.fraction<.8))return null;
  if(attached(a,b)||attached(b,a))return null;
  if(probe)return {state:'possible',reason:'放置探针与邻件相交，缺少完整碰撞体'};
  if(approx)return {state:'possible',reason:'球体或胶囊体的近似外包盒相交'};
  const support=[a,b].some(x=>/^Pillar/.test(x.tag))&&!similar;
  if(support)return {state:'possible',reason:'支柱深入其他构件，请确认是否有意穿插'};
  if([a,b].some(x=>x.rules.bAdjustPlacementIfCollide||x.rules.bUsePlacementCollisionCheck===false||x.rules.bDontCheckSnapsForObstruction))
    return {state:'possible',reason:'碰撞体有交集，构件含特殊放置规则'};
  if(similar||hit.fraction>.92&&hit.core>=5)return {state:'overlap',reason:'静态碰撞体内部重叠'};
  return {state:'possible',reason:'静态碰撞体交叠，需核对吸附关系'};
}
function start(){return {issues:[],unknown:[],checked:0,pairs:0,skipped:0,truncated:false};}
function check(out,a,b,i,j,opts){
  if(!broad(a.box,b.box))return;
  out.pairs++;
  const hit=pair(a,b);if(!hit)return;
  const thing=classify(a,b,hit);
  if(!thing&&!opts.raw){out.skipped++;return;}
  out.issues.push({i,j,depth:Math.round(hit.depth*100)/100,...thing,...(opts.raw?{fraction:hit.fraction,core:hit.core}:null)});
}
export function checkPlacement(catalog,entries,source,options={}){
  const out=start(),i=options.index??-1,a=body(catalog,source);
  if(!a){out.unknown.push(i);return out;}
  out.checked++;
  for(let j=0;j<entries.length;j++){
    if(j===i)continue;
    const b=body(catalog,entries[j]);if(!b){out.unknown.push(j);continue;}
    out.checked++;check(out,a,b,i,j,options);
  }
  return out;
}
export function checkCollisions(catalog,entries,options={}){
  const out=start(),sweep=[];
  for(let i=0;i<entries.length;i++){
    const a=body(catalog,entries[i]);if(!a){out.unknown.push(i);continue;}
    out.checked++;sweep.push({a,i});
  }
  sweep.sort((u,v)=>u.a.box[0]-v.a.box[0]||u.i-v.i);
  let work=0;
  for(let k=0;k<sweep.length;k++){
    const {a,i}=sweep[k];
    for(let h=k+1;h<sweep.length;h++){
      const {a:b,i:j}=sweep[h];if(b.box[0]>=a.box[3]-EPS)break;
      if(++work>12000000||out.pairs>300000||out.issues.length>=50000){out.truncated=true;return out;}
      if(i>j)check(out,a,b,i,j,options);else check(out,b,a,j,i,options);
    }
  }
  return out;
}


// Terrain objects have no ARK structure snap relationships. Reuse the raw
// convex hull cache and separating-axis narrow phase without seam exemptions.
export {body as structureBody, sat as intersectConvex, bounds as pointBounds, matrix as ueMatrix, transform as rotatePoints}
