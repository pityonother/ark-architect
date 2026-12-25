// White Ray's walkable pier. Coordinates use the main hall's grid in XY,
// actual ARK snap elevations in Z. The exported segment has its own pivot.
import assert from 'node:assert/strict'
import { readFileSync, mkdirSync, writeFileSync } from 'node:fs'
import { pathToFileURL } from 'node:url'
import { newTemplate, checkTemplate, stringifyTemplate } from '../work/exchange/exchange.js'
import { encodeNative } from '../work/exchange/writer.js'
import { parseBinary } from '../work/exchange/native.js'
import { solve } from '../work/snap/solve.js'

const read = name => JSON.parse(readFileSync(new URL('../work/' + name, import.meta.url)))
const catalog = read('snap/catalog.json')
const known = new Set([...Object.keys(catalog.classes), ...Object.keys(read('output/skins/snap/catalog.json').classes)])
const skins = read('output/manta/manta.json').entries
const dye = { white: 106, cream: 115, gold: 113, tide: 123, teal: 50, navy: 58, pearl: 55, blush: 7 }
const { white, cream, gold, tide, teal, navy, pearl, blush } = dye
const tile = 300

// Reuse the exact skins, host classes and variants of the first edition.
// Every feature can be disabled separately for stock hammer placement tests.
export function buildTail({
  anchor = [0, -17, 0], decor = true, arches = true, rails = true, stairs = true,
  supports = 'pillar', step = 3, floors = 3, width = 'tide', scale = true,
} = {}) {
  const offset = anchor.map(n => tile * n)
  const zones = [], links = [], used = new Set()
  const template = newTemplate('逐潮 · 听潮尾廊')
  template.creator = 'ARK Architect'
  template.description = '接潮汐厅后门，桥脊向南延伸。交替花台、观海拱门和迎宾阶。'
  const deck = 50 + tile * floors
  assert(Number.isInteger(floors) && floors >= 1 && floors <= 3)
  assert(Number.isInteger(step) && step >= 1 && step <= 4)
  assert(['pillar', 'wall'].includes(supports))
  assert(['tide', 'plain', 'full'].includes(width))
  function add(zone, ref, x, row, z, yaw, parent, colors, size = 1) {
    const e = structuredClone(skins[ref - 1])
    const box = e.structure.endsWith('DecorBox_Small_C')
    e.loc = { x: x * tile - offset[0], y: -row * tile - offset[1], z: z - offset[2] }
    e.rot = { pitch: box ? 90 : 0, yaw, roll: 0 }
    e.skinData.stringParams = e.skinData.stringParams.filter(v => !v.startsWith('BSE^'))
    if (scale && size !== 1) e.skinData.stringParams.push('BSE^0|0|0|' + size)
    if (colors) e.colors = Array.isArray(colors)
      ? Array.from({ length: 6 }, (_, i) => colors[i] || 0)
      : Array(6).fill(colors)
    const key = JSON.stringify([e.structure, e.loc])
    assert(!used.has(key), 'Duplicate ' + key)
    used.add(key)
    let socket = null
    if (parent && !box) {
      socket = solve(catalog, parent, e.structure, e.loc, yaw).find(s =>
        Math.hypot(...['x', 'y', 'z'].map(axis => e.loc[axis] - s.loc[axis])) < 0.01 &&
        Math.abs(((s.rot.yaw - yaw + 540) % 360) - 180) < 0.01 &&
        Math.abs(s.rot.pitch) < 0.01 && Math.abs(s.rot.roll) < 0.01)
      assert(socket, 'No snap for ' + zone + ' ' + key)
    }
    links.push([parent ? template.entries.indexOf(parent) + 1 : 0, socket?.to ?? null, socket?.from ?? null])
    template.entries.push(e)
    zones.push(zone)
    return e
  }
  const ids = Array.from({ length: 19 }, (_, i) => i + 8)
  const span = stairs ? [...ids, ...Array.from({ length: floors }, (_, i) => 27 + i)] : ids
  const order = rows => rows.slice().sort((a, b) => Math.abs(a - 17) - Math.abs(b - 17))
  const base = new Map(), pier = new Map(), bridge = new Map()
  for (const row of order(span)) {
    const previous = base.get(row + Math.sign(17 - row))
    base.set(row, add('听潮尾廊 · 龙骨', 1, 0, row, 0, 0, previous))
  }
  // A bay sits directly above a foundation. Use the same Z as the aligned
  // DevKit fixture, not a multiple of the tile height measured from the ground.
  for (const row of order(ids)) {
    if (Math.abs(row - 17) % step && row !== 8 && row !== 26) continue
    let p = base.get(row)
    for (let i = 0; i < floors; i++)
      p = supports === 'pillar'
        ? add('听潮尾廊 · 桥墩', 450, 0, row, 200 + i * tile, 0, p, [navy, gold, tide])
        : add('听潮尾廊 · 桥墩', 23, 0.5, row, 200 + i * tile, 0, p, [navy])
    pier.set(row, p)
  }
  function slab(x, row, p, colors) {
    const e = add(row >= 24 ? '栈桥 · 迎宾台' : '听潮尾廊 · 栈道', 114, x, row, deck, 0, p, colors)
    bridge.set(x + '/' + row, e)
    return e
  }
  const at = (x, row) => bridge.get(x + '/' + row)
  for (const row of order(ids)) {
    const p = pier.get(row) || at(0, row + Math.sign(17 - row))
    assert(p)
    slab(0, row, p, row >= 24 ? tide : row % 4 === 1 ? gold : cream)
  }
  for (const row of ids) for (const s of [-1, 1]) {
    const curved = (Math.floor((row - 8) / 4) % 2 ? 1 : -1) === s
    if (row >= 24 || width === 'full' || (width === 'tide' && curved))
      slab(s, row, at(0, row), row >= 24 ? white : row % 4 === 1 ? tide : white)
  }
  if (stairs) {
    let p = at(0, 26)
    for (let j = 0; j < floors; j++)
      p = add('栈桥 · 迎宾梯', 1710, 0, 27 + j, deck - 150 - tile * j, 90, p)
  }
  if (arches) for (const row of [9, 13, 17, 21, 25])
    add('听潮尾廊 · 花拱', 22, 0, row + 0.5, deck + 150, -90, at(0, row))
  if (rails) for (const row of ids) for (const s of [-1, 1]) {
    const side = at(s, row)
    add('听潮尾廊 · 金栏', row >= 24 ? 1440 : 642, s * (side ? 1.5 : 0.5), row, deck + 50,
      s === 1 ? 0 : 180, side || at(0, row), row >= 24 ? [tide, gold] : [0, gold, navy])
    if (side) for (const d of [-1, 1]) if (!at(s, row + d))
      add('听潮尾廊 · 护栏', 642, s, row + 0.5 * d, deck + 50, -90 * d, side, [0, gold, teal])
  }
  // Decor boxes need a physical ground hit. Every one sits on its own
  // side tile, leaving the full width of the central route clear.
  if (decor) for (const row of ids) for (const s of [-1, 1]) {
    const side = at(s, row)
    if (!side) continue
    const lamp = row === 25 || (row < 24 && row % 4 === 3)
    const ref = lamp ? 449 : [1441, 1523, 1437][row % 3]
    add(lamp ? '听潮尾廊 · 珠灯' : '听潮尾廊 · 花台', ref, s, row, deck,
      (row * 35 * s) % 180, side, lamp ? pearl : [0, blush, 6], lamp ? 0.66 : row >= 24 ? 1.05 : 0.9)
  }
  assert.deepEqual(checkTemplate(template, known).errors, [])
  assert.deepEqual(parseBinary(encodeNative(template)), template)
  return { template, zones, offset, links }
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  const result = buildTail(JSON.parse(process.argv[2] || '{}'))
  const p = new URL('../work/output/ray-tail/', import.meta.url)
  mkdirSync(p, { recursive: true })
  writeFileSync(new URL('tail.json', p), stringifyTemplate(result.template))
  writeFileSync(new URL('tail.template', p), encodeNative(result.template))
  writeFileSync(new URL('tail-info.json', p), JSON.stringify(result))
  console.log(result.template.entries.length, 'pieces', result.offset, 'cm', result.links.filter(v => v[1] !== null).length, 'validated sockets')
}
