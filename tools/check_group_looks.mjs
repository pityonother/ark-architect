// Local-only cross-check. Run node tools/check_group_looks.mjs from anywhere.
// --index <cache> checks unpackaged skin assets. --library <folder> checks a published library.
// --evidence <cache> selects separately extracted UE registrations/mesh keys. --report <label>
// keeps results from different runs. --strict gates a fully packaged build.
// --capture freezes the original (pre-fix) cohorts once, guarded by their exact counts.
// --no-write prints only a summary. Python with Pillow reads selected WebP pixels.
// No template, application or library writes.
import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {createHash} from 'node:crypto'
import fs from 'node:fs'
import path from 'node:path'
import {DatabaseSync} from 'node:sqlite'
import {parseArgs} from 'node:util'
import {gunzipSync} from 'node:zlib'
import {parseBinary} from '../work/exchange/native.js'
import {parseTemplate,stringifyTemplate} from '../work/exchange/exchange.js'
import {hasSkin} from '../work/exchange/base.js'
import {Library} from '../work/skins/library.js'
import {Appearances,geometry} from '../work/skins/render.js'
import {worldMatrix} from '../work/src/view.js'

const opts=Object.fromEntries(['library','index','evidence','report'].map(k=>[k,{type:'string'}]))
const {values:args}=parseArgs({options:{...opts,capture:{type:'boolean'},strict:{type:'boolean'},'no-write':{type:'boolean'}}})
assert(!(args.capture&&args['no-write']))
const root=path.resolve(import.meta.dirname,'..')
const group=path.join(root,'local-data/collections/changqing')
const base=path.join(root,'work/output/changqing/audit')
const report=args.report||'current'
assert.match(report,/^[a-zA-Z0-9_-]+$/)
const dest=path.join(base,report)
const baseline=path.join(base,'baseline.json')
const sha=b=>createHash('sha256').update(b).digest('hex')
const read=p=>JSON.parse(fs.readFileSync(p,'utf8').replace(/^\uFEFF/,''))
const app=path.join(root,'outputs/ARK-Architect-V2')
const libRoot=args.library?path.resolve(args.library):path.resolve(app,read(path.join(app,'library.json')).directory)
const index=args.index&&path.resolve(args.index)
const evidence=path.resolve(args.evidence||index||process.env.ASA_STUDIO_CACHE||path.join(root,'work/output/skins/index'))
const signature={
 library:sha(fs.readFileSync(path.join(libRoot,'catalog.db'))),
 resolver:sha(fs.readFileSync(path.join(root,'work/skins/library.js'))),
 parameters:sha(fs.readFileSync(path.join(root,'work/skins/parameters.js'))),
 effects:sha(fs.readFileSync(path.join(root,'work/skins/effects.js'))),
 presets:sha(fs.readFileSync(path.join(root,'work/skins/presets.js'))),
 renderer:sha(fs.readFileSync(path.join(root,'work/skins/render.js'))),
 index:index?sha(fs.readFileSync(path.join(index,'all-catalog.json'))):null
}
if(!args.library)assert.equal(signature.library,read(path.join(app,'library.json')).indexSha256)
const db=new DatabaseSync(path.join(libRoot,'catalog.db'),{readOnly:true})
const pack=fs.openSync(path.join(libRoot,'resources.pack'),'r')
const find=db.prepare('SELECT sha,offset,size FROM assets JOIN objects USING(sha) WHERE id=?')
function resource(id){
 const obj=find.get(id)
 assert(obj,'Missing library asset '+id)
 const buf=Buffer.alloc(obj.size)
 assert.equal(fs.readSync(pack,buf,0,obj.size,obj.offset),obj.size,id)
 assert.equal(sha(buf),obj.sha,id)
 return buf
}
const json=id=>JSON.parse(gunzipSync(resource(id)))
const cat=index?read(path.join(index,'all-catalog.json')):json('skin-catalog')
const core=json('core'), lib=new Library(cat,core.catalog.classes)
const works=new Map(json('wk-index').items.flatMap(w=>w.files.filter(f=>f.native).map(f=>[f.native,f])))
const ids=new Set(cat.sets.map(s=>s.id))
const counts=(rows,key)=>{
 const out=Object.create(null)
 for(const r of rows){const k=key(r);out[k]=(out[k]||0)+1}
 return out
}
const loaded=new Set(),textures=new Set(),geos=new Map()
const loadMesh=k=>{
 const b=gunzipSync(index?fs.readFileSync(path.join(index,'shape',k+'.gz')):resource('skin-m-'+k))
 loaded.add(k)
 return b
}
const render=new Appearances({surfaces:{quality:true,glow:1},scene:{add(){}}})
render.index=lib
const imageBytes=k=>index?fs.readFileSync(path.join(index,'maps2',k+'.webp')):resource('skin-t-'+k)
// Use real material construction without a browser image loader. Check WebP container and storage.
render.texture=k=>{
 if(!k)return null
 if(!textures.has(k)){
  const b=imageBytes(k)
  assert.equal(b.toString('ascii',0,4),'RIFF',k)
  assert.equal(b.toString('ascii',8,12),'WEBP',k)
  assert.equal(b.readUInt32LE(4)+8,b.length,k)
  textures.add(k)
 }
 return {isTexture:true,key:k,userData:{ready:Promise.resolve()}}
}
// A valid RIFF container may still be an all-black shader input, or contain no
// visible cutout pixels. Decode once per unique map used on the two known cases.
const pixels=new Map(),foliageModels=new Map(),checkedCards=new Set()
function inspectPixels(k){
 if(!pixels.has(k)){
  const program=[
   'import io,json,sys',
   'from PIL import Image',
   'im=Image.open(io.BytesIO(sys.stdin.buffer.read())).convert("RGBA")',
   'visible=[p for p in im.getdata() if p[3]>0]',
   'print(json.dumps(dict(visible=len(visible),size=im.size,alpha=im.getextrema()[3],',
   '  peak=[max((p[i] for p in visible),default=0) for i in range(3)])))'
  ].join('\n')
  const result=execFileSync('python',['-B','-c',program],{input:imageBytes(k),windowsHide:true})
  pixels.set(k,JSON.parse(result))
 }
 return pixels.get(k)
}
function appearanceCheck(e,a,draw,mats,slots){
 if(e.skinId===1183089&&String(cat.sets[a.s].version)==='9416108'){
  const d=e.skinVariant===1&&a.tag==='Gate'?100:e.skinVariant===2&&a.tag==='Door_Double'?50:0
  if(!d)return
  if(draw.length!==2||draw[0][0]!==draw[1][0]||draw[0][1][7]!==d||
     draw[1][1][7]!==-d||draw[0][1][5]!==-draw[1][1][5])return 'check-door-leaves'
  return 'closed-door-pair'
 }
 if(e.skinId!==1263098&&e.skinId!==1308587)return
 const defs=draw.flatMap(p=>p[2].map(k=>cat.materials[k]))
 const used=slots.filter(i=>mats[i].visible&&mats[i].opacity>0)
 if(e.skinId===1263098&&e.skinVariant===3335){
  const metal=used.filter(i=>defs[i].name==='GoldMat_Main_MI')
  if(!metal.length)return 'check-gold-slot'
  for(const i of metal){
   const m=mats[i],rgb=m.color.toArray()
   const peak=m.map?inspectPixels(m.map.key).peak:[255,255,255]
   if(!peak.some((v,j)=>v*rgb[j]>0))return 'check-gold-black'
   if(!m.map&&!e.colors?.length&&!(rgb[0]>rgb[1]&&rgb[1]>rgb[2]))return 'check-gold-tint'
  }
  return 'gold'
 }
 if(e.skinId===1308587&&e.skinVariant===2&&a.n===1){
  const flower=used.find(i=>/AS30_Flower03Back/i.test(defs[i].name))
  if(flower===undefined)return 'check-pink-tree-flowers'
  const m=mats[flower]
  if(!m.map)return 'check-pink-tree-texture'
  const stats=inspectPixels(m.map.key)
  if(!stats.visible||!stats.peak.some(Boolean)||stats.alpha[1]<=255*m.alphaTest)return 'check-pink-tree-invisible'
  if(!(m.alphaTest>0||m.transparent)||!(stats.alpha[0]<255||m.alphaMap))return 'check-pink-tree-mask'
  // The conventional LOD only contains the stem. In this release the second
  // section comes from a sample of the 162,616 original Nanite flower cards.
  const [mesh,,keys]=draw.find(([,,keys])=>keys.some(k=>/AS30_Flower03Back/i.test(cat.materials[k].name)))
  const {groups,foliage}=cat.models[mesh]
  const indices=groups.reduce((sum,[,n,j])=>sum+(/AS30_Flower03Back/i.test(cat.materials[keys[j]].name)?n:0),0)
  foliageModels.set(mesh,{...foliage,indices,alphaTest:m.alphaTest})
  if(foliage?.kind==='cluster-preview')return 'pink-tree-cluster-preview'
  if(foliage?.kind!=='nanite-cards'||!Number.isInteger(foliage.cards)||foliage.cards<1||
     foliage.cards>foliage.sourceCards||indices!==6*foliage.cards)return 'check-pink-tree-cards'
  if(String(cat.sets[a.s].version)==='9404131'&&foliage.sourceCards!==162616)return 'check-pink-tree-source'
  return 'pink-tree-nanite-cards'
 }
}
function geoInfo(a,model,flip){
 const key=model+'|'+Number(flip)
 if(!geos.has(key)){
  const g=geometry(cat,a,loadMesh,flip)
  const bb=g.boundingBox
  assert(Number.isFinite(g.boundingSphere.radius)&&g.boundingSphere.radius>0,key)
  assert(g.index.count>0&&g.index.count%3===0&&g.groups.length,key)
  for(const field of ['position','normal'])assert(g.attributes[field].array.every(Number.isFinite),key+' '+field)
  for(const i of g.index.array)assert(i<g.attributes.position.count,key)
  for(const slot of g.groups)assert(slot.start>=0&&slot.count>0&&slot.count%3===0&&slot.start+slot.count<=g.index.count,key)
  // A usable quad needs two complete triangles and non-collapsed UV extents.
  // BSE changes positions, never these two arrays. Check once per mesh.
  if(a.parts.length===1){
   const mesh=a.parts[0][0],meta=cat.models[mesh].foliage
   if(meta?.kind==='nanite-cards'&&!checkedCards.has(mesh)){
    const section=g.groups.find(s=>s.materialIndex===1)
    assert(section&&section.count===6*meta.cards,'Missing flower card geometry')
    const uv=g.attributes.uv
    for(let i=section.start;i<section.start+section.count;i+=6){
     const corners=[...new Set(g.index.array.subarray(i,i+6))]
     assert.equal(corners.length,4,'Broken flower card')
     const us=corners.map(k=>uv.getX(k)),vs=corners.map(k=>uv.getY(k))
     assert(Math.max(...us)>Math.min(...us)&&Math.max(...vs)>Math.min(...vs),'Collapsed flower UV')
    }
    checkedCards.add(mesh)
   }
  }
  geos.set(key,{bounds:[...bb.min.toArray(),...bb.max.toArray()],slots:[...new Set(g.groups.map(g=>g.materialIndex))]})
  g.dispose()
 }
 return geos.get(key)
}
function inspect(model,e){
 const a=render.item(model)
 for(const fx of a.fx||[])for(const k of [fx.map,fx.mask])if(k)render.texture(k)
 const {bounds,slots}=geoInfo(a,model,e.bIsFlipped)
 const mats=render.mats(model,false,false,e)
 const draw=render.renderedParts(model)
 const used=slots.map(i=>mats[i])
 assert(used.every(Boolean),model)
 for(const m of used){
  assert(m.opacity>=0&&m.opacity<=1&&Number.isFinite(m.metalness)&&Number.isFinite(m.roughness),model)
  assert(m.color.toArray().every(Number.isFinite)&&m.emissive.toArray().every(Number.isFinite),model)
 }
 const alpha=[...new Set(used.map(m=>m.opacity))]
 const visible=used.some(m=>m.visible&&m.opacity>0)
 const emitterMaterial=used.some(m=>m.emissiveMap&&m.emissiveIntensity>0)
 const appearance=appearanceCheck(e,a,draw,mats,slots)
 for(const mat of mats)mat.dispose()
 const names=draw.map(([k])=>cat.models[k].name)
 const materials=render.slots(model).map(({d})=>d)
 return {names,matNames:[...new Set(materials.map(d=>d.name))],alpha,visible,bounds,emitterMaterial,appearance,
  simplified:materials.some(d=>d.kind==='plain'),textured:materials.some(d=>d.map),
  partial:!!a.partial,placeholder:names.some(name=>/^(?:placeholder|dummy|box|cube|default|sm cube|unit cube|sphere)$/i.test(name))}
}

