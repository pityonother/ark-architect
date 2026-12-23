import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {solve} from './solve.js';

const dir=path.dirname(fileURLToPath(import.meta.url));
const catalog=JSON.parse(fs.readFileSync(path.join(dir, 'catalog.json')));
const byName=Object.fromEntries(Object.keys(catalog.classes).map(k=>[k.split('.')[1].slice(0,-2),k]));
const vec=(x=0,y=0,z=0)=>({x,y,z});
const key=k=>byName[k];
function snap(a,b,cursor,yaw=0) {
  return solve(catalog,{structure:key(a),loc:vec(),rot:{yaw}},key(b),cursor);
}
const f='Floor_Metal',w='Wall_Metal',c='Ceiling_Metal',q='StructureBP_Wall_Half_Metal',
  t='BP_TriFoundation_Tek',b='Beam_Metal',tc='BP_TriCeiling_Tek';
assert.equal(snap(f,w).length,4);
assert.deepEqual(snap(f,w,vec(150,0,50))[0].loc,vec(150,0,200));
assert.deepEqual(snap(f,w,vec(0,150,50))[0].loc,vec(0,150,200));
assert.equal(snap(f,w,vec(0,150,50))[0].rot.yaw,90);
assert.equal(snap(f,w,vec(0,150,50),90)[0].rot.yaw,90);
assert.deepEqual(snap(f,q,vec(150,-75,50))[0].loc,vec(150,-75,125));
assert.equal(snap(f,q).length,8);
assert.deepEqual(snap(c,b,vec(150,75))[0].loc,vec(225,75));
assert.equal(snap(w,w).length,4);
assert.deepEqual(snap(w,w,vec(0,0,150))[0].loc,vec(0,0,300));
assert.ok(snap(w,c).some(v=>v.loc.x===-150 && v.loc.y===0 && v.loc.z===150));
assert.equal(snap(f,f).filter(v=>v.loc.z===0).length,4);
assert.deepEqual(snap(f,f,vec(0,-150,50))[0].loc,vec(0,-300));
assert.equal(snap(tc,tc).length,3);
assert.equal(snap(t,t).filter(v=>v.loc.z===0).length,3);
assert.equal(snap(t,w).length,3);
assert.deepEqual(snap(t,w,vec(0,75,50))[0].loc,vec(0,75,200));
assert.equal(snap(t,w,vec(0,75,50))[0].rot.yaw,60);
assert.ok(Math.abs(snap(f,t,vec(150,0,50))[0].loc.x-279.903)<1e-4);
assert.equal(snap('Doorframe_Metal','Door_Metal').length,2);
assert.equal(snap(w,'Door_Metal').length,0);
assert.equal(snap(f,'Door_Metal').length,0);
assert.equal(snap('missing',w).length,0);
assert.equal(snap(w,'missing').length,0);
console.log('Basic placement tests passed');

// For each imported part, look for at least one OTHER part that can generate its
// observed transform. We do not know original parents or placement order.
const input = path.dirname(dir);
const dist=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y,a.z-b.z);
const dYaw=(a,b)=>Math.abs(((a-b)%360+540)%360-180);
const tag=s=>catalog.classes[s].tag;
for(const name of fs.readdirSync(input).filter(f=>/^template-.*\.json$/.test(f))) {
  const entries=JSON.parse(fs.readFileSync(path.join(input,name))).entries;
  let hits=0,yawHits=0;
  const unmatched={};
  for (const item of entries) {
    const near=entries.filter(e=>e!==item && dist(e.loc,item.loc)<500)
      .sort((a,b)=>dist(a.loc,item.loc)-dist(b.loc,item.loc));
    let pos=false,rot=false;
    for (const e of near) {
      const options=solve(catalog,e,item.structure,item.loc,item.rot.yaw);
      for(const v of options) {
        if(dist(v.loc,item.loc)>1)continue;
        pos=true;
        if(dYaw(v.rot.yaw,item.rot.yaw)<0.25 && dYaw(v.rot.pitch,item.rot.pitch)<0.25 &&
          dYaw(v.rot.roll,item.rot.roll)<0.25){ rot=true;break; }
      }
      if(rot)break;
    }
    hits+=Number(pos);yawHits+=Number(rot);
    if(!pos)unmatched[tag(item.structure)]=(unmatched[tag(item.structure)]||0)+1;
  }
  console.log(name, {entries:entries.length,position:hits,positionAndRotation:yawHits,unmatched});
}
