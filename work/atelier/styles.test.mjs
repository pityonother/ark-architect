// Run with node --test work/atelier/styles.test.mjs. Installed assets are optional.
import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync,existsSync} from 'node:fs'
import {fileURLToPath} from 'node:url'
import {join} from 'node:path'
import {styles,design,partsFor,copy} from './styles.js'
import {Library} from '../skins/library.js'
import {makeEntry,newTemplate,checkTemplate,parseTemplate,stringifyTemplate} from '../exchange/exchange.js'
import {parseBinary} from '../exchange/native.js'
import {palette} from '../paint/paint.js'
import {encodeGroupNative} from '../../tools/group_native.mjs'

function fixture(){
 const db={wood:{tag:'Pillar',item:'test'},Greenhouse:{tag:'Pillar',item:'test',material:'温室'}}
 const set={plugin:'DollhouseDeluxe',cid:48115,id:1375642,skin:'/test.Pillar_C'}
 const models={column:{groups:[[0,3,0],[3,3,1],[6,3,2]],name:'Column'}}
 const materials={a:{name:'Stone',dyeSlot:1},b:{name:'Trim',dyeSlot:1},c:{name:'Hidden',dyeSlot:2,alpha:0}}
 const looks=[8,5].map(n=>({tag:'Pillar',n,parts:[['column',[],['a','b','c']]],s:0}))
 const lib=new Library({sets:[set],materials,models,looks,known:[]},db)
 const e=lib.apply(makeEntry('wood'),looks[0])
 return {lib,e,looks,materials}
}

test('palettes use game dye IDs and the four designs have distinct primary colors',()=>{
 assert.ok(styles.length>=4)
 assert.equal(new Set(styles.map(s=>s.id)).size,styles.length)
 assert.equal(new Set(styles.map(s=>s.swatches[0])).size,styles.length)
 for(const s of styles)for(const id of s.swatches)assert.ok(id>0&&palette[id]?.id===id)
})

test('copies preserve opaque IDs and native signed zero without aliasing nested data',()=>{
 const {lib,e}=fixture()
 const t={...newTemplate(),entries:[e]}
 e.extra={ids:[42]}
 const serialized=stringifyTemplate(t)
 const src=parseTemplate(JSON.rawJSON?serialized.replace('[42]','[18446744073709551615]'):serialized)
 src.entries[0].rot.roll=-0
 for(const out of [copy(src),design(src,lib,'amber')]){
  assert.equal(out.entries[0].rot.roll,-0)
  assert.equal(JSON.stringify(out.entries[0].extra),JSON.stringify(src.entries[0].extra))
  out.entries[0].extra.ids.push(1)
  assert.equal(src.entries[0].extra.ids.length,1)
 }
})

test('one row per visible region, preserving unrelated paint and BSE strings',()=>{
 const {lib,e}=fixture()
 e.colors=[55,0,56,57,58,59]
 e.skinData.stringParams.unshift('BSE^0|0|0|1.5')
 assert.deepEqual(partsFor(e,lib),[{slot:1,role:'梁柱',material:'Stone / Trim'}])
 const out=design({...newTemplate(),entries:[e]},lib,'amber').entries[0]
 assert.deepEqual(out.skinData,e.skinData)
 assert.deepEqual(out.colors,[55,9,56,57,58,59])
 assert.equal(e.colors[1],0)
})

test('do not guess missing variants, repaint glazing or mutate unknown appearance records',()=>{
 const {lib,e,looks,materials}=fixture()
 const greenhouse={...e,structure:'Greenhouse'}
 const missing={...e,skinVariant:12345}
 const run=()=>design({...newTemplate(),entries:[e,greenhouse,missing]},lib,'amber').entries
 assert.equal(lib.resolve(run()[0]),looks[1])
 looks[1].readOnly=true
 assert.equal(lib.resolve(run()[0]),looks[0])
 materials.a.name='MIC_ClearGlass'
 materials.a.alpha=.45
 assert.deepEqual(run(),[e,greenhouse,missing])
})

