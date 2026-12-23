/** ASA 101.4.350.866339 local support evidence.
 * The placement template does not store terrain, LinkedStructures, ownership
 * or the actors' runtime bIsFoundation. Report geometric witnesses, not
 * construction permissions. See evidence.md for the native branches.
 */
import {solve} from '../snap/solve.js';
import {socketReach} from '../snap/audit.js';

const BIN=500, MAX=5000, MAX_PAIRS=300000, MAX_SOLVES=24000;
const pause=()=>globalThis.scheduler?.yield?.()??new Promise(r=>setTimeout(r,1));
const valid=e=>e?.loc && [e.loc.x,e.loc.y,e.loc.z,e.rot?.pitch??0,e.rot?.yaw??0,e.rot?.roll??0].every(Number.isFinite);
const angle=(a,b)=>Math.abs(((a-b)%360+540)%360-180);
const xy=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y);
const origin={x:0,y:0,z:0};
const grid=x=>Math.floor(x/BIN);
const key=(x,y,z)=>x+','+y+','+z;
const zero=(index,summary='缺少构件数据，无法核查支撑')=>({
  state:'unknown',summary,index,foundation:-1,distance:null,limit:null,
  evidence:'unknown',reasons:[],chain:[],grounded:null,links:0,kind:'unknown'
});

