// White Ray, split-wing edition. All coordinates before the final translation
// refer to the centre foundation of the original building, in ASA centimetres.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { makeEntry, newTemplate } from '../work/exchange/exchange.js'
import { solve } from '../work/snap/solve.js'
import { Library } from '../work/skins/library.js'

const read = file => JSON.parse(readFileSync(new URL('../work/' + file, import.meta.url)))
const catalog = read('snap/catalog.json')
const db = { ...catalog.classes, ...read('output/skins/snap/catalog.json').classes }
const lib = new Library(read('output/skins/index/all-catalog.json'), db)
const white = 106, ivory = 115, gold = 113, foam = 54, tide = 123, azure = 57, deep = 58
const materials = {
  Floor_Square: [1375642, 48115, 6],
  Pillar: [1176885, 1013, 0],
  Wall: [1062233, 210, 0],
  Ceiling_Square: [1375642, 48115, 36],
  Deck: [1062233, 212, 0],
  Ramp: [1375642, 48115, 24],
  Roof: [1375642, 48115, 24],
}

function piece(kind, loc, yaw, color) {
  const tag = kind === 'Deck' ? 'Ceiling_Square' : kind
  const [id, theme, n] = materials[kind]
  const set = lib.proxySets.get([id, theme].join('|'))
  const look = lib.keys.get([set, tag.toLowerCase(), n].join('|'))
  assert(look && !look.partial && !look.readOnly, 'Missing White Ray appearance: ' + kind)
  const path = lib.paths(look).find(p => db[p].material === '泰克' && p.startsWith('/Game/PrimalEarth/'))
  assert(path, kind)
  const e = lib.apply(makeEntry(path, loc, { yaw }), look)
  e.colors = Array.isArray(color) ? Array.from({ length: 6 }, (_, i) => color[i] || 0) : Array(6).fill(color)
  assert.equal(lib.resolve(e), look)
  return e
}

// Directed socket matches are cached by class pair and relative pose. The
// subsequent ordering requires an already placed parent even on level ground.
const socketCache = new Map()
function seats(a, b) {
  const delta = ['x','y','z'].map(k => b.loc[k] - a.loc[k])
  if (delta.some(v => Math.abs(v) > 300)) return false
  const key = [a.structure, a.rot.yaw, b.structure].join('|')
  if (!socketCache.has(key)) {
    const points = solve(catalog, makeEntry(a.structure, {}, a.rot), b.structure)
    socketCache.set(key, new Set(points.map(({loc, rot}) =>
      [loc.x, loc.y, loc.z, rot.yaw].map(Math.round).join())))
  }
  return socketCache.get(key).has([...delta, b.rot.yaw].join())
}

// X, first and last Y, outward rise in 300 cm storeys. Flat landings at
// the inflections provide actual ceiling sockets to receive vertical piers.
const bays = [
  [5,-6,6,0], [6,-6,6,0], [7,-5,5,0],
  [8,-5,5,-.5], [9,-4,5,-.5], [10,-4,4,0],
  [11,-4,4,-.5], [12,-3,4,-.5], [13,-3,3,0],
  [14,-3,2,0], [15,-2,2,0], [16,-2,2,.5],
  [17,-2,1,.5], [18,-2,1,0], [19,-2,0,.5],
  [20,-2,0,.5], [21,-2,-1,0], [22,-2,-2,1], [23,-2,-2,1]
]
const piers = [
  [5,[-5,-2,0,2,5]], [7,[-4,-2,0,2,4]], [10,[-3,0,3]],
  [13,[-2,1,3]], [15,[-2,1]], [18,[-2,1]], [21,[-2]]
]

// DollhouseDeluxe 48115. The marble skin's two 46 cm borders share a
// channel. Only the outside flights carry gilt, not the whole roof grid.
// Slot indices are zero-based. Solid Concrete's outer shell uses slot 4.
function glaze(x, y, from, to, flat) {
  const front = y === to, back = y === from
  const inset = front ? foam : back ? tide : white
  if (flat) return [0, ivory, 0, 0, inset]
  const edge = front || back
  const top = x === 23 ? ivory : inset
  const belly = back ? azure : front ? tide : ivory
  return [top, belly, edge ? gold : white]
}

