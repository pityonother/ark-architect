import assert from 'node:assert/strict'
import test from 'node:test'
import fs from 'node:fs'
import {resolve} from 'node:path'
import {fileURLToPath} from 'node:url'
process.chdir(fileURLToPath(new URL('../',import.meta.url)))
const lib=JSON.parse(fs.readFileSync('tiers/eligible.json'))
const get=id=>lib.items.find(w=>w.id===String(id)).files[0]
globalThis.scheduler={yield:async()=>{}}
test('library review compares pre-sort and saved order, never reports pre-existing hits as new',async()=>{
 const {runOne}=await import('./fleet.mjs')
 const x=await runOne(get(212),['金属','泰克'])
 assert.deepEqual(x.rows.map(v=>v.add),[18,2])
 for(const row of x.rows){
  assert.equal(row.swaps,607);assert.equal(row.main.old,20)
  assert.equal(row.main.fresh.length,0)
  assert.equal(row.main.batches,123)
  assert.equal(row.saved.fresh.length,0)
  assert.deepEqual(row.main.wait,[])
  assert.deepEqual(row.saved.wait,[])
 }
})
test('unknown original, earlier contact and unresolved order are not silently classified as changes',async()=>{
 const {kind}=await import('./fleet.mjs')
 assert.equal(kind({inherited:true,prior:'hit',previousFirst:3,first:3}),'old')
 assert.equal(kind({prior:'unknown',previousFirst:3,first:3}),'unsure')
 assert.equal(kind({prior:'clear',previousFirst:null,first:3}),'unsure')
 assert.equal(kind({prior:'clear',previousFirst:3,first:3}),'new')
})
test('pillar-only works retain unresolved default and a separate conditional schedule',async()=>{
 const {runOne}=await import('./fleet.mjs')
 const x=await runOne(get(198),['金属'])
 assert.equal(x.rows[0].main.pending,849)
 assert.equal(x.rows[0].ground.pending,3)
 assert.equal(x.rows[0].ground.assumed,81)
 assert.deepEqual(x.rows[0].main.wait,[])
})
test('a verified source hash is mandatory before dispatching any checks',async()=>{
 const {runOne}=await import('./fleet.mjs')
 await assert.rejects(runOne({...get(212),n:1},['木制']))
})
