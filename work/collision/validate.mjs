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
const files=fs.readdirSync(path.dirname(dir)).filter(k=>/^template-.*\.json$/.test(k));
const samples=files.map(k=>parseTemplate(fs.readFileSync(path.join(dir,'..',k),'utf8')));
const tag=e=>C.classes[e.structure]?.tag||'unknown';

import assert from 'node:assert/strict';
const base=process.env.ARK_TEMPLATE_DIR ||
  'C:/Program Files (x86)/Steam/steamapps/common/ARK Survival Ascended/ShooterGame/Saved/StructureTemplates';
const shape=t=>JSON.stringify(t.entries.map(e=>[e.structure,...['x','y','z'].map(k=>e.loc[k].toFixed(2)),...['pitch','yaw','roll'].map(k=>e.rot[k].toFixed(2)),!!e.bIsFlipped]).sort());
const seen=new Set(samples.map(stringifyTemplate)),seenShapes=new Set(samples.map(shape));
const novel=[];
if(fs.existsSync(base))for(const name of fs.readdirSync(base).filter(k=>k.toLowerCase().endsWith('.template'))){
  const t=parseBinary(fs.readFileSync(path.join(base,name))),s=stringifyTemplate(t),locs=shape(t);
  if(!seen.has(s)&&!seenShapes.has(locs))novel.push(t);
  seen.add(s);seenShapes.add(locs);
}
const aggregate=(items)=>{
 let output={files:items.length,entries:0,known:0,checkedComponents:0,checkedMeshes:0,probes:0,unknown:0,truncated:0,broad:0,raw:0,joinsExcluded:0,overlap:0,possible:0,duplicateDetected:0,farClear:0,parity:0,classes:0};
 let examples={},sets=new Set();
 for (const t of items){
  const rows=t.entries, initial=stringifyTemplate(t);
  const r=checkCollisions(C,rows);
  output.entries+=rows.length;output.known+=r.checked;output.unknown+=r.unknown.length;
  output.truncated+=r.truncated;output.broad+=r.pairs;output.raw+=r.issues.length+r.skipped;
  output.joinsExcluded+=r.skipped;
  const expected=rows.map(()=>new Set);
  for(const x of r.issues){
    output[x.state]++;const key=[tag(rows[x.i]),tag(rows[x.j])].sort().join(' / ');
    examples[key]=(examples[key]??0)+1;
    expected[x.i].add(x.j);expected[x.j].add(x.i);
    assert.ok(Number.isFinite(x.depth)&&x.depth>0);
  }
  for(const [i,e] of rows.entries()){
    sets.add(e.structure);
    const wire=collisionWire(C,e);
    if(wire.kind==='unknown')continue;
    assert.ok(wire.positions.length>0&&wire.positions.length%6===0&&wire.positions.every(Number.isFinite));
    output[{component:'checkedComponents',mesh:'checkedMeshes',probe:'probes'}[wire.kind]]++;
    const duplicate={...e,loc:{...e.loc}}, displaced={...e,loc:{...e.loc,x:e.loc.x+1e6}};
    assert.equal(checkPlacement(C,[e],duplicate).issues.length,1);
    assert.equal(checkPlacement(C,[e],displaced).issues.length,0);
    output.duplicateDetected++;output.farClear++;
    if(i%7===0||expected[i].size){
      const scan=checkPlacement(C,rows,e,{index:i});
      assert.deepEqual(new Set(scan.issues.map(x=>x.j)),expected[i]);
      output.parity++;
    }
  }
  assert.equal(initial,stringifyTemplate(t));
 }
 output.classes=sets.size;
 return {...output,types:Object.fromEntries(Object.entries(examples).sort((a,b)=>b[1]-a[1]))};
};
const results={wikily:aggregate(samples),localDeduplicated:aggregate(novel)};
for(const [group,{types,...rest}] of Object.entries(results)){
  console.log(group,JSON.stringify(rest));console.log('Top contacts',Object.entries(types).slice(0,7));
}
fs.writeFileSync(path.join(dir,'results.json'),JSON.stringify(results,null,2)+'\n');

