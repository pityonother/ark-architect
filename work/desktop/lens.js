// Compare decoded, unaltered frames in source-pixel coordinates. CSS handles
// the synchronized view. Only the small measurement rectangle is read back.
const W=2228,H=1213,limit=(v,a,b)=>Math.min(b,Math.max(a,v))
const pct=(n,x)=>100*n/x+'%'
export const center=[W/2,H/2]
export function frame(point=center,zoom=1,size=[96,96]){
 if(![...point,...size,zoom].every(Number.isFinite)||size[0]<1||size[1]<1||size[0]>W||size[1]>H)
  throw Error('取样位置超出原图')
 const [w,h]=size.map(Math.round)
 zoom=limit(zoom,1,Math.min(8,W/w,H/h))
 const x=limit(Math.round(point[0]-w/2),0,W-w),y=limit(Math.round(point[1]-h/2),0,H-h)
 const width=W/zoom,height=H/zoom,cx=x+w/2,cy=y+h/2
 const left=limit(cx-width/2,0,W-width),top=limit(cy-height/2,0,H-height)
 return {x,y,w,h,cx,cy,left,top,width,height,zoom}
}
export function areaStats(pixels){
 if(!pixels.length||pixels.length%4)throw Error('需要 RGBA 像素')
 const count=pixels.length/4,values=new Float32Array(count)
 let dark=0
 for(let n=0,k=0;n<count;n++,k+=4){
  const v=.2126*pixels[k]+.7152*pixels[k+1]+.0722*pixels[k+2]
  values[n]=v
  if(v<64)dark++
 }
 values.sort()
 const median=(values[(count-1)>>1]+values[count>>1])/2
 return {median:Math.round(median),dark:Math.round(1000*dark/count)/10}
}
export function photoLens(dialog,regions,angles,selectCamera){
 const bar=document.createElement('section')
 bar.id='photoFocus'
 bar.setAttribute('aria-label','同机位局部放大与亮度读取')
 bar.innerHTML='<label>局部 <select id="photoRegion" aria-label="局部细节"><option value="">自由选点</option></select></label>'+
  '<div role="group" aria-label="同步放大倍数">'+[1,2,4,8].map(n=>'<button type="button" data-zoom="'+n+'">'+(n===1?'全图':n+'×')+'</button>').join('')+
  '</div><small>点任一照片同步放大，拖动或按方向键移动金框。</small>'
 dialog.querySelector('nav').after(bar)
 const pick=bar.querySelector('select')
 const opts=(regions||[]).filter(r=>angles.includes(r.number)&&Array.isArray(r.rect)&&r.rect.length===4)
 opts.forEach((r,i)=>pick.add(new Option(r.camera+' · '+r.name,String(i))))
 pick.hidden=!opts.length
 pick.parentElement.hidden=!opts.length
 const buttons=[...bar.querySelectorAll('button')]
 const canvas=document.createElement('canvas')
 const ctx=canvas.getContext('2d',{willReadFrequently:true})
 let state=frame(),windows=[],camera=0,timer,busy=false
 function read(){
  if(!dialog.open)return
  const {x,y,w,h}=state
  try{
   if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h}
   for(const {image,stat}of windows){
    ctx.drawImage(image,x,y,w,h,0,0,w,h)
    const data=areaStats(ctx.getImageData(0,0,w,h).data)
    stat.textContent='金框 '+w+' × '+h+' px　中位亮度 '+data.median+'　暗部 '+data.dark.toFixed(1)+'%'
   }
  }catch{
   for(const {stat}of windows)stat.textContent='当前照片不支持读取像素'
  }
 }
 function redraw(changed=false){
  clearTimeout(timer)
  const {x,y,w,h,left,top,width,height,zoom}=state
  const selecting=zoom>1||pick.value!==''
  buttons.forEach(b=>b.setAttribute('aria-pressed',String(+b.dataset.zoom===zoom)))
  for(const {image,stat,mark,holder} of windows){
   Object.assign(image.style,{width:pct(W,width),height:pct(H,height),left:pct(-left,width),top:pct(-top,height)})
   holder.classList.toggle('magnified',selecting)
   Object.assign(mark.style,{left:pct(x-left,width),top:pct(y-top,height),width:pct(w,width),height:pct(h,height)})
   mark.hidden=stat.hidden=!selecting
   if(selecting)stat.textContent='正在读取金框内的原图像素…'
  }
  if(!selecting)return
  if(changed)timer=setTimeout(read,90)
  else read()
 }
 function free(x,y,zoom,moving=false){
  pick.value=''
  state=zoom===1?frame():frame([x,y],zoom)
  redraw(moving)
 }
 function tap(holder,e){
  const rect=holder.getBoundingClientRect()
  return [state.left+(e.clientX-rect.left)*state.width/rect.width,
          state.top+(e.clientY-rect.top)*state.height/rect.height]
 }
 function windowFor(image){
  const holder=document.createElement('div'),stat=document.createElement('small'),mark=document.createElement('i')
  holder.className='photoWindow'
  holder.tabIndex=0
  holder.setAttribute('aria-label',image.alt+'，按回车放大，方向键移动，Home 回到全图')
  mark.setAttribute('aria-hidden','true')
  let pressed=null
  holder.onpointerdown=e=>{
   if(busy||!e.isPrimary||e.button!==0)return
   holder.setPointerCapture(e.pointerId)
   pressed={start:[e.clientX,e.clientY],frame:state,moved:false}
  }
  holder.onpointermove=e=>{
   if(!pressed||!e.isPrimary||busy)return
   const {frame:t,start:[sx,sy]}=pressed,dx=e.clientX-sx,dy=e.clientY-sy
   if(!pressed.moved&&Math.hypot(dx,dy)<4)return
   pressed.moved=true
   if(t.zoom===1)return
   const rect=holder.getBoundingClientRect()
   free(t.cx-dx*t.width/rect.width,t.cy-dy*t.height/rect.height,t.zoom,true)
  }
  holder.onpointerup=e=>{
   if(!pressed||!e.isPrimary)return
   const move=pressed.moved
   pressed=null
   if(busy)return
   if(move&&state.zoom!==1){redraw();return}
   const [x,y]=tap(holder,e)
   free(x,y,state.zoom===1?4:state.zoom)
  }
  holder.onlostpointercapture=holder.onpointercancel=()=>{pressed=null}
  holder.onkeydown=e=>{
   if(busy)return
   const s=e.shiftKey?64:8
   const d={ArrowUp:[0,-s],ArrowDown:[0,s],ArrowLeft:[-s,0],ArrowRight:[s,0],Enter:[0,0],Home:[0,0]}[e.key]
   if(!d)return
   e.preventDefault();e.stopPropagation()
   free(state.cx+d[0],state.cy+d[1],e.key==='Home'?1:state.zoom===1?4:state.zoom,true)
  }
  image.draggable=false
  holder.append(image,mark)
  return {image,holder,stat,mark}
 }
 function preset(){
  const r=opts[pick.value]
  if(!r)return free(...center,1)
  const [x,y,w,h]=r.rect
  const zoom=[4,2,1].find(z=>w*z<W*.85&&h*z<H*.85)||1
  state=frame([x+w/2,y+h/2],zoom,[w,h])
  redraw()
 }
 buttons.forEach(b=>b.onclick=()=>free(state.cx,state.cy,+b.dataset.zoom))
 pick.onchange=async()=>{
  const next=opts[pick.value]
  if(next&&next.number!==camera){
   const wanted=pick.value
   await selectCamera(next.number)
   if(camera!==next.number){pick.value='';return}
   pick.value=wanted
  }
  preset()
 }
 return {
  busy(flag){busy=flag;[...buttons,pick].forEach(b=>b.disabled=flag)},
  display(index,panels,frames){
   if(index!==camera){state=frame();pick.value='';camera=index}
   windows=frames.map(([image,label],i)=>{
    const v=windowFor(image),desc=document.createElement('figcaption')
    desc.append(label,v.stat)
    panels[i].replaceChildren(v.holder,desc)
    return v
   })
   redraw()
  },
  dispose(){clearTimeout(timer);windows=[];canvas.width=canvas.height=1}
 }
}
