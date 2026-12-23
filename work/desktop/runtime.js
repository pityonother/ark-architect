import {gunzipSync,strFromU8} from 'fflate'
import {attachWorkspace} from './workspace.js'
import {attachLab} from './lab.js'
import {Library} from '../skins/library.js'
import {garden} from '../skins/garden.js'

// Native commands carry documents and status only. Large binary resources use
// the private origin with typed GETs, never message payloads or arbitrary paths.
const native=window.chrome?.webview
const query=new URLSearchParams(location.search)
const scope=query.get('collection')==='1'?'collection':query.get('showroom')==='1'?'garden':query.get('library')==='1'?'gallery':'home'
const storage={home:'ark-architect:local:1',garden:'ark-architect:showroom:1',gallery:'ark-architect:library-draft:1',collection:'ark-architect:collection:1'}[scope]
const waiting=new Map()
let serial=0
native?.addEventListener('message',({data})=>{
 const p=waiting.get(data?.id)
 if(!p)return
 waiting.delete(data.id)
 clearTimeout(p.timer)
 if(data.error)p.reject(Error(data.error));else p.resolve(data.result)
})
function send(action,options={}){
 if(!native)return Promise.reject(Error('请在桌面应用中使用工作区。'))
 return new Promise((resolve,reject)=>{
  const id=++serial,timer=setTimeout(()=>{waiting.delete(id);reject(Error('本机操作超时'))},20000)
  waiting.set(id,{resolve,reject,timer})
  native.postMessage({...options,scope:options.scope||scope,id,action})
 })
}
const raw=new Map(),reading=new Map(),seen=new Map()
let reporter
function updateLoads(){
 if(reporter)reporter(new Set([...reading.keys(),...parsing.keys()]).size)
}
function watchLoads(cb){reporter=cb;updateLoads()}
const limit=48*1024*1024
let size=0,inline=0
const url=key=>{
 if(!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,129}$/.test(key))throw Error('无效的本地资源编号')
 return 'assets/'+key
}
const bad=key=>Error('资源读取或校验失败 · '+key+'。请在工作区核对资源库版本。')
function cache(key,bytes){
 if(!bytes.byteLength)throw bad(key)
 if(raw.has(key))return raw.get(key)
 seen.set(key,bytes.length)
 while(size+bytes.length>limit&&raw.size){
  const head=raw.keys().next().value
  size-=raw.get(head).length;raw.delete(head)
 }
 raw.set(key,bytes);size+=bytes.length
 return bytes
}
function hit(key){
 const v=raw.get(key);if(v){raw.delete(key);raw.set(key,v)}return v
}
async function binary(key){
 const cached=hit(key)
 if(cached)return cached
 if(!reading.has(key))reading.set(key,(async()=>{
  try{
   const res=await fetch(url(key))
   if(!res.ok)throw bad(key)
   return cache(key,new Uint8Array(await res.arrayBuffer()))
  }finally{reading.delete(key);updateLoads()}
 })())
 updateLoads()
 return reading.get(key)
}
// These indexes live as long as their corresponding panels. Inflate them off
// the UI thread on first use. Mesh and image buffers stay in the bounded LRU.
const indexes=new Set(['core','wk-index','wk-levels','detail-fleet','skin-catalog'])
const parsed=new Map(),parsing=new Map()
async function prime(key){
 if(!indexes.has(key))return binary(key)
 if(parsed.has(key))return
 if(!parsing.has(key))parsing.set(key,(async()=>{
  try{
   const bytes=await binary(key)
   if(parsed.has(key))return
   const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))
   const value=await new Response(stream).json()
   if(!parsed.has(key))parsed.set(key,value)
  }finally{parsing.delete(key);updateLoads()}
 })())
 updateLoads()
 return parsing.get(key)
}
async function warm(keys){
 const todo=Array.from(new Set(keys.filter(Boolean)))
 let i=0
 await Promise.all(Array.from({length:Math.min(todo.length,8)},async()=>{
  while(i<todo.length)await prime(todo[i++])
 }))
}
// Selection, drag, undo and snapping require an immediate answer. Interactive
// entry points prime the cache asynchronously. Cold one-off lookups use the
// same local host handler and are accounted separately for regression tests.
function read(key){
 const cached=hit(key)
 if(cached)return cached
 inline++
 const req=new XMLHttpRequest()
 req.open('GET',url(key),false)
 req.overrideMimeType('text/plain; charset=x-user-defined')
 req.send()
 if(req.status!==200)throw bad(key)
 const text=req.responseText,out=new Uint8Array(text.length)
 for(let i=0;i<out.length;i++)out[i]=text.charCodeAt(i)&255
 return cache(key,out)
}
function decode(key){return gunzipSync(read(key))}
function json(key){
 if(parsed.has(key))return parsed.get(key)
 const value=JSON.parse(strFromU8(decode(key)))
 if(indexes.has(key))parsed.set(key,value)
 return value
}
function onDemand(o,prop,key){
 Object.defineProperty(o,prop,{configurable:true,enumerable:true,get(){
  const result=json(key)
  Object.defineProperty(o,prop,{value:result,writable:true,enumerable:true,configurable:true})
  return result
 }})
}
let core,boot,library
function skinLibrary(){
 return library??=new Library(json('skin-catalog'),core.catalog.classes)
}
async function terrain(area){
 if(!area||area==='free'||!Object.hasOwn(core.atlas.areas,area))return
 await warm(['map-'+area,'scenery-'+area,'foliage-'+area,'scenery-world','detail-resources','detail-scenery','detail-hazards'])
}
async function prepare(t,survey,includeSkins=true){
 const entries=t?.entries||[]
 const looks=includeSkins&&entries.some(e=>e.skin&&e.skin!=='None')
 if(looks&&!library)await prime('skin-catalog')
 const set=looks?skinLibrary():null,keys=new Set()
 for(const e of entries){
  const active=set?.resolve(e)
  if(active)for(const [k]of active.parts)keys.add('skin-m-'+k)
  else if(core.meshes[e.structure]?.resource)keys.add(core.meshes[e.structure].resource)
 }
 await Promise.all([warm([...keys]),terrain(survey?.site?.area)])
}
const stats=()=>({inline,bytes:size,seen:[...seen.keys()],inflight:reading.size})
let latest
function mirror(value,kind='draft'){
 if(!native||kind==='draft'&&value===latest)return
 latest=value
 const indicator=document.getElementById('draft')
 return send('save',{kind,body:value}).then(id=>{
  if(latest===value&&indicator&&indicator.textContent==='请手动存工程')indicator.textContent='本机草稿已保存'
  return id
 }).catch(e=>{
  if(latest===value)latest=null
  if(indicator)indicator.textContent='本机未归档 · 请存工程'
  if(kind!=='draft')throw e
  console.warn('本机工作区',e.message)
 })
}
function failure(e){
 const el=document.getElementById('loading')
 if(el){el.classList.add('failed');el.textContent='工作区未能启动 · '+(e?.message||e)}
}
addEventListener('error',e=>{if(e.message)failure(e)})
addEventListener('unhandledrejection',e=>failure(e.reason))
async function start(){
 const preload=document.createElement('link')
 preload.rel='preload';preload.as='script';preload.href='editor.js';document.head.append(preload)
 ;[boot]=await Promise.all([native?send('boot'):{},prime('core')])
 core=json('core')
 core.examples=new Array(core.exampleCounts.length)
 for(const i of core.exampleCounts.keys())onDemand(core.examples,i,'sample-'+i)
 for(const n of ['fleet','hazards','resources','scenery'])onDemand(core,n,'detail-'+n)
 // A large draft can exceed browser storage. Never replace the committed
 // SQLite version with a stale localStorage value from the previous session.
 let draft=boot.draft
 if(!draft)try{draft=localStorage.getItem(storage)}catch{}
 latest=boot.draft
 if(scope==='collection'&&!draft&&native)draft=await send('demoProject',{key:'rose'})
 const empty=boot.testing&&query.get('empty')==='1'
 if(empty)draft=JSON.stringify({arkArchitect:1,locked:[],ref:-1,survey:null,templateText:JSON.stringify({
  dataVersion:1,name:'Empty performance study',creator:'Player',description:'',miscData:'',snapOverrides:[],entries:[]
 })})
 if(draft){
  try{
   const p=JSON.parse(draft),t=JSON.parse(p.templateText)
   await prepare(t,p.survey)
   if(typeof p.ref==='string')await warm(['wk-index','wk-levels','detail-fleet'])
  }catch(e){throw Error('草稿无法载入，已保留原件。'+e.message)}
 }else if(scope==='garden'){
  await warm(['skin-catalog'])
  const scene=garden(skinLibrary())
  if(scene)await prepare(scene)
 }
 else{await warm(['sample-5']);await prepare(core.examples[5])}
 const api={core,draft,scope,storage,boot,url,read,binary,decode,json,warm,stats,send,mirror,prepare,terrain,skinLibrary,watchLoads,
  native:!!native,attach:editor=>{
   if(boot.testing)api.testView=editor.view
   attachWorkspace(api,editor)
   if(native)attachLab(api,editor)
  }}
 window.arkAssets=api
 const script=document.createElement('script');script.src='editor.js'
 script.onerror=()=>failure(Error('程序文件不完整'))
 script.onload=()=>{
  if(document.getElementById('loading'))return
  requestAnimationFrame(()=>requestAnimationFrame(()=>{
   window.arkFirstPaint=performance.now()
   if(native)send('ready').then(t=>{window.arkReady=t.elapsed}).catch(failure)
  }))
 }
 document.body.append(script)
}
start().catch(failure)
