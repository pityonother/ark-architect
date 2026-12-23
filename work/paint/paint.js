import palette from './palette.json' with {type:'json'}
import regions from './regions.json' with {type:'json'}
import skins from './skins.json' with {type:'json'}

export {palette, skins}
const slots=[0,1,2,3,4,5]
const regionData = entry => {
  const path=typeof entry==='string' ? entry : entry?.structure
  return typeof path==='string' && Object.hasOwn(regions,path) ? regions[path] : undefined
}
const emptySkin = () => ({floatParams:[],stringParams:[],objectParams:[],nameParams:[]})
const lookup = new Map(skins.map(p=>[p.id,p]))
const bySkin = new Map(skins.map(p=>[p.skin,p.column]))

export function colorSlots(entry) {
  return slots.map(i => entry?.colors?.[i] ?? 0)
}

/** A null result means that the active skin/structure has no local region data. */
export function paintMask(entry) {
  if(entry?.skin && entry.skin !== 'None') {
    const column=bySkin.get(entry.skin)
    if(!column || entry.skinVariant!==0 || entry.skinId!==0) return null
    return regionData(entry)?.[column] ?? null
  }
  return regionData(entry)?.[0] ?? null
}

export function allowedSlots(entry) {
  const mask=paintMask(entry) ?? 63
  return slots.filter(i=>mask & (1<<i))
}

export function clearPaint(entry) {
  entry.colors=[]
  return true
}

/** Mutate only the requested region(s). Return false for an ineligible target. */
export function setColor(entry, slot, id) {
  if(!Number.isInteger(slot)||slot < -1||slot > 5) throw new RangeError('区域索引必须为 0 到 5，或 -1 代表全部。')
  if(!Number.isInteger(id)||id < 0||id >= palette.length) throw new RangeError('无效染料编号。')
  if(slot===-1 && id===0) return clearPaint(entry)
  if(entry.colors!=null && (!Array.isArray(entry.colors) || ![0,6].includes(entry.colors.length) || !entry.colors.every(Number.isInteger)))
    throw new TypeError('非标准染色数据，请使用单件 JSON 编辑或清除染色。')
  const targets=allowedSlots(entry)
  if(id && (!targets.length || (slot!==-1 && !targets.includes(slot)))) return false
  const colors=colorSlots(entry)
  if(slot===-1) for (const i of targets) colors[i]=id
  else colors[slot]=id
  entry.colors=colors.some(Boolean)?colors:[]
  return true
}

export function skinOptions(entry) {
  const path=typeof entry==='string'?entry:entry?.structure
  const data=regionData(entry)
  return skins.filter(p=>(p.column && data?.[p.column]!=null) || p.structures.includes(path))
}

export function currentSkin(entry) {
  if (!entry?.skin || entry.skin==='None') return null
  const data=entry.skinData || emptySkin()
  if(typeof data!=='object'||Array.isArray(data)) return null
  return skins.find(p=>p.skin===entry.skin && p.skinId===entry.skinId &&
    p.skinVariant===entry.skinVariant && Object.keys(data).length===Object.keys(p.skinData).length &&
    Object.keys(p.skinData).every(k=>JSON.stringify(data[k])===JSON.stringify(p.skinData[k]))) ?? null
}

/** Use a complete observed preset. No inferred custom IDs or invented parameters. */
export function applySkin(entry, id) {
  if(id==='') {
    Object.assign(entry,{skin:'None',skinId:0,skinVariant:0,skinData:emptySkin()})
    return true
  }
  const preset=lookup.get(id)
  if(!preset) throw new RangeError('未知的建筑皮肤预设。')
  if(!skinOptions(entry).includes(preset)) return false
  const {skin,skinId,skinVariant,skinData}=preset
  Object.assign(entry,{skin,skinId,skinVariant,skinData:JSON.parse(JSON.stringify(skinData))})
  return true
}

export function linearToHex(rgb) {
  if(rgb?.length!==3 || !Array.from(rgb).every(Number.isFinite)) throw new TypeError('需要三个线性 RGB 数值。')
  return '#'+Array.from(rgb,v=>{
    const x=Math.max(0,Math.min(1,v))
    const c=x<=.0031308?12.92*x:1.055*x**(1/2.4)-.055
    return Math.round(255*c).toString(16).padStart(2,'0')
  }).join('')
}
export function hexToLinear(hex) {
  if(typeof hex!=='string'||!/^#[0-9a-f]{6}$/i.test(hex)) throw new TypeError('需要 #RRGGBB 格式的颜色。')
  return [1,3,5].map(i=>{
    const c=parseInt(hex.slice(i,i+2),16)/255
    return c<=.04045?c/12.92:((c+.055)/1.055)**2.4
  })
}

export function checkPaint(entry) {
  const errors=[], warnings=[]
  const colors=entry?.colors ?? []
  if(!Array.isArray(colors) || ![0,6].includes(colors.length) || !colors.every(Number.isInteger)) {
    errors.push('颜色应为空数组或六个整数。')
  } else {
    if(colors.some(i=>i<0||i>=palette.length)) warnings.push('含本机染料表未定义的编号，已保留原值。')
    const mask=paintMask(entry)
    if(mask!=null && colors.some((id,i)=>id && !(mask & (1<<i)))) warnings.push('部分染色区域在本机静态数据中未启用。')
  }
  if(entry?.skin && entry.skin!=='None') {
    const preset=currentSkin(entry)
    if(!preset || !skinOptions(entry).includes(preset)) warnings.push('皮肤或参数组合未经本机样本核对。')
    if(entry.skinId) warnings.push('使用外部皮肤，需要对应模组或外观资源。')
  }
  return {errors,warnings}
}
