import {test} from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import zlib from 'node:zlib'
import {baseTemplate} from '../exchange/base.js'
import {compareBuild} from './buildability.js'
import {verifyStage,heldPieces} from './stage.js'
import {makeCatalog,planUpgrade,upgrade} from './convert.js'
import {parseTemplate} from '../exchange/exchange.js'
const read=f=>JSON.parse(fs.readFileSync(new URL('../'+f,import.meta.url)))
const cat=read('snap/catalog.json')
cat.collision=read('collision/shapes.json')
const idx=makeCatalog(cat,read('mesh/meshes.json'))
const h=read('wikily/cache/library.json').items.find(w=>w.id==='212').files[0].hash
const src=baseTemplate(parseTemplate(zlib.gunzipSync(fs.readFileSync(new URL('../wikily/cache/gzip/'+h+'.gz',import.meta.url))).toString()))
test('separate construction phase preserves each retained entry and remaps snap references, greenhouse is protected',async()=>{
 const a=upgrade(src,planUpgrade(src,idx,{target:'金属'}))
 const r=await compareBuild(cat,src.entries,a.entries)
 assert.deepEqual(heldPieces(cat,a,r),[336])
 assert.deepEqual(heldPieces(cat,a,r,new Set([336])),[])
 assert.deepEqual(heldPieces(cat,a,{...r,limited:true}),[])
 const snapshot=JSON.stringify(a)
 const copy=await verifyStage(cat,{...a,snapOverrides:[243,336,337,481]},r)
 assert.deepEqual(copy.delay,[336]);assert.equal(copy.steps.length,1)
 assert.equal(copy.kept.length,614)
 assert.deepEqual(copy.plan.pending,[]);assert.deepEqual(copy.file.pending,[])
 assert.deepEqual(copy.rest.batches,[[336]])
 assert.deepEqual(copy.steps[0].after,[337])
 assert.deepEqual(parseTemplate(copy.text).snapOverrides,[243,336,480])
 assert.deepEqual(parseTemplate(copy.text).entries,copy.kept.map(i=>a.entries[i]))
 assert.equal(JSON.stringify(a),snapshot)
 const change=structuredClone(a)
 change.entries[336].structure='/Game/Test/Greenhouse_C'
 assert.deepEqual(heldPieces(cat,change,r),[])
})