export function buildWing({ side = 1, anchor = [side * 14, 0, 0] } = {}) {
  assert(side === 1 || side === -1)
  const name = side === 1 ? '右翼' : '左翼'
  const template = newTemplate('逐潮 · 白鳐 ' + name)
  template.creator = 'ARK Architect'
  template.description = '翼根连接主厅，沿翼向外先降后升。原点为翼下中部地基，需平坦地面。'
  const offset = anchor.map(v => v * 300)
  const zones = []
  const built = template.entries
  let pending = []
  function add(kind, x, y, z, yaw, color, zone) {
    const loc = { x: x * side * 300 - offset[0], y: y * 300 - offset[1], z: z - offset[2] }
    const entry = piece(kind, loc, yaw, color)
    pending.push({ entry, zone: name + ' · ' + zone })
  }
  function lay() {
    while (pending.length) {
      const deferred = []
      for (const child of pending) {
        const e = child.entry
        if (built.length ? built.some(p => seats(p, e)) : Object.values(e.loc).every(n => n === 0)) {
          built.push(e)
          zones.push(child.zone)
        } else deferred.push(child)
      }
      if (deferred.length === pending.length) {
        const first = deferred[0].entry
        throw new Error('No preceding socket for ' + lib.tag(first) + ' at ' +
          JSON.stringify(first.loc) + ', yaw ' + first.rot.yaw + ', remaining ' + deferred.length)
      }
      pending = deferred
    }
  }
  // A branching footing follows the centre rib. No continuous floor under
  // most of the wings, so light can penetrate the underside.
  const footing = []
  const arms = new Map(piers)
  for (let x = 5; x <= 21; x++) {
    const row = arms.get(x) || []
    for (let y = Math.min(0, ...row); y <= Math.max(0, ...row); y++) footing.push([x, y])
  }
  const distance = ([x, y]) => Math.abs(side * x - anchor[0]) + Math.abs(y - anchor[1])
  footing.sort((a,b) => distance(a) - distance(b))
  for (const [x,y] of footing)
    add('Floor_Square', x, y, 0, 0, [0,0,azure,deep,azure], '潮线基座')
  lay()
  const roofs = new Map()
  let level = 5
  for (const [x,from,to,rise] of bays) {
    roofs.set(x, { from, to, level, rise })
    level += rise
  }
  for (let k = 0; k < 7; k++) for (const [x, row] of piers) for (const y of row) {
    const cabin = x <= 7 && Math.abs(y) <= 2
    const h = cabin ? 3 : roofs.get(x).level
    if (k < h)
      add('Pillar', x, y, 200 + k * 300, 0, [k === h-1 ? gold : azure, ivory, tide], '潮汐墩柱')
  }
  lay()
  for (let x = 5; x <= 7; x++) for (let y = -2; y <= 2; y++)
    add('Deck', x, y, 950, 0, [109], '临海木台')
  lay()
  for (let k = 0; k <= 1; k++) {
    for (let y = -2; y <= 2; y++)
      add('Wall', 7.5, y, 1100 + 300*k, side === 1 ? 0 : -180, [tide], '临海玻璃阁')
    for (let x = 5; x <= 7; x++) for (const s of [-1,1])
      add('Wall', x, 2.5*s, 1100 + 300*k, s*90, [tide], '临海玻璃阁')
  }
  lay()
  // Work out from the piers before closing the slope spans. The curved
  // silhouette is made from the physical incline of each piece. Pitch remains 0.
  for (const flat of [true, false]) {
    for (const [x, { from, to, level, rise }] of roofs) {
      if ((rise === 0) !== flat) continue
      const kind = rise === 0 ? 'Ceiling_Square' : Math.abs(rise) === 1 ? 'Roof' : 'Ramp'
      const yaw = side * rise < 0 ? -180 : 0
      for (let y = from; y <= to; y++) {
        const color = glaze(x, y, from, to, flat)
        add(kind, x, y, 50 + (level + rise / 2) * 300, yaw, color, '白瓷卷翼')
      }
    }
    lay()
  }
  return { template, zones, offset }
}