// Compare actual extents and material slots to the expected BSE and glass settings.
// A match proves that the workshop applied its settings, not that the game uses them.
function effects(e,a,m,transform,expected){
 const p=e.skinData.stringParams
 const raw=p.find(s=>s.startsWith('BSE^'))
 const delta=e.skinId===1062233&&e.skinVariant===210?p.find(s=>/^[+-]?\d+\.\d+$/.test(s)):null
 if(!raw&&!delta)return {}
 if(!a)return {effect:'unresolved'}
 const set=cat.sets[a.s]
 const close=(a,b)=>Math.abs(a-b)<1e-4*Math.max(1,Math.abs(b))
 if(delta){
  const target=Math.max(0,Math.min(1,set.opacity+Number(delta)))
  return {effect:m.alpha.some(v=>close(v,target))?'glass':'check-glass',expected:target}
 }
 if(transform!=='exact')return {effect:'check-transform',expected}
 const [rx,ry,rz]=raw.slice(4).split('|').map(Number)
 const {bounds}=geoInfo(a,'@skin/'+a.id,e.bIsFlipped)
 const extent=[0,2,1].map(i=>bounds[i+3]-bounds[i]>1e-4?(m.bounds[i+3]-m.bounds[i])/(bounds[i+3]-bounds[i]):null)
 let effect=expected[0]===1?'unity':'scale'
 if(rx||ry||rz)effect='rotate'
 else if(expected.some(n=>n<0))effect='flip'
 else if(!extent.every(n=>n===null||close(n,expected[0])))effect='check-transform'
 return {effect,expected,extent}
}

