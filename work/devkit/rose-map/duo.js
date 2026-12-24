import {strFromU8,unzlibSync} from 'fflate'
import {verifySample,loadSample,simulate,verifyGroups,loadGroup} from './duo-core.js'
const el=id=>document.getElementById(id)
function read64(text){return Uint8Array.from(atob(text.trim()),c=>c.charCodeAt(0))}
const data=JSON.parse(strFromU8(unzlibSync(read64(el('payload').textContent))))
const fmt=n=>n.toLocaleString('zh-CN')
const T='T', A=48115, B=48117, C=48119, D=48121
const label={T:'模板皮肤',0:'无皮肤',[A]:'基础',[B]:'外墙',[C]:'花园',[D]:'家具灯具'}
const list=[T,B,A,D,C]
function make(parent,tag,txt='',cls=''){
  const e=document.createElement(tag);e.textContent=txt
  if(cls)e.className=cls
  parent.appendChild(e);return e
}
function button(parent,txt,callback,cls=''){
  const b=make(parent,'button',txt,cls);b.type='button';b.addEventListener('click',callback)
  return b
}
const names=[...data.views]
const split=el('split')
function change(){
  el('frame').style.setProperty('--split',split.value+'%')
  split.setAttribute('aria-valuetext','五锤占 '+split.value+'%')
  document.querySelector('.one').hidden=Number(split.value)<20
  document.querySelector('.two').hidden=Number(split.value)>80
}
split.oninput=change
change()
function photo(k){
  const token=String(k+1).padStart(2,'0')
  el('before').src='对照照片/five-'+token+'.png'
  el('after').src='对照照片/pair-'+token+'.png'
  for(const [j,b] of [...el('cameraNav').children].entries())b.setAttribute('aria-pressed',j===k)
  el('caption').textContent=names[k]+' · 拖动分界线查看两次真实拍摄。左侧五锤全还原，右侧两锤只选了模板皮肤。'
}
names.forEach((s,j)=>button(el('cameraNav'),s,()=>photo(j)))
photo(0)
for(const img of [el('before'),el('after')])img.onerror=()=>{
  el('caption').textContent='未找到照片。请先解压完整资料包，保留核对页旁的「对照照片」目录。'
}

