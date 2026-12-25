// Standalone publisher for the read-only desktop resource library. Node 24+.
// A library revision is immutable. There is no dependency on opening or parsing the V1 HTML.
const fs=require('node:fs'),p=require('node:path'),crypto=require('node:crypto'),z=require('node:zlib')
const {DatabaseSync}=require('node:sqlite')
const {Library}=require('../skins/library.js')
const out=p.resolve(process.argv[2]||'')
if(!process.argv[2])throw Error('Pass a new empty library directory')
process.chdir(p.resolve(__dirname,'..'))
fs.mkdirSync(out,{recursive:true})
if(fs.readdirSync(out).length)throw Error('Refusing to replace an existing library')
const db=new DatabaseSync(p.join(out,'catalog.db'))
const pack=fs.openSync(p.join(out,'resources.pack'),'wx')
const hash=b=>crypto.createHash('sha256').update(b).digest('hex')
const digest=crypto.createHash('sha256')
db.exec('PRAGMA foreign_keys=ON; PRAGMA user_version=2; BEGIN IMMEDIATE')
db.exec(fs.readFileSync(p.join(__dirname,'schema.sql'),'utf8'))
const add=(table,n)=>{const s=db.prepare('INSERT INTO '+table+' VALUES('+Array(n).fill('?').join(',')+')')
 return (...args)=>s.run(...args.map(x=>x??null))}
const blob=add('objects',3),asset=add('assets',4),info=add('metadata',2)
const keys=new Map(),unique=new Set()
let position=0,total=0
const store=(id,bytes,mime='application/octet-stream')=>{
 if(!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,129}$/.test(id)||!bytes.length||bytes.length>64*1024*1024)throw Error('Bad resource '+id)
 const sha=hash(bytes)
 if(keys.has(id)){if(keys.get(id)!==sha)throw Error('Duplicate key '+id);return}
 if(!unique.has(sha)){
  unique.add(sha);blob(sha,position,bytes.length)
  let i=0
  while(i<bytes.length){const n=fs.writeSync(pack,bytes,i,bytes.length-i);if(!n)throw Error('Incomplete write');i+=n}
  digest.update(bytes);position+=bytes.length
 }
 keys.set(id,sha);total+=bytes.length
 const type=id.match(/^(wk-original|wk-model|wk-cover|group-native|group-photo|skin-m|skin-t|surface|mesh|thumb|map|scenery|foliage|detail|sample|sky|picture)-/)?.[1]||'index'
 asset(id,sha,type,mime)
}
const json=(id,value)=>store(id,z.gzipSync(JSON.stringify(value),{level:6}))
const image=(id,uri)=>{
 const m=uri.match(/^data:(image\/(?:png|webp|avif|jpeg));base64,/)
 if(!m)throw Error('Bad image '+id)
 store(id,Buffer.from(uri.slice(m[0].length),'base64'),m[1])
 return 'assets/'+id
}
const {data,skins}=require('../bundle_data.cjs')()
if(!data.skinStats||!data.fleet)throw Error('Missing V1 catalog')
const {catalog,materials}=data
const structure=add('structures',6),appearance=add('looks',7),skin=add('skins',6)
const src=add('sources',4),variantMesh=add('look_meshes',3)
const work=add('works',6),entry=add('templates',5),area=add('terrain',4),surface=add('surfaces',2)
const metrics={schema:2,kit:'101.4',classes:Object.keys(catalog.classes).length,models:Object.keys(data.meshes).length,
 skinModels:data.skinStats.models,skinMaps:data.skinStats.maps,skinSets:data.skinStats.active}
