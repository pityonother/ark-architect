/** Local ASA placement evidence. No game process, terrain, server settings or
 * runtime Blueprint callbacks are consulted. A match never certifies buildability.
 */
import {solve} from './solve.js';
import {socketReach} from './audit.js';

const d2 = (a,b) => Math.hypot(a.x-b.x,a.y-b.y);
const d3 = (a,b) => Math.hypot(a.x-b.x,a.y-b.y,a.z-b.z);
const angle = (a,b) => Math.abs(((a-b)%360+540)%360-180);
const finite = e => e?.loc && [e.loc.x,e.loc.y,e.loc.z,e.rot?.pitch??0,e.rot?.yaw??0,e.rot?.roll??0].every(Number.isFinite);
const flat = e => angle(e.rot?.pitch??0,0)<.25 && angle(e.rot?.roll??0,0)<.25;
const aligned = (rot,other) => ['pitch','yaw','roll'].every(k=>angle(rot?.[k]??0,other?.[k]??0)<.25);
const panelTags = new Set(['Wall','Wall_Window','Wall_Doorway','Wall_Doorway_Short','Wall_Doorway_Double']);
const squareTags = new Set(['Floor_Square','Floor_Thin_Square','Ceiling_Square','Ceiling_Doorway']);
const slot = tag => panelTags.has(tag) ? 'wall' : squareTags.has(tag) ?
  (tag.startsWith('Floor')?'foundation':'ceiling') : '';
const matchesType = (list,e,meta) => list?.some(k=>k===e.structure || meta.ancestry?.includes(k));

export function summarizeRules(catalog) {
  const all=Object.values(catalog.classes), sets=Object.values(catalog.snaps);
  const stats={classes:all.length, withRules:0, withSnaps:0, snapSets:0, points:0, perField:{},
    enabled:{}, declaredFields:catalog.ruleStats?.columns??0, cdoCount:catalog.ruleStats?.packageCDOs??0,
    directClasses:Object.keys(catalog.ruleDefs??{}).length};
  for (const cls of all) {
    if (catalog.snaps[cls.snaps]?.length) stats.withSnaps++;
    const fields=Object.entries(cls.rules??{});
    if (fields.length) stats.withRules++;
    for (const [k,v] of fields) {
      stats.perField[k]=(stats.perField[k]??0)+1;
      if (v===true) stats.enabled[k]=(stats.enabled[k]??0)+1;
    }
  }
  for (const set of sets) {
    if (set.length) stats.snapSets++;
    stats.points+=set.length;
  }
  stats.distinctFields=Object.keys(stats.perField).length;
  return stats;
}

// Find the closest Blueprint ancestor with a serialized property override.
export function ruleOrigin(catalog,key,field) {
  return [key,...(catalog.classes[key]?.ancestry??[])].find(k =>
    Object.hasOwn(catalog.ruleDefs?.[k]??{},field))??null;
}

// A floor is a possible surface underneath the proposed actor. Boundary tests
// use the side and corner points embedded in the structure, never render bounds.
function underFoot(catalog, element, meta, loc) {
  const tag=meta.tag;
  if (!/^(Floor|Ceiling)_(Thin_)?(Square|Quarter|Triangle)$/.test(tag) || !flat(element)) return false;
  const pts=catalog.snaps[meta.snaps]??[];
  const point=pts.find(p=>p.to && /^TO (Front|Back)( Middle)?$/.test(p.name));
  if (!point || element.loc.z+point.p[2]>loc.z+1) return false;
  const yaw=(element.rot?.yaw??0)*Math.PI/180;
  const dx=loc.x-element.loc.x, dy=loc.y-element.loc.y;
  const x=dx*Math.cos(yaw)+dy*Math.sin(yaw), y=dy*Math.cos(yaw)-dx*Math.sin(yaw);
  const half=Math.abs(point.p[0]);
  if (Math.abs(x)>half+1) return false;
  if (tag.endsWith('Triangle')) {
    const corner=pts.find(p=>p.to && /^Pillar Corner (Right|Left)$/.test(p.name));
    if (!corner || !half) return false;
    return Math.abs(y)<=Math.abs(corner.p[1])*(half-x)/(2*half)+1;
  }
  return Math.abs(y)<=half+1;
}

function lookup(catalog,entries,source,info,options) {
  const {index=-1,parent=-1,from=-1,to=-1}=options;
  const focus=Number.isInteger(parent) && parent>=0;
  const known=options.auditRow;
  if (known && ['exact','angle','none','unknown'].includes(known.state)) return known;
  const near=[], reach=socketReach(catalog,source.structure);
  if(!catalog.snaps[info.snaps]?.length) return {state:'unknown'};
  const n=focus?Math.min(parent+1,entries.length):entries.length;
  for(let i=focus?parent:0;i<n;++i) {
    const e=entries[i];
    if (i===index || !finite(e)) continue;
    const d=d3(e.loc,source.loc);
    if(d<=reach.from+socketReach(catalog,e.structure).to+1) near.push({d,i});
  }
  near.sort((a,b)=>a.d-b.d || a.i-b.i);
  let best;
  for (const {i} of near.slice(0,128)) {
    for (const s of solve(catalog,entries[i],source.structure,source.loc,source.rot?.yaw??0)) {
      if(d3(s.loc,source.loc)>1)continue;
      const candidate={state:'exact',parent:i,from:s.from,to:s.to,name:s.name};
      if(aligned(s.rot,source.rot)) {
        if (focus && (from!==s.from || to!==s.to)) candidate.alternate=true;
        return candidate;
      }
      if(!best)best={...candidate,state:'angle'};
    }
  }
  return best??{state:near.length>128?'unknown':'none'};
}

