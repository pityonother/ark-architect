// Compare the candidate sets at a common pose. No saved placement is used as an answer key.
import {solve as oldSolve} from './baseline-solve.js'
import {solve} from './solve.js'
import fs from 'node:fs'
import assert from 'node:assert/strict'
const read=p=>JSON.parse(fs.readFileSync(new URL(p,import.meta.url)))
const keys=new Set(),catalog=read('catalog.json')
for(const file of fs.readdirSync(new URL('../',import.meta.url)).filter(k=>/^template-.*\.json$/.test(k))){
 for(const e of read('../'+file).entries)keys.add(e.structure)
}
const pose={loc:{x:0,y:0,z:0},rot:{yaw:0,pitch:0,roll:0}}
const key=x=>[...Object.values(x.loc),...Object.values(x.rot)].map(y=>Math.round(y*1e4)).join(',')
let old=0,now=0,lost=0,added=0,fewer=0
for(const p of keys)for(const q of keys){
 const e={...pose,structure:p}
 const a=oldSolve(catalog,e,q),b=solve(catalog,e,q)
 old+=a.length;now+=b.length
 if(a.length>b.length)fewer++
 const prev=new Set(a.map(key)),cur=new Set(b.map(key))
 for(const k of prev)if(!cur.has(k))lost++
 for(const k of cur)if(!prev.has(k))added++
}
console.log({classes:keys.size,pairs:keys.size**2,old,now,lost,added,fewer})
assert.equal(now,54927)
assert.equal(added,0)
