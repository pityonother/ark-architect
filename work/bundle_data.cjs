// Keep both publishers on the same input data and structural class ordering.
const fs=require('node:fs')
const json=p=>JSON.parse(fs.readFileSync(p,'utf8'))
module.exports=function prepare(){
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
 return {data,skins}
}
