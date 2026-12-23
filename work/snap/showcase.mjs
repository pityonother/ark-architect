/** Generate the editor's original showcase from the installed DevKit socket catalog.
 * Run with Node. Every proposed transform except the first foundation must be
 * obtained from a previous component through solve(), even for angled walls.
 */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {solve} from './solve.js';
import {audit} from './audit.js';
import {inspectPlacement} from './diagnostics.js';
import {newTemplate,makeEntry,checkTemplate,stringifyTemplate,parseTemplate} from '../exchange/exchange.js';

const json = name=>JSON.parse(fs.readFileSync(new URL(name,import.meta.url)));
const catalog=json('./catalog.json'), meshes=json('../mesh/meshes.json');
const ids=Object.fromEntries(Object.keys(catalog.classes).map(s=>[s.split('.')[1].slice(0,-2),s]));
const t=newTemplate('棱光庭院');
t.description='11×7 格泰克玻璃别墅。正面双宽楼梯通往二层露台，玻璃中庭与悬挑主楼之间设有观景廊。建议选择平地试建。';
const {entries}=t;
const F='Floor_Tek', W='Wall_Tek', G='Greenhouse_Wall', C='Ceiling_Tek', S='Greenhouse_Ceiling';
const P='Pillar_Tek', R='Railing_Tek', D='BP_DoubleDoorframe_Tek', H='BP_DoubleDoor_Tek';
const T='BP_Ramp_Tek', L='Greenhouse_Roof';
const sockets=k=>catalog.snaps[catalog.classes[ids[k]].snaps];
const edge=sockets(F).find(p=>p.to&&p.name==='TO Front Middle').p;
const step=2*edge[0], rise=2*sockets(W).find(p=>p.to&&p.name==='TO Top Middle').p[2];
const loc=(x,y,z)=>({x:x*step,y:y*step,z:z===null?0:edge[2]+rise*z});
const dist=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y,a.z-b.z);
const delta=(a,b)=>Math.abs(((a-b)%360+540)%360-180);
const matches=(v,at,yaw)=>dist(v.loc,at)<.001 && delta(v.rot.yaw,yaw)<.001 &&
                          Math.abs(v.rot.pitch)<.001 && Math.abs(v.rot.roll)<.001;
const parents=[];
function add(key,x,y,z,yaw=0) {
  const at=loc(x,y,z), cls=ids[key];
  assert.ok(meshes[cls]?.vertices && meshes[cls].indices && catalog.classes[cls].item,key);
  if (!entries.length) {
    assert.equal(key,F);
    entries.push(makeEntry(cls,at));
    parents.push(-1);
    return;
  }
  const nearby=entries.map((e,i)=>({e,i,d:dist(at,e.loc)})).filter(o=>o.d<=step*1.5);
  nearby.sort((a,b)=>a.d-b.d||a.i-b.i);
  for (const {e,i} of nearby) {
    const best=solve(catalog,e,cls,at,yaw).find(v=>matches(v,at,yaw));
    if (!best) continue;
    entries.push(makeEntry(cls,best.loc,best.rot));
    parents.push(i);
    return;
  }
  throw Error('No socket from an earlier part for '+[key,x,y,z,yaw].join(' '));
}
function wall(key,x,y,level,yaw) {
  add(key,x,y,level+.5,yaw);
  if (key===D) add(H,x,y,level+.5,yaw);
}
const rail=(x,y,level,yaw)=>add(R,x,y,level+50/rise,yaw);
const column=(x,y,level,height)=>{for(let h=0;h<height;h++) add(P,x,y,level+h+.5)};
const line=(a,b,visit)=>{for(let i=a;i<=b;i++)visit(i)};
const grid=(a,b,c,d,visit)=>line(c,d,y=>line(a,b,x=>visit(x,y)));

// Full plinth, grown radially from the middle. The front faces +Y.
const cells=[];
grid(-5,5,-3,3,(x,y)=>cells.push([x,y]));
cells.sort(([x,y],[a,b])=>Math.abs(x)+Math.abs(y)-Math.abs(a)-Math.abs(b));
for(const [x,y] of cells) add(F,x,y,null);

// Both wings share a single ground-level interior, with recessed entries.
for(let h=0;h<2;h++) {
  line(-5,4,x=>wall(x===-5||x===4||x===0||(!h&&x>-2)?W:G,x,-3.5,h,-90));
  line(-3,2,y=>wall(y===-3||y===1&&h===0?W:G,-5.5,y,h,-180));
  line(-3,1,y=>wall(y===-3||y===0?W:G,4.5,y,h,0));
  line(-5,-2,x=>wall(!h&&x===-3?D:G,x,2.5,h,90));
  line(1,2,y=>wall(G,-1.5,y,h,0));
  line(-1,0,x=>wall(W,x,.5,h,90));
  wall(W,.5,1,h,-180);
  line(1,4,x=>wall(!h&&x===2?D:x===1||x===4?W:G,x,1.5,h,90));
}
for (const y of [-3.5,-.5,2.5]) column(5.5,y,0,2);
for (const x of [.5,3.5]) column(x,2.5,0,2);