// Exercise the same per-scene effect creation as the editor. No WebGL context,
// shader compilation or claim of pixel equivalence is implied by this check.
function emitters(entryRows,entries){
 const relevant=entryRows.filter(r=>r.matched&&r.particles?.some(p=>/\/(LeafParticle|NS_Lamp_LIGHT)\./.test(p)))
 if(!relevant.length)return {}
 render.view.rows=relevant.map(({index0:i,model:p})=>({i,p,e:entries[i],matrix:worldMatrix(entries[i])}))
 render.effectsForScene()
 const objects=render.fx.group.children
 let lamps=0,leaves=0
 for(const obj of objects){
  assert(obj.position.toArray().every(Number.isFinite),'Non-finite emitter origin')
  if(obj.isPointLight){
   assert(obj.intensity>0&&obj.distance>0,'Unlit lamp')
   lamps++
  }else if(obj.isMesh){
   assert(obj.material.map&&obj.material.alphaMap&&obj.geometry.attributes.leafSeed?.count>0,'Invalid leaf emitter')
   leaves++
  }
 }
 const target=counts(relevant,r=>r.mod)
 for(const r of relevant){
  if(r.mod===1338202&&lamps!==target[1338202])r.particleCheck='check-lamps'
  if(r.mod===1247925&&leaves!==target[1247925])r.particleCheck='check-leaves'
 }
 render.fx.clear()
 return {lamps,leaves}
}