try{
 // Retain every attribute byte, including half precision UV1 and packed normals.
 // Several classes intentionally reference the same vertex range.
 const ranges=new Map()
 for(const a of Object.values(data.meshes)){
  const start=a.offset,end=Math.max(start+12*a.vertices+4*a.indices,...['uvOffset','uv1Offset','normalOffset'].filter(k=>a[k]!=null).map(k=>a[k]+4*a.vertices))
  if(!Number.isSafeInteger(start)||start<0||end>skins.bin.length||end<=start)throw Error('Invalid mesh range')
  ranges.set(start,Math.max(end,ranges.get(start)||0))
 }
 for(const [start,end]of ranges)store('mesh-'+start,z.gzipSync(skins.bin.subarray(start,end)))
 for(const a of Object.values(data.meshes)){
  const start=a.offset
  a.resource='mesh-'+start
  for(const k of ['offset','uvOffset','uv1Offset','normalOffset'])if(a[k]!=null){
   if(a[k]<start)throw Error('Cross-mesh attribute')
   a[k]-=start
  }
 }
 for(const [k,v] of Object.entries(materials.maps)){
  materials.maps[k]=image('surface-'+k,v);surface(k,'surface-'+k)
 }
 for(const [k,v] of Object.entries(materials.skies)){
  store('sky-'+k,Buffer.from(v.pixels,'base64'));delete v.pixels
 }
 for(const [k,c] of Object.entries(catalog.classes)){
  structure(k,c.zh,c.tag,c.material,c.item,data.meshes[k]?.resource)
 }
 data.pics=data.pics.map((uri,i)=>image('picture-'+i,uri))
 if(data.poster)data.poster=image('picture-poster',data.poster)
 for(const [k,m] of Object.entries(data.hazards.context.maps))m.image=image('picture-map-'+k,m.image)
 for(const [i,example]of data.examples.entries())json('sample-'+i,example)
 data.exampleCounts=data.examples.map(t=>t.entries.length)
 delete data.examples
 for(const name of ['fleet','hazards','resources','scenery']){
  json('detail-'+name,data[name]);delete data[name]
 }
 store('scenery-world',fs.readFileSync('terrain/scenery.gz'))
 for(const key of Object.keys(data.atlas.areas)){
  for(const prefix of ['map-','foliage-','scenery-']){
   const f=prefix==='map-'?key:prefix+key
   store(prefix+key,fs.readFileSync('terrain/'+f+'.gz'))
  }
  area(key,'map-'+key,'foliage-'+key,'scenery-'+key)
 }
 metrics.areas=Object.keys(data.atlas.areas)
 const cat=require('./skin_regions.cjs')(cb=>skins.pack(cb),store)
 metrics.skinMaps=[...keys.keys()].filter(k=>k.startsWith('skin-t-')).length
 data.skinStats.maps=metrics.skinMaps
 const lib=new Library(cat,catalog.classes)
 const plugins=new Set()
 cat.sets.forEach((s,i)=>{
  const plugin=s.plugin||'DevKit'
  if(!plugins.has(plugin)){src(plugin,String(s.id||0),String(s.version||''),s.pack||plugin);plugins.add(plugin)}
  skin(i,plugin,s.title,s.skin,s.cid,String(s.id||0))
 })
 for(const a of cat.looks){
  appearance(a.id,a.s,a.n,a.tag,Number(a.decor),a.label||cat.models[a.parts[0][0]].name,a.group.first.id)
  a.parts.forEach(([key],i)=>variantMesh(a.id,i,'skin-m-'+key))
 }
 Object.assign(metrics,{decor:lib.boxes.length,boxChoices:cat.looks.filter(a=>a.decor).length,building:lib.structures.length})
 let wk,levels
 const group=fs.existsSync(p.resolve(__dirname,'../../local-data/collections/changqing'))
 require('../wikily/pack.cjs')((id,bytes,mime)=>{
  if(id==='wk-index')wk=JSON.parse(z.gunzipSync(bytes))
  if(group&&id==='wk-levels')levels=JSON.parse(z.gunzipSync(bytes))
  if(!group||!['wk-index','wk-levels'].includes(id))store(id,bytes,mime)
 })
 if(group){
  require('./group_samples.cjs')({wk,levels,store,catalog,meshes:data.meshes,lib})
  json('wk-index',wk);json('wk-levels',levels)
 }
 for(const w of wk.items){
  work(String(w.id),w.title,w.by,w.mode,w.photo?'wk-cover-'+w.photo:null,w.listed)
  for(const [i,f]of w.files.entries())entry(String(w.id),i,'wk-original-'+f.hash,f.n,
   !f.model?null:f.native?'group-photo-'+f.native:'wk-model-'+f.hash)
 }
 Object.assign(metrics,{works:wk.items.length,templates:wk.totals.distinct,parts:wk.totals.parts})
 // Local originals are optional. Keep full .arkwork text (layers, skin parameters,
 // locks) in its own compressed asset, never in core or the Wikily template index.
 const ray=p.resolve(__dirname,'../../local-data/collections/originals/WhiteRay')
 if(fs.existsSync(ray+'.arkwork')&&fs.existsSync(ray+'.jpg')){
  const body=fs.readFileSync(ray+'.arkwork','utf8').replace(/^\uFEFF/,'')
  const project=JSON.parse(body)
  if(project.arkArchitect!==1||!Array.isArray(project.locked))throw Error('白鳐工程格式无效')
  const t=require('../exchange/exchange.js').parseTemplate(project.templateText??JSON.stringify(project.template))
  const cover=fs.readFileSync(ray+'.jpg')
  if(cover[0]!==255||cover[1]!==216)throw Error('白鳐封面应为 JPEG 图片')
  json('original-white-ray',body)
  store('picture-white-ray',cover,'image/jpeg')
  metrics.whiteRay={pieces:t.entries.length}
 }
 const thumbs=process.env.ARK_THUMB_DIR
 if(thumbs){
  const map=JSON.parse(fs.readFileSync(p.join(thumbs,'index.json')))
  for(const [path,id]of Object.entries(map)){
   if(!catalog.classes[path]||!/^[0-9a-f]{24}$/.test(id))throw Error('Bad thumbnail key')
   const bytes=fs.readFileSync(p.join(thumbs,id+'.webp'))
   if(hash(bytes).slice(0,24)!==id||bytes.toString('ascii',8,12)!=='WEBP')throw Error('Thumbnail mismatch')
   store('thumb-'+id,bytes,'image/webp')
  }
  data.thumbnails=map;metrics.thumbnails=Object.keys(map).length
 }
 json('core',data)
 fs.fsyncSync(pack)
 Object.assign(metrics,{assets:keys.size,objects:unique.size,bytes:position,saved:total-position,packSha256:digest.digest('hex')})
 info('summary',JSON.stringify(metrics))
 db.exec('COMMIT')
 if(db.prepare('PRAGMA integrity_check').get().integrity_check!=='ok'||db.prepare('PRAGMA foreign_key_check').get())throw Error('Bad catalog')
 console.log(JSON.stringify(metrics))
}finally{fs.closeSync(pack);db.close()}
