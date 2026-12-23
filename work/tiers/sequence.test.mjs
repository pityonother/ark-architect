import test from 'node:test'
import assert from 'node:assert/strict'
import {makeEntry,newTemplate,stringifyTemplate} from '../exchange/exchange.js'
import {readStages} from '../terrain/assembly.js'
function fixture(){
 const t=newTemplate('不移动原件')
 const paths=['Wall','Greenhouse_Window','Railing','Lamp','Foundation']
 t.entries=paths.map((n,i)=>makeEntry('/Game/Folder/'+n+'.'+n+'_C',{x:i*10}))
 Object.assign(t.entries[1],{skin:'greenhouse',skinVariant:5,colors:[3,2,5,1,4,6]})
 t.snapOverrides=[2,1,0,2]
 return t
}
test('replacement order is a complete permutation, maps references and pins greenhouse indices',async()=>{
 const {orderedCopy,compactOrder,expandOrder}=await import('./order_copy.js')
 const t=fixture(),raw=stringifyTemplate(t),order=[2,1,3,0,4]
 const o=orderedCopy(t,order)
 assert.deepEqual(o.snapOverrides,[0,1,3,0])
 assert.deepEqual(o.entries[1],t.entries[1])
 assert.deepEqual(o.entries,order.map(i=>t.entries[i]))
 assert.equal(raw,stringifyTemplate(t))
 assert.deepEqual(expandOrder(t.entries.length,compactOrder(order)),order)
 for(const invalid of [[0,1,2],[0,1,2,4,4],[0,2,1,3,4],[0,1,2,3,99]])assert.throws(()=>orderedCopy(t,invalid))
})
test('separate phases conserve every item including all greenhouse fields and do not repeat an anchor',async()=>{
 const {phaseArchive}=await import('./order_copy.js')
 const t=fixture()
 const restored=readStages(phaseArchive(t,[2],[]))
 assert.equal(stringifyTemplate(restored.t),stringifyTemplate(t))
 assert.deepEqual(restored.survey.layers.map(g=>g.ids),[[0,1,3,4],[2]])
 assert.throws(()=>phaseArchive(t,[1],[]))
 assert.throws(()=>phaseArchive(t,[3,3],[]))
})
test('ordering constraints are directional and a cycle cannot silently win by dropping a piece',async()=>{
 const {arrangements}=await import('./sequence.mjs')
 const t=fixture()
 const trials=arrangements(t.entries,[{first:0,last:2},{first:0,last:3}],new Set([1]))
 assert.ok(trials.length)
 for(const order of trials){
  assert.equal(order[1],1)
  assert.ok(order.indexOf(3)<order.indexOf(0)&&order.indexOf(2)<order.indexOf(0))
 }
 assert.deepEqual(arrangements(t.entries,[{first:0,last:2},{first:2,last:0}],new Set([1])),[])
})
test('a new delay, lost prior support, or reverse hit cannot count as a repair',async()=>{
 const {allowChange}=await import('./sequence.mjs')
 const s=(hits,unknown=[],pending=[])=>({hits:new Set(hits),unknown:new Set(unknown),pending:new Set(pending)})
 const b=s(['2>4','1>5'],[],[9])
 assert.equal(allowChange(b,s(['1>5'],[],[9])),true)
 assert.equal(allowChange(b,s(['1>5','4>2'],[],[9])),false)
 assert.equal(allowChange(b,s(['1>5'],['4>2'],[9])),false)
 assert.equal(allowChange(b,s(['1>5'],[],[8])),false)
})