const root=fileURLToPath(new URL('../../',import.meta.url))
const path=f=>join(root,f)
const read=f=>JSON.parse(readFileSync(path(f)))
const base='local-data/collections/changqing/'
const catalog='work/output/skins/index/all-catalog.json'
const classes=['work/snap/catalog.json','work/output/skins/snap/catalog.json']
const installed=[base+'index.json',catalog,...classes].every(f=>existsSync(path(f)))
const items=installed?read(base+'index.json').items:[]
const mill=items.find(r=>r.title==='风车—1')
const lib=installed?new Library(read(catalog),Object.assign({},...classes.map(f=>read(f).classes))):null
const load=r=>parseBinary(readFileSync(path(base+r.native+'.template')))
const withoutAppearance=({skin,skinId,skinVariant,skinData,colors,...rest})=>rest

test('ordinary unskinned wood, stone and metal structures receive all four schemes',
 {skip:!installed},()=>{
  const t=newTemplate()
  for(const [p,d]of Object.entries(lib.db)){
   if(!p.startsWith('/Game/')||!d.item||!['木制','石制','金属'].includes(d.material))continue
   if(/^(wall|fence|floor|ceiling|door|gate|garagedoor|pillar|railing|ramp|roof|stairs|ladder)/i.test(d.tag))
    t.entries.push(makeEntry(p))
  }
  for(const m of ['木制','石制','金属'])for(const tag of ['Wall','Floor_Square','Ceiling_Square','Roof','Railing','Pillar'])
   assert.ok(t.entries.some(e=>lib.db[e.structure].material===m&&lib.tag(e)===tag))
  for(const style of styles){
   const next=design(t,lib,style.id)
   for(const [i,e]of next.entries.entries()){
    assert.deepEqual(withoutAppearance(e),withoutAppearance(t.entries[i]))
    assert.ok(e.colors.some(n=>style.swatches.includes(n)),e.structure)
    if(/^Roof|^Pillar$|^Railing$/.test(lib.tag(e)))assert.ok(lib.can(lib.resolve(e),e),e.structure)
   }
  }
 })

test('installed windmill designs have real alternative roofs, railings, posts and native round trips',
 {skip:!mill},()=>{
  const t=load(mill),before=structuredClone(t),signatures=new Set()
  assert.equal(t.entries.length,651)
  for(const style of styles){
   const next=design(t,lib,style.id)
   assert.equal(next.entries.length,t.entries.length)
   assert.deepEqual(checkTemplate(next).errors,[])
   assert.deepEqual(parseBinary(encodeGroupNative(next)),next)
   const tags=new Set(),variants=new Set()
   for(const [i,e]of next.entries.entries()){
    const old=t.entries[i]
    assert.deepEqual(withoutAppearance(e),withoutAppearance(old))
    assert.ok(e.colors.every(n=>palette[n]))
    if(lib.resolve(old)&&lib.glass(lib.resolve(old))!=null)assert.deepEqual(e,old)
    if(lib.resolve(old)===lib.resolve(e))continue
    assert.ok(lib.can(lib.resolve(e),e))
    tags.add(lib.tag(e))
    variants.add([lib.tag(e),e.skinId,e.skinVariant,...e.skinData.stringParams].join('/'))
   }
   for(const tag of ['Roof','Roof_Triangle','Railing','Pillar'])assert.ok(tags.has(tag),tag)
   signatures.add([...variants].sort().join('|'))
  }
  assert.equal(signatures.size,styles.length)
  assert.deepEqual(t,before)
 })

test('all local examples preserve host structure, protected and unresolved records, and BSE',
 {skip:!installed},()=>{
  for(const r of items){
   const t=load(r)
   for(const s of styles){
    const result=design(t,lib,s.id)
    assert.deepEqual(checkTemplate(result).errors,[])
    assert.equal(result.entries.length,t.entries.length)
    for(const [i,e]of result.entries.entries()){
     const old=t.entries[i]
     assert.deepEqual(withoutAppearance(e),withoutAppearance(old))
     if(lib.protected(old)||lib.box(old)||(old.skin!=='None'&&!lib.resolve(old)))assert.deepEqual(e,old)
     if(old.skinData.stringParams.some(v=>v.startsWith('BSE^')))assert.deepEqual(e.skinData,old.skinData)
     if(lib.resolve(old))assert.ok(lib.resolve(e))
    }
   }
  }
 })