/** options.index excludes the part being edited. options.parent restricts checks
 * to a chosen target. options.auditRow reuses a completed audit for this index.
 * options.inWater may be omitted when the scene has no trusted environment.
 */
export function inspectPlacement(catalog,entries,proposed,options={}) {
  const meta=catalog?.classes?.[proposed?.structure], rules=meta?.rules??{};
  const issues=[];
  function add(code,level,message,index=-1,field='') {
    if(issues.some(r=>r.code===code)) return;
    const origin=field?ruleOrigin(catalog,proposed.structure,field):null;
    issues.push({code,level,message,index,field,origin});
  }
  const report={state:'unknown',summary:'缺少本机构件数据',issues,parent:-1,from:-1,to:-1,name:'',rules};
  if(!finite(proposed) || !Array.isArray(entries)) {
    report.summary='位置或旋转不完整';
    add('invalid','conflict',report.summary);
    report.state='conflict';
    return report;
  }
  if (!meta || !Object.keys(rules).length) {
    add('unknown','info',report.summary);
    return report;
  }
  const index=options.index??-1;
  const hit=lookup(catalog,entries,proposed,meta,options);
  if(hit.parent>=0) Object.assign(report,{parent:hit.parent,from:hit.from??-1,to:hit.to??-1,name:hit.name||''});
  const parent=entries[report.parent], parentCls=catalog.classes[parent?.structure];
  const targetPoint=catalog.snaps[parentCls?.snaps]?.[report.to];
  const sourcePoint=catalog.snaps[meta.snaps]?.[report.from];
  const matched=hit.state==='exact';
  report.match=hit.state;
  const a=proposed.loc;
  let footing=-1,nearest=-1,baseDist=Infinity,nearestWall=-1,wallDist=Infinity;
  let conditional=-1,conditionalDist=Infinity;
  const shape=slot(meta.tag);
  for (let i=0;i<entries.length;i++) {
    if (i===index)continue;
    const e=entries[i], c=catalog.classes[e?.structure];
    if (!c || !finite(e))continue;
    const d=d2(a,e.loc), dz=Math.abs(a.z-e.loc.z);
    const r=c.rules??{};
    if (r.bIsFoundation && (!r.bIsFenceFoundation || rules.bUseFenceFoundation)) {
      if (r.bOnlyFoundationIfSnappedToFoundation) {
        if (d<conditionalDist) { conditionalDist=d; conditional=i; }
      } else if (d<baseDist) { baseDist=d; nearest=i; }
    }
    if (rules.bRequiresPlacingOnWall && r.bIsWall && Math.hypot(d,dz)<wallDist) {
      wallDist=Math.hypot(d,dz); nearestWall=i;
    }
    if (rules.bRequiresPlacementOnStructureFloors && r.bIsFloor && d<301 &&
        (footing===-1 || e.loc.z>entries[footing].loc.z) && underFoot(catalog,e,c,a)) footing=i;
    if (Math.hypot(d,dz)>1)continue;
    const yaw=angle(e.rot?.yaw??0,proposed.rot?.yaw??0);
    if (proposed.structure===e.structure && aligned(proposed.rot,e.rot)) {
      add('duplicate','conflict','同一建筑件在此位置和朝向重复出现',i);
      continue;
    }
    if (rules.bAllowSnapOntoSameLocation || r.bAllowSnapOntoSameLocation)continue;
    if (shape && shape===slot(c.tag) && flat(e) && flat(proposed) &&
        Math.abs(yaw - Math.round(yaw/(shape==='wall'?180:90))*(shape==='wall'?180:90))<.25) {
      add('occupied','conflict','同一平面的建筑位已有'+c.zh+'，请检查是否需要替换',i);
    }
    if (rules.bRequireFreePrimarySnappedStructure && r.bRequireFreePrimarySnappedStructure &&
        meta.tag===c.tag && flat(e) && flat(proposed) && (yaw<.25 || yaw>179.75)) {
      add('primary-occupied','conflict','主吸附位置已有同类附属件',i,'bRequireFreePrimarySnappedStructure');
    }
  }
  const required = rules.bRequiresSnapping || rules.bRequireFreePrimarySnappedStructure;
  if(hit.state==='angle') add('rotation','review','位置可对齐，朝向与吸附候选不一致',report.parent);
  if (!matched && hit.state!=='angle' && required) {
    const text=hit.state==='unknown'?'吸附资料不完整，无法核对必需吸附点':
      options.parent>=0?'所选目标没有匹配的吸附点':'此构件需要吸附，附近未找到匹配点';
    add('needs-snap','review',text,-1,rules.bRequiresSnapping?'bRequiresSnapping':'bRequireFreePrimarySnappedStructure');
  }
  if (!matched && hit.state==='none' && options.parent>=0 && !required) {
    add('target-mismatch','review','与指定目标的吸附点不匹配',options.parent);
  }
  if (rules.bRequiresPlacementOnStructureFloors) {
    if (footing<0) add('needs-floor','review','需要建筑地面，正下方未找到已知地基或天花板',-1,'bRequiresPlacementOnStructureFloors');
    else add('floor-under','info','下方存在候选地面，实际贴合高度需在游戏确认',footing,'bRequiresPlacementOnStructureFloors');
  }
  if (rules.bRequiresPlacingOnWall && nearestWall<0) add('needs-wall','review','需要墙面，模板中未找到墙体',-1,'bRequiresPlacingOnWall');
  if (rules.bOnlyFoundationIfSnappedToFoundation) add('conditional-base','info','柱脚是否提供支撑还取决于接地或直连地基的结果',-1,'bOnlyFoundationIfSnappedToFoundation');
  if(footing>=0)report.floor=footing;
  if(nearestWall>=0&&wallDist<350)report.wall=nearestWall;
  const limit=rules.MaximumFoundationSupport2DBuildDistance;
  if (options.support) {
    const s=options.support;
    report.support=s;
    if(['conditional','overhang'].includes(s.state))add('support','review',s.summary,s.foundation,'MaximumFoundationSupport2DBuildDistance');
  } else if (Number.isFinite(limit) && limit>0) {
    const conditionalOnly=baseDist>limit && conditionalDist<=limit;
    report.support={index:conditionalOnly?conditional:nearest,
      distance:conditionalOnly?conditionalDist:nearest<0?null:baseDist,limit,conditionalOnly};
    if (conditionalOnly) add('support-conditional','info',
      '参考范围内有条件支撑柱，需确认柱底接地或与有效地基相连',conditional,'MaximumFoundationSupport2DBuildDistance');
    else if (nearest<0 || baseDist>limit) add('support','review',nearest<0?
        '模板内未找到独立地基，请核对外部支撑或已接地的柱子':
        '最近独立地基水平距离约 '+Math.round(baseDist)+'，超过蓝图参考值 '+limit+'，请核对实际支撑',
        nearest,'MaximumFoundationSupport2DBuildDistance');
  }
  if (rules.bForcePlacingOnGround || rules.bFoundationRequiresGroundTrace ||
      rules.bRequiresGroundedPlacement || ((rules.bSnapRequiresPlacementOnGround || rules.bForceSnappedStructureToGround)
      && !targetPoint?.noGround && !sourcePoint?.noGround)) {
    const field=['bForcePlacingOnGround','bFoundationRequiresGroundTrace','bRequiresGroundedPlacement',
      'bSnapRequiresPlacementOnGround','bForceSnappedStructureToGround'].find(k=>rules[k]);
    add('ground','info','需要结合实际地形核对落地高度',-1,field);
  }
  if (rules.bOnlyAllowPlacementInWater || rules.bPreventPlacementInWater) {
    const wet=!!rules.bOnlyAllowPlacementInWater;
    if (options.inWater!==wet) add('water',typeof options.inWater==='boolean'?'review':'info',
      wet?'此件需要水下环境':'此件禁止放在水下',-1,wet?'bOnlyAllowPlacementInWater':'bPreventPlacementInWater');
  }
  if (matched && (targetPoint?.override || sourcePoint?.override || rules.bUseBPOverrideAllowSnapByTypeFlags ||
      rules.bUseBPOverrideAllowSnapByClassAndTags || parentCls?.rules?.bUseBPOverrideSnapTargetAllowSnapPoint))
    add('callback','info','蓝图可动态改变此吸附结果，需在游戏验证',report.parent);
  if (proposed.bIsFlipped && rules.bIsFlippable===false)
    add('flip','review','此件蓝图禁用了翻转',-1,'bIsFlippable');
  if (footing>=0) {
    const e=entries[footing], c=catalog.classes[e.structure];
    if(matchesType(rules.PreventPlacingOnFloorClasses,e,c) ||
       (rules.AllowPlacingOnFloorClasses?.length && !matchesType(rules.AllowPlacingOnFloorClasses,e,c)))
      add('floor-type','review','下方候选地面与蓝图允许的类型不一致',footing);
  }
  const conflict=issues.find(r=>r.level==='conflict'), review=issues.find(r=>r.level==='review');
  report.state=conflict?'conflict':review?'review':matched?'matched':
    hit.state==='unknown' && required?'unknown':'free';
  report.summary=conflict?.message || review?.message || (matched?'吸附位置与朝向吻合':
    rules.bIsFoundation?'地基位置待核对地形':'未发现必需吸附的限制');
  return report;
}
