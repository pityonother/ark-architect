// Shared copy and the downloaded worksheet use original, zero-based template indices.
export const verdict={filtered:'规则过滤',clear:'检测盒未碰到',hit:'检测命中',unknown:'信息不足'}
export const ranks={new:'新增命中',inherited:'原搭配也命中',order:'顺序敏感',filtered:'规则过滤',clear:'检测盒未碰到',unknown:'待核对'}
export const priority={new:0,inherited:1,order:2,unknown:3,filtered:4,clear:5}
export function explain(p){
 if(!p)return '没有可用施工顺序'
 const names={
  disabled:'待放构件未启用普通侵占检测',
  parent:'候选吸附点设置了忽略父件',
  snap:'候选吸附点允许跳过侵占检测',
  mask:'待放件的忽略掩码 '+p.ignore+' 包含已建件的类型位 '+p.otherFlags,
  different:'待放件类型值 '+p.flags+' 与已建件 '+p.otherFlags+' 不同，按本机默认规则忽略异类',
  tag:'已建件标签在待放件的忽略列表中',
  only:'已建件不在允许检测的类型范围内',
  outside:'普通放置检测盒及其扫掠范围均未碰到已建件',
  probe:'检测区域碰到已建件，仍需核对实际通道和吸附点',
  special:'存在特殊放置流程，无法仅凭普通检测盒判定',
  shape:'存在翻面、替代检测范围或近似碰撞体，需复核',
  channel:'组件关闭了碰撞，或使用未确认的通道响应，无法按普通碰撞体推断',
  missing:'缺少可验证的构件或碰撞数据'
 }
 return names[p.reason]||verdict[p.state]
}
export function description(p){
 if(!p?.count)return explain(p)
 return explain(p)+'。半尺寸 '+p.half.join(' × ')+' cm，'+p.points+' / '+p.count+' 个检测位置与碰撞体相交'+(p.count>1?'，扫掠相交 '+p.sweeps+' / '+(p.count-1):'')
}
export function bitCounts(report){
 const pairs=report.pairs
 const all=[...pairs,...report.scan.outside]
 const count=k=>pairs.filter(p=>p.rank===k).length
 const extra=all.filter(p=>p.rank==='new').length
 return {extra,watched:pairs.filter(p=>p.known?.exact.files).length,
  baseline:count('inherited'),unknown:count('unknown'),sensitive:count('order'),excluded:count('filtered'),clear:count('clear')}
}
export const numbers=ids=>ids.map(i=>'#'+i).join('、')
export const batch=(p,i)=>p.rows[i].phase===0?'已建':p.rows[i].phase<0?'待排':'第 '+p.rows[i].phase+' 批'
export function ordered(pair,plan,file=false){
 const ids=file?pair.file:pair.placed?[pair.first,pair.last]:null
 return !ids?'缺少可推演顺序':ids.map(i=>'#'+i+'（'+batch(plan,i)+'）').join(' → ')
}
const field=x=>typeof x==='number'&&Number.isFinite(x)?String(x):'"'+String(x??'').replace(/^\s*[=+@-]/,"'$&").replaceAll('"','""')+'"'
const csv=rows=>'\uFEFF'+rows.map(line=>line.map(field).join(',')).join('\r\n')
export function reportCSV(r,doc,label){
 const name=i=>label(doc.entries[i].structure)
 const list=[['项目','先放编号','先放件','后放编号','后放件','静态穿入 cm','离线分类','DevKit 预排','文件顺序','类型值（待放 / 已建）','待放忽略掩码','正向结果','反向结果','原搭配同方向','检测位置','几何命中','扫掠命中','本机规则','同类同姿态文件','其中这两件无皮肤','样本编号','推演吸附目标','推演支撑根','自动建造实测']]
 const covered=new Set()
 for(const p of [...r.pairs,...r.scan.outside]){
  const t=p.test,w=p.known?.exact,q=r.after.plan.rows[p.last]
  covered.add(p.first+'-'+p.last)
  list.push([p.extra?'其他新增放置命中':'新增静态相交',p.first,name(p.first),p.last,name(p.last),p.depth,ranks[p.rank],
   ordered(p,r.after.plan),ordered(p,r.after.file,true),t.flags+' / '+t.otherFlags,t.ignore,
   verdict[t.state],verdict[p.reverse.state],verdict[p.original.state],t.count,t.points,t.sweeps,explain(t),w?.files??'未索引',w?.bare,
   w?.examples.map(e=>'#'+e.id).join('、'),q.parent>=0?q.parent:'',q.root>=0?q.root:'','未进行'])
 }
 for(const h of r.scan.hits){
  if(covered.has(h.first+'-'+h.last))continue
  list.push(['其他放置命中',h.first,name(h.first),h.last,name(h.last),'',h.inherited?'原搭配也命中':'需复核',
    ordered({...h,placed:true},r.after.plan),'','','','检测命中','',h.inherited?'检测命中':'','',h.points,h.sweeps,'','','','','','','未进行'])
 }
 return csv(list)
}
export function stepsCSV(stage,doc,label){
 const rows=[['完整模板补件编号','补件名称','完整模板吸附对象','主体文件吸附对象','吸附对象名称','在这些构件之后补放（完整编号）','吸附点','FROM','TO','X cm','Y cm','Z cm','Pitch','Yaw','Roll','翻面','说明']]
 for(const s of stage.steps){
  const e=doc.entries[s.i],p=doc.entries[s.j]
  rows.push([s.i,label(e.structure),s.j,s.mainIndex,label(p.structure),numbers(s.after),s.name,s.from,s.to,e.loc.x,e.loc.y,e.loc.z,e.rot.pitch,e.rot.yaw,e.rot.roll,!!e.bIsFlipped,'主体完成后手动补放，坐标相对模板原点，编号从 0 开始'])
 }
 return csv(rows)
}
