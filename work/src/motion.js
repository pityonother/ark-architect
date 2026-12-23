// Adapt only the 3D drawing buffer. OrbitControls, picking, dimensions in CSS
// pixels and the original scene stay unchanged. No animation loop while idle.
const prefKey='ark-architect:viewport:1'
export function motionScale(mode,w,h,dpr,slow=false){
 if(mode==='full')return 1
 const pixels=w*h*dpr*dpr
 if(mode==='fast')return Math.min(.67,Math.max(.43,Math.sqrt(850000/Math.max(1,pixels))))
 const ceiling=slow?.7:1,budget=slow?900000:1480000
 return Math.max(.5,Math.min(ceiling,Math.sqrt(budget/Math.max(1,pixels))))
}
export class CameraMotion{
 constructor(view,badge){
  this.view=view;this.badge=badge
  this.base=view.r.getPixelRatio();this.scale=1;this.mode='auto';this.show=true
  this.active=false;this.moving=false;this.busy=0;this.lastRate=0;this.slowUntil=0
  this.cache=0;this.textures=0;this.lastError=0
  this.info=document.getElementById('motionInfo')
  this.select=document.getElementById('motionQuality')
  this.check=document.getElementById('motionShow')
  try{
   const prefs=JSON.parse(localStorage.getItem(prefKey))
   if(['full','fast','auto'].includes(prefs?.mode))this.mode=prefs.mode
   if(prefs?.show===false)this.show=false
  }catch{}
  this.select.value=this.mode;this.check.checked=this.show
  this.select.onchange=()=>{
   this.stop();this.mode=this.select.value;this.slowUntil=0
   this.persist()
  }
  this.check.onchange=()=>{this.show=this.check.checked;this.persist();this.refresh()}
  this.view.canvas.dataset.motion='still'
  globalThis.arkAssets?.watchLoads?.(n=>this.loads(n,this.textures))
  const cancel=()=>{this.active=false;this.stop()}
  window.addEventListener('blur',cancel)
  this.view.canvas.addEventListener('pointercancel',cancel)
  document.addEventListener('visibilitychange',()=>{if(document.hidden)cancel()})
  this.refresh()
 }
 persist(){
  try{localStorage.setItem(prefKey,JSON.stringify({mode:this.mode,show:this.show}))}catch{}
 }
 reset(){
  this.stop();this.mode=this.select.value='auto';this.show=this.check.checked=true
  this.slowUntil=0;this.lastRate=0;this.persist();this.refresh()
 }
 async prepareLight(preset){
  // PMREM generation runs on the render thread. Give the status line a
  // chance to paint before the first conversion. Cached skies skip this.
  this.light=preset==='day'?'正在生成日光环境':'正在生成夜景环境'
  this.refresh()
  if(this.show&&!document.hidden)
   await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))
 }
 finishLight(){
  if(!this.light)return
  this.light='';this.ready()
 }
 attach(controls){
  this.active=false;this.stop()
  controls.addEventListener('start',()=>{this.active=true})
  controls.addEventListener('change',()=>{if(this.active)this.move()})
  controls.addEventListener('end',()=>{this.active=false;if(this.moving)this.delayStop(105)})
 }
 delayStop(ms){
  clearTimeout(this.settle)
  this.settle=setTimeout(()=>this.stop(),ms)
 }
 move(){
  if(!this.moving){
   this.moving=true;this.rate=0;this.first=0;this.last=0;this.frames=0;this.slow=0;this.announce=false
   this.view.canvas.dataset.motion='moving'
   this.since=performance.now();this.justReady=false
   clearTimeout(this.dismiss)
  }
  // Wheel and pointer streams can have gaps. One resize at the beginning
  // and one final redraw avoids thrashing the canvas while changing direction.
  this.delayStop(175)
 }
 target(){
  const c=this.view.canvas
  return motionScale(this.mode,c.clientWidth,c.clientHeight,this.base,this.slowUntil>performance.now())
 }
 resize(value){
  if(Math.abs(this.scale-value)<.003)return
  this.scale=value
  this.view.r.setPixelRatio(this.base*value)
 }
 before(now){
  if(!this.moving)return
  if(!this.first){
   this.first=now;this.last=now
   this.resize(this.target())
   return
  }
  const delta=now-this.last
  this.last=now;this.frames++
  if(this.mode==='auto'&&delta>23&&delta<160)this.slow++
  if(this.mode==='auto'&&this.slow>=3&&this.slowUntil<=now){
   this.slowUntil=now+12000
   this.resize(Math.min(this.scale,this.target()))
  }
  if(now-this.first>=240){
   this.rate=Math.round(1000*this.frames/(now-this.first))
   this.first=now;this.frames=0;this.slow=0;this.refresh()
  }
  if(!this.announce&&now-this.since>85){this.announce=true;this.refresh()}
 }
 stop(redraw=true){
  if(!this.moving)return
  clearTimeout(this.settle)
  this.moving=false
  if(this.rate)this.lastRate=this.rate
  this.view.canvas.dataset.motion='still'
  this.resize(1)
  if(redraw)this.view.draw()
  if(this.announce)this.ready()
  else this.refresh()
 }
 loads(cache,textures,failures=this.lastError){
  const prior=this.busy
  this.cache=cache;this.textures=textures;this.busy=cache+textures;this.lastError=failures
  if(!prior&&this.busy){
   this.showLoad=false;this.justReady=false;clearTimeout(this.dismiss)
   this.wait=setTimeout(()=>{this.showLoad=true;this.refresh()},95)
  }
  if(!this.busy&&prior){
   clearTimeout(this.wait)
   const displayed=this.showLoad
   this.showLoad=false
   if(displayed&&!this.moving)requestAnimationFrame(()=>{
    if(!this.busy&&!this.moving&&!this.light)this.ready()
   })
  }
  if(!this.update)this.update=requestAnimationFrame(()=>{this.update=0;this.refresh()})
 }
 ready(){
  this.justReady=true
  clearTimeout(this.dismiss)
  this.dismiss=setTimeout(()=>{this.justReady=false;this.refresh()},780)
  this.refresh()
 }
 refresh(){
  const loading=this.busy>0
  const reading=[this.cache?'本机资源 '+this.cache+' 项':'',this.textures?'贴图 '+this.textures+' 张':''].filter(Boolean).join(' · ')
  let text='',state='ready'
  if(this.light){
   state='loading';text=this.light
  }else if(loading&&(this.showLoad||this.announce&&this.moving)){
   state='loading';text='正在准备 · '+reading
  }else if(this.moving&&this.announce){
   state='moving'
   text=(this.scale>=.997?'原画预览':'拖动预览 '+Math.round(this.scale*100)+'%')+
    (this.rate?' · '+this.rate+' 帧/秒':'')+(this.lastError?' · 贴图缺失':' · 资源就绪')
  }else if(!loading&&!this.moving&&this.justReady){
   text=this.lastError?'有 '+this.lastError+' 张贴图未能载入':'资源就绪 · 完整画质'
   if(this.lastError)state='warn'
  }
  if(this.badge.textContent!==text)this.badge.textContent=text
  this.badge.dataset.state=state
  this.badge.hidden=!this.show||!text
  const rate=this.moving?this.rate:this.lastRate
  this.info.textContent=this.light||(loading?'正在准备 · '+reading:
   (this.lastError?'贴图缺失 '+this.lastError+' 张':'资源就绪')+(rate?' · '+(this.moving?'当前':'上次拖动')+' '+rate+' 帧/秒':''))
 }
}
