// Private, local-only samples. Keep upstream Wikily data and project examples immutable.
const fs=require('node:fs'),path=require('node:path'),z=require('node:zlib')
const assert=require('node:assert/strict')
const {createHash}=require('node:crypto')
const {parseBinary}=require('../exchange/native.js')
const {parseTemplate,stringifyTemplate}=require('../exchange/exchange.js')
const {hasSkin}=require('../exchange/base.js')
const {makeCatalog,unify}=require('../tiers/convert.js')
const sha=bytes=>createHash('sha256').update(bytes).digest('hex')

module.exports=function appendGroup(options){
 const root=path.resolve(__dirname,'../../local-data/collections/changqing')
 if(!fs.existsSync(root))return
 const source=appendCollection(options,root,'changqing')
 let previousIndex
 for(const kind of ['restored','completed','video','design']){
  const folder=root+'-'+kind
  if(!fs.existsSync(path.join(folder,'index.json')))continue
  const digest=appendCollection(options,folder,kind,source,previousIndex)
  if(kind==='completed'||kind==='video')previousIndex=digest
 }
}

function appendCollection({wk,levels,store,catalog,meshes,lib},root,collection,source,previousIndex){
 const manifest=fs.readFileSync(path.join(root,'index.json'))
 const {items,source:origin,parent}=JSON.parse(manifest)
 const restored=collection!=='changqing',completed=collection==='completed',video=collection==='video',design=collection==='design'
 if(restored)assert.equal(origin,source,'补全版与当前原件库不符')
 if(video||design){
  assert(previousIndex,'衍生作品缺少上版清单')
  assert.equal(parent,previousIndex,'衍生作品与当前上版清单不符')
 }
 const overlay=path.join(root,'covers','index.json')
 const covers=fs.existsSync(overlay)?JSON.parse(fs.readFileSync(overlay)):null
 const photos=covers?.source===sha(manifest)?covers.images:{}
 const index=makeCatalog(catalog,meshes),names=new Set(wk.items.map(w=>w.id))
 const originalKeys=new Set(wk.items.flatMap(w=>w.files.map(f=>f.hash)))
 const read=(h,ext,digest,folder=root)=>{
  if(!/^[a-f0-9]{64}$/.test(h))throw Error('Invalid native template ID')
  const file=fs.readFileSync(path.join(folder,h+ext))
  if(sha(file)!==digest)throw Error('Unexpected content in group library '+h+ext)
  return file
 }
 const totals=wk.totals
 wk.labels.pack='内置外观'
 wk.labels.modLooks='外部皮肤'
 wk.labels.plain='基础建筑'
 for(const {native,hash,image,aliases,from} of items){
  const id=(design?'ds-':video?'vd-':completed?'cp-':restored?'rs-':'cq-')+native.slice(0,10)
  if(names.has(id))throw Error('Duplicate sample ID '+id)
  names.add(id)
  const raw=read(native,'.template',native),bytes=read(native,'.json',hash)
  const photo=photos[native]
  const preview=photo?read(photo,'.jpg',photo,path.join(root,'covers')):restored?null:read(native,'.jpg',image)
  const t=parseTemplate(bytes.toString('utf8'))
  assert.deepEqual(t,JSON.parse(stringifyTemplate(parseBinary(raw))))
  const n=t.entries.length
  const stats=lib.summary(t.entries),pack=new Set(),mods=new Set()
  const materials=new Set(),types=new Set()
  const missing={}
  let official=0,external=0,stale=0,hit=0,bse=0,bseMatched=0
  for(const e of t.entries){
   types.add(e.structure)
   if(Object.hasOwn(meshes,e.structure))hit++
   if(catalog.classes[e.structure]?.material)materials.add(catalog.classes[e.structure].material)
   if(e.skinId){
    external++
    mods.add(String(e.skinId))
    const look=lib.resolve(e)
    if(!look)missing[e.skinId]=(missing[e.skinId]||0)+1
    if(e.skinData.stringParams.some(x=>x.startsWith('BSE^'))){bse++;if(look)bseMatched++}
   }else if(e.skin.startsWith('/Game/Packs/')){
    official++
    pack.add(e.skin.split('/')[3])
   }else if(e.skin==='None'&&hasSkin(e))stale++
  }
  const file={hash,native,model:!!preview,order:1,name:t.name,creator:t.creator,n,types:types.size,
   aliases:aliases.length,indices:[0],hit,matched:stats.resolved,skins:official+external,
   materials:[...materials],pack:[...pack],providers:[...mods],official,external,stale,boxes:stats.boxes,
   missing,bse,bseMatched}
  const work={id,title:t.name,by:t.creator||'未署名',collection,aliases,
   category:'other',label:external?'modLooks':official?'pack':'plain',date:'',downloads:0,likes:0,mode:'',
   mods:[],n,listed:n,sourceCount:aliases.length,failed:0,files:[file]}
  if(restored){
   if(completed||video||design){
    assert(preview,'缺少补肤预览图 '+t.name)
    assert.equal(stats.resolved,from.count+from.originalCount,'本机皮肤可见数量有变 '+t.name)
    assert.equal(stats.resolved+from.protected+from.unsupported,n)
    assert.equal(from.count,from.exact+from.inferred)
   }
   if(video||design){
    const previous=wk.items.find(w=>w.collection===(design?'video':'completed')&&w.files[0].native===from.parent)
    assert(previous&&previous.from.original===from.original&&previous.n===n,'原片配色与来源模板不符 '+t.name)
    if(design){
     assert(from.theme&&from.status==='工坊原创改造'&&from.changed>0&&from.changed<=n)
     assert.equal(from.left,official)
     assert.equal(from.builtin,previous.files[0].official)
    }else assert(['原片对应','共用主体','待确认'].includes(from.status),'原片对照状态缺失 '+t.name)
    for(const count of [from.colorCount,from.lookCount])
     assert(Number.isInteger(count)&&count>=0&&count<=n,'原片配色构件计数异常 '+t.name)
   }
   for(const key of completed||video||design?[from.original]:[from.original,from.source])
    assert(wk.items.some(w=>w.collection==='changqing'&&w.files[0].native===key),'补全来源缺失')
   work.from=from
  }
  wk.items.push(work)
  store('group-native-'+native,raw)
  // A byte-identical JSON on Wikily may have a different author/thumbnail.
  // The local preview and original binary stay anchored to this source.
  if(preview)store('group-photo-'+native,preview,'image/jpeg')
  if(!originalKeys.has(hash)){
   originalKeys.add(hash)
   const {info,level,plan,t:base}=unify(t,index)
   levels[hash]={level,from:plan?.replaced||0,green:info.green,count:info.count,other:info.other,
    skins:t.entries.filter(hasSkin).length,left:plan?.skipped||0,digest:sha(stringifyTemplate(base))}
   store('wk-original-'+hash,z.gzipSync(bytes))
   totals.distinct++;totals.bytes+=bytes.length;totals.structures+=n;totals.matched+=hit
   if(preview)totals.models++
  }
  totals.total++;totals.parts++;totals.works++
 }
 totals[restored?collection:'group']=items.length
 return sha(manifest)
}
