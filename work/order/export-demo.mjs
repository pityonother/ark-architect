import fs from 'node:fs'
import {audit} from '../snap/audit.js'
import {analyze} from './analyze.js'
import {asCSV} from './simulate.js'
const load=k=>JSON.parse(fs.readFileSync(new URL('../'+k+'.json',import.meta.url)))
const c=load('snap/catalog');c.collision=load('collision/shapes')
const t=load('snap/showcase'),e=t.entries
const a=await analyze(c,e,await audit(c,e))
const dest=new URL('../../outputs/Courtyard-Construction.csv',import.meta.url)
fs.writeFileSync(dest,asCSV(a.plan,e,p=>c.classes[p]?.zh||p.split('.').at(-1).replace(/_C$/,'')))
console.log('CSV',a.plan.batches.length,e.length,a.plan.pending.length)