function appearance(id,vrt){
  return (label[id]??('系列 '+id))+(id&&vrt?' · '+vrt.replaceAll('VRT^',''):'')
}
const sample=el('sampleResult')
function showSample(bytes,name){
  sample.replaceChildren()
  el('clear').hidden=false
  try{
    const rows=loadSample(bytes,name)
    const result=verifySample(data.mini,rows)
    make(sample,'b',name+' · 文件吻合 '+result.hits+' / 18')
    make(sample,'p',result.hits===18?'18 件都与设计一致。确认场内外观后再试两锤。':'请先查缺项，暂缓整宫施工。')
    const dl=make(sample,'details')
    dl.open=result.hits!==18
    make(dl,'summary','逐件看差异')
    const items=make(dl,'ol')
    for(const {actor:a,id,faults} of result.rows){
      const t=data.mini[id]
      const actual=appearance(a.skinVariant,a.skinData.stringParams.join(' '))
      const goal=appearance(t.skinVariant,t.skinData.stringParams.join(' '))
      make(items,'li',faults.length ? goal+' → '+actual+'　检查'+faults.join('、'):goal+'　吻合',faults.length?'fault':'')
    }
  }catch(e){make(sample,'p',String(e.message).slice(0,160),'fault')}
}
let request=0
async function file(f){
  if(!f)return
  const id=++request
  if(f.size>4194304 || !/\.(json|template)$/i.test(f.name)){
    el('clear').hidden=false
    sample.textContent='请选 4 MB 以内的 .template 或 .json 回存文件。'
    return
  }
  try{
    const bytes=new Uint8Array(await f.arrayBuffer())
    if(id===request)showSample(bytes,f.name)
  }catch(e){if(id===request)sample.textContent='文件读取失败，请换一个本机副本。'}
}
el('select').onclick=()=>el('file').click()
el('file').onchange=ev=>{file(ev.target.files?.[0]);ev.target.value=''}
el('example').onclick=()=>{request++;showSample(read64(data.saved),'DevKit 实测回存.template')}
el('clear').onclick=()=>{request++;sample.replaceChildren();el('clear').hidden=true}
for(const event of ['drop','dragover'])window.addEventListener(event,e=>e.preventDefault())
for(const event of ['dragover','dragleave','drop'])el('drop').addEventListener(event,e=>{
  e.preventDefault()
  el('drop').classList.toggle('active',event==='dragover')
  if(event==='drop')file(e.dataTransfer.files?.[0])
})
const groupResult=el('groupResult')
let returnRequest=0
el('groupClear').onclick=()=>{
  returnRequest++
  groupResult.replaceChildren()
  el('groupClear').hidden=true
}
el('importGroups').onclick=()=>el('groupFiles').click()
el('groupFiles').onchange=ev=>{
  const files=Array.from(ev.target.files||[])
  ev.target.value=''
  compareReturns(files)
}
el('groupExample').onclick=()=>compareReturns(data.returns.map(x=>new File([read64(x.content)],x.name)))
async function compareReturns(files){
  if(!files.length)return
  const number=++returnRequest
  groupResult.textContent='正在核对相对位置…'
  el('groupClear').hidden=false
  try{
    if(files.length>32 || files.reduce((n,f)=>n+f.size,0)>20*1024*1024 || files.some(f=>f.size>4194304||!/\.(json|template)$/i.test(f.name))){
      throw Error('请一次选择最多 32 个文件，单个不超过 4 MB，合计不超过 20 MB。')
    }
    const groups=[]
    let total=0
    for(const f of files){
      const bytes=new Uint8Array(await f.arrayBuffer())
      if(number!==returnRequest)return
      const entries=loadGroup(bytes,f.name)
      total+=entries.length
      if(total>16000)throw Error('合计不能超过 16,000 条，请减少重叠区域。')
      groups.push({name:f.name,entries})
    }
    const r=verifyGroups(data.design,groups)
    groupResult.replaceChildren()
    const ok=!r.missing.length&&!r.wrong.length
    make(groupResult,'b',ok?'2,148 件文件数据均与原稿吻合。':'本次覆盖 '+fmt(r.rows.length)+' / 2,148 件，未收录 '+fmt(r.missing.length)+' 件，发现差异 '+fmt(r.wrong.length)+' 件。')
    make(groupResult,'p','在已收录的构件中，带皮肤件吻合 '+fmt(r.correct)+' / '+fmt(r.dressed)+'，无皮肤件吻合 '+fmt(r.untouched)+' / '+fmt(r.bare)+'。合并了 '+fmt(r.overlaps)+' 条相同记录。')
    const list=(title,values,f)=>{
      if(!values.length)return
      const box=make(groupResult,'details')
      make(box,'summary',title+' · '+fmt(values.length))
      const ol=make(box,'ol')
      for(const x of values)make(ol,'li',f(x))
    }
    list('已读取文件',r.groups,x=>x.name+'　'+x.size+' 件')
    const names=new Map(data.rows.map(r=>[r.id,r.name]))
    list('查看差异',r.wrong,r=>{
      const t=data.design[r.id],a=r.actor
      const display=e=>appearance(e.skinVariant,e.skinData.stringParams.join(' '))
      return '#'+r.id+' '+names.get(r.id)+'　'+r.faults.join('、')+'　原稿 '+display(t)+'　回存 '+display(a)
    })
    list('回存未收录，需补选或核对现场',r.missing,i=>'#'+i+' '+names.get(i))
  }catch(e){
    if(number!==returnRequest)return
    groupResult.replaceChildren()
    make(groupResult,'p',String(e.message).slice(0,195),'fault')
  }
}
const presets={recommended:[[T,B,A],[T,D]],actual:[[T],[T]],reverse:[[T,A,B],[T,D]],roof:[[T,B,A],[T,D,C]]}
let order=presets.recommended.map(a=>a.slice())
const stage=[1,2].map(n=>data.rows.filter(r=>r.stage===n))
let records=[],page=0
const perPage=12
function showRow(r){
  const body=el('text')
  body.replaceChildren()
  make(body,'h3','#'+r.id+' 　 '+r.name)
  const dl=make(body,'dl','','names')
  const add=(k,v)=>{make(dl,'dt',k);make(dl,'dd',v)}
  add('实际顺序','第 '+r.stage+' 锤 · 第 '+(r.built+1)+' 件')
  add('文件 / 上传下标',r.file+' / '+r.upload)
  add('相对坐标 XYZ',r.origin.join('，')+' cm')
  add('俯仰 / 偏航 / 翻滚',r.rot.join('°，')+'°')
  add('实测实体',r.actor)
  add('文件皮肤系列',r.wire?label[r.wire]:r.target?'空，保留变体':'空')
  add('文件变体',r.vrt||'无')
  add('适用系列',r.allow.map(s=>label[s]).join('、')||'无')
  add('目标 / 实测',appearance(r.target,r.vrt)+' / '+appearance(r.seen,r.actual))
  add('当前推演',appearance(r.picked,r.vrt))
  add('目标模型',r.want||'无可见网格')
  add('两锤实测模型',r.model||'无可见网格')
  el('detail').showModal()
}
el('close').onclick=()=>el('detail').close()
const filters={
 all:()=>true,wrong:r=>!r.ok,miss:r=>r.seen!==r.target||r.vrt!==r.actual,
 seams:r=>[1563,1564,1565,1566,1678,1679,1680,1681].includes(r.id),
 late:r=>[1517,1519,1632,1634,1682,1683,1684].includes(r.id),
 anchor:r=>[378,603].includes(r.id),bare:r=>!r.target
}
function renderRows(){
  const query=el('search').value.trim().replace(/^#/,'')
  const check=filters[el('filter').value]
  const found=records.filter(r=>check(r)&&(!query||String(r.id)===query||r.name.includes(query)))
  const count=Math.max(1,Math.ceil(found.length/perPage))
  page=Math.max(0,Math.min(page,count-1))
  el('pageInfo').textContent=fmt(found.length)+' 件　'+(page+1)+' / '+count+' 页'
  el('prev').disabled=page===0;el('next').disabled=page===count-1
  const tbody=el('rows')
  tbody.replaceChildren()
  if(!found.length)make(make(tbody,'tr'),'td','没有符合筛选条件的构件。').colSpan=7
  for(const r of found.slice(page*perPage,(page+1)*perPage)){
    const line=make(tbody,'tr')
    button(make(line,'td'),'#'+r.id,()=>showRow(r),'link')
    make(line,'td','锤 '+r.stage+' · '+fmt(r.idx+1))
    make(line,'td',r.name)
    make(line,'td',r.wire?label[r.wire]:(r.target?'保留参数':'无皮肤'))
    make(line,'td',appearance(r.target,r.vrt))
    make(line,'td',appearance(r.seen,r.actual),filters.miss(r)?'wrong':'')
    make(line,'td',appearance(r.picked,r.vrt),r.ok?'':'wrong')
  }
}
const refresh=()=>{page=0;renderRows()}
el('search').oninput=refresh
el('filter').onchange=refresh
el('prev').onclick=()=>{page--;renderRows()}
el('next').onclick=()=>{page++;renderRows()}
function render(focus){
  const root=el('menus');root.replaceChildren()
  let correct=0, total=0, changed=0
  records=[]
  for(const p of el('presets').children)p.setAttribute('aria-pressed',JSON.stringify(order)===JSON.stringify(presets[p.dataset.preset]))
  stage.forEach((rows,i)=>{
    const a=make(root,'article')
    const report=simulate(rows,order[i])
    records.push(...report.detail)
    const head=make(a,'div','','row')
    make(head,'h3',i===0?'第一锤 · 主楼和花园':'第二锤 · 屋顶和内饰')
    make(head,'b',fmt(report.correct)+' / '+fmt(report.skinned))
    const opts=make(a,'div','','options')
    list.forEach(id=>{
      const b=button(opts,label[id],()=>{order[i].push(id);render('remove-'+i+'-'+id)})
      b.id='add-'+i+'-'+id;b.disabled=order[i].includes(id)
      b.setAttribute('aria-label','第'+(i+1)+'锤添加'+label[id])
    })
    const slots=make(a,'div','','slots')
    order[i].forEach((id,n)=>{
      const b=button(slots,(n+1)+'　'+label[id],()=>{order[i].splice(n,1);render('add-'+i+'-'+id)})
      b.id='remove-'+i+'-'+id
      b.title='移除'+label[id]
    })
    if(!slots.childElementCount)make(slots,'small','未选任何皮肤，按跳过完工选肤计算。')
    const bind=report.bind
    make(a,'p',bind?'第 '+fmt(bind.index+1)+' 件（#'+bind.id+'）将模板皮肤确定为'+label[bind.series]+'系列。':'模板皮肤未选或没有读到系列。')
    const bad=report.detail.find(r=>!r.ok)
    if(bad)make(a,'strong','首个差异　#'+bad.id+' '+bad.name+' · '+label[bad.target]+' → '+label[bad.picked])
    else make(a,'b','当前顺序可覆盖本锤的全部外观。')
    make(make(a,'div','','ratio'),'span').style.width=((report.correct+report.bare-report.bareChanged)*100/rows.length)+'%'
    correct+=report.correct;total+=report.skinned;changed+=report.bareChanged
  })
  el('score').textContent=fmt(correct)+' / '+fmt(total)
  el('impact').textContent=changed?'原本无皮肤的构件中有 '+changed+' 件被误套':'201 件无皮肤构件均保留原样'
  if(focus)el(focus)?.focus({preventScroll:true})
  refresh()
}
for(const b of el('presets').children)b.onclick=()=>{
  order=presets[b.dataset.preset].map(s=>s.slice());render()
}
render()
