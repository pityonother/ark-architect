import assert from 'node:assert/strict';
import fs from 'node:fs';
import {room} from './room.js';
import {solve} from './solve.js';
import {audit} from './audit.js';
import {checkTemplate,stringifyTemplate,parseTemplate} from '../exchange/exchange.js';

const json = p => JSON.parse(fs.readFileSync(new URL(p,import.meta.url)));
const c = json('./catalog.json'), keys = new Set(Object.keys(c.classes));
const mesh = json('../mesh/meshes.json');
const tag = e => c.classes[e.structure].tag;
const dist = (a,b) => Math.hypot(a.x-b.x,a.y-b.y,a.z-b.z);
const starter = json('./starter.json');
assert.deepEqual(room(c,{}),starter);
assert.throws(()=>room(c,{tier:'虚构'}),RangeError);
assert.throws(()=>room(c,{height:7}),RangeError);
assert.throws(()=>room(c,{depth:0}),RangeError);
assert.throws(()=>room(c,{width:21}),RangeError);
assert.throws(()=>room(c,{width:3.5}),RangeError);

let count=0,total=0;
for (const tier of ['泰克','金属','石制','木制']) {
  for (const [width,depth,height,glass,roof] of [
    [3,3,2,true,true], [20,20,2,true,true], [20,20,6,true,true],
    [3,3,1,false,false], [1,1,1,true,true], [20,1,1,false,true],
    [1,20,6,true,false], [2,2,3,false,true], [4,9,4,true,true],
  ]) {
    const t=room(c,{width,depth,height,tier,glass,roof}), entries=t.entries;
    assert.deepEqual(checkTemplate(t,keys),{errors:[],warnings:[]});
    assert.deepEqual(parseTemplate(stringifyTemplate(t)),t);
    assert.equal(entries.length, width*depth*(roof ? 2 : 1) + 2*(width+depth)*height + 1);
    const floors=entries.filter(e=>tag(e)==='Floor_Square');
    assert.equal(floors.length,width*depth);
    assert.equal(floors.filter(e=>e.loc.z!==0).length,0);
    for (const k of ['x','y']) assert.equal(floors.reduce((n,e)=>n+e.loc[k],0),0);
    assert.equal(entries.filter(e=>tag(e)==='Ceiling_Square').length,roof?width*depth:0);
    assert.equal(entries.filter(e=>tag(e)==='Door_Short').length,1);
    assert.equal(entries.filter(e=>tag(e)==='Wall_Doorway_Short').length,1);
    const door=entries.find(e=>tag(e)==='Door_Short');
    assert.equal(door.loc.y,depth*150);
    assert.deepEqual(door.loc,entries.find(e=>tag(e)==='Wall_Doorway_Short').loc);
    assert.equal(entries.some(e=>c.classes[e.structure].material==='温室'),glass);
    assert.ok(entries.every(e=>mesh[e.structure]?.vertices>0 && mesh[e.structure]?.indices>0));
    assert.equal(new Set(entries.map(e=>JSON.stringify([e.structure,e.loc]))).size,entries.length);
    // Check every piece against earlier pieces only, independently of the generator.
    for (let i=1;i<entries.length;i++) {
      const e=entries[i];
      const ok=entries.slice(0,i).reverse().some(parent=>{
        if (dist(parent.loc,e.loc)>350) return false;
        return solve(c,parent,e.structure,e.loc,e.rot.yaw).some(v=>
          dist(v.loc,e.loc)<0.001 && Math.abs(v.rot.yaw-e.rot.yaw)<0.001);
      });
      assert.ok(ok, 'Missing previous parent for '+t.name+' #'+i);
    }
    const result=await audit(c,entries);
    assert.ok(result.every(row=>row.state==='exact'));
    count++;
    total+=entries.length;
    console.log(tier, width,depth,height,glass,roof,entries.length,'OK');
  }
}
console.log('Room checks passed',count,total);
