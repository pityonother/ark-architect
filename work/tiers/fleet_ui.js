import {describePlan,labelFor} from './fleet_export.js'
const $=id=>document.getElementById(id)
const fmt=n=>n.toLocaleString('en-US')
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const active=r=>r.fix&&r.fix.mode!=='limit'
const label=r=>r.fix?.mode==='full'?'整份调序':r.fix?.mode==='phase'?'分段后装':r.fix?.mode==='limit'?'超长分段':!r.swaps?'原件保留':'原序保留'
const filters=[
 ['fixed','已自动调整',active],
 ['risk','常规新增',r=>r.fresh],
 ['residual','常规仍有命中',r=>r.left],
 ['full','整份调序',r=>r.fix?.mode==='full'],
 ['phase','分段后装',r=>r.fix?.mode==='phase'],
 ['ground','仅柱脚接地',r=>r.ground&&!r.fresh],
 ['unassigned','未排入的接触',r=>r.potential],
 ['added','新增静态相交',r=>r.add],
 ['limit','超过 2,000 件',r=>r.fix?.mode==='limit'],
 ['all','所有版本',()=>true]
]
const choice=(k,v)=>'<option value="'+esc(k)+'">'+esc(v)+'</option>'
const meter=(k,n,note)=>'<div><small>'+k+'</small><b>'+fmt(n)+'</b><span>'+note+'</span></div>'
const pathText=k=>({main:'预排序',saved:'文件顺序',ground:'底柱接地'})[k]
const post=x=>Object.values(x.paths).some(v=>!v)
export function versionDetails(element,r,inspect,save){
 const info=r.fix?.mode==='phase'?'<div class="flStage"><b>01　主体</b><span>同一原点、同一朝向　→</span><b>02　后装 '+r.fix.delay.length+' 件</b></div>':''
 const pairs=[...(r.contacts||[])].sort((x,y)=>Number(post(y))-Number(post(x)))
 element.innerHTML='<section class="flSummary"><div><b>默认施工版　·　'+esc(labelFor(r))+'</b><button id="flExport">下载'+(r.fix&&r.fix.mode!=='full'?'分段包':'施工版')+'</button></div>'+
  '<p>'+esc(describePlan(r).replace(labelFor(r)+' ',''))+'</p>'+info+
  (r.fresh?'<p>调序前，预排序命中 '+r.main+' 对，文件顺序命中 '+r.saved+' 对。合并去重共 '+r.fresh+' 对。</p>':'')+
  (pairs.length?'<details><summary>换材新增放置命中 · '+pairs.length+' 对，按原构件编号定位</summary><div class="flPairs">'+pairs.map((p,i)=>'<button data-flpair="'+i+'"><b>#'+p.first+' '+esc(p.names[0])+' → #'+p.last+' '+esc(p.names[1])+'</b><span>'+Object.entries(p.paths).map(([k,v])=>pathText(k)+(v?'已消除':'仍命中')).join(' · ')+'</span></button>').join('')+'</div></details>':'')+
  '<small>下方为调序前的检测明细，沿用作者原编号。导出时已自动采用上方的施工版。</small></section>'
 $('flExport').onclick=save
 for(const el of element.querySelectorAll('[data-flpair]'))el.onclick=()=>inspect(pairs[+el.dataset.flpair])
}
export function makeFleet({db,lib,tiers,cover,dialog,open,save}){
 if(!db)return null
 const all=[]
 for(const w of lib.items)for(const f of w.files){
  const file=db.files[f.hash]
  if(!file)continue
  const query=[w.title,w.by,f.name,w.id].join(' ').toLowerCase()
  for(const r of file.rows)all.push({w,f,r,query})
 }
 const score=({r})=>(r.fresh?1e6:0)+(r.fresh-r.left)*1000+r.ground*10+Number(!!r.fix)
 all.sort((a,b)=>score(b)-score(a)||Number(a.w.id)-Number(b.w.id)||a.f.order-b.f.order)
 let state={mode:'fixed',tier:'',query:'',pve:false,page:0}
 function show(){
  const s=db.stats
  dialog('fleet','施工版本库',
   '<div class="flWrap"><div class="flStats">'+meter('离线检查',s.runs,fmt(Object.keys(db.files).length)+' 份去重文件 × 6 种材质')+
   meter('常规新增命中',s.regularPairs,'涉及 '+s.fresh+' 个换材版本')+
   meter('自动消除',s.regularPairs-s.leftPairs,s.normalDone+' 个版本的常规新增已清零')+
   meter('仍有命中',s.leftPairs,'分布在 '+s.left+' 个版本')+'</div>'+
   '<div class="flTools"><input id="flSearch" type="search" placeholder="搜索作品、作者或 #编号" aria-label="搜索施工版本">'+
   '<select id="flTier" aria-label="筛选材质">'+choice('','全部材质')+tiers.map(k=>choice(k,k)).join('')+'</select>'+
   '<select id="flMode" aria-label="筛选施工结果">'+filters.map(([k,v])=>choice(k,v)).join('')+'</select>'+
   '<button id="flPve" aria-pressed="false">仅 PvE</button></div>'+
   '<div id="flCount" role="status"></div><div id="flList"></div><div id="flPager"></div>'+
   '<p class="flFoot">默认导出保留全部构件和温室。静态相交只表示形状重叠，常规新增按预排序与文件顺序去重。接地假设单列。未运行游戏或模拟具体场地。</p></div>')
  $('flSearch').value=state.query;$('flTier').value=state.tier;$('flMode').value=state.mode
  const pageSize=12
  function render(page=0){
   state.page=page
   const q=state.query.trim().toLowerCase(),id=q.match(/^#(\d+)$/)?.[1],fn=filters.find(v=>v[0]===state.mode)[2]
   const seen=new Set(),list=[]
   for(const x of all){
    if(state.tier&&x.r.target!==state.tier||!fn(x.r)||state.pve&&x.w.mode!=='pve')continue
    if(id?x.w.id!==id:q&&!x.query.includes(q))continue
    const key=x.f.hash+x.r.id
    if(seen.has(key))continue
    seen.add(key);list.push(x)
   }
   const count=Math.ceil(list.length/pageSize)||1,items=list.slice(page*pageSize,page*pageSize+pageSize)
   $('flCount').textContent=fmt(list.length)+' 个去重版本　·　同源作品共用施工版，输入 #编号 可查对应原作'
   $('flPve').setAttribute('aria-pressed',state.pve)
   $('flPve').classList.toggle('on',state.pve)
   $('flList').innerHTML=items.map(({w,f,r},i)=>{
    const z=r.fix&&r.fix.mode!=='full'
    const norm=r.fresh?'常规 '+r.fresh+' → '+r.left+' 对':r.ground?'接地 '+r.ground+' → '+r.groundLeft+' 对':r.potential?'未排入 '+r.potential+' 对':r.swaps?'未见新增命中':'无构件换材'
    const label2=r.fix?.mode==='phase'?'后装 '+r.fix.delay.length+' 件':r.fix?.mode==='full'?'重排 '+r.fix.moved+' 个索引':'静态新增 '+r.add+' 对'
    return '<article class="flRow" data-flid="'+esc(w.id)+'" data-version-material="'+r.id+'">'+
     (w.photo?'<img alt="" loading="lazy" src="'+cover(w)+'">':'<div class="flThumb" aria-hidden="true">#'+esc(w.id)+'</div>')+'<div class="flName"><b title="'+esc(w.title)+'">'+esc(w.title)+'</b><span>#'+esc(w.id)+' · 第 '+f.order+' 份 · '+fmt(f.n)+' 件 · 温室 '+f.green+'</span></div>'+
     '<strong>'+r.target+'</strong><div class="flMetric"><b class="'+(r.left||r.groundLeft?'flRisk':'')+'">'+norm+'</b><span>'+label(r)+' · '+label2+'</span></div>'+
     '<div class="flOps"><button data-flopen="'+i+'">预览</button><button data-flsave="'+i+'" title="直接下载默认施工版">下载 '+(z?'ZIP':'JSON')+'</button></div></article>'
   }).join('')||'<div class="flEmpty">当前筛选下没有版本。<button id="flReset">查看全部版本</button></div>'
   if($('flReset'))$('flReset').onclick=()=>{state={query:state.query,tier:'',pve:false,mode:'all',page:0};if(state.query&&!all.some(x=>x.query.includes(q.replace(/^#/,''))))state.query='';show()}
   for(const bt of document.querySelectorAll('[data-flopen]'))bt.onclick=()=>open(items[+bt.dataset.flopen])
   for(const bt of document.querySelectorAll('[data-flsave]'))bt.onclick=async()=>{
    bt.disabled=true
    try{await save(items[+bt.dataset.flsave]);bt.textContent='已生成'}catch(e){$('flCount').textContent=e.message}
    finally{bt.disabled=false}
   }
   $('flPager').innerHTML='<button id="flPrev" '+(!page?'disabled':'')+'>上一页</button><span>'+(page+1)+' / '+fmt(count)+'</span><button id="flNext" '+(page>=count-1?'disabled':'')+'>下一页</button>'
   $('flPrev').onclick=()=>render(page-1);$('flNext').onclick=()=>render(page+1)
   $('content').scrollTop=0
  }
  $('flSearch').oninput=()=>{state.query=$('flSearch').value;if(state.query)state.mode=$('flMode').value='all';render()}
  $('flMode').onchange=()=>{state.mode=$('flMode').value;render()}
  $('flTier').onchange=()=>{state.tier=$('flTier').value;render()}
  $('flPve').onclick=()=>{state.pve=!state.pve;render()}
  render(state.page)
 }
 return show
}
