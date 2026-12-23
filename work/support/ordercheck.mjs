/** Compare file order and editor order independently of the editor's
 * progression routines. Only aggregate data are written. */
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import assert from 'node:assert/strict';
import {parseTemplate,stringifyTemplate} from '../exchange/exchange.js';
import {parseBinary} from '../exchange/native.js';
import {auditSupport} from './support.js';
import {sortedIndices} from '../order/plan.js';

const work=fileURLToPath(new URL('../',import.meta.url));
const cat=JSON.parse(fs.readFileSync(path.join(work,'snap/catalog.json')));
const local=process.env.ARK_TEMPLATE_DIR ||
  'C:/Program Files (x86)/Steam/steamapps/common/ARK Survival Ascended/ShooterGame/Saved/StructureTemplates';
const seen=new Set(),shapes=new Set();
const shape=t=>JSON.stringify(t.entries.map(e=>[e.structure,...['x','y','z'].map(k=>e.loc[k].toFixed(2)),
  ...['pitch','yaw','roll'].map(k=>e.rot[k].toFixed(2)),!!e.bIsFlipped]).sort());
const batchSize=5;
const kinds=['all','foundation','pillar','fenceOnly','required','optional','unknown'];
const stats=()=>({total:0,priorBatch:0,sameEarlier:0,sameLater:0,laterBatch:0,noParent:0,
  earlierInOrder:0,earlierUndirected:0,reverseOnly:0,isolated:0,
  eitherDirection:{priorBatch:0,sameEarlier:0,sameLater:0,laterBatch:0,noParent:0}});
const order=()=>Object.fromEntries(kinds.map(k=>[k,stats()]));
const counts=()=>({files:0,file:order(),sorted:order()});
const summary={batchSize,wikily:counts(),localUnique:counts(),starter:counts(),showcase:counts(),duplicatesSkipped:0};

