/** Aggregate only. Never changes source templates. Run after rule development. */
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {audit} from './audit.js';
import {inspectPlacement} from './diagnostics.js';
import {parseBinary} from '../exchange/native.js';
import {parseTemplate,stringifyTemplate} from '../exchange/exchange.js';
const dir=path.dirname(fileURLToPath(import.meta.url));
const base=process.env.ARK_TEMPLATE_DIR ||
  'C:/Program Files (x86)/Steam/steamapps/common/ARK Survival Ascended/ShooterGame/Saved/StructureTemplates';
const read=k=>JSON.parse(fs.readFileSync(path.join(dir,k)));
const c=read('catalog.json');
const seen=new Set();
const groups={wikily:[], local:[], novel:[]};
const seenShapes=new Set();
const shape=t=>JSON.stringify(t.entries.map(e=>[e.structure,...['x','y','z'].map(k=>e.loc[k].toFixed(2)),...['pitch','yaw','roll'].map(k=>e.rot[k].toFixed(2)),!!e.bIsFlipped]).sort());
const totals=()=>({files:0,entries:0,known:0,sockets:0,exact:0,angle:0,none:0,unknown:0,flipped:0,overrides:0,
  diag_matched:0,diag_free:0,diag_review:0,diag_conflict:0,diag_unknown:0});
async function measure(t) {
  const rows=await audit(c,t.entries);
  const x=totals();x.files=1; x.overrides=t.snapOverrides?.length??0;
  for(const [i,e] of t.entries.entries()){
    x.entries++;
    if(e.bIsFlipped)x.flipped++;
    const cls=c.classes[e.structure];
    if(cls)x.known++;
    if(c.snaps[cls?.snaps]?.length)x.sockets++;
    x[rows[i].state]++;
    const inspection=inspectPlacement(c,t.entries,e,{index:i,auditRow:rows[i]});
    x['diag_'+inspection.state]++;
  }
  return x;
}
for(const k of fs.readdirSync(path.dirname(dir)).filter(k=>/^template-.*\.json$/.test(k))){
  const t=parseTemplate(fs.readFileSync(path.join(dir,'..',k),'utf8'));
  groups.wikily.push(await measure(t)); seen.add(stringifyTemplate(t));seenShapes.add(shape(t));
}
if(fs.existsSync(base)){
  for(const k of fs.readdirSync(base).filter(k=>k.toLowerCase().endsWith('.template'))){
    const t=parseBinary(fs.readFileSync(path.join(base,k)));
    const x=await measure(t);
    groups.local.push(x);
    const s=stringifyTemplate(t);
    const locs=shape(t);
    if(!seen.has(s)&&!seenShapes.has(locs))groups.novel.push(x);
    seen.add(s);seenShapes.add(locs);
  }
}
for(const [group,rows] of Object.entries(groups)) {
  const summary=totals();
  for (const x of rows) for (const k in summary) summary[k]+=x[k];
  console.log(group,summary);
}