// Independent UE rotator formula for column vectors, in centimetres.
const xyz=(t,v=0)=>['X','Y','Z'].map(x=>t?.[x]??v)
const rot=(r={},d=[0,0,0])=>{
 const [p,y,b]=[(r.Pitch||0)+d[1],(r.Yaw||0)+d[2],(r.Roll||0)+d[0]].map(x=>x*Math.PI/180)
 const cp=Math.cos(p),cy=Math.cos(y),cr=Math.cos(b),sp=Math.sin(p),sy=Math.sin(y),sr=Math.sin(b)
 return [[cp*cy,sr*sp*cy-cr*sy,-cr*sp*cy-sr*sy],[cp*sy,sr*sp*sy+cr*cy,cy*sr-cr*sp*sy],[sp,-sr*cp,cr*cp]]
}
function matrixFromSource(root,c,decor,scale=[1,1,1],rotation){
 const adjust=rot({},rotation)
 const tr=rot(root.RootRot).map(row=>row.map((_,j)=>row.reduce((s,x,i)=>s+x*adjust[i][j],0)))
 const loc=xyz(root.RootLoc),sc=xyz(c.MeshScale,1),a=rot(c.MeshRot),b=xyz(c.MeshLoc)
 const rows=tr.map((row,i)=>Array.from({length:4},(_,j)=>row.reduce((sum,v,k)=>
  sum+v*scale[k]*(j===3?b[k]:a[k][j]*sc[j]),j===3?loc[i]:0)))
 return (decor?[rows[2],rows[1],rows[0].map(x=>-x)]:rows).flat()
}