// An open-air, double-width stair ascends two levels to a recessed landing.
for (const x of [-1,0]) for (const h of [0,1]) add(T,x,3-h,h+.5,-90);
for (const h of [0,1]) {
  add('StructureBP_Railing_Sloped_Right_Tek',-1.5,3-h,h+.5+50/rise,-180);
  add('StructureBP_Railing_Sloped_Tek',.5,3-h,h+.5+50/rise,0);
}
// A perimeter gallery runs along the main wing. Leave the stairs unroofed.
grid(-1,5,-3,2,(i,y)=>{
  const x=4-i;
  if (y===2 && x<=0) return;
  add(C,x,y,2);
});
line(-1,0,x=>rail(x,-3.5,2,-90));
line(1,5,x=>rail(x,2.5,2,90));
line(1,2,y=>rail(5.5,y,2,0));
// Keep the stair's sloped rail at (.5,2), avoiding the overlapping flat rail.
// Low terrace edging leaves an unobstructed approach to both ground doors.
line(-5,-4,x=>rail(x,3.5,0,90));
line(3,5,x=>rail(x,3.5,0,90));
line(-2,3,y=>rail(5.5,y,0,0));
rail(-5.5,3,0,-180);
rail(5,-3.5,0,-90);

// The three-storey glass atrium has a ridge skylight with two sloping sides.
line(-3,2,i=>{
  const y=-1-i;
  wall(G,-5.5,y,2,-180);
  wall(G,-1.5,y,2,0);
});
for (const s of [-1,1]) {
  const y=s===1?2.5:-3.5;
  line(-5,-2,x=>wall(G,x,y,2,s*90));
  for (const x of [-4,-3]) wall(G,x,y,3,s*90);
  for (const x of [-5,-2]) {
    const left=(x===-5)===(s===1);
    add('Greenhouse_Sloped_Wall_'+(left?'Left':'Right'),x+(x===-5?.25:-.25),y,3.5,s*90);
    // Both quarter sockets pass the GEOMETRIC check. The visual centre has
    // a +/- 75 cm offset, so also align the actual sloping end panel to its bay.
    const placed=entries.at(-1), bounds=meshes[placed.structure].bounds;
    const centreX=placed.loc.x-s*(bounds[1]+bounds[4])/2;
    assert.ok(Math.abs(centreX-x*step)<2,'Gable glass shifted off its wall');
  }
}
line(-3,2,y=>{
  add(L,-5,y,3.5,0);
  add(L,-2,y,3.5,-180);
  add(y===-3||y===2?C:S,-4,y,4);
  add(y===-3||y===2?C:S,-3,y,4);
});

// Offset penthouse, deep shade over the terrace and a glazed roof lantern.
for (let h=2;h<=3;h++) {
  line(1,5,x=>{
    wall(x===1||x>=4?W:G,x,-3.5,h,-90);
    wall(x===2&&h===2?D:x===5?W:G,x,.5,h,90);
  });
  line(-3,0,y=>{
    wall(y===-3?W:h===2&&y===-1?D:G,.5,y,h,-180);
    wall(y===0||y===-3?W:G,5.5,y,h,0);
  });
}
column(.5,1.5,2,2);
column(5.5,1.5,2,2);
grid(0,5,-3,1,(i,y)=>{
  const x=5-i;
  add(x>=2&&x<=4&&y>=-2&&y<=-1?S:C,x,y,4);
});

// Verify the final exchange object from scratch, including a causal parent
// witness for each part. Pairwise checks on a finished house alone miss cycles.
assert.deepEqual(checkTemplate(t,new Set(Object.keys(catalog.classes))),{errors:[],warnings:[]});
const encoded=stringifyTemplate(t);
assert.deepEqual(parseTemplate(encoded),t);
const rows=await audit(catalog,entries);
for (const [i,e] of entries.entries()) {
  if (i) {
    assert.ok(parents[i]>=0&&parents[i]<i);
    const earlier=entries[parents[i]];
    assert.ok(solve(catalog,earlier,e.structure,e.loc,e.rot.yaw).some(v=>matches(v,e.loc,e.rot.yaw)));
  }
  assert.equal(rows[i].state,'exact');
  const report=inspectPlacement(catalog,entries,e,{index:i,auditRow:rows[i]});
  assert.equal(report.state,'matched',i+' '+e.structure+' '+report.summary);
}
fs.writeFileSync(new URL('./showcase.json',import.meta.url),encoded);
console.log(t.name,entries.length,'entries,',new Set(entries.map(e=>e.structure)).size,'classes,',
            parents.length-1,'verified preceding attachments, all matched.');
