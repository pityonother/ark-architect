import * as T from 'three'
import {gunzipSync,strFromU8} from 'fflate'
import {createElement, Box, ExternalLink, Download, Search, X, ChevronLeft, ChevronRight, Copy, Square, RotateCcw, Play, Pause} from 'lucide'

const $=id=>document.getElementById(id)
const icons={box:Box,external:ExternalLink,save:Download,find:Search,clear:X,left:ChevronLeft,right:ChevronRight,copy:Copy,front:Square,reset:RotateCcw,play:Play,pause:Pause}
function decorate(){
 for(const n of document.querySelectorAll('i[data-icon]'))n.replaceWith(createElement(icons[n.dataset.icon],{'aria-hidden':'true'}))
}
const number=n=>n==null?'—':n.toLocaleString('zh-CN')
const txt=(id,value)=>$(id).textContent=value
const el=(tag,content,cls)=>{const n=document.createElement(tag);if(content!=null)n.textContent=content;if(cls)n.className=cls;return n}
const fileName=s=>s?.split('.').pop()?.split('/').pop()
const b64=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0))
const index=window.recordingIndex
const cache=new Map()
function chunk(key,file){
 if(cache.has(key))return cache.get(key)
 let job=new Promise((resolve,reject)=>{
  const script=el('script')
  script.src='data/'+file+'.js'
  script.onload=()=>{
   try{resolve(JSON.parse(strFromU8(gunzipSync(b64(window[key])))))}
   catch(e){reject(e)}
   finally{delete window[key];script.remove()}
  }
  script.onerror=()=>{script.remove();cache.delete(key);reject(Error('缺少实录数据 '+file))}
  document.head.append(script)
 })
 cache.set(key,job)
 return job
}
async function readRun(info){
 const key='run'+info.key
 const data=await chunk(key,key)
 if(!data.map){
  data.info=info
  data.list=data.rows.map(t=>Object.fromEntries(data.columns.map((name,k)=>[name,t[k]])))
  data.map=new Map(data.list.map(t=>[t.id,t]))
  data.rows=null
 }
 return data
}
const family={48115:'基础',48117:'外墙',48119:'花园',48121:'家具灯饰'}
const titles={Floor_Stone:'石地基',Wall_Stone:'石墙',Pillar_Stone:'石柱',Pillar_Half_Stone:'半高石柱',Pillar_Flat_Stone:'扁石柱',Railing_Wood:'木栏杆',Ceiling_Stone:'石天花板',BP_DoubleDoor_Stone:'石双开门',BP_DoubleDoorframe_Stone:'石双开门框',BP_Ramp_Stone:'石斜坡',StructureBP_DecorBox_Small:'小装饰箱',MetalRoof_SM:'金属斜屋顶',Greenhouse_Ceiling:'温室天花板',Greenhouse_Wall:'温室墙',Greenhouse_Roof:'温室斜屋顶',Greenhouse_Sloped_Wall_Left:'温室左斜墙',Greenhouse_Sloped_Wall_Right:'温室右斜墙',StructureBP_Roof_Corner_Right_Metal:'金属右屋角',StructureBP_Roof_Corner_Left_Metal:'金属左屋角',SimpleBed:'简易床',WoodTable:'木桌',StructureBP_WoodChair:'木椅',StructureBP_WoodBench:'木凳',StorageBox_Large:'大储物箱',StorageBox_Huge:'巨型储物箱',StorageBox_AnvilBench:'铁匠台',StorageBox_Fabricator:'机床'}
function type(r){return titles[r.structure.replace(/_C$/,'')]||r.structure}
function bad(r){return r.status!=='已建 · 未完工'&&(r.family_ok===0||r.params_ok===0||r.exact===0||r.save_ok===0||!r.actor||r.pos_error>.1||r.rot_error>.05)}
function words(r){
 return [type(r),r.structure,r.label,r.id,r.actor,r.structure_id,r.vrt,r.actual_vrt,r.series,r.actual_series,family[r.series],r.actual_model,r.expected_model,r.status,r.blueprint_tag,r.blueprint_label,r.blueprint_models,
  r.label?.includes('Chandelier')?'灯 吊灯':'',r.label?.includes('Palladian')?'拱窗 窗':'',r.tag,r.failure_reason].join(' ').toLowerCase()
}
function matches(row,q){
 return q.every(t=>{
  if(/^#?\d+$/.test(t))return [String(row.id),String(row.structure_id),String(row.series)].includes(t.replace(/^#/,''))&&(!t.startsWith('#')||String(row.id)===t.slice(1))
  if(/^vrt\^\d+$/.test(t))return [row.vrt,row.actual_vrt].includes(t.toUpperCase())
  const f=t.match(/^(锤|建造|上传|文件|顺位|顺序|蓝图)(\d+)$/)
  if(f&&['顺位','顺序'].includes(f[1]))return row.seq!=null&&row.seq+1===+f[2]
  if(f)return row[{锤:'stage',建造:'built_idx',上传:'upload_idx',文件:'file_idx',蓝图:'blueprint_idx'}[f[1]]]===+f[2]
  return words(row).includes(t)
 })
}
function showError(e){$('warn').hidden=false;txt('warn',e.message||String(e));console.error(e)}
function fix(v,d=3){return v==null?'—':Number(v.toFixed(d)).toString()}
function line(xs){return xs?.map(t=>fix(t,4)).join(' / ')||'—'}
function opt(v,name){const e=el('option',name);e.value=v;return e}
const pageSize=36
let active,ref,shown=[],pos=0,page=0,loop,epoch=0
function pause(){
 if(loop){clearInterval(loop);loop=null;$('play').innerHTML='<i data-icon="play"></i>';decorate()}
}
function filter(keep){
 pause()
 const by=$('sorting').value,stage=$('stage').value,kind=$('kind').value
 const q=$('needle').value.trim().toLowerCase().split(/\s+/).filter(Boolean)
 shown=active.list.filter(r=>(stage==='all'||r.stage===+stage)&&matches(r,q)&&(
  kind==='all'||kind==='diff'&&bad(r)||kind==='miss'&&!r.actor||kind==='match'&&!bad(r)&&(r.exact===1||index.local&&r.params_ok&&r.family_ok)||kind==='bare'&&r.skin==='None'||
  kind==='menu'&&r.menu_sample!=null||kind==='box'&&r.structure==='StructureBP_DecorBox_Small_C'))
 shown.sort((a,b)=>(by==='id'?0:a.stage-b.stage)||((a[by]??Infinity)-(b[by]??Infinity))||a.file_idx-b.file_idx)
 txt('found',number(shown.length)+' / '+number(active.list.length)+' 件')
 pos=Math.max(0,shown.findIndex(r=>r.id===keep))
 $('empty').hidden=!!shown.length;$('focus').hidden=!shown.length
 if(!shown.length)txt('empty','没有匹配项。可输入原稿号、模型名或“建造74”。')
 page=Math.floor(pos/pageSize)
 drawList()
 if(shown.length)inspect(pos,false)
}
function drawList(){
 const area=$('items');area.replaceChildren()
 const total=Math.max(1,Math.ceil(shown.length/pageSize))
 $('prevPage').disabled=!page;$('nextPage').disabled=page+1>=total;txt('page',(page+1)+' / '+total)
 const base=page*pageSize
 for(const [i,r] of shown.slice(base,base+pageSize).entries()){
  const b=el('button',null,'entry'),name=el('div')
  b.type='button';b.dataset.pos=base+i;b.setAttribute('role','option');b.setAttribute('aria-selected',String(pos===base+i))
  name.append(el('b',type(r)+' · '+(r.vrt||(r.skin==='None'?'无皮肤':'默认外观'))),el('small','锤 '+r.stage+'  /  建造 '+(r.built_idx??'—')+'  /  '+r.status))
  b.append(el('span','#'+r.id,'num'),name,el('em',null,bad(r)?'bad':''))
  b.addEventListener('click',()=>{pause();inspect(i+base)})
  area.append(b)
 }
 area.scrollTop=area.scrollLeft=0
}
async function selectRun(id,keep){
 const token=++epoch;pause()
 $('detail').setAttribute('aria-busy','true')
 const info=index.runs.find(r=>r.run===id)||index.runs[0]
 const result=await readRun(info)
 if(token!==epoch)return
 active=result
 if(!active.map.has(keep)&&info.state==='partial')keep=active.list.find(r=>!r.actor)?.id
 $('run').value=info.run
 $('stage').replaceChildren(opt('all','全部锤次'),...active.stages.map(s=>opt(s.stage,'第 '+s.stage+' 锤 · '+s.planned+' 件')))
 $('detail').setAttribute('aria-busy','false')
 filter(keep)
}

const modelCache=new Map()
function loadGeometry(key){
 if(modelCache.has(key))return modelCache.get(key)
 const result=chunk('mesh'+key,key).then(([bounds,n,packed,indices,groups])=>{
  const xyz=new Uint16Array(b64(packed).buffer)
  const raw=new Float32Array(3*n)
  for(let i=0;i<xyz.length;i++){let k=i%3;raw[i]=bounds[k]+(bounds[k+3]-bounds[k])*xyz[i]/65535}
  const idx=n>=65536?new Uint32Array(b64(indices).buffer):new Uint16Array(b64(indices).buffer)
  const g=new T.BufferGeometry()
  g.setAttribute('position',new T.BufferAttribute(raw,3))
  g.setIndex(new T.BufferAttribute(idx,1))
  g.computeVertexNormals()
  if(groups.length)for(const [a,b,m] of groups)g.addGroup(a,b,m)
  else g.addGroup(0,idx.length,0)
  return g
 })
 modelCache.set(key,result)
 return result
}
// Unreal local transform in centimeters. Swap world Y/Z once for the canvas.
function localMatrix([loc,[r,p,y],s]){
 const [R,P,Y]=[r,p,y].map(x=>x*Math.PI/180)
 const [sr,sp,sy]=[R,P,Y].map(Math.sin), [cr,cp,cy]=[R,P,Y].map(Math.cos)
 const a=new T.Matrix4().set(
   cp*cy,sr*sp*cy-cr*sy,-cr*sp*cy-sr*sy,loc[0],
   cp*sy,sr*sp*sy+cr*cy,-cr*sp*sy+sr*cy,loc[1],
   sp,-sr*cp,cr*cp,loc[2], 0,0,0,1)
 a.scale(new T.Vector3(...s))
 return new T.Matrix4().set(1,0,0,0, 0,0,1,0, 0,1,0,0, 0,0,0,1).multiply(a)
}
const mats=new Map()
function surface(m,idx){
 const glass=/glass|windowpane|crystal/i.test(m)
 const color=glass?0x91ccda:/leaf|bush|hedge|vine|green|grass/i.test(m)?0x70af8b:
  /flower|rose|petal/i.test(m)?0xda7775:/gold|metal|brass|iron/i.test(m)?0xd0a15c:
  /wood/i.test(m)?0xc59268:[0xebe1c6,0xc4ad84,0xba9279,0xc7dbdf][idx%4]
 if(!mats.has(color))mats.set(color,new T.MeshStandardMaterial({color,side:T.DoubleSide,flatShading:true,roughness:.73,metalness:.08,transparent:glass,depthWrite:!glass,opacity:glass?.35:1}))
 return mats.get(color)
}
let renderer,camera,views=[],scale=1,yaw=.37,pitch=.19,zoom=1,renderToken=0,worldPose=true
const region=$('stage3d')
function setup(){
 if(renderer)return
 renderer=new T.WebGLRenderer({canvas:$('model'),alpha:true,antialias:true,preserveDrawingBuffer:true})
 renderer.setClearColor(0x102f2c,0)
 renderer.setPixelRatio(Math.min(window.devicePixelRatio,2))
 renderer.autoClear=false
 camera=new T.OrthographicCamera(-1,1,1,-1,.01,40)
 new ResizeObserver(()=>draw()).observe(region)
}
function draw(){
 if(!renderer||!views.length)return
 const width=region.clientWidth,h=region.clientHeight,w=Math.floor(width/views.length)
 if(!h||!w)return
 const len=scale*2.8
 camera.position.set(len*Math.cos(yaw)*Math.cos(pitch),len*Math.sin(pitch),len*Math.sin(yaw)*Math.cos(pitch))
 camera.lookAt(0,0,0)
 const dh=Math.max(.78,.59*h/w)*scale/zoom,dw=dh*w/h
 camera.left=-dw;camera.right=dw;camera.top=dh*1.045;camera.bottom=-dh*.955
 camera.far=len*3;camera.near=.001;camera.updateProjectionMatrix()
 renderer.setSize(width,h,false)
 renderer.setScissorTest(false)
 renderer.clear()
 renderer.setScissorTest(true)
 for(let i=0;i<views.length;i++){
  renderer.setViewport(w*i,0,w,h);renderer.setScissor(w*i,0,w,h)
  renderer.render(views[i],camera)
 }
 renderer.setScissorTest(false)
}
async function model(parts,useWorld){
 const view=new T.Scene(), root=new T.Group()
 const key=new T.DirectionalLight(0xfff5dc,2.65)
 key.position.set(6,7,-4)
 const fill=new T.DirectionalLight(0xffe4cc,1.05)
 fill.position.set(-2,2,5)
 view.add(root,key,fill,new T.HemisphereLight(0xfffbed,0x81a59b,1.65))
 const pieces=await Promise.all(parts.map(async ([asset,code,local,world,materials])=>{
  const transform=useWorld?world:local
  if(!code||!transform)throw Error('本机缺少展示用网格或组件姿态。可核对下方实体路径。')
  const g=await loadGeometry(code)
  const max=Math.max(0,...g.groups.map(q=>q.materialIndex))
  const mesh=new T.Mesh(g,Array.from({length:max+1},(_,i)=>surface(materials?.[i]||'',i)))
  mesh.matrixAutoUpdate=false
  mesh.matrix.copy(localMatrix(transform))
  return mesh
 }))
 for(const mesh of pieces)root.add(mesh)
 const box=new T.Box3().setFromObject(root,true)
 const size=box.getSize(new T.Vector3())
 root.position.copy(box.getCenter(new T.Vector3()).negate())
 return {view,size}
}
function resetCamera(){
 yaw=.37;pitch=.19;zoom=1
 if(views.length&&views.every(v=>v.userData.flat))pitch=1.02
 draw()
}
async function showGeometry(a,b,single=false){
 const token=++renderToken
 $('threeError').hidden=true
 try{
  if(single&&!a?.length)throw Error('没有现场网格，请查看位置图和实体记录。')
  if(!single&&!b?.length)throw Error('未取得参照网格。可核对下方实体记录。')
  setup()
  const both=await Promise.all((single?[a]:[a,b]).map(parts=>
   parts?.length?model(parts,worldPose):{view:new T.Scene(),size:new T.Vector3()}))
  if(token!==renderToken)return
  views=both.map(({view,size})=>{view.userData.flat=size.y<.44*Math.max(size.x,size.z);return view})
  scale=Math.max(.01,...both.map(({size})=>Math.max(size.x,size.y,size.z)))
  resetCamera()
 }catch(e){
  if(token!==renderToken)return
  views=[];renderer?.clear()
  txt('threeError',renderer?e.message:'当前环境无法绘制 WebGL，实际模型名、位置及参数仍可查阅。')
  $('threeError').hidden=false
 }
}
let pointer
region.addEventListener('pointerdown',e=>{
 if(layout||e.target.closest('button'))return
 pointer=[e.clientX,e.clientY];region.setPointerCapture(e.pointerId);region.classList.add('drag')
})
region.addEventListener('pointermove',e=>{
 if(!pointer)return
 yaw-=(e.clientX-pointer[0])*.011;pitch=Math.max(-1.53,Math.min(1.53,pitch+(e.clientY-pointer[1])*.011))
 pointer=[e.clientX,e.clientY];draw()
})
region.addEventListener('lostpointercapture',()=>{pointer=null;region.classList.remove('drag')})
region.addEventListener('wheel',e=>{
 if(layout)return
 e.preventDefault();zoom=Math.max(.25,Math.min(6,zoom*Math.exp(-e.deltaY*.0015)));draw()
},{passive:false})
$('reset').onclick=resetCamera
let layout=index.local, projection=0, candidates=[]
const mapCanvas=el('canvas')
mapCanvas.hidden=true
region.insertBefore(mapCanvas,$('model'))
const planContext=mapCanvas.getContext('2d')
function mapDraw(){
 const r=shown[pos]
 if(!layout||!active||!r||mapCanvas.hidden)return
 const w=region.clientWidth,h=region.clientHeight,ratio=Math.min(devicePixelRatio,2)
 mapCanvas.width=w*ratio;mapCanvas.height=h*ratio
 const ctx=planContext;ctx.scale(ratio,ratio)
 const anchor=JSON.parse(active.stages[0].origin)||[0,0,0]
 const pts=active.list.map(row=>[row,...['x','y','z'].map((k,j)=>row['r'+k]??(row['target_'+k]-anchor[j]))])
 candidates=[]
 for(const [side,u,v] of [[0,1,2],[1,projection?2:1,3]]){
  const x=side*w/2+20,y=53,width=w/2-40,height=h-105
  if(width<1||height<1)continue
  const range=k=>pts.reduce(([a,b],p)=>[Math.min(a,p[k]),Math.max(b,p[k])],[Infinity,-Infinity])
  const [a,b]=range(u),[c,d]=range(v)
  const m=Math.min(width/Math.max(300,b-a),height/Math.max(300,d-c))
  const px=t=>x+width*.5+(t-(a+b)*.5)*m,py=t=>y+height*.5-(t-(c+d)*.5)*m
  ctx.lineWidth=.65;ctx.strokeStyle='#a2b6a838'
  const step=300*Math.max(1,Math.ceil(Math.max(b-a,d-c)/9000))
  ctx.beginPath()
  for(let j=0;j<35;j++){const u0=a+j*step;if(u0>b+.01)break;ctx.moveTo(px(u0),py(c));ctx.lineTo(px(u0),py(d))}
  for(let j=0;j<35;j++){const v0=c+j*step;if(v0>d+.01)break;ctx.moveTo(px(a),py(v0));ctx.lineTo(px(b),py(v0))}
  ctx.stroke()
  const span=Math.max(1.7,Math.min(6,100*m))
  let x0,y0
  for(const p of pts){
   const t=p[0],xx=px(p[u]),yy=py(p[v])
   if(t.id===r.id){x0=xx;y0=yy}
   const done=t.seq!=null&&(r.seq==null||t.seq<=r.seq)
   ctx.fillStyle=!t.actor?'#ff9987':!done?'#b7c3b435':bad(t)?'#ea957d':'#b1dfc2'
   ctx.fillRect(xx-span/2,yy-span/2,span,span)
   candidates.push([xx,yy,t.id])
  }
  ctx.lineWidth=2;ctx.strokeStyle='#f9d485';ctx.fillStyle='#f9d485'
  ctx.beginPath();ctx.arc(x0,y0,8,0,Math.PI*2);ctx.stroke()
  ctx.beginPath();ctx.arc(x0,y0,3,0,Math.PI*2);ctx.fill()
  if(!side){
   const angle=(r.wh??r.yaw)*Math.PI/180
   ctx.beginPath();ctx.moveTo(x0,y0);ctx.lineTo(x0+Math.cos(angle)*17,y0-Math.sin(angle)*17);ctx.stroke()
  }
 }
}
mapCanvas.addEventListener('click',e=>{
 const box=mapCanvas.getBoundingClientRect(),x=e.clientX-box.left,y=e.clientY-box.top
 let min=13,hits=[]
 for(const [a,b,id] of candidates){
  const dist=Math.hypot(x-a,y-b)
  if(dist<min-.01){min=dist;hits=[id]}else if(Math.abs(dist-min)<.01)hits.push(id)
 }
 if(!hits.length)return
 const options=hits.filter(id=>shown.some(r=>r.id===id))
 if(!options.length)return
 const id=options[(options.indexOf(shown[pos]?.id)+1)%options.length]
 pause();inspect(shown.findIndex(row=>row.id===id))
})
new ResizeObserver(mapDraw).observe(region)
function paint(r){
 const a=active.components[r.id],b=ref.components[r.id]
 const single=index.local&&active.info.run===ref.info.run
 region.classList.toggle('single',!layout&&single)
 mapCanvas.hidden=!layout;$('model').hidden=layout;$('mode').hidden=!index.models
 $('reset').hidden=layout
 $('worldPose').hidden=layout
 $('worldPose').setAttribute('aria-pressed',String(worldPose))
 txt('worldPose',worldPose?'世界朝向':'局部朝向')
 txt('mode',layout?'模型':'位置图')
 $('turn').title=layout?'换立面方向':'正面视图'
 txt('turn',layout?(projection?'看 XZ':'看 YZ'):'正面')
 region.querySelector('.canvasTip').textContent=layout?'点选构件 · 重叠处再点切换':'拖动旋转 · 滚轮缩放'
 if(layout){
  ++renderToken;$('threeError').hidden=true
  region.setAttribute('aria-label','俯视及立面位置图，金色圆点表示当前构件')
  txt('realCount','XY 俯视');txt('actualName','金圈为当前构件')
  region.querySelector('.first div').firstChild.textContent='位置图 '
  txt('refName',projection?'YZ 立面':'XZ 立面')
  txt('wishName','横向 '+(projection?'Y':'X')+' · 高度 Z')
  txt('modelNote','按全楼顺序 · 绿色已建 · 红色差异或未建 · 灰色后续构件')
  mapDraw()
 }else{
  region.setAttribute('aria-label',single?'现场模型，拖动旋转，滚轮缩放':'两件网格的同步三维视图，拖动旋转，滚轮缩放')
  region.querySelector('.first div').firstChild.textContent='现场模型 '
  txt('realCount',(a?.length||0)+' 个组件')
  txt('actualName',a?.map(m=>fileName(m[0])).join(' + ')||(r.actor?'无可见模型':'未建成 · 无现场模型'))
  txt('refName',index.local?'原生施工 · 补应用前':'完整还原参照 · '+(ref.info.run==='five'?'五锤实测':'轮盘另测'))
  txt('wishName',b?.map(m=>fileName(m[0])).join(' + ')||'未读到')
  const direction=t=>t?.wh==null?'—':fix(t.wh,2)+'°'
  const heading=worldPose?'按实测朝向 · 偏航角 '+direction(r)+(single?'':' / '+direction(ref.map.get(r.id))):'按建筑局部朝向'
  txt('modelNote',heading+(single?' · 本机简化网格 · 示意材质':' · 分别居中 · 同比例简化网格 · 示意材质'))
  showGeometry(a,b,single)
 }
}
$('mode').onclick=()=>{layout=!layout;paint(shown[pos])}
$('worldPose').onclick=()=>{worldPose=!worldPose;paint(shown[pos])}
$('turn').onclick=()=>{
 if(layout){projection=1-projection;paint(shown[pos])}
 else{yaw=0;pitch=0;zoom=1;draw()}
}
function table(id,labels,values){
 const table=$(id),tr=el('tr')
 tr.append(...labels.map(l=>el('th',l)))
 const head=el('thead'),body=el('tbody')
 head.append(tr)
 for(const [cells,cls] of values){
  const row=el('tr',null,cls)
  row.append(...cells.map(c=>el('td',c??'—')))
  body.append(row)
 }
 table.replaceChildren(head,body)
}
function coords(row){
 const block=(title,keys,angles)=>[[title,...[...keys,...angles].map(k=>fix(row[k],5))]]
 const a=['roll','pitch','yaw'], b=['wr','wp','wh']
 table('xyz',['坐标系','X','Y','Z','Roll','Pitch','Yaw'],[
  block('模板 · 本锤',['x','y','z'],a),
  block('目标 · 世界',['target_x','target_y','target_z'],a),
  block('实测 · 世界',['wx','wy','wz'],b),
  block('实测 · 工程',['rx','ry','rz'],b)])
 txt('error','差值  '+fix(row.pos_error,6)+' cm   /   '+fix(row.rot_error,6)+'°')
}
async function compareRows(){
 if(!$('across').open||!shown[pos])return
 const all=await chunk('comparisons','comparisons'),id=shown[pos]?.id
 if(id==null)return
 const rows=all[id]||[]
 table('otherRuns',['施工记录','锤','文件','上传','建造','系列','变体','现场模型','核对'],rows.map(([key,k,f,u,b,s,v,m,status])=>[
   [index.runs[key].name,k,f,u,b,s||'—',v,m?JSON.parse(m).join(' + '):'—',status],key===active.info.key?'ok':''
 ]))
 for(const [i,row] of [...$('otherRuns').tBodies[0].rows].entries()){
  const meta=index.runs[rows[i][0]]
  if(meta.key===active.info.key)continue
  const button=el('button',meta.name)
  button.onclick=()=>{
   $('stage').value='all';$('kind').value='all';$('needle').value=''
   selectRun(meta.run,id).then(()=>{$('detail').scrollTop=0}).catch(showError)
  }
  row.cells[0].replaceChildren(button)
 }
}
function inspect(n,scroll=true){
 if(n<0||n>=shown.length)return
 pos=n
 const r=shown[pos],id=r.id,st=active.stages[r.stage-1],later=active.info.phase!=='native'
 if(Math.floor(n/pageSize)!==page){page=Math.floor(n/pageSize);drawList()}
 const nodes=[...$('items').children]
 for(const node of nodes)node.setAttribute('aria-selected',String(+node.dataset.pos===pos))
 const current=nodes.find(d=>+d.dataset.pos===pos)
 if(current){
  const box=current.getBoundingClientRect(),list=$('items').getBoundingClientRect()
  if(list.width>0&&current.offsetWidth<list.width*.9)$('items').scrollLeft+=box.left-list.left
  else if(box.top<list.top||box.bottom>list.bottom)$('items').scrollTop+=box.top-list.top-(list.height-box.height)/2
 }
 $('cursor').max=shown.length-1;$('cursor').value=pos
 $('back').disabled=pos===0;$('next').disabled=pos===shown.length-1;$('play').disabled=shown.length<2
 txt('nOf',(pos+1)+' / '+shown.length)
 txt('eyebrow',active.info.name+'  ·  第 '+r.stage+' 锤 / 共 '+active.stages.length+' 锤')
 txt('serial','#'+id);txt('caption',type(r)+(r.label?' · '+r.label:''))
 txt('subtitle',r.structure+'　基础样式 '+(r.variant==='None'?'默认':r.variant)+(r.flipped?' · 已翻转':'')+'　'+(r.series?(family[r.series]||'系列')+' '+r.series:r.skin==='None'?'无皮肤':fileName(r.skin)))
 txt('grade',r.status);$('grade').className=bad(r)?'bad':''
 const partial=active.info.state==='partial'
 $('problem').hidden=!partial&&!!r.actor
 if(!$('problem').hidden){
  const reason=r.failure_reason?[r.failure_reason,'放置返回值 '+(r.placement_code??'未记录'),r.snapped===0?'未吸附':r.snapped===1?'已吸附':'',r.snap_parent?fileName(r.snap_parent):''].filter(Boolean):[]
  txt('problem',[partial?'本次中途停止，仅显示已尝试的锤次。未启动的分段没有现场结果。':'',
   !r.actor?'此件没有对应的已建实体。':'',reason.join(' · ')].filter(Boolean).join(' '))
 }
 const alternate=active.info.design==='caps-to-uprights-v1'
 $('phase').hidden=!later&&!alternate
 if(alternate){
  const orig=ref.map.get(r.id)
  const rotated=!index.local&&orig&&Math.abs(orig.yaw-r.yaw)>1
  txt('phase',(rotated?'本件偏航角从 '+fix(orig.yaw)+'° 改为 '+fix(r.yaw)+'°，以便吸附直下方的整柱。':'八柱转向稿只改变八根檐部半柱的偏航角。')+
   (index.local?'本页坐标以转向稿为准。':'本页按五锤原稿核对外观，转向稿与原稿的姿态差异保留。'))
 }
 if(later)txt('phase',active.info.phase==='cpp'?'独立编辑器实验。建筑放置后由辅助脚本按 C++ 计算结果应用变体。模板本身不包含脚本。':active.info.phase==='menu'?'原生施工已经结束。此记录单独显示本机脚本补应用变体后的实体。请切回原生自动建造查看模板本身的效果。':'完工后的独立轮盘操作。顺序、按键及施工记录属于原生两锤，左图显示补选后的实体。')
 const one=active.components[id]
 paint(r)
 $('chain').replaceChildren()
 for(const [field,value,tip] of [['文件下标',r.file_idx],['上传下标',r.upload_idx],['建造下标',r.built_idx,r.built_idx!=null?'第 '+(r.built_idx+1)+' 件':''],['完工采样',r.menu_sample,r.menu_sample?'已访问':st.menu?(st.menu_count&&r.before_skin&&r.before_skin!=='None'?'已套跳过':'未记录'):'未打开'],['全楼顺位',r.seq!=null?r.seq+1:null,'从 1 计']]){
  const part=el('div'),strong=el('strong',number(value))
  if(tip)strong.append(el('b',' '+tip))
  part.append(el('span',field),strong);$('chain').append(part)
 }
 const flag=r.apply_skin===1?'开':r.apply_skin===0?'关':'未知'
 const t=JSON.parse(st.timing)
 txt('timing',[r.press?'本锤第 '+r.press+' 次启动':null,r.observed_sec!=null?'锤内 '+fix(r.observed_sec,3)+' 秒采到此件':null,
  r.menu_sec!=null?'锤内 '+fix(r.menu_sec,3)+' 秒采到完工扫描':'单次采样可包含多件建筑',t.rate>1?'独立场景 '+t.rate+' 倍速':'标准速度'].filter(Boolean).join('　·　'))
 txt('switch','施工时套皮肤 '+flag+'　/　完工菜单 '+(st.menu?'已选模板皮肤':'未选'))
 const ss=[]
 function item(lbl,pfx,cls=''){
  const s=r[pfx+'skin'], v=r[pfx+'series'], vr=r[pfx+'vrt'],m=r[pfx+'model']
  let names=m?JSON.parse(m).join(' + '):'—'
  if(!pfx)names=r.expected_model?JSON.parse(r.expected_model).join(' + '):'—'
  const args=JSON.parse(r[pfx+'params']||'{}')||{}
  const readings=[...(args.stringParams||[])]
  if(args.floatParams?.length)readings.push('数值 '+JSON.stringify(args.floatParams))
  if(args.nameParams?.length)readings.push('名称 '+args.nameParams.join(' '))
  if(args.objectParams?.length)readings.push('对象 '+args.objectParams.map(fileName).join(' '))
  if(s!=null)ss.push([[lbl,s==='None'?'无皮肤':(v||fileName(s)),readings.join(' · ')||vr||'空',names||'无可见模型'],cls])
 }
 item('模板目标','')
 item('首次读到','spawn_')
 if(r.copied_vrt)ss.push([['辅助应用',r.actual_series,r.copied_vrt,'锤内 '+fix(r.copy_sec,4)+' 秒']])
 if(partial&&!st.menu)item('停止时','actual_')
 else{
  item('施工结束','before_')
  item(active.info.phase==='cpp'?'辅助实验后':active.info.phase==='menu'?'补应用后':later?'轮盘后':'完工后','actual_',bad(r)?'bad':'ok')
 }
 if(r.resaved){
  const s=JSON.parse(r.resaved)
  ss.push([['游戏再取样',s.s?(s.family||fileName(s.s)):'无皮肤',s.params.join(' ')||'空',r.save_ok?'与现场参数相同':'与现场有差异']])
 }
 table('skin',['取值时点','系列','变体与参数','可见网格 / 核对说明'],ss)
 $('blueprint').hidden=r.blueprint_idx==null
 if(r.blueprint_idx!=null){
  txt('variantTitle','蓝图下标 '+r.blueprint_idx+' · '+r.blueprint_label+'　'+r.blueprint_tag+' 表共 '+r.blueprint_size+' 款')
  const variants=[...JSON.parse(r.blueprint_neighbors),{index:r.blueprint_idx,title:r.blueprint_label,components:JSON.parse(r.blueprint_models)}]
  variants.sort((a,b)=>a.index-b.index)
  table('variants',['模板参数','蓝图下标','款式名','表内网格'],variants.map(v=>[
   ['VRT^'+(v.index+1),v.index,v.title.trim(),v.components.join(' + ')],v.index===r.blueprint_idx?'ok':''
  ]))
 }
 compareRows().catch(showError)
 coords(r)
 txt('source',!r.actor?'没有对应的实体':r.link==='BuiltStructures'?'模板实体表直接关联':'按建筑类与位姿对位')
 txt('identity',[r.actor,r.structure_id!=null?'ID '+r.structure_id:null,r.placed_stamp||null,r.actual_variant&&r.actual_variant!=='None'?r.actual_variant:null].filter(Boolean).join('  ·  '))
 $('components').replaceChildren()
 for(const [asset,,local,world,materials] of one||[]){
  const item=el('div',fileName(asset))
  if(local)item.append(el('small','局部位置 '+line(local[0])+'　旋转 '+line(local[1])+'　缩放 '+line(local[2])))
  if(world)item.append(el('small','世界位置 '+line(world[0])+'　旋转 '+line(world[1])+'　缩放 '+line(world[2])))
  item.append(el('small','材质  '+(materials?.map(fileName).join('  ·  ')||'无记录')))
  $('components').append(item)
 }
 const record={...r,stageInfo:st,pressInfo:active.presses.find(p=>p.stage===r.stage&&p.press===r.press),
   components:(one||[]).map(([asset,,local,world,materials])=>({asset,local,world,materials}))}
 txt('data',JSON.stringify(record,null,2))
 if(scroll&&$('detail').scrollTop>region.offsetHeight)$('detail').scrollTop=0
 const h=new URLSearchParams({run:active.info.run,id:String(r.id)})
 try{history.replaceState(null,'','#'+h.toString())}catch{}
}
function boot(){
 decorate()
 $('across').hidden=index.runs.length<2
 $('across').ontoggle=()=>compareRows().catch(showError)
 if(index.local){
  document.title='方舟工坊 · 构件实录'
  const link=document.querySelector('.brand a')
  link.textContent='本机实测';link.removeAttribute('href')
  document.querySelectorAll('nav a:not([download]),.viewFoot a').forEach(a=>a.remove())
  $('needle').placeholder='原稿编号、VRT、建筑或网格'
  $('kind').querySelector('option[value=match]').textContent='参数吻合'
 }
 const params=new URLSearchParams(location.hash.slice(1))
 for(const r of index.runs)$('run').append(opt(r.run,r.name))
 $('run').onchange=()=>selectRun($('run').value,shown[pos]?.id).catch(showError)
 for(const id of ['needle','stage','kind','sorting'])$(id).addEventListener(id==='needle'?'input':'change',()=>{if(active)filter(shown[pos]?.id)})
 $('clear').onclick=()=>{$('needle').value='';$('stage').value='all';$('kind').value='all';filter(shown[pos]?.id)}
 $('back').onclick=()=>{pause();inspect(pos-1)}
 $('next').onclick=()=>{pause();inspect(pos+1)}
 $('cursor').oninput=()=>{pause();inspect(+$('cursor').value)}
 $('prevPage').onclick=()=>{pause();inspect((page-1)*pageSize)}
 $('nextPage').onclick=()=>{pause();inspect((page+1)*pageSize)}
 $('play').onclick=()=>{
  if(loop)return pause()
  if(pos===shown.length-1)inspect(0)
  $('play').innerHTML='<i data-icon="pause"></i>';decorate()
  loop=setInterval(()=>{if(pos+1>=shown.length)pause();else inspect(pos+1,false)},650)
 }
 document.addEventListener('keydown',e=>{
  if(e.altKey||e.ctrlKey||e.metaKey||e.target.matches('input,select,button,textarea'))return
  if(['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key)){
   e.preventDefault();pause();inspect(pos+(['ArrowLeft','ArrowUp'].includes(e.key)?-1:1))
  }
 })
 $('raw').onclick=async()=>{
  try{
   await navigator.clipboard.writeText($('data').textContent)
   $('raw').querySelector('span').textContent='已复制'
   setTimeout(()=>$('raw').querySelector('span').textContent='复制记录',1800)
  }catch{
   $('json').open=true;const range=document.createRange();range.selectNodeContents($('data'))
   const s=window.getSelection();s.removeAllRanges();s.addRange(range)
   $('data').scrollIntoView({block:'start'});$('raw').querySelector('span').textContent='已选中'
  }
 }
 readRun(index.runs.find(r=>r.run===index.reference)).then(r=>{
  ref=r;return selectRun(params.get('run'),params.has('id')?Number(params.get('id')):(index.local?undefined:366))
 }).catch(showError)
}
boot()
