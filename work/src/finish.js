import {palette,allowedSlots,paintMask,colorSlots,setColor} from '../paint/paint.js'
export function appearance(ui,ids,edit,after){
 const {entries,btn,row,note,esc,modal,on,$,close,toast,html,view}=ui
 const base=ids.map(i=>entries[i]),sample=base[0],active=base.map(e=>allowedSlots(e.structure))
 const zones=Array.from({length:6},(_,i)=>active.filter(a=>a.includes(i)).length)
 const current=colorSlots(sample)
 const unknown=base.filter(e=>paintMask(e.structure)===null).length
 const colors=palette.slice(1).map(p=>'<button class="dye" data-dye="'+p.id+'" aria-label="'+esc(p.zh+' '+p.id)+'" title="'+esc(p.zh+' · '+p.name+'  #'+p.id)+'" style="background:'+p.hex+'"></button>').join('')
 const tabs=zones.map((qty,i)=>{
  const common=base.every(e=>colorSlots(e)[i]===current[i])
  const col=common&&palette[current[i]]
  return '<button data-zone="'+i+'" title="区域 '+(i+1)+' · '+(common?(col?.zh||'未识别'):'多种颜色')+' · '+qty+' 件可染" '+(!qty&&!current[i]?'disabled':'')+'><i style="background:'+(common&&current[i]?col?.hex||'transparent':'transparent')+'"></i>'+(i+1)+'</button>'
 }).join('')
 const matches=base.filter(e=>view.surfaces.definitions(view.model(e)).some(a=>a.d?.mask||a.d?.kind==='glass')).length
 modal('外观 · '+ids.length+' 件可编辑',
 '<div class="finish"><h3>染色区域</h3><div class="zones"><button data-zone="-1">全部</button>'+tabs+'</div>'+
 '<div class="row"><span id="dyeText">保持原色</span><span class="spacer"></span>'+btn('dyeReset','清除该区')+btn('dyeUndo','取消染色修改')+'</div>'+
 '<div class="dyes">'+colors+'</div><div id="finishNote"></div>'+
 note('区域从 1 至 6，对应模板 colors[0] 至 [5]。玻璃片与泰克发光常用第 5 区。'+matches+' 件有可用分区材质。'+(unknown?unknown+' 件区域数据不完整，开放六区试色。':''))+
 row(btn('finishCancel','取消')+btn('finishApply','应用外观','primary'))+'</div>')
 let zone=-1,dye=null
 const pick=()=>{
  document.querySelectorAll('[data-zone]').forEach(el=>el.classList.toggle('on',+el.dataset.zone===zone))
  document.querySelectorAll('[data-dye]').forEach(el=>el.classList.toggle('chosen',+el.dataset.dye===dye))
  $('dyeText').textContent=dye==null?'未修改颜色':dye===0?'恢复默认色':palette[dye].zh+'   #'+dye
  $('dyeReset').textContent=zone<0?'清除全部':'清除该区'
  html('finishNote',note((zone<0?'所有开放区域':'第 '+(zone+1)+' 区')+' · '+(zone<0?zones.some(Boolean)?'按各件可染区域生效':'无已知开放区域':zones[zone]+' 件可染')+'。每次应用一组颜色，可重复打开继续修改。'))
  $('finishApply').disabled=dye==null
 }
 document.querySelectorAll('[data-zone]').forEach(el=>el.onclick=()=>{zone=+el.dataset.zone;pick()})
 document.querySelectorAll('[data-dye]').forEach(el=>el.onclick=()=>{dye=+el.dataset.dye;pick()})
 on('dyeReset',()=>{dye=0;pick()});on('dyeUndo',()=>{dye=null;pick()});on('finishCancel',close)
 pick()
 on('finishApply',()=>{
  let col=0
  const modified=base.map(x=>({...x}))
  try{
   for(const e of modified){
    const paint={structure:e.structure,colors:e.colors}
    if(dye!==null&&setColor(paint,zone,dye)){e.colors=paint.colors;col++}
   }
  }catch(err){html('finishNote',note(err.message));return}
  close();edit(()=>ids.forEach((i,j)=>entries[i]=modified[j]))
  after()
  toast('染色应用 '+col+' 件。可撤销。')
 })
}
