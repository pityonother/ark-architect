import assert from 'node:assert/strict';
import fs from 'node:fs';
import test from 'node:test';
import {makeEntry} from '../exchange/exchange.js';
import {inspectSupport,auditSupport,supportLimit} from './support.js';

const read=p=>JSON.parse(fs.readFileSync(new URL(p,import.meta.url)));
const catalog=read('../snap/catalog.json');
const id=Object.fromEntries(Object.keys(catalog.classes).map(k=>[k.split('.')[1].slice(0,-2),k]));
const part=(k,x=0,z=0,y=0,yaw=0)=>makeEntry(id[k]||k,{x,y,z},{yaw});
const floor=part('Floor_Tek'), panel=part('Wall_Tek',150,200);
const tile=x=>part('Ceiling_Tek',x,50);
const cantilever=[floor,tile(300),tile(600),tile(900),tile(1200)];
const withField=(klass,rules)=>{
  const k=id[klass], c=catalog.classes[k];
  return {...catalog,classes:{...catalog.classes,[k]:{...c,rules:{...c.rules,...rules}}}};
};

test('Sparse defaults, blueprint overrides and additive platform support',()=>{
  assert.equal(supportLimit(),950);
  assert.equal(supportLimit(catalog.classes[id.Wall_Tek].rules),1110);
  assert.equal(supportLimit({},catalog.classes[id.TreePlatform_Metal_SM].rules),3250);
  assert.equal(supportLimit(catalog.classes[id.Wall_Tek].rules,catalog.classes[id.TreePlatform_Metal_SM].rules),3410);
  const cat=withField('Floor_Tek',{AdditionalFoundationSupportDistanceForLinkedStructures:2300});
  const row=inspectSupport(cat,cantilever,4);
  assert.equal(row.state,'linked');
  assert.equal(row.limit,3250);
});

test('Overhang, strict less-than boundary and disconnected neighbor',async()=>{
  let done=-1;
  const res=await auditSupport(catalog,cantilever,(v,n)=>{
    assert.ok(v>=done&&v<=n&&n===5);done=v;
  });
  assert.equal(done,5);
  assert.deepEqual(res.map(r=>r.state),['foundation','linked','linked','linked','overhang']);
  assert.deepEqual(res[4].chain,[4,3,2,1,0]);
  assert.equal(res[4].distance,1200);
  assert.equal(res[4].limit,950);
  const cat=withField('Ceiling_Tek',{MaximumFoundationSupport2DBuildDistance:900});
  assert.equal(inspectSupport(cat,cantilever,3).state,'overhang');
  const detached=inspectSupport(catalog,[floor,tile(600),tile(900)],1);
  assert.equal(detached.state,'conditional');
  assert.equal(detached.reasons[0],'disconnected');
  assert.deepEqual(detached.chain,[]);
});

test('Horizontal distance and conditional pillar flags stay distinct',async()=>{
  const post=z=>part('Pillar_Tek',0,z);
  const stack=[floor,post(200),post(500),post(800),post(1100),post(1400)];
  const rows=await auditSupport(catalog,stack);
  assert.deepEqual(rows.map(r=>r.state),['foundation','pillar','linked','linked','linked','linked']);
  assert.equal(rows[5].distance,0);
  assert.equal(rows[5].kind,'pillar');
  assert.equal(rows[5].grounded,null);
  const free=stack.slice(1);
  assert.equal(inspectSupport(catalog,free,2).state,'conditional');
  const placed=await auditSupport(catalog,free,()=>{},{grounded:{0:true}});
  assert.deepEqual(placed.map(r=>r.state),['pillar','linked','linked','linked','linked']);
  assert.equal(placed[2].grounded,true);
  assert.equal(placed[2].foundation,0);
  assert.equal(placed[2].evidence,'geometry');
  assert.equal(placed[0].evidence,'external');
});

test('Terrain, fences and opt-out checks are independent',()=>{
  const fence=part('FenceFoundation_Tek');
  const test=k=>inspectSupport(catalog,[fence,part(k,0,150)],1);
  assert.equal(test('Wall_Tek').state,'linked');
  assert.equal(test('Greenhouse_Wall').state,'conditional');
  assert.equal(test('Greenhouse_Wall').reasons[0],'fence-filter');
  assert.equal(inspectSupport(catalog,[floor,panel],0).grounded,null);
  assert.equal(inspectSupport(catalog,[floor,panel],1,{grounded:[false]}).state,'conditional');
  assert.equal(inspectSupport(catalog,[floor,panel],1,{grounded:[true]}).grounded,true);
  assert.equal(inspectSupport(catalog,[part('GateFrame_Tek')],0).state,'exempt');
});

test('IsValidSnapParent tolerances and both point-level linking flags',()=>{
  assert.equal(inspectSupport(catalog,[floor,tile(310)],1).state,'linked');
  assert.equal(inspectSupport(catalog,[floor,tile(310.01)],1).state,'conditional');
  const strict=withField('Floor_Tek',{bEnforceStructureLinkExactRotation:true});
  for(const [yaw,want] of [[3,'linked'],[3.01,'conditional']]){
    const row=inspectSupport(strict,[floor,part('Wall_Tek',150,200,0,yaw)],1);
    assert.equal(row.state,want);
  }
  const name=catalog.classes[id.Floor_Tek].snaps;
  for(const forceLink of [false,true]){
    const pts=catalog.snaps[name].map(v=>({...v,noLink:true,forceLink}));
    const cat={...catalog,snaps:{...catalog.snaps,[name]:pts}};
    assert.equal(inspectSupport(cat,[floor,panel],1).state,forceLink?'linked':'conditional');
  }
});

test('Missing sources and oversized inputs do not masquerade as failures',async()=>{
  assert.equal(inspectSupport(catalog,[part('Unknown')],0).state,'unknown');
  assert.equal(inspectSupport(catalog,[part('Floor_Tek',NaN)],0).state,'unknown');
  assert.deepEqual(await auditSupport(catalog,[]),[]);
  const giant=await auditSupport(catalog,Array(5001).fill(floor));
  assert.ok(giant.every(x=>x.state==='unknown'));
});

test('An entrance stair may attach to a foundation in only one direction',async()=>{
  const stairs=part('BP_Ramp_Tek',0,200,300,-90);
  const links=[],parents=[];
  await auditSupport(catalog,[floor,stairs],()=>{},{links,parents});
  assert.deepEqual(links,[[1],[0]]);
  assert.deepEqual(parents,[[],[0]]);
});

test('Both editor examples have direct foundations and connected support candidates',async()=>{
  for(const f of ['starter','showcase']){
    const {entries}=read('../snap/'+f+'.json');
    const links=[],parents=[];
    const rows=await auditSupport(catalog,entries,()=>{},{links,parents});
    assert.equal(links.length,entries.length);
    assert.equal(parents.length,entries.length);
    assert.deepEqual(rows,await auditSupport(catalog,entries));
    assert.equal(rows.length,entries.length);
    for(const row of rows) {
      const i=row.index;
      if(i>0)assert.ok(parents[i].some(j=>j<i));
      assert.ok(links[i].every(j=>links[j].includes(i)));
      assert.ok(links[i].every(j=>parents[i].includes(j)||parents[j].includes(i)));
      assert.ok(parents[i].every(j=>links[i].includes(j)));
      assert.ok(['foundation','pillar','linked'].includes(row.state));
      assert.equal(row.grounded,null);
      assert.equal(row.chain[0],row.index);
      assert.equal(row.chain.at(-1),row.foundation);
      assert.equal(inspectSupport(catalog,entries,row.index,{rows}),row);
    }
  }
});
