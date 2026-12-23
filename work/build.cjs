const fs=require('fs'),z=require('zlib'),es=require('esbuild')
process.chdir(__dirname)
// Identical output for a Windows worktree and an LF-only archive.
const read=p=>fs.readFileSync(p,'utf8').replace(/\r\n/g,'\n'),json=p=>JSON.parse(fs.readFileSync(p,'utf8'))
const ids=['405','2054','1459','452','452b']
const data={materials:json('materials/library.json'),catalog:json('snap/catalog.json'),examples:ids.map(k=>json('template-'+k.replace('b','')+'-building-'+Number(k.endsWith('b'))+'.json')),pics:ids.slice(0,4).map(i=>'data:image/avif;base64,'+fs.readFileSync(i+'.avif').toString('base64')),meshes:fs.existsSync('mesh/meshes.json')?json('mesh/meshes.json'):{}}
data.catalog.collision=json('collision/shapes.json')
if(fs.existsSync('tiers/fleet-index.json'))data.fleet=json('tiers/fleet-index.json')
data.atlas=json('terrain/atlas.json');data.hazards=json('terrain/hazards.json');data.cases=json('terrain/cases.json')
data.hazards.context=json('terrain/context.json')
data.resources=json('terrain/foliage.json')
data.scenery=json('terrain/scenery.json')
for(const [k,v] of Object.entries(json('terrain/clearing.json')))data.atlas.areas[k].clearSeeds=v
for(const [k,m] of Object.entries(data.hazards.context.maps))m.image='data:image/png;base64,'+fs.readFileSync('terrain/map-'+k+'.png').toString('base64')
data.examples.push(json('snap/showcase.json'))
if(fs.existsSync('src/showcase.jpg'))data.poster='data:image/jpeg;base64,'+fs.readFileSync('src/showcase.jpg').toString('base64')
const skins=require('./skins/pack.cjs')(data,fs.existsSync('mesh/meshes.bin')?fs.readFileSync('mesh/meshes.bin'):Buffer.alloc(0))
const bundle=es.buildSync({entryPoints:['src/app.js'],bundle:true,write:false,format:'iife',minify:true,target:'chrome109',legalComments:'inline'}).outputFiles[0].text
const encode=x=>z.gzipSync(x,{level:6}).toString('base64')
fs.mkdirSync('../outputs',{recursive:true})
if(!process.env.ARK_MATERIAL_SHELL)fs.copyFileSync('snap/showcase.json','../outputs/Tek-Courtyard.json')
if(!process.env.ARK_MATERIAL_SHELL)fs.copyFileSync('snap/starter.json','../outputs/Tek-Glasshouse-3x3.json')
let file=process.env.ARK_HTML||'../outputs/ARK-Architect.html'
let html=read('src/index.html').replace('/*STYLE*/',()=>read('src/style.css')+'\n'+read('terrain/style.css')+'\n'+read('wikily/gallery.css')+'\n'+read('tiers/review.css')+'\n'+read('skins/studio.css')).replace('/*BUNDLE*/',()=>bundle.replaceAll('</script','<\\/script')).replace('@@DATA@@',()=>encode(JSON.stringify(data))).replace('@@MESH@@',()=>skins.bin.length?encode(skins.bin):'')
const terrainBlock=(id,file)=>'<script type="application/octet-stream" id="'+id+'">'+fs.readFileSync('terrain/'+file+'.gz').toString('base64')+'</script>'
const terrain=terrainBlock('scenery-world','scenery')+Object.keys(data.atlas.areas).map(k=>
 terrainBlock('map-'+k,k)+terrainBlock('foliage-'+k,'foliage-'+k)+terrainBlock('scenery-'+k,'scenery-'+k)).join('')
html=html.replace('@@ATLAS@@',()=>terrain)
const licenses=['three','lucide','fflate'].map(n=>n+'\n'+read('node_modules/'+n+'/LICENSE')).join('\n\n').replaceAll('--','– –')
html=html.replace('</body>','<!--\n'+licenses+'\n-->\n</body>')
// Make the integrated editor replaceable only when its entire payload exists.
const [before,after]=html.split('@@WIKILY@@')
if(!before||!after)throw Error('No sample library slot')
const tmp=file+'.partial'
const fd=fs.openSync(tmp,'w')
try{
 fs.writeFileSync(fd,before)
 if(fs.existsSync('wikily/cache/library.json')&&process.env.ARK_SKIP_LIBRARY!=='1')require('./wikily/pack.cjs')(fd)
 skins.pack(fd)
 fs.writeFileSync(fd,after)
}finally{fs.closeSync(fd)}
fs.renameSync(tmp,file)
console.log('Offline HTML',fs.statSync(file).size,'bytes',Object.keys(data.meshes).length,'meshes')
