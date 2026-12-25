// Independent design in 300 cm tile units. Positions are converted to UE centimetres in coord().
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import assert from 'node:assert/strict'
import { Library } from '../work/skins/library.js'
import { newTemplate, makeEntry, checkTemplate, stringifyTemplate } from '../work/exchange/exchange.js'
import { encodeNative } from '../work/exchange/writer.js'
import { parseBinary } from '../work/exchange/native.js'
const root = fileURLToPath(new URL('../', import.meta.url))
const read = (p) => JSON.parse(readFileSync(root + p))
const folder = root + 'work/output/manta/'
const db = { ...read('work/snap/catalog.json').classes, ...read('work/output/skins/snap/catalog.json').classes }
const lib = new Library(read('work/output/skins/index/all-catalog.json'), db)
const t = newTemplate('逐潮 · 云海白鳐')
t.creator = 'ARK Architect'
t.description =
  '原创海上行宫。由尾桥登上潮汐厅，穿过天井下的旋纹石坪，前往双卷翼之间的观海台。东翼茶室，西翼观星卧房。工坊设计稿，支撑、碰撞与自动建造尚未实测。'
const zones = []
let zone = ''
const { sin, cos, hypot, atan2, abs, round, sqrt, PI } = Math
const rad = PI / 180,
  pol = (r, a, z = 0) => [r * cos(a * rad), r * sin(a * rad), z]
const plus = ([x, y, z], [i, j, k]) => [x + i, y + j, z + k]
const blend = (p, q, s) => p.map((x, i) => x + (q[i] - x) * s)
const dec = (x, n = 4) => Number(x.toFixed(n)) || 0
const coord = (a) => ({ x: dec(a[0] * 300), y: dec(a[1] * 300), z: dec(a[2] * 300) })
const W = 106,
  cream = 115,
  ice = 54,
  ocean = 57,
  navy = 58,
  jade = 50,
  tide = 123,
  aqua = 122,
  glow = 55,
  gold = 113,
  amber = 118,
  wood = 109,
  coral = 7
const S = 48115,
  B = 48119
const D = 3.2
const hosts = new Map()
// Catalog IDs are scoped to each Mod. These are deliberate pairs for this design.
const modByTheme = {
  2: 1308587, // Trees
  3: 1376200, 6: 1376200, // ElvenStructureSkins
  9: 1247925, // Vines
  210: 1062233, 212: 1062233, // ArkitectsParadise
  1012: 1176885, 1013: 1176885, // Skins_ModernPlaster
  3337: 1263098, // OrientalSanctum
  [S]: 1375642, [B]: 1375642, // DollhouseDeluxe
}
function appearance(tag, cid, n) {
  const mod = modByTheme[cid]
  assert(mod, 'No source Mod for ' + cid)
  const s = lib.proxySets.get(mod + '|' + cid)
  const a = lib.keys.get(s + '|' + tag.toLowerCase() + '|' + n)
  assert(a && !a.partial && !a.readOnly, 'unavailable ' + [mod, cid, tag, n])
  return a
}
function put(tag, pos, yaw, cid, n, dye = 0, scale = 1, pitch = 0, roll = 0) {
  const a = appearance(tag, cid, n)
  if (!hosts.has(tag)) {
    const host = lib.paths(a).find((p) => db[p].material === '泰克') ?? lib.paths(a)[0]
    assert(host, tag)
    hosts.set(tag, host)
  }
  const e = lib.apply(
    makeEntry(hosts.get(tag), coord(pos), { yaw: dec(yaw), pitch: dec(pitch), roll: dec(roll) }),
    a,
  )
  if (dye) e.colors = Array.isArray(dye) ? Array.from({ length: 6 }, (_, i) => dye[i] || 0) : Array(6).fill(dye)
  scale = dec(scale, 4)
  if (scale !== 1) {
    const s = lib.sets[a.s],
      [lo, hi] = s.extents || [0, 0]
    assert(s.scale && scale >= lo && scale <= hi, JSON.stringify({ tag, cid, n, scale, lo, hi }))
    e.skinData.stringParams.push('BSE^0|0|0|' + scale)
  }
  assert(lib.resolve(e) === a, tag + ' ' + cid + ' ' + n)
  zones.push(zone)
  t.entries.push(e)
  return e
}
function box(n, p, size = 1, yaw = 0, dye = 0, pitch = 90, roll = 0, cid = B) {
  return put('DecorBox_Small', p, yaw, cid, n, dye, size, pitch, roll)
}
function slab(p, color, yaw = 0, pitch = 0, roll = 0, size = 1, v = 36) {
  const q = size <= 0.605 && v === 36
  return put(q ? 'Ceiling_Quarter' : 'Ceiling_Square', p, yaw, S, v, color, q ? size * 2 : size, pitch, roll)
}
function wedge(p, color, yaw, pitch = 0, roll = 0, size = 1, n = 54) {
  return put('Ceiling_Triangle', p, yaw, S, n, color, size, pitch, roll)
}
function rod(a, b, col = gold, width = 1) {
  // Thin, thick or half pillar chosen so the shaft thickness remains consistent.
  const [dx, dy, dz] = b.map((x, i) => x - a[i]),
    len = hypot(dx, dy, dz)
  const count = Math.max(1, round(len / width))
  const size = len / count
  const fat = width >= 1.7,
    half = width <= 0.62
  const path = fat ? 'Pillar_Flat' : half ? 'Pillar_Flat_Half_Thin' : 'Pillar_Flat_Thin'
  for (let i = 0; i < count; i++)
    put(
      path,
      blend(a, b, (i + 0.5) / count),
      atan2(dy, dx) / rad - 90,
      S,
      4,
      col,
      (half ? 2 : 1) * (size + 0.012),
      0,
      -atan2(dz, hypot(dx, dy)) / rad,
    )
}
function arc(r, z, col, steps = 24, width = 1, start = 0, length = 360, offset = [0, 0, 0]) {
  const p = (i) => plus(offset, pol(r, start + (length * i) / steps, z))
  for (let i = 0; i < steps; i++) rod(p(i), p(i + 1), col, width)
}
function band(r, z, n, size, col, pitch = 0, twist = 0, skin = 36, offset = 0) {
  for (let i = 0; i < n; i++) {
    const a = (360 * i) / n + offset
    slab(pol(r, a, z + (i % 2) * 0.012), typeof col === 'function' ? col(i) : col, a + twist, pitch, 0, size, skin)
  }
}
function along(p, q, col, v = 5, scale = 1) {
  const [dx, dy, dz] = q.map((a, i) => a - p[i]),
    length = hypot(dx, dy, dz)
  put(
    'Railing',
    blend(p, q, 0.5),
    atan2(dy, dx) / rad - 90,
    S,
    v,
    col,
    scale * length,
    0,
    -atan2(dz, hypot(dx, dy)) / rad,
  )
}
const pair = [-1, 1]