function classify(e) {
  const r=cat.classes[e.structure]?.rules;
  if(!r)return 'unknown';
  if(r.bIsFoundation)return r.bOnlyFoundationIfSnappedToFoundation?'pillar':'foundation';
  if(r.bIsFenceFoundation)return 'fenceOnly';
  return r.bRequiresSnapping||r.bRequireFreePrimarySnappedStructure?'required':'optional';
}
function count(order,entries,links,parents,output) {
  assert.equal(order.length,entries.length);
  const position=new Int32Array(entries.length).fill(-1);
  for(const [k,i] of order.entries()) {
    assert.ok(Number.isInteger(i)&&i>=0&&i<entries.length&&position[i]===-1);
    position[i]=k;
  }
  for(const [i,e] of entries.entries()) {
    const p=position[i], current=Math.floor(p/batchSize);
    const first=parents[i].reduce((m,j)=>Math.min(m,position[j]),Infinity);
    const linked=links[i].reduce((m,j)=>Math.min(m,position[j]),Infinity);
    function when(min) {
      if(!Number.isFinite(min))return 'noParent';
      const b=Math.floor(min/batchSize);
      return b<current?'priorBatch':b>current?'laterBatch':min<p?'sameEarlier':'sameLater';
    }
    for(const bucket of [output.all,output[classify(e)]]) {
      bucket.total++;
      bucket[when(first)]++;
      bucket.eitherDirection[when(linked)]++;
      if(first<p)bucket.earlierInOrder++;
      if(linked<p)bucket.earlierUndirected++;
      if(!parents[i].length&&links[i].length)bucket.reverseOnly++;
      if(!links[i].length)bucket.isolated++;
    }
  }
  for(const bucket of Object.values(output)) {
    assert.equal(bucket.total,bucket.priorBatch+bucket.sameEarlier+bucket.sameLater+bucket.laterBatch+bucket.noParent);
    assert.equal(bucket.noParent,bucket.reverseOnly+bucket.isolated);
    assert.equal(bucket.earlierInOrder,bucket.priorBatch+bucket.sameEarlier);
    assert.ok(bucket.earlierInOrder<=bucket.earlierUndirected);
    assert.equal(Object.values(bucket.eitherDirection).reduce((x,y)=>x+y),bucket.total);
    assert.equal(bucket.eitherDirection.noParent,bucket.isolated);
  }
  assert.equal(kinds.slice(1).reduce((n,k)=>n+output[k].total,0),output.all.total);
}
async function add(t,group,dedupe=true,custom=null){
  const text=stringifyTemplate(t),body=shape(t);
  if(dedupe&&(seen.has(text)||shapes.has(body))){summary.duplicatesSkipped++;return;}
  seen.add(text);shapes.add(body);
  const {entries}=t, source=JSON.stringify(entries);
  const links=[],parents=[];
  const rows=await auditSupport(cat,entries,()=>{},{links,parents});
  assert.equal(links.length,entries.length);
  assert.equal(parents.length,entries.length);
  const file=entries.map((_,i)=>i),sorted=Array.from(sortedIndices(cat,entries));
  count(file,entries,links,parents,group.file);
  count(sorted,entries,links,parents,group.sorted);
  if(custom)await custom(rows,entries,links,parents,file,sorted);
  assert.equal(JSON.stringify(entries),source);
  group.files++;
}
if(process.argv.includes('--bundled')) {
  const {bundled}=await import('../order/fixtures.mjs');
  const {checkCollisions}=await import('../collision/collision.js');
  const {audit}=await import('../snap/audit.js');
  cat.collision=JSON.parse(fs.readFileSync(path.join(work,'collision/shapes.json')));
  const result={batchSize,all:counts(),samples:[]};
  const zero=()=>({entries:0,support:{foundation:0,pillar:0,linked:0,conditional:0,overhang:0,exempt:0,unknown:0},
    snap:{exact:0,angle:0,none:0,unknown:0},collision:{checked:0,unknown:0,pairs:0,overlap:0,possible:0,truncated:0}});
  const total=zero();
  for(const [i,t] of (await bundled()).entries()){
    await add(t,result.all,false,async(rows,entries,links,parents,file,sorted)=>{
      const m=zero();
      m.entries=entries.length;
      const col=checkCollisions(cat,entries);
      assert.equal(col.checked+col.unknown.length,entries.length);
      Object.assign(m.collision,{checked:col.checked,unknown:col.unknown.length,pairs:col.pairs,truncated:Number(col.truncated)});
      for(const hit of col.issues)m.collision[hit.state]++;
      for(const r of rows)m.support[r.state]++;
      for(const r of await audit(cat,entries))m.snap[r.state]++;
      const before=order(),after=order();
      count(file,entries,links,parents,before);
      count(sorted,entries,links,parents,after);
      result.samples.push({i,...m,before:before.all,after:after.all});
      total.entries+=m.entries;
      for(const key of ['snap','support','collision'])for(const [k,v] of Object.entries(m[key]))total[key][k]+=v;
    });
  }
  result.total=total;
  fs.writeFileSync(new URL('./bundled-statistics.json',import.meta.url),JSON.stringify(result,null,2)+'\n');
  console.log('bundled',result.all.files,total);
  console.log('file',result.all.file.all,result.all.file.required);
  console.log('sorted',result.all.sorted.all,result.all.sorted.required);
} else {
for(const f of fs.readdirSync(work).filter(f=>/^template-.+\.json$/.test(f)))
  await add(parseTemplate(fs.readFileSync(path.join(work,f),'utf8')),summary.wikily);
for(const f of fs.readdirSync(local).filter(f=>/\.template$/i.test(f)))
  await add(parseBinary(fs.readFileSync(path.join(local,f))),summary.localUnique);
for(const f of ['starter','showcase'])
  await add(parseTemplate(fs.readFileSync(path.join(work,'snap/'+f+'.json'),'utf8')),summary[f],false);
for(const k of ['wikily','localUnique','starter','showcase'])for(const key of ['file','sorted']) {
  const group=summary[k][key];
  console.log(k,key,'all',group.all,'required',group.required);
}
fs.writeFileSync(new URL('./order-statistics.json',import.meta.url),JSON.stringify(summary,null,2)+'\n');
}