/** Defaults from FPrimalStructureSparseClassData constructor, overridden by CDOs. */
export function supportLimit(sourceRules={},foundationRules={}) {
  return Math.fround(Math.fround(sourceRules.MaximumFoundationSupport2DBuildDistance??950)+
                    Math.fround(foundationRules.AdditionalFoundationSupportDistanceForLinkedStructures??0));
}
function groundAt(data,i) {
  const x=typeof data==='function'?data(i):data instanceof Map?data.get(i):data?.[i];
  return typeof x==='boolean'?x:null;
}
function* compute(catalog,entries,options) {
  const n=entries.length;
  const links=Array.isArray(options.links)?options.links:null;
  const parents=Array.isArray(options.parents)?options.parents:null;
  if(links)links.length=0;
  if(parents)parents.length=0;
  if(n>MAX) return entries.map((_,i)=>zero(i,'模板超过支撑核查上限，未推断支撑'));
  const graph=Array.from({length:n},()=>[]), bins=new Map(), cache=new Map();
  const directed=parents?Array.from({length:n},()=>[]):null;
  const rows=entries.map((e,i)=>{
    const c=catalog.classes[e?.structure];
    if (!valid(e)||!c?.rules)return null;
    const {x,y,z}=e.loc, k=key(grid(x),grid(y),grid(z));
    if(!bins.has(k))bins.set(k,[]);
    bins.get(k).push(i);
    const r=c.rules, pillar=!!(r.bIsFoundation&&r.bOnlyFoundationIfSnappedToFoundation);
    const reach=socketReach(catalog,e.structure);
    return {i,e,c,r,pillar,root:!!r.bIsFoundation&&!pillar,ground:groundAt(options.grounded,i),
      hasPoints:!!catalog.snaps[c.snaps]?.length, radius:Math.max(reach.to,reach.from)};
  });
  const maxRadius=Math.max(0,...rows.map(row=>row?.radius??0));
  const stop=()=>entries.map((_,i)=>zero(i,'局部构件过密，未推断支撑'));
  let count=0;
  // Solve each oriented class pair once, translating only the actor origin.
  function direction(a,b) {
    const rot=a.e.rot??{}, p=a.e.loc, q=b.e.loc;
    const id=[a.e.structure,rot.pitch??0,rot.yaw??0,rot.roll??0,b.e.structure].join('|');
    let candidates=cache.get(id);
    if(!candidates) {
      candidates=solve(catalog,{structure:a.e.structure,rot,loc:origin},b.e.structure,origin)
        .filter(v=>{
          const src=catalog.snaps[b.c.snaps][v.from],dst=catalog.snaps[a.c.snaps][v.to];
          return !(src.noLink||dst.noLink)||src.forceLink||dst.forceLink;
        });
      cache.set(id,candidates);
    }
    const x=q.x-p.x, y=q.y-p.y, z=q.z-p.z;
    const strict=a.r.bEnforceStructureLinkExactRotation||b.r.bEnforceStructureLinkExactRotation;
    return candidates.some(v=>Math.fround(Math.hypot(x-v.loc.x,y-v.loc.y,z-v.loc.z))<=10 &&
       (!strict || Math.fround(angle(v.rot.yaw,b.e.rot?.yaw??0))<=3));
  }
  for(const a of rows) {
    if(a?.hasPoints) {
      const p=a.e.loc, span=Math.ceil((a.radius+maxRadius+10)/BIN);
      if(span>10)return stop();
      for(let x=grid(p.x)-span;x<=grid(p.x)+span;x++)
      for(let y=grid(p.y)-span;y<=grid(p.y)+span;y++)
      for(let z=grid(p.z)-span;z<=grid(p.z)+span;z++) {
        const bucket=bins.get(key(x,y,z));
        if(!bucket)continue;
        for (const j of bucket) {
          const b=rows[j];
          if(j<=a.i||!b.hasPoints) continue;
          const q=b.e.loc, d=Math.hypot(q.x-p.x,q.y-p.y,q.z-p.z);
          if(d>a.radius+b.radius+10.001) continue;
          if(++count>MAX_PAIRS || cache.size>MAX_SOLVES)return stop();
          if(count%64===0)yield a.i;
          if(d<5&&(a.r.bAllowSnapOntoSameLocation||b.r.bAllowSnapOntoSameLocation)) {
            const door=r=>r.c.ancestry?.includes('/Script/ShooterGame.PrimalStructureDoor');
            if(!!door(a)===!!door(b))continue;
          }
          const bOnA=direction(a,b), aOnB=(directed||!bOnA)&&direction(b,a);
          if(directed&&bOnA)directed[j].push(a.i);
          if(directed&&aOnB)directed[a.i].push(j);
          if(bOnA||aOnB) {
            graph[a.i].push(j);graph[j].push(a.i);
          }
        }
      }
    }
    if(a)yield a.i+1;
  }
  // Only direct contact with a non-conditional foundation is evidence of
  // a pillar becoming a foundation. This flag never spreads up the stack.
  const roots=[], uncertain=[];
  for(const row of rows) {
    if(!row)continue;
    if(row.root&&row.ground!==false)roots.push(row);
    if(!row.pillar)continue;
    row.foot=graph[row.i].find(j=>rows[j].root&&rows[j].ground!==false);
    if(row.ground===true||row.foot!==undefined)roots.push(row);
    else if(row.ground===null)uncertain.push(row);
  }
  // Connected components are reconstructed from possible bidirectional links,
  // not from nearest actors. A shortest path is returned as an inspectable witness.
  const component=new Int32Array(n).fill(-1);
  for(let i=0;i<n;i++)if(component[i]<0) {
    component[i]=i;
    const queue=[i];
    for(let k=0;k<queue.length;k++)for(const j of graph[queue[k]]) {
      if(component[j]<0){component[j]=i;queue.push(j);}
    }
  }
  const seen=new Int32Array(n).fill(-1), prev=new Int32Array(n), queue=new Int32Array(n);
  function path(i,target) {
    if(target===i)return [i];
    let next=1;
    seen[i]=i;queue[0]=i;
    for(let k=0;k<next;k++)for(const j of graph[queue[k]]) {
      if(seen[j]===i)continue;
      seen[j]=i;prev[j]=queue[k];queue[next++]=j;
      if(j===target) {
        const links=[j];
        for(let x=j;x!==i;) {x=prev[x];links.push(x);}
        return links.reverse();
      }
    }
    return [];
  }
  const result=[];
  function inspect(i) {
    const a=rows[i], out=zero(i);
    if(!a)return out;
    const {r,pillar,root,ground}=a;
    out.links=graph[i].length;
    out.kind=pillar?'pillar':root?(r.bIsFenceFoundation?'fence':'foundation'):'part';
    out.grounded=ground;
    function done(state,summary,evidence,...reasons) {
      return Object.assign(out,{state,summary,evidence,reasons});
    }
    if(root) {
      out.foundation=i;out.distance=0;out.chain=[i];
      if(ground===false)return done('conditional','已标记未接地，暂不计为有效地基','external','ground-false');
      return done('foundation',ground?'已标记接地的地基':r.bIsFenceFoundation?'栅栏地基，需核对地面和构件许可':
        r.bForceGroundForFoundation?'树平台，需在游戏中核实附着面':'地基候选，接地情况待确认',
        ground?'external':'blueprint',ground?'ground-true':'ground-unknown');
    }
    if(pillar&&(ground===true||a.foot!==undefined)) {
      const foot=ground===true?i:a.foot;
      out.foundation=foot;out.chain=i===foot?[i]:[i,foot];
      out.distance=xy(a.e.loc,rows[foot].e.loc);
      out.grounded=rows[foot].ground;
      return done('pillar',ground?'柱底已标记接地':'柱子与独立地基有直接吸附候选',
        ground?'external':'geometry',ground?'ground-true':'pillar-direct');
    }
    if(r.bSnappingRequiresNearbyFoundation===false)
      return done('exempt','蓝图关闭了吸附时的邻近地基检查','blueprint','disabled');
    if(!out.links&&!r.bRequiresSnapping&&!pillar)
      return done('exempt','未找到吸附关系，暂不应用吸附支撑检查','inferred','unsnapped');
    if(!a.hasPoints)return out;
    out.limit=supportLimit(r);
    let best,near,unrelated,possible,excluded=false;
    const consider=(b,uncertain)=>{
      if(b.i===i)return;
      if(b.r.bIsFenceFoundation&&!r.bUseFenceFoundation) {excluded=true;return;}
      const d=xy(a.e.loc,b.e.loc), max=supportLimit(r,b.r);
      const vertical=Math.abs(a.e.loc.z-b.e.loc.z)>15000;
      const candidate={b,d,max,vertical};
      if(component[b.i]!==component[i]) {
        if(!uncertain&&d<max&&(!unrelated||d<unrelated.d))unrelated=candidate;
      } else if(uncertain||vertical) {
        if(d<max&&(!possible||d<possible.d))possible=candidate;
      } else {
        if(!near||d<near.d)near=candidate;
        if(d<max&&(!best||d<best.d))best=candidate;
      }
    };
    for(const b of roots)consider(b,false);
    if(!best)for(const b of uncertain)consider(b,true);
    const selected=best??possible??near??unrelated;
    if(selected) {
      const {b,d,max}=selected;
      out.foundation=b.i;out.distance=d;out.limit=max;
      out.grounded=b.pillar&&b.ground!==true&&b.foot!==undefined?rows[b.foot].ground:b.ground;
      if(selected!==unrelated)out.chain=path(i,b.i);
    }
    if(best)return done('linked',pillar?'柱子通过吸附链连接地基，自身未确认为地基':'吸附链内存在距离合规的地基候选',
      'geometry','chain','within-limit',...(pillar?['pillar-not-root']:[]));
    if(possible)return done('conditional',possible.vertical?'高度跨度较大，需要游戏碰撞查询':'链内有条件支撑柱，需确认柱底接地',
      'inferred',possible.vertical?'height-query':'pillar-ground');
    if(pillar&&ground===null)return done('conditional','柱子未直连独立地基，需核实底部接地或地基命中','inferred','pillar-ground');
    if(near)return done('overhang','链内地基水平距离达到或超过支撑上限','geometry','outside-limit');
    if(unrelated)return done('conditional','附近有地基，但未核实完整的吸附链','inferred','disconnected');
    if(excluded)return done('conditional','未找到合适地基，此构件不能使用栅栏地基','inferred','fence-filter');
    return done('conditional',out.links?'吸附链中未找到已知独立地基':'缺少可验证的吸附支撑，需检查外部地基','inferred','no-foundation');
  }
  for(let i=0;i<n;i++) {
    result.push(inspect(i));
    yield i+1+n;
  }
  if(links)links.push(...graph);
  if(parents)parents.push(...directed);
  return result;
}

/** Pass optional external ground observations as options.grounded[index].
 * For an existing audit, options.rows avoids recomputing the complete graph. */
export function inspectSupport(catalog,entries,index,options={}) {
  if(!Number.isInteger(index)||index<0||index>=entries.length)return zero(index);
  if(options.rows?.[index])return options.rows[index];
  const process=compute(catalog,entries,options);
  let part;
  do part=process.next();while(!part.done);
  return part.value[index];
}
/** Optional output arrays options.links and options.parents are filled on
 * success only. links[i] are possible links in either direction. parents[i]
 * lists j for which attaching source i to target j passed the link filters.
 * These are IsValidSnapParent candidates, not recorded template dependencies. */
export async function auditSupport(catalog,entries,progress=()=>{},options={}) {
  const process=compute(catalog,entries,options), n=entries.length;
  progress(0,n);
  let end=performance.now()+8;
  for(;;) {
    const part=process.next();
    if(part.done){progress(n,n);return part.value;}
    if(performance.now()>=end) {
      progress(Math.floor(part.value/2),n);
      await pause();
      end=performance.now()+8;
    }
  }
}
