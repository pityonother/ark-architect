import {createElement, X, History, Save, FolderOpen, Layers, Library, PanelTop, Database, ArrowRight, Download, Check, Archive, ArrowDownToLine} from 'lucide'
import {parseTemplate} from '../exchange/exchange.js'
import {share} from './share.js'

const labels={home:'常用工程',gallery:'示例试阅',garden:'翼影庭院',collection:'作品试阅'}
const scopes=Object.keys(labels)
const stamp=iso=>new Date(iso).toLocaleString('zh-CN',{hour12:false,month:'2-digit',day:'2-digit',year:'numeric',hour:'2-digit',minute:'2-digit'})
const bytes=n=>((n||0)/1048576).toLocaleString('zh-CN',{maximumFractionDigits:1})+' MiB'
const count=n=>n.toLocaleString('zh-CN')
const icon=i=>createElement(i).outerHTML
const keys={skin:'ark-architect:skin-favorites:1',wiki:'ark-architect:wikily:v1'}
const link=(id,s,i,cls='')=>'<button type="button" id="'+id+'" class="'+cls+'">'+icon(i)+s+'</button>'
function parse(body){
 if(typeof body!=='string')throw Error('不是工程文本')
 const p=JSON.parse(body)
 if(p.arkArchitect!==1||!Array.isArray(p.locked))throw Error('请选择工坊导出的 .arkwork 工程')
 const t=parseTemplate(p.templateText??JSON.stringify(p.template))
 if(!p.templateText)p.templateText=JSON.stringify(t)
 return {p,t}
}
function mergeFavorites(x){
 const get=(k,v)=>JSON.parse(localStorage.getItem(k)||'null')||v
 const arr=a=>Array.isArray(a)?a.filter(s=>typeof s==='string'&&s.length<1024):[]
 const old=get(keys.wiki,{}),next=x.wiki||{}
 const seen=new Map()
 for(const rows of [old.seen,next.seen])if(Array.isArray(rows))for(const row of rows){
  if(!Array.isArray(row)||typeof row[0]!=='string'||!Number.isFinite(row[1]))continue
  seen.set(row[0],Math.max(seen.get(row[0])||0,row[1]))
 }
 localStorage.setItem(keys.wiki,JSON.stringify({stars:[...new Set([...arr(old.stars),...arr(next.stars)])],seen:[...seen]}))
 localStorage.setItem(keys.skin,JSON.stringify([...new Set([...arr(get(keys.skin,[])),...arr(x.skin)])]))
}
export function attachWorkspace(api,editor){
 const {scope,send,boot}=api,{esc,toast,snapshot}=editor
 const main=document.getElementById('workspace')
 if(!main)return
 const modal=document.createElement('dialog')
 modal.id='desk';modal.setAttribute('aria-labelledby','deskTitle')
 document.body.appendChild(modal)
 let tab=scope,page=0,rev=0
 const q=id=>document.getElementById('desk'+id)
 const report=(message,warn=false)=>{
  const n=q('Msg')
  if(n&&modal.open){n.textContent=message;n.classList.toggle('warn',warn)}
  else toast(message)
 }
 const failure=e=>report(e.message||String(e),true)
 async function openBody(body,token=null){
  const {p,t}=parse(body)
  await api.prepare(t,p.survey)
  if(typeof p.ref==='string'){await api.warm(['wk-index','wk-levels','detail-fleet']);editor.ensureGallery()}
  if(token!==null&&(!modal.open||token!==rev))return
  await editor.read(body)
  modal.close()
 }
 async function backup(){
  const drafts={[scope]:snapshot()}
  for(const name of scopes)if(name!==scope){
   const saved=await send('read',{scope:name,version:0})
   if(saved)drafts[name]=saved
  }
  const wiki=JSON.parse(localStorage.getItem(keys.wiki)||'{}'),skin=JSON.parse(localStorage.getItem(keys.skin)||'[]')
  const file=new Blob([JSON.stringify({arkWorkspace:1,drafts,wiki,skin})],{type:'application/json'})
  if(file.size>64*1024*1024)throw Error('草稿合计超过 64 MiB，请分别存工程。')
  const a=document.createElement('a')
  a.download='ARK-草稿与收藏-'+new Date().toISOString().slice(0,10)+'.json'
  a.href=URL.createObjectURL(file);a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),30000)
  report('已请求备份 '+Object.keys(drafts).length+' 份当前草稿和收藏。历史版本另存于工程目录。')
 }
 async function display(){
  const token=++rev
  const [stats,items]=await Promise.all([send('stats'),send('history',{scope:tab,offset:page*30})])
  if(token!==rev||!modal.open)return
  const s=stats.summary
  q('Tabs').innerHTML=scopes.map(k=>'<button data-tab="'+k+'" class="'+(k===tab?'on':'quiet')+'">'+labels[k]+'</button>').join('')
  q('History').innerHTML=items.slice(0,30).map(i=>'<button class="desk-row" data-ver="'+i.id+'" title="载入历史工程，可撤销">'+
    '<span class="desk-state '+i.kind+'">'+icon(i.active?Check:i.kind==='draft'?History:Archive)+'</span><span><b>'+esc(i.title)+'</b><small>'+
    stamp(i.time)+'　·　'+({snapshot:'手动版本',draft:'自动草稿',import:'导入版本'}[i.kind])+(i.active?'　·　上次使用':'')+
    '</small></span><span>'+count(i.pieces)+' 件</span>'+icon(ArrowRight)+'</button>').join('')||
   '<div class="desk-empty">此处还没有工程版本</div>'
  q('Previous').disabled=!page;q('Next').disabled=items.length<31
  q('Page').textContent='第 '+(page+1)+' 页'
  q('Switch').hidden=tab===scope
  q('Switch').textContent='进入'+labels[tab]
  q('Msg').textContent=tab===scope?'点击历史版本即可载入，Ctrl + Z 可撤销。手动版本会单独保留。':
   '点击版本将副本载入「'+labels[scope]+'」。要继续编辑原工程，请点「进入'+labels[tab]+'」。'
  const pair=(title,n)=>'<div class="desk-pair"><span>'+title+'</span><b>'+n+'</b></div>'
  q('Summary').innerHTML=pair('构件 / 皮肤',count(s.classes)+' / '+count(s.skinSets))+
    pair('装饰造型',count(s.decor))+pair('示例文件',count(s.templates))+pair('地形分区',s.areas.length)+
    '<div class="desk-divider"></div>'+pair('资源包',bytes(s.bytes))+pair('内容去重节省',bytes(s.saved))+
    pair('本次累计读取',bytes(stats.readBytes))+
    pair('已访问资源',count(Object.values(stats.groups).reduce((n,g)=>n+g.count,0))+' / '+count(s.assets))+
    '<div class="desk-divider"></div><span class="desk-rev">索引 '+esc(stats.revision.slice(0,10))+' · '+(stats.errors?'读取失败 '+stats.errors+' 次':'本机只读')+'</span>'
 }
 async function migrate(file){
  if(!file)return
  if(file.size>64*1024*1024)throw Error('迁移包超过 64 MiB，请分次导入')
  const value=await file.text(),bundle=JSON.parse(value)
  if(bundle.arkArchitect===1){
   const {p}=parse(value)
   await send('save',{scope:tab,body:JSON.stringify(p),kind:'import'})
   page=0;await display();report('已加入历史版本，点击对应行打开。');return
  }
  if(bundle.arkWorkspace!==1||!bundle.drafts||typeof bundle.drafts!=='object')throw Error('请选择 .arkwork 或旧版工作区迁移文件')
  const staging=scopes.filter(s=>typeof bundle.drafts[s]==='string').map(s=>[s,JSON.stringify(parse(bundle.drafts[s]).p)])
  for(const [dest,body]of staging)await send('save',{scope:dest,body,kind:'import'})
  mergeFavorites(bundle)
  if(staging[0])tab=staging[0][0]
  page=0;await display();report('已归档 '+staging.length+' 份草稿并合并收藏。重新打开应用后刷新收藏。')
 }
 function open(){
  tab=scope;page=0
  modal.innerHTML='<header><div><strong id="deskTitle">本机工作区</strong><small>ARK Architect　/　'+esc(document.querySelector('meta[name="application-version"]').content)+'</small></div><span class="spacer"></span>'+
   link('deskClose','',X,'quiet')+'</header>'+
   '<div class="desk-main"><section><div class="desk-current"><div>'+icon(Layers)+'<b>'+esc(editor.project().name||'未命名建筑')+'</b>'+
   '<span>'+editor.project().entries.length+' 件</span></div>'+link('deskSave','留存版本',Save,'primary')+'</div>'+
   '<div class="desk-subtitle"><strong>工程历史</strong><span class="spacer"></span><button id="deskSwitch" class="quiet" hidden></button></div>'+
   '<div id="deskTabs"></div><div id="deskHistory"></div><div class="desk-pager"><button id="deskPrevious">上一页</button><span id="deskPage"></span><button id="deskNext">下一页</button></div>'+
   '</section><aside><h3>'+icon(Database)+'本机资源库</h3><div id="deskSummary"></div>'+
   '<div class="desk-links">'+link('deskLibrary','资源目录',Library)+link('deskFolder','工程目录',FolderOpen)+'</div>'+
   '<h3>'+icon(PanelTop)+'导入与分享</h3>'+
   link('deskImport','导入旧版工作区',ArrowDownToLine)+
   '<input id="deskFile" type="file" accept=".json,.arkwork" hidden>'+
   link('deskBackup','备份草稿与收藏',Archive)+
   link('deskShare','导出三维展示页',Download)+
   '<small>展示页只打包当前建筑所用的预览资源。可编辑的副本请用「存工程」。</small></aside></div>'+
   '<footer id="deskMsg" aria-live="polite">点击历史版本即可载入，Ctrl + Z 可撤销。手动版本会单独保留。</footer>'
  modal.showModal()
  q('Close').setAttribute('aria-label','关闭工作区')
  q('Close').onclick=()=>modal.close()
  q('Save').onclick=async()=>{try{
   await api.mirror(snapshot(),'snapshot');tab=scope;page=0;await display();report('已留存当前版本。相同工程内容只保存一份。')
  }catch(e){failure(e)}}
  q('Tabs').onclick=e=>{const k=e.target.closest('[data-tab]')?.dataset.tab;if(k){tab=k;page=0;display().catch(failure)}}
  q('History').onclick=async e=>{
   const id=e.target.closest('[data-ver]')?.dataset.ver
   if(!id)return
   const token=++rev
   try{const text=await send('read',{scope:tab,version:+id});if(modal.open&&token===rev)await openBody(text,token)}catch(e){failure(e)}
  }
  q('Switch').onclick=()=>send('navigate',{target:tab}).catch(failure)
  q('Previous').onclick=()=>{if(page>0){page--;display().catch(failure)}}
  q('Next').onclick=()=>{page++;display().catch(failure)}
  q('Folder').onclick=()=>send('folder',{target:'workspace'}).catch(failure)
  q('Library').onclick=()=>send('folder',{target:'library'}).catch(failure)
  q('Import').onclick=()=>q('File').click()
  q('Backup').onclick=()=>backup().catch(failure)
  q('File').onchange=e=>{migrate(e.target.files[0]).catch(failure);e.target.value=''}
  q('Share').onclick=async e=>{
   const button=e.currentTarget;button.disabled=true
   try{report('正在整理当前工程使用的模型和材质…');const n=await share(api,editor);report('已生成 '+bytes(n)+' 的展示页，请在保存对话框中选择位置。')}
   catch(err){failure(err)}finally{button.disabled=false}
  }
  display().catch(failure)
 }
 main.onclick=open
 api.openBody=openBody
 if(boot.requested)openBody(boot.requested).catch(failure)
}
