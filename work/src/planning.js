import {checkPlacement,collisionWire} from '../collision/collision.js'
import {batchSize,batchDelay} from '../order/plan.js'
import {asCSV} from '../order/simulate.js'

const status={foundation:'地基',pillar:'直连柱',linked:'链内',conditional:'支撑待核',overhang:'超距',exempt:'免检',unknown:'缺数据'}
const kinds={component:'独立碰撞组件',mesh:'网格简化碰撞体',probe:'放置探针',unknown:'资料缺失'}
const num=x=>Math.round(x*10)/10
const counter=(a,fn)=>a.reduce((n,x)=>n+!!fn(x),0)
export function inspection(ui,i,analysis,chain,wire){
 const {block,kv,note,row,btn,entries,catalog,esc}=ui
 const entry=entries[i],s=analysis?.support[i],r=analysis?.plan.rows[i]
 const geom=collisionWire(catalog,entry)
 const pairs=(analysis?.collisions??checkPlacement(catalog,entries,entry,{index:i})).issues.filter(p=>p.i===i||p.j===i)
 const text=s?'<p class="'+(s.state==='conditional'||s.state==='overhang'?'amber':'')+'">'+esc(s.summary)+'</p>'+
  (s.distance!=null&&s.limit!=null?kv('水平距离 / 上限',num(s.distance)+' / '+num(s.limit)+' cm'):'')+
  (s.chain.length>1?'<div class="chain">'+s.chain.map(j=>'<button data-link="'+j+'">#'+j+'</button>').join('<small>→</small>')+'</div>':'')+
  kv('排序组',r.phase===0?'锁定底图':(r.base?'地基':'普通')+' · Z '+r.key)+
  (r.phase===0?'':kv('候选顺序 / 推演批次',(r.pos+1)+' / '+(r.phase>0?r.phase:'待核'))+
  note(r.reason+(r.parent>=0?' · 前件 #'+r.parent:'')+(r.tie?' · 同分顺序可能变化':''))):note('计算整栋建筑，查看当前件的支撑路径与施工批次。')
 return block('支撑与施工',text+row(btn('trace',s?(chain?'隐藏链路':'显示链路'):'计算支撑',chain?'on':'')+btn('jumpPlan','施工预演')))+
  block('碰撞边界',kv('来源',(kinds[geom.kind]||'未知')+(geom.envelope?' · 近似包围盒':''))+
   (geom.positions.length?btn('collisionBox',wire.length?'隐藏碰撞线框':'显示碰撞线框','whole'+(wire.length?' on':'')):'')+
   (wire.length?note('青色为当前件，橙色为相交件。'):'')+
   (pairs.length?pairs.slice(0,25).map(p=>'<button class="flat amber" data-other="'+(p.i===i?p.j:p.i)+'"><span>#'+(p.i===i?p.j:p.i)+' · '+esc(p.reason)+'</span><samp>'+p.depth+' cm</samp></button>').join(''):geom.positions.length?note('过滤吸附接缝后未发现明显交叠。'):''))
}
export function review(ui,a){
 const {block,kv,btn,note,issue,esc}=ui
 const s=a.support,c=a.collisions,p=a.plan
 const n=state=>counter(s,x=>x.state===state)
 const risk=s.filter(x=>['conditional','overhang','unknown'].includes(x.state))
 const heavy=c.issues.filter(x=>x.state==='overlap')
 const links=c.issues.slice().sort((a,b)=>Number(b.state==='overlap')-Number(a.state==='overlap')||b.depth-a.depth)
 return block('自动建造预演',kv('已排入 / 待核',p.order.length-p.pending.length+' / '+p.pending.length)+kv('推演批次',p.batches.length)+btn('goPlan','逐批预览施工','primary whole'))+
  block('结构支撑',kv('地基 / 直连柱',n('foundation')+' / '+n('pillar'))+kv('支撑链内 / 免检',n('linked')+' / '+n('exempt'))+
   kv('超距 / 待核 / 未知',[n('overhang'),n('conditional'),n('unknown')].join(' / '))+
   (risk.length?'<details class="proof"><summary>查看 '+risk.length+' 件</summary>'+risk.map(x=>issue(x.index,status[x.state])).join('')+'</details>':'')+
   note(p.terrain?'已按当前场地采样，未命中的地基不计入支撑起点。':'按吸附关系重建支撑链。模板不含地形，地基和柱脚仍需核对实际接地。'))+
  block('碰撞复核',kv('有形体或探针 / 缺数据',c.checked+' / '+c.unknown.length)+kv('静态重叠 / 可能相交',heavy.length+' / '+(c.issues.length-heavy.length)+' 对')+
   (c.truncated?'<p class="amber">已达到本次计算上限，结果不完整。</p>':'')+
   (links.length?'<div class="risklist">'+links.slice(0,300).map(x=>'<button class="flat" title="'+esc(x.reason)+'" data-pair="'+x.i+','+x.j+'"><span>#'+x.i+' × #'+x.j+' · '+(x.state==='overlap'?'重叠':'待核')+'</span><samp>'+x.depth+' cm</samp></button>').join('')+'</div>':'')+
   note((links.length>300?'列出前 300 对。':'')+'点击编号对查看线框。显示最小分离深度，常见吸附接缝已过滤，有意穿插仍可能出现。'))
}
export function construction(ui,a,step,playing){
 const {block,kv,btn,note,row,issue,esc,entries,label}=ui
 const p=a.plan,n=p.batches.length,queued=p.order.length-p.pending.length,done=step===null?queued:p.batches.slice(0,step).reduce((n,x)=>n+x.length,0)
 const ids=step===null?[]:p.batches[step-1]||[]
 const current=ids.map(i=>issue(i,p.rows[i].parent>=0?'前件 #'+p.rows[i].parent:p.rows[i].base?'地基组':'独立')).join('')
 return block('',row('<em>自动建造 · 离线推演</em><span class="spacer"></span>'+btn('batchCsv','导出 CSV'))+
  '<div class="figures"><div><b>'+queued+'</b>排入</div><div><b>'+p.pending.length+'</b>待核</div><div><b>'+n+'</b>批次</div></div>'+
  (p.fixed?kv('锁定底图',p.fixed+' 件视为已建'):'')+
  '<label class="toggle">柱脚接地<select id="assume" '+(p.terrain?'disabled':'')+'><option value="none">'+(p.terrain?'地形采样':'不预设')+'</option><option value="bottom" '+(p.pillars==='bottom'?'selected':'')+'>每列底柱</option><option value="all" '+(p.pillars===true?'selected':'')+'>全部支撑柱</option></select></label>'+
  '<label class="toggle"><input type="checkbox" id="avoidOverlap" '+(p.avoidOverlap?'checked':'')+'>暂缓与已建件静态重叠的后放件</label>'+
  note(p.terrain?'使用地形面板的场地与高度。地基未接地或低层板被埋时暂缓，库存假定齐全。':'假设独立地基可落地、备料齐全。'+(p.pillars?'另假设 '+p.assumptions+' 根柱脚接地。':'可切换柱脚条件对照结果。')+'碰撞暂缓仅供排查。'))+
  block('施工进度',kv(step===null?'完整模型':'第 '+step+' / '+n+' 批',step===null?entries.length+' 件':done+' / '+queued+' 件')+
   '<input aria-label="施工批次" id="batchSlider" type="range" min="0" max="'+n+'" value="'+(step??n)+'" '+(n?'':'disabled')+'>'+
   row(btn('batchPrev','上一批')+btn('batchPlay',playing?'暂停':'播放','primary')+btn('batchNext','下一批'))+
   row(btn('batchFirst','回到起点')+btn('batchAll','完整模型',step===null?'on':''))+
   (step==null?note('拖动进度或播放。当前批次以青色高亮，点击单件可回到完整模型查看支撑。'):current||note('当前仅显示已建底图。')))+
  (p.pending.length?block('待复核 · '+p.pending.length,note('未找到满足当前假设的先行条件。游戏中的外部支撑和地形可能改变结果。')+
   '<div class="risklist">'+p.pending.map(i=>issue(i,esc(p.rows[i].reason))).join('')+'</div>'):'')+
  block('候选顺序','<div class="row"><input aria-label="原构件编号" id="locateNum" type="number" min="0" max="'+(entries.length-1)+'" placeholder="原构件编号 0–'+(entries.length-1)+'">'+btn('locateEntry','定位')+'</div>'+kv('高度组',p.bands+' 组')+kv('跳过后再排入',counter(p.rows,r=>r.deferred&&r.phase>0)+' 件')+
   note('先分地基组与普通组，各按高度组升序。组内按 X＋Y 交替正反排列。相同分值的先后可能变化。')+
   '<details class="proof"><summary>查看候选序号与原件编号</summary><div class="risklist">'+p.order.map(i=>'<button class="flat" data-index="'+i+'"><span>'+(p.rows[i].pos+1)+'　#'+i+' '+esc(label(entries[i].structure))+'</span><samp>'+(p.rows[i].phase>0?'批 '+p.rows[i].phase:'待核')+'</samp></button>').join('')+'</div></details>')+
  block('推演条件',note('DevKit 默认每批最多 '+batchSize+' 件，间隔参数 '+batchDelay+' 秒。播放已加速。每批重新扫描，暂时缺少前件会跳过。仅反向连接表示已建邻件可以吸向当前件，当前件未找到正向吸附证据。未计入游戏库存、权限、动态碰撞与服务端回调。')+note('施工视图只影响显示与 CSV。模板锤 JSON 保留原始顺序与对位索引。'))
}
export function downloadPlan(ui,a){ui.download(asCSV(a.plan,ui.entries,ui.label),'-施工推演.csv','text/csv')}
