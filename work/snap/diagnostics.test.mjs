import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
import test from 'node:test';
import {makeEntry} from '../exchange/exchange.js';
import {compatible, solve} from './solve.js';
import {audit, socketReach} from './audit.js';
import {inspectPlacement, ruleOrigin, summarizeRules} from './diagnostics.js';

const read = name=>JSON.parse(readFileSync(new URL(name,import.meta.url)));
const catalog=read('./catalog.json'), classes=catalog.classes;
const keys=Object.fromEntries(Object.keys(classes).map(p=>[p.split('.')[1].slice(0,-2),p]));
const part=(k,x=0,y=0,z=0,yaw=0)=>makeEntry(keys[k],{x,y,z},{yaw});
const info=e=>classes[e.structure];
const pts=e=>catalog.snaps[info(e).snaps];
const inspect=(e,list=[],options)=>inspectPlacement(catalog,list,e,options);
const has=(d,k)=>d.issues.some(v=>v.code===k);
const base=part('Floor_Metal'), panel=part('Wall_Metal',150,0,200);
const door=part('Door_Metal',150,0,200), frame=part('Doorframe_Metal',150,0,200);

test('The native direction-sensitive bit mask branches accept and reject independently',()=>{
  const a=pts(base)[0], b=pts(panel)[12];
  const accepts=(x,y)=>compatible(info(base),base.structure,{...a,...x},info(panel),panel.structure,{...b,...y});
  assert.equal(accepts(),true);
  assert.equal(accepts({to:false}),false);
  assert.equal(accepts({}, {from:false}),false);
  assert.equal(accepts({allow:0}),false);
  assert.equal(accepts({}, {allow:0}),true);
  assert.equal(accepts({deny:8}),false);
  assert.equal(accepts({}, {deny:2}),false);
  assert.equal(accepts({group:0}),false);
  assert.equal(accepts({}, {group:0}),false);
  assert.equal(accepts({group:128}),false);
  assert.equal(accepts({extraGroup:[0,0,0]}),false);
  assert.equal(accepts({}, {extraGroup:[0,0,0]}),true);
  assert.equal(accepts({extraGroup:[4,2,1]}, {extraGroup:[4,2,1]}),true);
  assert.equal(accepts({extraGroup:[4,2,0]}, {extraGroup:[4,2,1]}),false);
  assert.equal(accepts({extraAllow:[64,0,0]}),true);
  assert.equal(accepts({extraDeny:[64,0,0]}),false);
  assert.equal(accepts({}, {extraAllow:[2,0,0]}),true);
  assert.equal(accepts({}, {extraAllow:[4,0,0]}),false);
  assert.equal(accepts({}, {extraDeny:[2,0,0]}),false);
  assert.equal(accepts({toIncludeTypes:[info(panel).base]}),true);
  assert.equal(accepts({toExcludeTags:['Wall']}),false);
  assert.equal(accepts({}, {fromIncludeTags:['NotAFloor']}),false);
});

test('Class and structure tag filters are directional, including inherited classes and FName semantics',()=>{
  const a=pts(base)[0], b=pts(panel)[12];
  const accepts=(x,y,extra={})=>compatible(info(base),base.structure,{...a,...x},
    {...info(panel),...extra},panel.structure,{...b,...y});
  const distant=info(panel).ancestry[1];
  assert.ok(distant && distant!==info(panel).base);
  assert.equal(accepts({toIncludeTypes:[base.structure,distant]}),true);
  assert.equal(accepts({toIncludeTypes:[base.structure]}),false);
  assert.equal(accepts({toExcludeTypes:[distant]}),false);
  assert.equal(accepts({}, {fromIncludeTypes:[base.structure]}),true);
  assert.equal(accepts({}, {fromIncludeTypes:[panel.structure]}),false);
  assert.equal(accepts({}, {fromExcludeTypes:[base.structure]}),false);
  assert.equal(accepts({toIncludeTags:['wALL','Other']}, {fromIncludeTags:['Floor_Square']}),true);
  assert.equal(accepts({toIncludeTags:['Wall'],toExcludeTags:['wall']}),false);
  assert.equal(accepts({}, {fromExcludeTags:['Floor_Square']}),false);
  assert.equal(accepts({fromExcludeTags:['Wall']}, {toExcludeTags:['Floor_Square']}),true);
  assert.equal(accepts({toIncludeTags:['Other']}, {tag:'Other'}),false);
  const secondary={rules:{SecondaryStructureTags:['SnapToTriangleSlopes']}};
  assert.equal(accepts({toIncludeTags:['Other','snaptotriangleslopes']},{},secondary),true);
  assert.equal(accepts({toExcludeTags:['snaptotriangleslopes']},{},secondary),false);
  assert.equal(accepts({toIncludeTags:['None']},{},{tag:'None'}),false);
  assert.equal(accepts({toExcludeTags:['None']},{},{tag:'None'}),true);
});