function core() {
  zone = '藏潮阁 · 基座与下舱'
  // The first structure is the physical centre of the plinth.
  const cells = []
  for (let x = -8; x <= 8; x++) for (let y = -8; y <= 8; y++) cells.push([x, y])
  cells.sort(([x, y], [a, b]) => hypot(x, y) - hypot(a, b))
  const base = (x, y) => abs(x) <= 2 && abs(y) <= 2 && abs(x) + abs(y) < 4
  for (const [x, y] of cells) if (base(x, y)) put('Floor_Square', [x, y, 0], 0, S, 6, [0, 0, ocean, navy, ocean])
  for (const [x, y] of cells)
    if (base(x, y))
      for (const a of [0, 90, 180, 270]) {
        const [u, v] = pol(1, a).map(round)
        if (base(x + u, y + v)) continue
        const b = [x + u / 2, y + v / 2, 0],
          door = (x === 0 && v === 1) || (y === 0 && u !== 0)
        if (door) put('Wall_Doorway_Double', plus(b, [0, 0, 0.7]), a, 1012, 0, [cream, tide, gold, navy])
        else put('Wall', plus(b, [0, 0, 0.7]), a, 210, 0, [tide])
        for (let z of [1.7, 2.7]) put('Wall', plus(b, [0, 0, z]), a, 210, 0, [navy])
      }
  for (let i = 0; i < 8; i++) {
    const a = i * 45 + 22.5
    rod(pol(2.33, a, 0.2), pol(4.7, a, 3.14), ocean, 2)
    rod(pol(2.58, a, 0.17), pol(5.38, a, 3.17), gold, 2)
  }
  zone = '潮汐大厅 · 主层楼板'
  const deck = (x, y) =>
    hypot(x, y) <= 5.35 ||
    (abs(x) < 8 && abs(y) <= 2) ||
    (abs(y - 5) <= 1 && abs(x) <= 3) ||
    (y >= -7 && y <= -4 && abs(x) <= 2)
  for (const [x, y] of cells)
    if (deck(x, y)) {
      if (x === -6 && y === -1) continue
      let d = hypot(x, y)
      if ((d > 4.7 && abs(x) <= 2) || (abs(x) >= 5 && abs(y) <= 2))
        put('Ceiling_Square', [x, y, D], 90, 212, 0, [wood])
      else slab([x, y, D], d < 3.85 ? ocean : d < 4.6 ? cream : navy, 0, 0, 0, 1, 6)
    }
  // Below the two room floors are paired stone cantilevers and a central keel.
  for (let s of pair)
    for (let j of [-2, 2]) {
      rod([2 * s, j, 0.46], [7.2 * s, j, 3.1], navy, 1.9)
      rod([2 * s, j, 0.71], [7.2 * s, j, 3.08], gold, 1.25)
    }
  // Two practical rooms behind the colonnade, with openings in line with the main aisle.
  zone = '翼根 · 双侧工坊'
  for (let s of pair) {
    for (let j of [-2, -1, 0, 1, 2]) {
      for (let x of [4.5, 7.5]) {
        const pos = [s * x, j, D + 0.5]
        if (x === 4.5 && abs(j) < 2) put('Wall_Doorway_Double', pos, 90 + 90 * s, 1013, 0, [W, jade, amber])
        else put('Wall', pos, s > 0 ? 0 : 180, 210, 0, [tide])
        put('Wall', plus(pos, [0, 0, 1]), s > 0 ? 0 : 180, 210, 0, [tide])
      }
    }
    for (let k of pair)
      for (let i = 5; i <= 7; i++)
        for (let h = 0; h < 2; h++) put('Wall', [s * i, k * 2.5, D + 0.5 + h], k * 90, 210, 0, [tide])
  }
  zone = '潮汐之眼 · 旋纹地坪'
  // Fan-shaped whorls inlaid into the marble. A separate, concentric walk ring stays clear.
  arc(3.08, D + 0.045, gold, 24)
  arc(2.92, D + 0.05, tide, 18)
  arc(1.07, D + 0.062, gold, 12)
  for (let i = 0; i < 12; i++) {
    const a = i * 30
    wedge(pol(1.54, a, D + 0.075), i % 2 ? glow : ice, a + 22, 0, 0, 0.79)
    wedge(pol(2.27, a + 12, D + 0.08), i % 2 ? aqua : tide, a + 196, 0, 0, 1.08)
    wedge(pol(2.48, a + 26, D + 0.1), i % 2 ? gold : W, a + 45, 0, 0, 0.58, 56)
    wedge(pol(0.49, a, D + 0.064 + (i % 2) * 0.012), i % 2 ? ice : tide, a + 180, 0, 0, 0.51)
  }
  box(6, [0, 0, D + 0.1], 0.85)
  box(5, [0, 0, D + 0.09], 1.13, 0, [gold, amber, gold], 90, 0, 3337)
  box(96, [0, 0, D + 0.36], 0.95, 0, glow)
  zone = '潮汐之眼 · 海冠与环廊'
  for (let i = 0; i < 16; i++) {
    const a = (360 * (i + 0.5)) / 16
    for (let j = 0; j < 3; j++) put('Pillar', pol(4.02, a, D + 0.5 + j), a, 1013, 0, [cream, gold, tide])
    rod(pol(4.04, a, D + 3), pol(3.36, a, 7.32), gold, 1)
    if (i % 4 === 0) rod(pol(4.08, a, D + 2.5), pol(4.95, a, 6.12), jade, 1)
  }
  band(4.51, 6.39, 18, 1.83, navy, -12)
  band(4.52, 6.71, 20, 1.74, cream, -19)
  band(3.56, 7.22, 20, 1.47, W, -30, 4)
  arc(5.13, 6.23, gold, 20, 1.68)
  arc(5.18, 6.44, tide, 20, 1.68)
  arc(3.13, 7.63, amber, 24, 1)
  for (let i = 0; i < 24; i++) {
    const a = 15 * i + 7.5
    rod(pol(5.29, a, 6.52), pol(3.06, a, 7.64), gold, 1.47)
    along(pol(3.06, a, 7.78), pol(3.06, a + 15, 7.78), [0, gold, tide], 4)
  }
  box(6, [0, 0, 7.63], 2.79)
  for (let i = 0; i < 12; i++) {
    const a = 30 * i + 7.5
    wedge(pol(3.23, a, 7.97), i % 2 ? tide : jade, a, 53, 0, 1.04)
    box(96, pol(3.5, a, 8.26), 0.42, a, glow)
  }
}
function wings() {
  // March in one actual ceiling length per rib. Surfaces meet along a common
  // hinge line even though the pitch changes between successive panels.
  const widths = [13, 13, 12, 11, 10, 9, 8, 7, 6, 6, 5, 4, 4, 3, 3, 2, 2, 1, 1]
  for (const s of pair) {
    const sign = s < 0 ? '左翼' : '右翼'
    const h = s < 0 ? 1 : 0.83
    const samples = [[4.5, 6.24]]
    const front = (i) => 6.47 - 0.159 * i - 0.0151 * i * i

    const thick = (i) => 0.69 - 0.026 * i
    for (const slope of [-14, -19, -23, -23, -21, -16, -12, -7, -2, 3, 8, 12, 17, 22, 27, 31, 35, 39, 43]) {
      const [x, z] = samples.at(-1),
        b = slope * rad * (slope > 0 ? h : 1)
      samples.push([x + cos(b), z + sin(b)])
    }
    const pick = (i, y = 0, dz = 0) => {
      const [x, z] = samples[Math.min(i, samples.length - 1)]
      return [x * s, y, z + dz]
    }
    for (let i = 0; i < widths.length; i++) {
      let a = pick(i),
        b = pick(i + 1)
      let [x, , z] = blend(a, b, 0.5),
        yaw = s < 0 ? 180 : 0
      const pitch = atan2(b[2] - a[2], abs(b[0] - a[0])) / rad
      const f = front(i + 0.5),
        num = widths[i]
      const gap = thick(i + 0.5)
      for (let j = 0; j < num; j++) {
        const y = f - j - 0.5
        zone = sign + ' · 白瓷覆羽'
        let col = j === 0 && i < 16 ? ice : W
        if (j === num - 1 && i < 14) col = tide
        if (j === num - 2 && i < 9) col = glow

        slab([x, y, z], col, yaw, pitch, 0, 1, 36)
        zone = sign + ' · 深海腹甲'
        if (i >= 14) {
          slab([x, y, z - gap], j === 0 ? jade : ocean, yaw, pitch, 0, 1, 36)
        } else if (i % 2 === 0 && j % 2 === 0 && j + 1 < num) {
          const center = blend(a, pick(i + 2), 0.5)
          const angle = atan2(pick(i + 2)[2] - a[2], abs(pick(i + 2)[0] - a[0])) / rad
          slab([center[0], y - 0.7, center[2] - gap], j === 0 ? jade : ocean, yaw, angle, 0, 2, 36)
        }
      }
      zone = sign + ' · 双层金边'
      const leading = (k) => pick(k, front(k), 0.03)
      const hem = (k) => pick(k, front(k) - 0.06, -thick(k) + 0.005)
      rod(leading(i), leading(i + 1), gold, 1)
      rod(hem(i), hem(i + 1), tide, 1.85)
      const rear = (k) =>
        pick(k, front(k) - ((widths[k] || widths[i]) + (widths[k - 1] || widths[i])) / 2 + 0.19, 0.03)
      rod(rear(i), rear(i + 1), gold, 1.74)
      zone = sign + ' · 翼下肋架'
      if (i % 3 === 0) {
        rod([x, f - 0.13, z - gap - 0.045], [x, f - num + 0.15, z - gap - 0.045], gold, 1.94)
        rod([x, f - 0.12, z - gap], [x, f - 0.12, z], gold)
      }
      zone = sign + ' · 流线嵌饰'
      for (let [lane, c, d] of [
        [0.27, tide, 0.115],
        [0.31, gold, 0.147],
      ]) {
        let mid = (k) =>
          pick(k, front(k) - (lane * ((widths[k] || widths[i]) + (widths[k - 1] || widths[i]))) / 2, d)
        rod(mid(i), mid(i + 1), c, 1)
      }
      if (i < 14) wedge([x, f - num * 0.47, z + 0.056], tide, -90, 0, -pitch * s, 0.79, 56)
    }
    const end = samples.length - 1,
      [x, z] = samples[end]
    const y = front(end - 0.5) - 0.5
    const r = 43 * h * rad
    wedge(
      [s * (x + (sqrt(3) / 4) * cos(r)), y, z + (sqrt(3) / 4) * sin(r)],
      gold,
      s < 0 ? 180 : 0,
      43 * h,
      0,
      1,
      56,
    )
    // Fluted struts support the reading rooms under the inboard wing.
    zone = sign + ' · 翼根撑梁'
    for (const j of pair) {
      rod([s * 2.35, j * 1.55, 0.44], pick(9, j * 1.63, -0.48), tide, 2.1)
      rod([s * 6.5, j * 2.36, 3.21], pick(7, j * 1.96, -0.5), gold, 1.48)
      rod([s * 4.5, j * 2.5, D], pick(0, j * 2.5, -0.1), gold)
    }
  }
}
// A pair of tapering cephalic fins enclosing the open crescent court.
// The lower walk follows each white ribbon before the tips curl skyward.
function fins() {
  for (let s of pair) {
    zone = '听海月庭 · 双卷角'
    const pts = [
      [4.75, 4.46, 6.16],
      [4.78, 5.76, 6.13],
      [4.86, 6.88, 5.57],
      [4.73, 7.99, 5.02],
      [4.4, 9.1, 4.77],
      [3.9, 10.05, 4.98],
      [3.35, 10.72, 5.59],
      [2.85, 11.04, 6.42],
      [2.4, 11.11, 7.24],
    ].map(([x, y, z]) => [s * x, y, z])
    for (let i = 0; i < pts.length - 1; i++) {
      const a = pts[i],
        b = pts[i + 1],
        mid = blend(a, b, 0.5)
      const [dx, dy, dz] = b.map((v, k) => v - a[k]),
        yaw = atan2(dy, dx) / rad,
        pitch = atan2(dz, hypot(dx, dy)) / rad
      const size = hypot(dx, dy, dz)
      slab(mid, i === 7 ? ice : W, yaw, pitch, 0, size + 0.08)
      slab(plus(mid, [0, 0, -0.27]), navy, yaw, pitch, 0, size + 0.09)
      rod(plus(a, [0.55 * s, 0, 0]), plus(b, [0.55 * s, 0, 0]), gold, 1.28)
      rod(plus(a, [-0.5 * s, 0, -0.05]), plus(b, [-0.5 * s, 0, -0.05]), tide, 1.8)
      if (i >= 3 && i !== 7) box(96, plus(mid, [s * 0.34, 0, 0.08]), 0.32, yaw, glow)
    }
    box(96, pts.at(-1), 0.82, s * 32, aqua)
    rod([s * 4.45, 5.72, D], [s * 4.46, 5.92, 6.12], gold)
    for (let j = 0; j < 4; j++) {
      const x = s * (j === 3 ? 3.75 : 4)
      const y = j + 6
      for (let k = 0; k < (j === 0 ? 1 : 2); k++)
        slab([x - k * s, y, D - 0.016 * j], k ? ice : tide, 0, 0, 0, 1, 6)
      if (j === 1 || j === 3) {
        rod([x, y, D], [x + s * 0.5, y + 0.15, j === 3 ? 4.87 : 5.55], gold)
        rod([x, y, D - 0.1], [s * 2.17, 2.5, 0.38], navy, 2.4)
      }
      if (j > 0) along([x - 1.5 * s, y - 0.5, D + 0.18], [x - 1.5 * s, y + 0.5, D + 0.18], [0, gold, jade], 4)
      if (j === 3) {
        wedge([x - 0.5 * s, y + 0.77, D - 0.03], gold, 90, 0, 0, 1.25, 56)
        box(40, [x, y, D + 0.03], 1.17, 25 * s, [coral, coral, 5])
      }
    }
    for (let j of [4, 5]) slab([4 * s, j, D], cream, 0, 0, 0, 1, 6)
    for (let j of [1, 2, 3]) {
      const x = s * j
      if (j < 3) put('Railing', [x, 6.46, D + 0.17], 90, 6, 0, [jade, gold])
      box(39, [x, 6.06, D + 0.025], 0.86, j * 41 * s, [0, coral, 0])
    }
    box(65, [1.45 * s, 5.18, D + 0.02], 0.98, 270, [gold, wood, tide])
    put('Railing', [s * 2.69, 4.93, D + 0.22], 90, 6, 0, [tide, gold])
  }
  put('Railing', [0, 6.46, D + 0.17], 90, 6, 0, [jade, gold])
}
// A sinuous jetty. Stations are tangential to the approach line, in tile units.
function tail() {
  const pt = (u) => [1.24 * sin(u * 0.305) * Math.min(1, u / 6), -7 - u, D]
  const line = (u, w = 0, h = 0) => {
    const a = pt(u - 0.01),
      b = pt(u + 0.01)
    const yaw = atan2(b[0] - a[0], a[1] - b[1]) / rad
    return plus(pt(u), pol(w, yaw, h))
  }
  for (let j = 0; j < 17; j++) {
    zone = '听潮尾廊 · 栈道'
    const a = pt(j - 0.5),
      b = pt(j + 0.5)
    const yaw = atan2(b[0] - a[0], a[1] - b[1]) / rad
    if (j > 0) slab(line(j, 0, (j % 2) * 0.012), j % 4 === 0 ? gold : cream, yaw, 0, 0, 1.16, 6)
    for (let s of pair) {
      zone = '听潮尾廊 · 栈道'
      let near = line(j - 0.5, s * 0.68, 0.12),
        far = line(j + 0.5, s * 0.68, 0.12)
      along(near, far, [0, gold, navy], 4)
      if (j > 0) slab(line(j, 0.57 * s, -0.085 + (j % 2) * 0.012), jade, yaw, 0, 0, 0.54)
      if (j % 2 === 0) {
        const p = line(j, s * 0.7, 0.03)
        if (j % 4 === 0) {
          zone = '听潮尾廊 · 花拱'
          let q = line(j, s * 0.9, 1.26),
            r = line(j, s * 0.52, 2.12)
          rod(p, q, tide, 1.2)
          rod(q, r, gold)
          rod(r, line(j, 0, 2.29), gold, 0.66)
          box(39, q, 0.75, j * 15 + 90 * s, [0, 7, 93])
          box(38, r, 1.25, j * 45, [0, coral, 6])
        } else box(40, p, 0.88, j * 75, [0, coral, 6])
      }
    }
    if (j % 4 === 0) {
      zone = '听潮尾廊 · 珠灯'
      box(6, line(j, 0, 1.12), 1.03, yaw + 90, 0, 0)
      box(96, line(j, 0, 2.15), 0.61, yaw, glow, -90)
      if (j > 0) {
        zone = '听潮尾廊 · 桥墩'
        const k = pt(j)
        put('Floor_Square', [k[0], k[1], 0], yaw, S, 36, ocean)
        for (let s of pair) rod([k[0], k[1], 0.15], line(j, s * 0.68, -0.025), navy, 1.5)
      }
    }
  }
  zone = '栈桥 · 迎宾台'
  for (let x = -1; x <= 1; x++)
    for (let y = 0; y <= 2; y++) {
      const p = plus(pt(17), [x, -y, 0.022])
      slab(p, x === 0 ? tide : W, 0, 0, 0, 1, 6)
      if (x && y !== 1) box(39, plus(p, [0.29 * x, 0, 0.025]), 1.06, x * 40, [0, coral, 5])
      if (x) put('Railing', plus(p, [0.49 * x, 0, 0.19]), x > 0 ? 0 : 180, 6, 0, [tide, gold])
    }
  for (let s of pair) {
    for (let j = 0; j < 3; j++) {
      if (s === 1) put('Stairs', plus(pt(17), [0, -3 - j, -0.5 - j]), 90, 1013, 0, [cream, tide, gold])
      rod(plus(pt(17), [s * 0.54, -2.5 - j, 0.01 - j]), plus(pt(17), [s * 0.54, -3.5 - j, -0.99 - j]), gold)
    }
  }
}
function garden() {
  for (let s of pair) {
    zone = '云上花园 · 白鳐肩台'
    // Entry under the terraced rear canopy is open along the centre line.
    for (let j = 3; j <= 7; j++) {
      const f = j - 3
      const h = 6.1 - 0.082 * f
      for (let k = 0; k < 2; k++) {
        let x = 3 + k
        slab([x * s, -j, h], k ? W : ice, 0, 0, -4.7)
        if (j >= 4 && (x === 4 || j >= 5)) slab([x * s, -j, D], k ? tide : cream)
      }
      if (j === 5 || j === 7) {
        put('Railing', [2.53 * s, -j, h + 0.16], s > 0 ? 180 : 0, 6, 0, [tide, gold])
        box(39, [2.94 * s, -j, h + 0.05], 1.35, 35 * j, [0, coral, 6])
      }
      if (j === 5 || j === 7) {
        for (let k = 0; k < 2; k++) put('Pillar', [s * 3.84, -j, D + 0.5 + k], 0, 1013, 0, [gold, cream, jade])
        rod([s * 3.84, -j, D + 1.94], [s * 3.84, -j, h], gold)
        put('DecorBox_Medium', [s * 3.82, -j, h], s * 65 + f * 15, 2, 1, 0, j === 5 ? 0.89 : 0.65, 90)
      }
    }
    for (let i = 0; i < 3; i++) {
      const x = s * (2 + i)
      // A stepped tail fairing gathers the two rear hips into the bridge.
      const z = 5.66 - 0.18 * i
      slab([x, -7.79, z], W, s * 11, 0, -21, 1.36)
      wedge([x * 0.93, -8.88, z - 0.46], tide, -90, -23, 0, 1.34)
      rod([x, -7.1, z + 0.19], [x * 0.92, -9.32, z - 0.7], gold, 1.38)
      if (i > 0) box(41, [x, -7.5, z + 0.17], 1.14, 39 * i, [0, coral, 6])
      if (i > 0) box(22, [x, -8.26, z - 0.19], 1.13, 90, 0, 0, 0, 9)
    }
    for (let j of [5, 6, 7]) {
      const y = -j
      if (j !== 6) put('Railing', [s * 4.5, y, D + 0.18], 90 * (1 - s), 6, 0, [jade, gold])
      if (j === 7) rod([2 * s, -1.92, 0.38], [s * 4.26, y, D - 0.09], ocean, 2.5)
    }
    slab([s * 5, -6, D], jade)
    for (let dy of [-0.5, 0.5]) put('Railing', [s * 5, -6 + dy, D + 0.18], dy * 180, 6, 0, [jade, gold])
    put('Railing', [s * 5.5, -6, D + 0.18], 90 * (1 - s), 6, 0, [jade, gold])
    put('Wall_Doorway_Double', [s * 3, -7.46, D + 0.5], -90, 1012, 0, [cream, tide, gold])
    for (let u = 0; u < 3; u++)
      put('Ladder', [s * 4.56, -6, D + 0.5 + u], s > 0 ? 0 : 180, 3, 0, [gold, wood, jade])
    zone = '听海月庭 · 翼根花架'
    for (let i = 0; i < 4; i++) {
      const x = s * (3.53 + i * 0.97)
      const z = 6.21 - 0.273 * i
      if (i === 0) slab([x, 4.71, z], W, 0, 0, 0, 1.95)
      box(40, [x, 5.23, z + 0.1], 1.52, 63 * i, [0, coral, 6])
      if (i === 1 || i === 2) put('DecorBox_Medium', [x, 4.6, z + 0.04], s * 90 + 31 * i, 2, 3, 0, 1.54, 90)
      box(22, [x, 5.56, z], 0.83, 90, 0, 0, 0, 9)
    }
    for (let y of [3, 4, 5]) {
      put('Railing', [s * 4.45, y, D + 0.18], 90 * (s - 1), 6, 0, [jade, gold])
      box(40, [s * 4.08, y, D + 0.04], 1.09, 28 * y, [7, 0, 6])
    }
    for (const y of [-3.45, 3.45]) {
      box(46, [s * 2.08, y, D + 0.02], 1, 0, [gold, cream, tide])
      box(39, [s * 2.08, y, D + 0.57], 0.82, 17, [0, coral, 6])
    }
  }
  zone = '藏潮阁 · 内梯'
  // The hatch lives in the west room; keep the entire mosaic walkable.
  for (let x = -3; x >= -6; x--) {
    put('Floor_Square', [x, 0, 0], 0, S, 6, [0, 0, ocean, navy, ocean])
    put('Railing', [x, 0.48, 0.38], 90, 6, 0, [tide, gold])
    if (x > -6) put('Railing', [x, -0.48, 0.38], -90, 6, 0, [tide, gold])
  }
  put('Floor_Square', [-6, -1, 0], 0, S, 6, [0, 0, ocean, navy, ocean])
  for (let k = 0; k < 3; k++) put('Ladder', [-6, -1.38, 0.7 + k], 90, 3, 0, [gold, wood, jade])
  for (let s of pair) {
    put('Railing', [-6 + 0.5 * s, -1, D + 0.19], 90 * (1 - s), 6, 0, [tide, gold])
    put('Railing', [-6.48, (s - 1) / 2, 0.38], 180, 6, 0, [tide, gold])
  }
  put('Railing', [-6, -1.48, D + 0.19], -90, 6, 0, [tide, gold])
  for (let i = 0; i < 4; i++) slab(pol(0.39, i * 90, 0.21), navy, i * 90, 0, 0, 0.5)
  zone = '云上花园 · 后殿雨棚'
  // Rear canopy fan, carried by the last arch.
  for (let s of pair) {
    for (let k = 0; k < 3; k++) {
      const x = s * (k + 0.58)
      const q = 6 - 0.12 * k + 0.013 * s
      slab([x, -5.66, q], cream, 0, 0, -14, 1.97)
      slab([x, -6.98, q - 0.34], W, 0, 0, -14, 1.27)
      rod([x, -4.68, q + 0.41], [x, -7.5, q - 0.39], gold, 1.5)
    }
    rod([s * 0.6, -7.59, 5.56], [s * 2.47, -7.47, 5.5], jade, 1.6)
    rod([s * 0.97, -7.12, D], [s * 0.97, -7.12, 5.54], gold)
  }
}
function parlours() {
  const fabric = [cream, gold, tide],
    blue = [jade, gold, ice]
  for (const s of pair) {
    zone = s > 0 ? '东翼 · 临海茶室' : '西翼 · 观星卧房'
    // Brass skirting below the glass, with low sills and vertical mullions.
    const X = s * 7.43
    for (let k of pair) {
      rod([X, 0, D + 0.08], [X, k * 2.45, D + 0.08], gold, 1.28)
      rod([X, k * 1.46, D], [X, k * 1.46, D + 1.85], gold, 1.25)
      rod([X, k * 2.42, D], [X, k * 2.42, D + 1.79], tide, 1.23)
      rod([X, k * 2.42, D + 0.085], [s * 4.56, k * 2.42, D + 0.085], tide, 1.25)
      box(54, [s * 7, k * 2, D + 0.02], 0.92, 17 * k, fabric)
      box(96, [s * 6.14, k * 1.67, D + 1.79], 0.46, 45, glow, -90)
      rod([s * 6.14, k * 1.67, D + 1.78], [s * 6.14, k * 1.67, D + 2.01], gold, 0.5)
    }
    box(61, [s * 4.98, 1.9, D + 0.02], 0.87, s * 34, blue)
  }
  zone = '东翼 · 临海茶室'
  box(68, [6.07, 1.14, D + 0.015], 1.18, 90, fabric)
  box(58, [6.04, 1.14, D + 0.34], 0.55, 21, blue)
  box(80, [6.05, 1.98, D + 0.02], 1, 90, fabric)
  box(67, [6.75, 0.64, D + 0.02], 0.94, 26, blue)
  box(67, [5.33, 0.64, D + 0.02], 0.94, 154, blue)
  box(81, [6.98, -0.69, D + 0.02], 0.88, 0, fabric)
  box(52, [6.94, 0.08, D + 0.02], 0.89, 25, blue)
  zone = '西翼 · 观星卧房'
  for (let i = 0; i < 2; i++) box(69, [-6.48 + 0.48 * i, 1.42, D + 0.02], 1.14, 90, blue)
  box(68, [-5.17, 1.12, D + 0.02], 0.76, 0, fabric)
  box(59, [-5.17, 1.12, D + 0.23], 0.51, 67, blue)
  box(81, [-6.97, 0, D + 0.02], 1, 180, fabric)
  box(52, [-5.04, -1.96, D + 0.02], 1, 160, blue)
  zone = '栈桥 · 迎宾台'
  for (let s of pair) {
    put('Railing', [-1.11 + s, -26.49, D + 0.21], -90, 6, 0, [tide, gold])
    const x = -1.1 + s * 0.54
    box(46, [x, -26.33, D + 0.03], 0.95, s * 13, fabric)
    box(96, [x, -26.33, D + 0.67], 0.35, 0, glow)
  }
}
core()
wings()
fins()
tail()
garden()
parlours()
assert(t.entries.length <= 2000, 'exceeds single-template budget')
const seen = new Set()
for (const part of t.entries) {
  const key = JSON.stringify([part.loc, part.rot, part.structure])
  assert(!seen.has(key), 'Duplicate ' + key)
  seen.add(key)
}
const counts = {}
for (let q of zones) counts[q] = (counts[q] || 0) + 1
console.log(counts, t.entries.length, lib.summary(t.entries))
const verdict = checkTemplate(t, new Set(Object.keys(db)))
assert(!verdict.errors.length, verdict.errors.join(', '))
mkdirSync(folder, { recursive: true })
const raw = stringifyTemplate(t)
const archive = { arkArchitect: 1, locked: [], ref: -1, survey: { layers: [] }, templateText: raw }
writeFileSync(folder + 'manta.json', raw)
writeFileSync(folder + 'WhiteRay.arkwork', JSON.stringify(archive))
writeFileSync(folder + 'zones.json', JSON.stringify({ zones, counts }, null, 1))
{
  const encoded = encodeNative(t)
  assert.deepEqual(parseBinary(encoded), t)
  writeFileSync(folder + 'WhiteRay.template', encoded)
}
