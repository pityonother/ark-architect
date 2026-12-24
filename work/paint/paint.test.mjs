import assert from 'node:assert/strict'
import {test} from 'node:test'
import {readdirSync, readFileSync, existsSync} from 'node:fs'
import {join} from 'node:path'
import {parseTemplate, stringifyTemplate, makeEntry} from '../exchange/exchange.js'
import {parseBinary} from '../exchange/native.js'
import {encodeNative} from '../exchange/writer.js'
import {palette, skins, checkPaint, colorSlots, setColor, allowedSlots, paintMask,
        skinOptions, currentSkin, applySkin, linearToHex, hexToLinear, clearPaint} from './paint.js'

const dir=process.env.ARK_TEMPLATE_DIR || 'C:/Program Files (x86)/Steam/steamapps/common/ARK Survival Ascended/ShooterGame/Saved/StructureTemplates'
const examples=[[405,0],[2054,0],[1459,0],[452,0],[452,1]].map(([id,n])=>
  parseTemplate(readFileSync(new URL(`../template-${id}-building-${n}.json`,import.meta.url),'utf8')))
const sample=cls=>examples.flatMap(e=>e.entries).find(e=>e.structure.endsWith('.'+cls))

test('127 dyes, one-based IDs, no-paint marker and sRGB round-trip',()=>{
  assert.equal(palette.length,128)
  for(const [i,p] of palette.entries()){
    assert.equal(p.id,i)
    assert.ok(p.zh && p.name)
    assert.equal(linearToHex(p.linear),p.hex)
    assert.equal(linearToHex(hexToLinear(p.hex)),p.hex)
  }
  assert.deepEqual([67,99,115].map(id=>palette[id].name),['Cobalt','Charcoal','Cream'])
  assert.throws(()=>hexToLinear('#abc'))
})

test('only editable regions change, invalid IDs refused, no unrelated fields mutated',()=>{
  const vault=structuredClone(sample('StorageBox_Huge_C'))
  const copy=structuredClone(vault)
  assert.deepEqual(allowedSlots(vault),[0,1,4])
  assert.equal(setColor(vault,-1,115),true)
  assert.deepEqual(vault.colors,[115,115,0,0,115,0])
  assert.equal(setColor(vault,3,1),false)
  applySkin(vault,'')
  assert.throws(()=>setColor(vault,8,1))
  assert.throws(()=>setColor(vault,-1,128))
  clearPaint(vault)
  assert.deepEqual(vault,{...copy,colors:[]})
  const door=makeEntry(sample('Gate_Tek_C').structure)
  assert.deepEqual(allowedSlots(door),[0])
  assert.equal(setColor(door,-1,67),true)
  assert.deepEqual(door.colors,[67,0,0,0,0,0])
  setColor(door,0,0)
  assert.deepEqual(door.colors,[])
  const wall=makeEntry(sample('Wall_Tek_C').structure)
  assert.equal(paintMask(wall),63)
  const unknown=makeEntry('/Custom/Foo.Foo_C')
  assert.equal(paintMask(unknown),null)
  unknown.colors=[1001,0,0,0,0,0]
  setColor(unknown,4,7)
  assert.deepEqual(unknown.colors,[1001,0,0,0,7,0])
  assert.equal(checkPaint(unknown).warnings.length,1)
  assert.equal(applySkin(unknown,skins[0].id),false)
  assert.throws(()=>applySkin(unknown,'bogus'))
  unknown.colors=[1,'bad',0,0,0,0]
  assert.throws(()=>setColor(unknown,0,2))
  assert.equal(checkPaint(unknown).errors.length,1)
  assert.deepEqual(unknown.colors,[1,'bad',0,0,0,0])
})

function audit(records,t) {
  let entries=0,painted=0,skinned=0,unmatched=0,blocked=0
  const found=new Set()
  for (const doc of records) {
    const before=stringifyTemplate(doc)
    for(const entry of doc.entries) {
      ++entries
      const copy=structuredClone(entry)
      assert.deepEqual(checkPaint(entry).errors,[])
      if(entry.colors?.length) {
        ++painted
        assert.equal(entry.colors.length,6)
        clearPaint(copy)
        for(const [i,id] of colorSlots(entry).entries()) if(id){
          if (!setColor(copy,i,id)) ++blocked
        }
        assert.deepEqual(copy.colors,entry.colors)
      }
      if (entry.skin && entry.skin!=='None') {
        ++skinned
        const preset=currentSkin(entry)
        if(!preset||!skinOptions(entry).includes(preset)) ++unmatched
        else {
          applySkin(copy,'')
          assert.equal(applySkin(copy,preset.id),true)
          assert.deepEqual(copy,entry)
          assert.notEqual(copy.skinData,preset.skinData)
          found.add(preset.id)
        }
      }
    }
    assert.equal(stringifyTemplate(doc),before)
  }
  t.diagnostic(JSON.stringify({files:records.length,entries,painted,skinned,unmatched,blocked,presets:found.size}))
  return {painted,skinned,unmatched,blocked,found}
}
test('Wikily JSON fixtures reproduce every observed paint and skin preset',t=>{
  const out=audit(examples,t)
  assert.equal(out.found.size,skins.length)
  assert.equal(out.painted,39)
  assert.equal(out.unmatched+out.blocked,0)
})
// The workshop's own skin-binding experiment is not a native holdout.
// Its VRT-only records intentionally carry colors that are inactive on
// the bare host. Verify preservation, never infer that those slots can
// be freshly painted. Match the full archived bytes, not a filename.
const trial=new URL('../../outputs/方舟工坊实测/绯蔷宫完工重选/模板锤/00-MenuTest18.template',import.meta.url)
const generated=existsSync(trial)?readFileSync(trial):null
test('the 18-piece skin-binding experiment keeps inactive dye channels and standalone VRTs',{skip:!generated},()=>{
  const doc=parseBinary(generated)
  assert.equal(doc.entries.length,18)
  const edited=structuredClone(doc)
  let hidden=0,changed=0
  for (const e of edited.entries) {
    assert.deepEqual(checkPaint(e).errors,[])
    assert.match(e.skinData.stringParams[0],/^VRT\^\d+$/)
    const slots=allowedSlots(e),before=colorSlots(e)
    for(const [slot,id] of before.entries()) if(id&&!slots.includes(slot)){
      assert.equal(setColor(e,slot,id),false)
      hidden++
    }
    if(before.some(Boolean)){
      assert.equal(setColor(e,slots[0],5),true)
      const expected=before.slice()
      expected[slots[0]]=5
      assert.deepEqual(e.colors,expected)
      changed++
    }
  }
  assert.equal(hidden,24)
  assert.equal(changed,15)
  const restored=parseBinary(encodeNative(edited))
  assert.deepEqual(restored,edited)
  assert.deepEqual(restored.entries.map(e=>e.skinData),doc.entries.map(e=>e.skinData))
})
test('read-only local holdouts, excluding any duplicate JSON by exact contents',{skip:!existsSync(dir)},t=>{
  const seen=new Set(examples.map(stringifyTemplate))
  const holdout=[]
  for (const f of readdirSync(dir).filter(f=>f.endsWith('.template'))) {
    const bytes=readFileSync(join(dir,f))
    if(generated?.equals(bytes)){
      t.diagnostic('Separately verified byte-identical synthetic skin-binding experiment')
      continue
    }
    const doc=parseBinary(bytes)
    const key=stringifyTemplate(doc)
    if(seen.has(key)) continue
    seen.add(key)
    holdout.push(doc)
  }
  const out=audit(holdout,t)
  assert.equal(out.unmatched+out.blocked,0)
})
