/** Read-only template checks. Do not persist personal template paths or content. */
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import assert from 'node:assert/strict';
import {parseTemplate,stringifyTemplate} from '../exchange/exchange.js';
import {parseBinary} from '../exchange/native.js';
import {auditSupport} from './support.js';
const work=fileURLToPath(new URL('../',import.meta.url));
const cat=JSON.parse(fs.readFileSync(path.join(work,'snap/catalog.json')));
const local=process.env.ARK_TEMPLATE_DIR ||
  'C:/Program Files (x86)/Steam/steamapps/common/ARK Survival Ascended/ShooterGame/Saved/StructureTemplates';
const seen=new Set(),shapes=new Set();
const shape=t=>JSON.stringify(t.entries.map(e=>[e.structure,...['x','y','z'].map(k=>e.loc[k].toFixed(2)),
  ...['pitch','yaw','roll'].map(k=>e.rot[k].toFixed(2)),!!e.bIsFlipped]).sort());
const counts=()=>({files:0,entries:0,foundation:0,pillar:0,linked:0,conditional:0,overhang:0,exempt:0,unknown:0,reasons:{}});
const summary={wikily:counts(),localUnique:counts(),duplicatesSkipped:0};
async function add(t,group){
  const text=stringifyTemplate(t),body=shape(t);
  if(seen.has(text)||shapes.has(body)){summary.duplicatesSkipped++;return;}
  seen.add(text);shapes.add(body);
  const {entries}=t, source=JSON.stringify(entries);
  const rows=await auditSupport(cat,entries);
  assert.equal(JSON.stringify(entries),source);
  assert.equal(rows.length,entries.length);
  group.files++;
  for(const [i,r] of rows.entries()) {
    assert.equal(r.index,i);
    assert.ok(Object.hasOwn(group,r.state));
    assert.equal(r.grounded,null);
    if(r.state==='linked'||r.state==='overhang'){
      assert.equal(r.chain.at(0),i);
      assert.equal(r.chain.at(-1),r.foundation);
      assert.equal(r.distance<r.limit,r.state==='linked');
    }
    const reason=r.reasons[0]||'unknown';
    group.reasons[reason]=(group.reasons[reason]??0)+1;
    group.entries++;
    group[r.state]++;
  }
}
for(const f of fs.readdirSync(work).filter(f=>/^template-.+\.json$/.test(f)))
  await add(parseTemplate(fs.readFileSync(path.join(work,f),'utf8')),summary.wikily);
for(const f of fs.readdirSync(local).filter(f=>/\.template$/i.test(f)))
  await add(parseBinary(fs.readFileSync(path.join(local,f))),summary.localUnique);
const report=JSON.stringify(summary,null,2);
console.log(report);
fs.writeFileSync(new URL('./summary.json',import.meta.url),report+'\n');
