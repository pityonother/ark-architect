import {checkPlacement,checkCollisions,collisionWire} from './collision.js';
import fs from 'node:fs';
import {fileURLToPath} from 'node:url';
import {parseBinary} from '../exchange/native.js';
import {parseTemplate,stringifyTemplate} from '../exchange/exchange.js';
import path from 'node:path';
const dir=path.dirname(fileURLToPath(import.meta.url));
const read=k=>JSON.parse(fs.readFileSync(path.join(dir,k)));
const C=read('../snap/catalog.json');
C.collision=read('shapes.json');

import {bundled} from '../order/fixtures.mjs';
import assert from 'node:assert/strict';
const records=bundled();
const examples={}, missing=new Map;
const total={files:0,entries:0,checked:0,unknown:0,pairs:0,raw:0,skipped:0,overlap:0,possible:0,truncated:0};
const pairLabel=(x,t)=>[t.entries[x.i],t.entries[x.j]].map(e=>e.structure.split('.').pop()).sort().join('/');
const result={total,samples:[],types:{}};
for(const [idx,t] of records.entries()){
 const r=checkCollisions(C,t.entries,{raw:true});
 const stats={entries:t.entries.length,checked:r.checked,unknown:r.unknown.length,pairs:r.pairs,raw:r.issues.length,skipped:0,overlap:0,possible:0,truncated:Number(r.truncated)};
 for(const i of r.unknown){
  const k=t.entries[i].structure;
  missing.set(k, (missing.get(k)||0)+1);
 }
 for(const x of r.issues){
   if(!x.state){stats.skipped++;continue;}
   stats[x.state]++;
   const name=x.state+' '+pairLabel(x,t);
   const data=examples[name]??={count:0,example:{template:idx,i:x.i,j:x.j,depth:x.depth}};
   data.count++;
   const entry=t.entries[x.i];
   assert.ok(checkPlacement(C,t.entries,entry,{index:x.i}).issues.some(q=>q.j===x.j&&q.state===x.state));
 }
 assert.equal(stats.checked+stats.unknown,stats.entries);
 assert.equal(stats.skipped+stats.possible+stats.overlap,stats.raw);
 result.samples.push(stats);total.files++;
 for(const k in stats)total[k]+=stats[k];
}
result.types=Object.fromEntries(Object.entries(examples).sort((a,b)=>b[1].count-a[1].count));
result.missing=Object.fromEntries(missing);
console.log(total);
console.log([...missing].map(([k,n])=>[k.split('.').at(-1),n]).slice(0,16));
console.log(Object.entries(result.types).slice(0,3));
fs.writeFileSync(path.join(dir,'bundled-results.json'),JSON.stringify(result,null,2)+'\n');