test('Each inherited placement field has a class-default source with identical value',()=>{
  const stats=summarizeRules(catalog);
  assert.ok(stats.classes>=700 && stats.withRules===stats.classes);
  assert.ok(stats.withSnaps>650 && stats.distinctFields>60);
  let checked=0;
  for (const [key,c] of Object.entries(classes)) {
    for(const [f,v] of Object.entries(c.rules)) {
      const owner=ruleOrigin(catalog,key,f);
      assert.ok(owner, key+' '+f);
      assert.deepEqual(catalog.ruleDefs[owner][f],v);
      checked++;
    }
  }
  assert.ok(checked>7000);
  assert.match(ruleOrigin(catalog,base.structure,'bIsFoundation'),/StructureBase_Floor_C$/);
  assert.equal(ruleOrigin(catalog,base.structure,'bForceGroundForFoundation'),null);
  assert.equal(info(base).rules.PlacementAdjustHeightLimitDown,-75);
  assert.equal(info(base).rules.PlacementAdjustHeightLimitUp,25);
  assert.equal(info(panel).rules.MaximumFoundationSupport2DBuildDistance,1110);
  assert.equal(info(panel).rules.bUseFenceFoundation,true);
  assert.equal(info(part('Greenhouse_Wall')).rules.bUseFenceFoundation,false);
});

test('Single free floor, edge snapping, duplicate, panel replacement and direction',()=>{
  assert.equal(inspect(base).state,'free');
  assert.ok(has(inspect(base),'ground'));
  assert.equal(inspect(panel,[base]).state,'matched');
  assert.ok(has(inspect(panel),'needs-snap'));
  assert.equal(inspect(base,[base]).state,'conflict');
  assert.equal(inspect(base,[base],{index:0}).state,'free');
  assert.ok(has(inspect(panel,[frame,base]),'occupied'));
  assert.ok(has(inspect(part('Wall_Stone',150,0,200,180),[panel,base]),'occupied'));
  assert.ok(!has(inspect(part('Wall_Stone',150,0,200,90),[panel,base]),'occupied'));
  assert.ok(has(inspect(part('Wall_Stone',150,0,200,90),[base]),'rotation'));
  assert.equal(inspect(panel,[base,frame],{index:1,parent:0}).parent,0);
});

test('Door shares the frame center without inheriting a free second opening',()=>{
  assert.equal(inspect(door,[base,frame]).state,'matched');
  assert.equal(inspect(door,[base,panel]).state,'review');
  assert.ok(has(inspect(door,[base,frame,part('Door_Metal',150,0,200,180)]),'primary-occupied'));
  assert.ok(has(inspect(door,[frame,base],{parent:1}),'needs-snap'));
  assert.equal(inspect(frame,[door,base]).state,'matched');
});

test('Ground, pillar, water, unsupported distance and floor surfaces remain conditional',()=>{
  assert.ok(has(inspect(part('Pillar_Metal')),'conditional-base'));
  assert.ok(has(inspect(part('StorageBox_Huge',0,0,60)),'needs-floor'));
  assert.ok(has(inspect(part('StorageBox_Huge',0,0,60),[base]),'floor-under'));
  assert.ok(has(inspect(part('StorageBox_Huge',0,0,-150),[base]),'needs-floor'));
  assert.ok(has(inspect(part('StorageBox_Huge',151.1,150,60),[base]),'needs-floor'));
  const tri=part('BP_TriFoundation_Tek');
  assert.ok(has(inspect(part('StorageBox_Huge',0,0,60),[tri]),'floor-under'));
  assert.ok(has(inspect(part('StorageBox_Huge',75,100,60),[tri]),'needs-floor'));
  const mine=part('SeaMine');
  assert.ok(has(inspect(mine),'water'));
  assert.equal(inspect(mine,[],{inWater:false}).state,'review');
  assert.equal(has(inspect(mine,[],{inWater:true}),'water'),false);
  assert.ok(has(inspect(panel,[part('Floor_Metal',-980,0,0)]),'support'));
  assert.equal(has(inspect(panel,[part('Floor_Metal',-960,0,0)]),'support'),false);
  const withColumn=inspect(panel,[part('Pillar_Metal')]);
  assert.ok(has(withColumn,'support-conditional'));
  assert.equal(withColumn.support.conditionalOnly,true);
  assert.equal(has(withColumn,'support'),false);
  assert.equal(inspect(makeEntry('/Unknown')).state,'unknown');
  assert.ok(has(inspect(part('Floor_Tek',NaN)),'invalid'));
});

test('A large gate can have a genuine socket beyond the old 500-unit limit',async()=>{
  const g=part('GateFrame_Large_Metal');
  assert.ok(socketReach(catalog,g.structure).to>500);
  const options=solve(catalog,g,g.structure,g.loc);
  const far=options.find(o=>Math.hypot(o.loc.x,o.loc.y,o.loc.z)>500);
  assert.ok(far);
  const child=makeEntry(g.structure,far.loc,far.rot);
  assert.equal(inspect(child,[g]).state,'matched');
  const rows=await audit(catalog,[g,child]);
  assert.equal(rows[1].state,'exact');
});

test('The starter design contains no duplicate warning or unsupported structural slot',async()=>{
  const {entries}=read('./starter.json');
  const rows=await audit(catalog,entries);
  for(const [i,e] of entries.entries()){
    const result=inspect(e,entries,{index:i,auditRow:rows[i]});
    assert.equal(result.state,'matched');
  }
});
