import {parseBinary} from '../../exchange/native.js'
import {checkTemplate} from '../../exchange/exchange.js'

const rad = Math.PI / 180
const axes = ['x','y','z']
const arrays = ['stringParams','nameParams','floatParams','objectParams']
function center(rows){
  return axes.map(k=>rows.reduce((a,r)=>a+r.loc[k],0)/rows.length)
}
// UE yaw-pitch-roll. Comparing unit quaternions handles vertical lamps and
// the two equivalent signs of a unit quaternion.
function rotation(r,extra=0) {
  const [p,y,b]=[r.pitch,r.yaw+extra,r.roll].map(v=>v*rad/2)
  const [sp,sy,sr]=[p,y,b].map(Math.sin), [cp,cy,cr]=[p,y,b].map(Math.cos)
  return [cr*sp*sy-sr*cp*cy,-cr*sp*cy-sr*cp*sy,cr*cp*sy-sr*sp*cy,cr*cp*cy+sr*sp*sy]
}
function rotationError(a,b,extra){
  const q=rotation(a,extra), p=rotation(b)
  return 2*Math.acos(Math.min(1,Math.abs(q.reduce((s,v,i)=>s+v*p[i],0))))/rad
}
function colors(e){ return (e.colors.length ? e.colors : [0,0,0,0,0,0]).join(',') }

function loadExport(bytes,name,sample){
  if(!bytes.length || bytes.length>4*1024*1024) throw Error('每个回存文件须在 4 MB 以内。')
  const data=/\.json$/i.test(name)
    ? JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes).replace(/^\uFEFF/,''))
    : parseBinary(bytes)
  if(!Array.isArray(data?.entries)) throw Error('文件缺少建筑列表。')
  if(sample && data.entries.length!==18) throw Error('需要完工后连家具一起重新保存的 18 件小样。')
  if(!sample && (!data.entries.length || data.entries.length>2000)) throw Error('每份回存文件须包含 1 到 2,000 件。')
  const {errors}=checkTemplate(data)
  if(errors.length || data.entries.some(e=>!Array.isArray(e.colors)||!e.skinData||
    arrays.some(k=>!Array.isArray(e.skinData[k]))||typeof e.skin!=='string'||
    !Number.isSafeInteger(e.skinVariant)||!Number.isSafeInteger(e.skinId))){
    throw Error('文件格式无法识别或缺少必要字段。请用模板锤重新保存为原生文件。')
  }
  if(data.entries.some(r=>r.skin==='None'&&r.skinData.stringParams.some(s=>s.startsWith('VRT^')))){
    throw Error('这是施工输入模板。请改选完工后在游戏里重新保存的文件。')
  }
  return data.entries
}
export const loadSample=(bytes,name)=>loadExport(bytes,name,true)
export const loadGroup=(bytes,name)=>loadExport(bytes,name,false)

function faultsFor(t,a,yaw=0) {
  const faults=[]
  if(a.structure!==t.structure || a.variant!==t.variant || a.bIsFlipped!==t.bIsFlipped) faults.push('建筑')
  if(rotationError(t.rot,a.rot,yaw)>.1) faults.push('朝向')
  if(colors(a)!==colors(t)) faults.push('染色')
  if(a.skin!==t.skin || a.skinId!==t.skinId || a.skinVariant!==t.skinVariant) faults.push('系列')
  if(!arrays.every(k=>JSON.stringify(a.skinData[k])===JSON.stringify(t.skinData[k]))) faults.push('变体')
  return faults
}

export function verifySample(want,actual){
  if(want.length!==18 || actual.length!==want.length) throw Error('请选 18 件小样。')
  // The six upright walls define a common forward axis. Use circular mean
  // to obtain the yaw even when some serialized values straddle +/-180.
  const wall=want[6].structure
  const walls=actual.filter(a=>a.structure===wall)
  if(walls.length!==6) throw Error('没有找到预期的六面石墙。请检查取样区域和材料。')
  const a0=center(want), b0=center(actual)
  const sum=f=>walls.reduce((s,e)=>s+f(e.rot.yaw*rad),0)
  const angle=Math.atan2(sum(Math.sin),sum(Math.cos))-want[6].rot.yaw*rad
  const c=Math.cos(angle), s=Math.sin(angle)
  const used=new Set()
  const rows=want.map((t,id)=>{
    const x=t.loc.x-a0[0], y=t.loc.y-a0[1], z=t.loc.z-a0[2]
    const pos=[b0[0]+c*x-s*y,b0[1]+s*x+c*y,b0[2]+z]
    const nearby=actual.filter(a=>Math.hypot(...axes.map((k,j)=>a.loc[k]-pos[j]))<=.1)
    if(nearby.length!==1 || used.has(nearby[0])) throw Error('无法按照 1 毫米容差唯一对位。请检查小样形状、方向和遗漏的装饰箱。')
    const a=nearby[0]
    used.add(a)
    return {id,actor:a,faults:faultsFor(t,a,angle/rad)}
  })
  return {rows,hits:rows.filter(r=>!r.faults.length).length,yaw:angle/rad}
}