// Independent source lookup, before any catalog recipe or renderer-specific mirror correction.
const aux=(f,fallback)=>fs.existsSync(path.join(evidence,f))?read(path.join(evidence,f)):fallback
const regs=[...aux('registrations.json',[]),...aux('builtin.json',[])]
const shapes=aux('all-shapes.json',{})
const key=(s)=>JSON.stringify([s.id,s.cid,s.skin])
const byKey=new Map(regs.map(r=>[key(r),r]))
const generic='/Game/PrimalEarth/Test/StructureSkinCustomBP.StructureSkinCustomBP_C'
// Do not import the publisher's row/numbering helpers. GoldenDynasty and Botanist
// feed LoadVariantIndices directly into Array_Get. Stock MultiSwap reserves zero
// for the base mesh. Stock SingleSwap stores variants directly on the skin CDO.
function recipe(r,host,tag,vrt){
 const data=r.props?.SkinData
 if(!data?.length&&r.plugin==='Trees'&&r.props?.SkinVariants){
  if(!r.targets?.includes(host)||!host.endsWith('.StructureBP_'+tag+'_C'))return {check:'wrong-host'}
  if(vrt){
   const pivot=r.props.SkinVariants[vrt-1]
   return {pivot,parts:pivot?.Components,selection:'SkinVariants['+(vrt-1)+']'}
  }
  const c=r.defaultComponent
  if(!c?.StaticMesh)return {check:'no-default-component'}
  return {pivot:{},selection:'MyStaticMesh',parts:[{StaticMesh:c.StaticMesh,MeshLoc:c.RelativeLocation,
   MeshRot:c.RelativeRotation,MeshScale:c.RelativeScale3D}]}
 }
 const d=data?.find(d=>d.Tag?.toLowerCase()===tag.toLowerCase())
 if(!d)return {check:'no-tag'}
 const direct=(r.plugin==='Vines'&&r.base?.startsWith('/Vines/Blueprints/CustomStructureCosmetic_MultiSwap_Botanist.'))||
  (r.plugin==='OrientalSanctum'&&r.base?.startsWith('/OrientalSanctum/Blueprints/CustomStructureCosmetic_MultiSwap_GoldenDynasty.'))
 if(direct||vrt){
  const i=direct?vrt:vrt-1,pivot=d.Variants?.[i]
  return {pivot,parts:pivot?.Components,selection:'Variants['+i+']'}
 }
 return {pivot:d,parts:d.bUseMeshForPreviewOnly?null:[d,...(d.ExtraComponents||[])],selection:'Mesh'}
}
function source(e,tag,vrt,a,model){
 const target={id:e.skinId,cid:e.skinVariant,skin:e.skin}
 if(e.skin===generic&&e.skinId){
  const options=regs.filter(r=>r.id===e.skinId&&r.cid===e.skinVariant)
  if(options.length!==1)return {check:options.length?'ambiguous-series':'no-series'}
  target.skin=options[0].skin
 }
 if(a&&key(cat.sets[a.s])!==key(target))return {check:'wrong-series'}
 if(a&&a.tag.toLowerCase()!==tag.toLowerCase())return {check:'wrong-tag'}
 if(a&&vrt!==a.n&&!a.aliases?.includes(vrt))return {check:'wrong-variant'}
 const r=byKey.get(key(target))
 if(!r)return {check:'no-series'}
 if(a&&r.id&&String(cat.sets[a.s].version)!==String(r.version))return {check:'wrong-version'}
 const {pivot,parts,selection,check:invalid}=recipe(r,e.structure,tag,vrt)
 if(!parts)return {check:invalid||'no-variant',selection}
 const ref=t=>typeof t==='string'?t:(t?.AssetPathName||t?.ObjectPath)
 const candidates=parts.map(c=>[c,[ref(c.StaticMesh),ref(c.Mesh)].find(p=>p?.startsWith('/'))]).filter(([,p])=>p)
 const refs=candidates.map(([,p])=>p.split('.')[0])
 const particles=parts.flatMap(c=>c.ParticleSystems||[]).map(p=>p.ParticleSystem?.AssetPathName).filter(Boolean)
 const expected=refs.map(p=>shapes[p]?.key)
 const instance=a&&render.item(model)
 const evidence={refs,particles,selection,sourceLabel:pivot.Name}
 const check=!refs.length?'no-source-mesh':expected.some(k=>!k)?'no-shape-key':!a?'available-unresolved':
  instance.s!==a.s||instance.n!==a.n?'wrong-render-recipe':
  JSON.stringify(expected)!==JSON.stringify(a.parts.map(p=>p[0]))?'different-mesh':
  JSON.stringify(expected)!==JSON.stringify(instance.parts.map(p=>p[0]))?'different-instance-mesh':'exact'
 if(check!=='exact')return {check,...evidence}
 const raw=e.skinData.stringParams.find(s=>s.startsWith('BSE^'))
 const [x=0,y=0,z=0,requested=1,fx,fy,fz]=raw?raw.slice(4).split('|').map(Number):[]
 const ext=r.props.SkinScaleExtents
 const size=ext?.X>0&&ext.Y>=ext.X?Math.max(ext.X,Math.min(ext.Y,requested||1)):(requested||1)
 const signed=[fx,fy,fz].map(f=>f>0?-size:size)
 const mounted=instance.parts
 if(r.plugin==='Vines'&&particles.length){
  const fx=a.fx?.find(f=>f.kind==='leaves')
  const particle=parts[0].ParticleSystems[0]
  const rgb=particle.ColorParams.find(p=>p.Key==='Linear Color').Value
  if(a.label!==pivot.Name||JSON.stringify(fx?.color)!==JSON.stringify([rgb.R,rgb.G,rgb.B])||
    fx.brightness!==particle.FloatParams.find(p=>p.Key==='EmissiveBrightness').Value)return {check:'different-leaf-effect',...evidence}
 }
 const decor=/^DecorBox_(Small|Medium|Large)$/i.test(tag)
 const match=mounted.length===candidates.length&&candidates.every(([c],j)=>{
  const mat=matrixFromSource(pivot,c,decor,signed,[x,y,z])
  return mat.every((v,k)=>Math.abs(v-mounted[j][1][k])<=1e-4*Math.max(1,Math.abs(v)))
 })
 return {check,...evidence,transform:match?'exact':'different-transform',signed}
}
function csv(file,rows){
 if(!rows.length)return fs.writeFileSync(path.join(dest,file),'\uFEFF')
 const keys=Object.keys(rows[0])
 const escape=x=>{
  let s=x==null?'':typeof x==='object'?JSON.stringify(x):String(x)
  if(typeof x==='string'&&/^[=+@\-\t\r]/.test(s))s="'"+s
  return '"'+s.replaceAll('"','""')+'"'
 }
 const lines=[keys.join(','),...rows.map(r=>keys.map(k=>escape(r[k])).join(','))]
 fs.writeFileSync(path.join(dest,file),'\uFEFF'+lines.join('\r\n')+'\r\n')
}
const orig=fs.existsSync(baseline)?read(baseline):null
if(args.capture)assert(!orig,'Baseline already exists')
const snapshot={schema:1,...signature,templates:{}}
const rows=[],samples=[],{items}=read(path.join(group,'index.json'))
function progress(list){
 return {
  previous:orig?list.filter(r=>r.previous).length:null,
  matched:list.filter(r=>r.matched).length,
  restored:orig?list.filter(r=>!r.previous&&r.matched).length:null,
  regressed:orig?list.filter(r=>r.previous&&!r.matched).length:null
 }
}
if(orig)assert.equal(Object.keys(orig.templates).length,items.length)
for(const {native,hash} of items){
 const raw=fs.readFileSync(path.join(group,native+'.template')),bytes=fs.readFileSync(path.join(group,native+'.json'))
 assert.equal(sha(raw),native)
 assert.equal(sha(bytes),hash)
 assert.deepEqual(resource('group-native-'+native),raw)
 const t=parseTemplate(bytes.toString('utf8'))
 assert.deepEqual(t,JSON.parse(stringifyTemplate(parseBinary(raw))))
 assert.deepEqual(t,json('wk-original-'+hash))
 render.enabled=false
 for(const e of t.entries)assert.equal(render.model(e),e.structure,'Disabled skin preview must show its host')
 render.enabled=true
 const prev=orig?.templates[native],old=[]
 if(orig){
  assert.equal(prev?.hash,hash)
  for(const [bin,list] of Object.entries(prev.index0))for(const i of list){
   assert.equal(old[i],undefined)
   old[i]=bin
  }
  assert.equal(old.length,t.entries.length)
 }
 const index0={plain:[],stale:[],official:[],hit:[],local:[],missing:[]}
 snapshot.templates[native]={hash,name:t.name,creator:t.creator,index0}
 const partRows=t.entries.map((e,i)=>{
  const tag=lib.tag(e),p=e.skinData.stringParams
  const vrtStr=p.find(x=>x.startsWith('VRT^')),vrt=vrtStr===undefined?0:Number(vrtStr.slice(4))
  const a=lib.resolve(e),s=a&&cat.sets[a.s],model=render.model(e),active=!!e.skinId||e.skin!=='None'
  assert.equal(model!==e.structure,!!a)
  const bin=!active?(hasSkin(e)?'stale':'plain'):!e.skinId?'official':a?'hit':ids.has(e.skinId)?'local':'missing'
  index0[bin].push(i)
  if(orig)assert(old[i])
  const cohort=old[i]||bin
  const {check,refs,particles,transform,signed,selection,sourceLabel}=active?source(e,tag,vrt,a,model):{check:'base'}
  const m=a?inspect(model,e):{}
  const particleCheck=a&&particles?.some(p=>p.includes('/NS_Lamp_LIGHT.'))&&!m.emitterMaterial?'check-lamp-material':undefined
  const {effect,expected,extent}=effects(e,a,m,transform,signed)
  const status=!active?'base':!a?(lib.protected(e)?'protected':ids.has(e.skinId)?'unresolved':'missing-mod'):
   !m.visible?'hidden':m.placeholder?'check-placeholder':'resolved'
  return {native,index0:i,order:i+1,name:t.name,creator:t.creator,cohort,status,check,
   active,previous:orig?(cohort==='official'||cohort==='hit'):null,matched:!!a,mod:e.skinId,cid:e.skinVariant,skin:e.skin,tag,structure:e.structure,variant:e.variant,vrt,
   params:e.skinData,bse:p.find(x=>x.startsWith('BSE^')),colors:e.colors,loc:e.loc,rot:e.rot,flip:e.bIsFlipped,
   model,plugin:s?.plugin,version:s?.version,series:s?.title,recipe:a?.n,label:a?.label,selection,sourceLabel,sourceMeshes:refs,particles,
   meshNames:m.names,bounds:m.bounds,partial:m.partial,materialNames:m.matNames,simplified:m.simplified,textured:m.textured,alpha:m.alpha,
   transform,effect,expected,extent,appearance:m.appearance,particleCheck}
 })
 const fx=emitters(partRows,t.entries)
 assert.deepEqual(t,json('wk-original-'+hash),'audit must not change wire data')
 const change=progress(partRows)
 assert.equal(lib.summary(t.entries).resolved,change.matched)
 const listed=works.get(native)
 assert.equal(listed?.hash,hash)
 const missing=counts(partRows.filter(r=>r.mod&&!r.matched),r=>r.mod)
 const bse=partRows.filter(r=>r.bse).length,bseMatched=partRows.filter(r=>r.bse&&r.matched).length
 const listingOK=listed.matched===change.matched&&listed.skins===partRows.filter(r=>r.active).length&&
  (listed.missing==null||(listed.bse===bse&&listed.bseMatched===bseMatched&&JSON.stringify(listed.missing)===JSON.stringify(missing)))
 samples.push({native,title:t.name,creator:t.creator,total:t.entries.length,active:partRows.filter(r=>r.active).length,
  ...change,listed:listed.matched,listingOK,sourceExact:partRows.filter(r=>r.check==='exact').length,
  bse,bseMatched,missing,fx,states:counts(partRows,r=>r.status)})
 rows.push(...partRows)
}
fs.closeSync(pack)
db.close()
const active=rows.filter(r=>r.active)
const summaryOf=list=>({
 total:list.length,...progress(list),
 status:counts(list,r=>r.status),source:counts(list,r=>r.check),transform:counts(list.filter(r=>r.transform),r=>r.transform),
 bse:list.filter(r=>r.bse).length,effects:counts(list.filter(r=>r.effect),r=>r.effect),withParticles:list.filter(r=>r.particles?.length).length,
 partial:list.filter(r=>r.partial).length,simplified:list.filter(r=>r.simplified).length,textured:list.filter(r=>r.textured).length,
 appearance:counts(list.filter(r=>r.appearance),r=>r.appearance),particleIssues:counts(list.filter(r=>r.particleCheck),r=>r.particleCheck)
})
const buckets=key=>Object.fromEntries(Object.entries(Object.groupBy(rows,key)).map(([k,list])=>[k,summaryOf(list)]))
const reportData={signature,baseline:orig?.library||null,templates:samples.length,pieces:rows.length,
 checkedGeometry:geos.size,checkedMeshes:loaded.size,checkedWebP:textures.size,
 texturePixels:Object.fromEntries(pixels),foliage:Object.fromEntries(foliageModels),
 lamps:samples.reduce((n,s)=>n+(s.fx.lamps||0),0),leafEmitters:samples.reduce((n,s)=>n+(s.fx.leaves||0),0),
 staleListing:samples.filter(x=>!x.listingOK).length,active:summaryOf(active),
 byCohort:buckets(r=>r.cohort),byMod:buckets(r=>!r.active?'base':r.mod||'builtin'),samples}
