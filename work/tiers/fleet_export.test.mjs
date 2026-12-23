import test from 'node:test'
import assert from 'node:assert/strict'
import {unzipSync,zipSync,strToU8,strFromU8} from 'fflate'
import {makeEntry,newTemplate,stringifyTemplate,parseTemplate} from '../exchange/exchange.js'
import {compactOrder,orderedCopy} from './order_copy.js'
import {readStages} from '../terrain/assembly.js'
import {checksum,versioned,versionPack,publishPlan} from './fleet_export.js'
const path=name=>'/Game/Structures/'+name+'.'+name+'_C'
async function fixture(){
 const t=newTemplate('导出检验')
 t.entries=['Floor','Greenhouse_Window','Railing','Lamp','Foundation'].map((n,i)=>makeEntry(path(n),{x:i*79}))
 Object.assign(t.entries[1],{skin:'glass-paint',skinVariant:77,colors:[24,2,5,1,4,6]})
 t.snapOverrides=[2,1,0,2]
 const order=[2,1,3,0,4],text=stringifyTemplate(t)
 const expected=stringifyTemplate(orderedCopy(t,order))
 const r={sha:await checksum(text),id:'Metal',target:'金属',swaps:2,ground:0,fresh:1,left:0,
  fix:{mode:'full',edits:compactOrder(order),moved:3,sha:await checksum(expected)}}
 return {t,text,r,expected,db:{files:{sample:{rows:[r]}}}}
}
test('exact full copy auto-orders; one coordinate change leaves custom work alone',async()=>{
 const {t,text,r,expected,db}=await fixture()
 const out=await versioned(db,text,'Sample-Metal.json')
 assert.equal(out.content,expected)
 assert.equal(out.filename,'Sample-Metal-Ordered.json')
 assert.deepEqual(parseTemplate(out.content).entries[1],t.entries[1])
 t.entries[0].loc.x++
 const edited=stringifyTemplate(t)
 assert.equal((await versioned(db,edited,'User.json')).content,edited)
 await assert.rejects(versioned(db,edited,'User.json',r),/不一致/)
 await assert.rejects(versioned(db,text,'User.json',{...r,fix:{...r.fix,sha:'x'}}),/校验失败/)
})
test('mixed pack changes only exact matching output and preserves the raw base',async()=>{
 const {text,expected,db}=await fixture()
 const files={'Q-base.json':strToU8(text),'Q-Metal.json':strToU8(text),'Q-TEK.json':strToU8('{"different":true}'),'说明.txt':strToU8('Q-Metal.json')}
 const x=await versionPack(db,{bytes:zipSync(files),copies:2}),actual=unzipSync(x.bytes)
 assert.equal(strFromU8(actual['Q-Metal-Ordered.json']),expected)
 assert.deepEqual(actual['Q-base.json'],files['Q-base.json'])
 assert.deepEqual(actual['Q-TEK.json'],files['Q-TEK.json'])
 assert.equal(strFromU8(actual['说明.txt']),'Q-Metal-Ordered.json')
 assert.equal(actual['Q-Metal.json'],undefined)
})
test('conditional phases mark delayed pending IDs, retain distinct front IDs, and reassemble losslessly',async()=>{
 const {t,text,r}=await fixture()
 const raw=publishPlan(text,{...r,ground:1,pending:2,groundLeft:0,fix:{mode:'phase',pending:[2,3],delay:[2],anchors:[{i:2,j:0,label:'栏杆',parent:'地板',name:'上中'}]}})
 const files=unzipSync(raw),guide=strFromU8(files['先读我.txt'])
 assert.match(guide,/第一段内原有未排入构件 · 原编号 #3/)
 assert.match(guide,/第二段有 1 件仅在底柱接地情景下排入。.*#2/)
 assert.equal(stringifyTemplate(readStages(raw).t),text)
 assert.deepEqual(parseTemplate(strFromU8(files['01-base.json'])).entries[1],t.entries[1])
 assert.equal(parseTemplate(strFromU8(files['02-part.json'])).entries.length,1)
 assert.throws(()=>publishPlan(text,{...r,fix:{mode:'phase',pending:[],delay:[1],anchors:[]}}),/温室/)
})