// The wire class is independent of the expected class. row gets its
// eligibility bitset from the observed Blueprint calls on that actor.
export function simulate(rows,order){
  const chosen=order.slice()
  if(new Set(order).size!==order.length) throw Error('候选重复')
  let bind=null, correct=0,bare=0,bareChanged=0
  const detail=rows.map((r,idx)=>{
    let picked=0
    for(let j=0;j<chosen.length;j++){
      if(chosen[j]==='T'){
        if(!r.wire)continue
        chosen[j]=r.wire
        bind={index:idx,id:r.id,series:r.wire}
      }
      if(r.allow.includes(chosen[j])){picked=chosen[j];break}
    }
    // Payloads are independently checked in the report builder.
    const ok=picked===r.target
    if(!r.target){bare++; if(!ok)bareChanged++}
    else if(ok)correct++
    return {...r,picked,ok,idx}
  })
  return {detail,bind,correct,bare,bareChanged,skinned:rows.length-bare}
}

// Coordinates and base structure alone determine associations. Skin values
// must not break a geometric tie, otherwise a wrong variant can look correct.
// Each group can have a different save pivot and a different world yaw.
export function verifyGroups(expected,groups){
  if(!groups.length || groups.length>32 || groups.reduce((n,g)=>n+g.entries.length,0)>16000)
    throw Error('请一次选 1 到 32 份回存，合计不超过 16,000 条。')
  const classes=new Map(), spatial=new Map()
  function put(map,key,id){
    if(!map.has(key))map.set(key,[])
    map.get(key).push(id)
  }
  const cell=(x,y,z)=>[x,y,z].map(Math.round).join(',')
  expected.forEach((e,i)=>{
    put(classes,e.structure,i)
    const {x,y,z}=e.loc
    // Add adjacent rounded keys only at cell boundaries.
    const keys=v=>new Set([Math.round(v-.11),Math.round(v+.11)])
    for(const a of keys(x))for(const b of keys(y))for(const c of keys(z))put(spatial,cell(a,b,c),i)
  })
  function align({entries:obs,name}){
    const anchors=obs.filter(e=>Math.abs(Math.cos(e.rot.pitch*rad))>.01&&classes.has(e.structure))
      .sort((a,b)=>classes.get(a.structure).length-classes.get(b.structure).length)
    const candidates=new Map()
    let best=0
    for(const a of anchors.slice(0,3)){
      for(const id of classes.get(a.structure)){
        const b=expected[id]
        const yaw=b.rot.yaw-a.rot.yaw
        if(rotationError(a.rot,b.rot,yaw)>.1)continue
        const c=Math.cos(yaw*rad), s=Math.sin(yaw*rad)
        const ids=[],used=new Set()
        let score=0
        for(const e of obs){
          const u=e.loc.x-a.loc.x, v=e.loc.y-a.loc.y
          const x=b.loc.x+c*u-s*v,y=b.loc.y+s*u+c*v,z=b.loc.z+e.loc.z-a.loc.z
          const nearby=(spatial.get(cell(x,y,z))||[]).filter(i=>{
            const p=expected[i].loc
            return Math.hypot(p.x-x,p.y-y,p.z-z)<=.1
          })
          const j=nearby.length===1?nearby[0]:nearby.find(i=>expected[i].structure===e.structure)
          if(j===undefined || used.has(j))break
          ids.push(j);used.add(j)
          const t=expected[j]
          if(t.structure===e.structure && rotationError(e.rot,t.rot,yaw)<=.1)score++
          if(score+obs.length-ids.length<best)break
        }
        if(ids.length===obs.length && score>=best){
          if(score>best)candidates.clear()
          best=score
          candidates.set(ids.join(','),{ids,yaw})
        }
      }
    }
    if(!candidates.size)throw Error(name+' 无法对位。请只选本宫构件，并带上朝向明确的地基或墙。')
    if(candidates.size!==1 || best<Math.min(3,obs.length))throw Error(name+' 对位不唯一。请连同主楼或相邻的不对称构件一起回存。')
    return candidates.values().next().value
  }
  const rows=new Map(),reports=[]
  let overlaps=0
  for(const group of groups){
    if(!group.entries.length||group.entries.length>2000)throw Error('回存件数超出单锤范围。')
    const {ids,yaw}=align(group)
    reports.push({name:group.name,size:ids.length,yaw})
    ids.forEach((id,i)=>{
      const a=group.entries[i],t=expected[id]
      const record={id,actor:a,faults:faultsFor(t,a,-yaw),yaw}
      const old=rows.get(id)
      if(old){
        overlaps++
        if(faultsFor(old.actor,a,old.yaw-yaw).length || old.faults.join()!==record.faults.join())
          throw Error('两份文件中的 #'+id+' 状态不一致。请勿混合不同时期的回存。')
      }else rows.set(id,record)
    })
  }
  const all=Array.from(rows.values()).sort((a,b)=>a.id-b.id)
  const missing=expected.flatMap((_,id)=>rows.has(id)?[]:[id])
  const dressed=all.filter(r=>expected[r.id].skin!=='None'),bare=all.filter(r=>expected[r.id].skin==='None')
  const correct=dressed.filter(r=>!r.faults.length).length
  const untouched=bare.filter(r=>!r.faults.length).length
  const wrong=all.filter(r=>r.faults.length)
  return {groups:reports,rows:all,overlaps,missing,wrong,correct,dressed:dressed.length,untouched,bare:bare.length}
}