const exceptions=rows.filter(r=>r.active?(r.check!=='exact'||r.status!=='resolved'||r.transform!=='exact'||
 /^check-/.test(r.effect)||/^check-/.test(r.appearance)||r.particleCheck):r.matched)
reportData.exceptions=exceptions.length
reportData.missingByMod=counts(rows.filter(r=>r.status==='missing-mod'),r=>r.mod)
if(!args['no-write']){
 fs.mkdirSync(dest,{recursive:true})
 if(args.capture){
  assert.deepEqual({...counts(rows,r=>r.cohort)},{plain:7202,stale:5,official:5567,hit:1808,local:1375,missing:2037})
  fs.writeFileSync(baseline,JSON.stringify(snapshot),{flag:'wx'})
 }
 fs.writeFileSync(path.join(dest,'summary.json'),JSON.stringify(reportData,null,2))
 csv('pieces.csv',rows)
 csv('templates.csv',samples)
 csv('exceptions.csv',exceptions)
 csv('effects.csv',rows.filter(r=>r.effect))
 const grouped=Object.groupBy(active,r=>JSON.stringify([r.mod,r.cid,r.skin,r.structure,r.variant,r.vrt,r.params,r.cohort,r.check,r.status,r.appearance]))
 csv('variants.csv',Object.values(grouped).map(list=>{
  const {mod,cid,skin,structure,variant,tag,vrt,params,cohort,check,status,series,label,selection,sourceLabel,sourceMeshes,meshNames,appearance}=list[0]
  return {mod,cid,skin,structure,variant,tag,vrt,params,cohort,check,status,series,label,selection,sourceLabel,sourceMeshes,meshNames,appearance,pieces:list.length}
 }))
}
console.log(JSON.stringify({dest:args['no-write']?null:dest,templates:samples.length,pieces:rows.length,baseline:!!orig||!!args.capture,
 lamps:reportData.lamps,leafEmitters:reportData.leafEmitters,exceptions:exceptions.length,missingByMod:reportData.missingByMod,foliage:reportData.foliage,
 active:reportData.active,listingDifferences:reportData.staleListing,local:reportData.byCohort.local,missing:reportData.byCohort.missing},null,2))
if(args.strict){
 assert.equal(exceptions.length,0,'Skin / model / matrix exceptions')
 if(!index)assert.equal(reportData.staleListing,0,'Stale workshop sample counts')
}
