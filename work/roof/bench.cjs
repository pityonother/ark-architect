// Build an offline repro of the affected mesh with the same shader, UVs and camera.
const fs=require('node:fs'),z=require('node:zlib'),es=require('esbuild'),path=require('node:path')
process.chdir(path.resolve(__dirname,'..'))
const read=s=>fs.readFileSync(s,'utf8'),json=s=>JSON.parse(read(s))
const entries=json('../outputs/Lookout-Materials/Lookout-Metal.json').entries
const classes=json('snap/catalog.json').classes,all=json('mesh/meshes.json'),materials=json('materials/library.json')
const used=new Set(entries.map(e=>e.structure)),meshes={},payload=[],source=fs.readFileSync('mesh/meshes.bin')
const defs=new Set(),maps=new Set()
let length=0
for(const k of used){
 const a=all[k],start=a.offset,end=(a.uv1Offset??a.normalOffset)+a.vertices*4
 const o=meshes[k]={...a}
 for(const f of ['offset','uvOffset','normalOffset','uv1Offset'])if(o[f]!=null)o[f]+=length-start
 payload.push(source.subarray(start,end));length+=end-start
 for(const x of a.materialPaths)defs.add(x)
}
for(const k in materials.definitions)if(!defs.has(k))delete materials.definitions[k];else for(const value of Object.values(materials.definitions[k]))if(typeof value==='string')maps.add(value)
for(const k in materials.maps)if(!maps.has(k))delete materials.maps[k]
const data={entries,catalog:{classes:Object.fromEntries([...used].map(k=>[k,classes[k]]))},meshes,materials}
const view=read('src/view.js').replace("powerPreference:'high-performance'}","powerPreference:'high-performance',...depthTestSettings()}")
if(!view.includes('depthTestSettings()'))throw Error('View renderer missing')
const bundle=es.buildSync({stdin:{contents:view+'\n'+read('roof/scene.js'),resolveDir:path.resolve('src'),sourcefile:'roof-test.js'},bundle:true,format:'iife',minify:true,target:'chrome109',write:false}).outputFiles[0].text
const block=(name,b)=>'<script id="'+name+'" type="application/octet-stream">'+z.gzipSync(b).toString('base64')+'</script>'
fs.writeFileSync('roof/bench.html','<!DOCTYPE html><meta charset="utf-8"><style>*{margin:0}canvas{display:block;width:100vw;height:100vh;background:radial-gradient(ellipse at 46% 34%,#4c6674,#293f4e 65%,#1b2e3c)}</style><canvas id="roof"></canvas>'+block('data',JSON.stringify(data))+block('mesh',Buffer.concat(payload))+'<script>'+bundle.replaceAll('</script','<\\/script')+'</script>')


const proofView=read('src/view.js').replace('logarithmicDepthBuffer:true,',"logarithmicDepthBuffer:canvas.id!=='old',")
if(proofView===read('src/view.js'))throw Error('Expected depth fix missing')
const proof=es.buildSync({stdin:{contents:proofView+'\n'+read('roof/proof.js'),resolveDir:path.resolve('src'),sourcefile:'roof-proof.js'},bundle:true,format:'iife',minify:true,target:'chrome109',write:false}).outputFiles[0].text
const credits=['three','fflate'].map(k=>read('node_modules/'+k+'/LICENSE')).join('\n').replaceAll('--','– –')
const html=read('roof/proof.html').replace('@@PAYLOAD@@',()=>block('data',JSON.stringify(data))+block('mesh',Buffer.concat(payload))+'<script>'+proof.replaceAll('</script','<\\/script')+'</script><!--'+credits+'-->')
fs.writeFileSync('../outputs/Lookout-Materials/Roof-Comparison.html',html)
